# LastMile Optimizer — Architecture Overview

This document summarises the architecture fixed during Phase 1 and the system built
across Phases 2-7: containerised infrastructure, data preparation, geospatial
processing, model training, model serving and the integrated frontend.

## Layers

1. **Data sources** — lecturer-provided `amazon_delivery.csv` plus generated
   complementary data (agents, routes, GPS traces, delivery attempts).
2. **Ingestion and object storage** — MinIO with `raw`, `processed` and `models`
   buckets, keeping original and derived data separated.
3. **Processing and geospatial analytics** — Apache Spark and Apache Sedona.
4. **Machine learning** — Spark MLlib Gradient Boosted Trees classifier.
5. **Application backend** — FastAPI exposing health, predictions and prediction
   history.
6. **Application storage** — MongoDB for prediction history.
7. **Frontend** — React driver interface and operations dashboard, served by nginx.

## Service topology

```
+-----------+      +-----------+      +-----------+
|  MinIO    | <--> |  Spark    | <--> |  MLlib    |
| raw/proc/ |      | + Sedona  |      |  GBT      |
| models    |      +-----------+      +-----------+
+-----------+             |                 |
      ^                   v                 v
      |            +---------------------------+
      |            |        FastAPI            |
      |            |  /health /predict /history|
      |            +---------------------------+
      |                 |             |
      |                 v             v
      |            +--------+    +-----------+
      |            | MongoDB|    |  React    |
      |            +--------+    |  + nginx  |
      |                          +-----------+
      +-------------------------------^
                    model-init
```

All services share the Docker bridge network `lastmile-net` and resolve each other
by service name (`minio`, `mongo`, `backend`, `spark-master`). The browser talks only
to nginx, which proxies `/api` to the backend.

## Concrete setup by phase

### Phase 2 — infrastructure

- `infrastructure/docker-compose.yml` defines MinIO, MongoDB, the one-shot
  `minio-init` bucket bootstrap, a named `model-init` uploader, the backend, the
  frontend, and profiled Spark services.
- Named volumes `minio-data` and `mongo-data` persist state across restarts.
- Healthchecks gate dependent services (`minio-init`, `model-init`, `backend`).
- Configuration is supplied through `.env` (template in `.env.example`).

### Phase 3 — data products

| Table | Rows | Storage |
| --- | --- | --- |
| `deliveries_clean` | 43,739 | `processed/deliveries_clean.parquet` |
| `agents` | 1,017 | `processed/agents.parquet` |
| `routes` | 17,545 | `processed/routes.parquet` |
| `delivery_attempts` | 46,383 | `processed/delivery_attempts.parquet` |
| `gps_traces` | 1,030,497 | `processed/gps_traces.parquet` |

The original file, synthetic CSVs, data dictionary and manifests sit under `raw/`.
All generated rows carry `is_synthetic = 1`. Validation passes 41/41 checks, and
Spark reads every processed table both locally and from MinIO over S3A.

### Phase 4 — geospatial processing

`spark/jobs/geospatial_processing.py` runs with Spark 3.5.1 and Sedona 1.6.1 and
writes:

| Output | Rows |
| --- | --- |
| `gps_segments` | 987,914 |
| `attempt_trajectories` | 42,583 |
| `route_trajectories` | 17,545 |
| `zone_features` | 145 |
| `failure_hotspots` | 40 |
| `attempt_spatial_features` | 42,583 |

`geospatial_summary.json` records an overall primary failure rate of 0.1777, a 5 km
hotspot radius and a minimum of 10 primary attempts per hotspot. The attempt-level
feature table excludes the failure label to prevent leakage.

### Phase 5 — model training

`scripts/run_phase5.py` joins the label, assembles ten pre-departure features and
trains a GBT classifier (80/20 split, 34,163 train / 8,420 test rows). Results:
PR-AUC 0.214 and ROC-AUC 0.573. The model is saved to `ml/models/gbt_phase5` (about
0.07 MB) and metrics to `ml/reports/metrics_5.json`.

### Phase 6 — model serving

`backend/app/predict.py` loads the model lazily, scores on the JVM through the
PySpark gateway, and exposes:

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | readiness and model-loaded status |
| GET | `/predict` | prediction from the ten query parameters |
| POST | `/predict` | prediction from a JSON body |
| GET | `/history` | recent predictions from MongoDB |

Requests are persisted to the `lastmile.predictions` collection. CORS is enabled for
the UI.

### Phase 7 — integration and containers

- `backend/Dockerfile` adds a headless JRE, installs pinned requirements (including
  numpy for Spark ML) and bakes in the model.
- `frontend/Dockerfile` builds with Node and serves the bundle through nginx;
  `frontend/nginx.conf` proxies `/api` to `backend:8000`.
- `model-init` mirrors the model into `models/gbt_phase5` in MinIO.
- `spark-jobs` is a one-shot runner for Phases 3-5; it defaults to `local[4]` and
  accepts `SPARK_JOB_MASTER` to use the standalone cluster.
- Ports are published as frontend 3001, backend 8000, MinIO 9000/9001, MongoDB
  27018, Spark master 7077 and Spark UI 8080 (all configurable via `.env`).

## Data flow

1. Raw original and synthetic files land in MinIO `raw`.
2. Phase 3 cleaning and generation produce typed Parquet in `processed`.
3. Spark/Sedona reads `processed`, reconstructs trajectories and enriches spatial
   features, writing results to `processed/geospatial`.
4. Phase 5 reads the geospatial features, trains the GBT model and writes the model
   to `ml/models` (and MinIO `models`).
5. The backend loads the baked model, writes predictions to MongoDB, and serves the
   React interfaces through nginx.

## Verification

- Backend health: `{"status":"ok","model_loaded":true,"spark_ready":true}`.
- Live POST prediction verified in the container
  (`{"probability_failure":0.2181,"risk_band":"Low"}`), with `/history` returning the
  stored row and the nginx proxy serving the same result at `/api/health`.
- Frontend responds with HTTP 200 at `http://localhost:3001`.
- MinIO `models/gbt_phase5` contains `data/`, `metadata/` and `treesMetadata/`.
