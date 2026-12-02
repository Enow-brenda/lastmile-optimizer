# LastMile Optimizer — Architecture Overview

This document summarises the architecture fixed during Phase 1 and the infrastructure
foundation built in Phase 2.

## Layers

1. **Data sources** — lecturer-provided `amazon_delivery.csv` plus generated
   complementary data (agents, routes, GPS traces, delivery attempts).
2. **Ingestion and object storage** — MinIO with `raw`, `processed` and `models`
   buckets, keeping original and derived data separated.
3. **Processing and geospatial analytics** — Apache Spark and Apache Sedona.
4. **Machine learning** — Spark MLlib Gradient Boosted Trees classifier.
5. **Application backend** — FastAPI exposing deliveries, predictions, outcomes and
   analytics.
6. **Application storage** — MongoDB for delivery records, prediction history and
   outcomes.
7. **Frontend** — React driver interface and operations dashboard.

## Service topology

```
+-----------+      +-----------+      +-----------+
|  MinIO    | <--> |  Spark    | <--> |  MLlib    |
| raw/proc/ |      | + Sedona  |      |  model    |
| models    |      +-----------+      +-----------+
+-----------+             |                 |
      ^                   v                 v
      |            +---------------------------+
      |            |        FastAPI            |
      |            +---------------------------+
      |                 |             |
      |                 v             v
      |            +--------+    +-----------+
      |            | MongoDB|    |  React    |
      |            +--------+    +-----------+
```

All services share the Docker bridge network `lastmile-net` and resolve each other
by service name (`minio`, `mongo`, `spark-master`).

## Phase 2 concrete setup

- `infrastructure/docker-compose.yml` defines MinIO, MongoDB and a one-shot
  `minio-init` bucket bootstrap, plus profiled stubs for Spark, backend and frontend.
- Named volumes `minio-data` and `mongo-data` persist state across restarts.
- Healthchecks gate `minio-init` so buckets are created only after MinIO is ready.
- Configuration is supplied through `.env` (template in `.env.example`).

## Data flow

1. Raw files land in MinIO `raw`.
2. Spark/Sedona reads `raw`, cleans and enriches, writes Parquet to `processed`.
3. Feature engineering and model training read `processed`, write model artifacts to
   `models`.
4. FastAPI loads the model, reads feature data, writes predictions/outcomes to
   MongoDB, and serves the React interfaces.

## Forward phases

- Phase 3: cleaning and synthetic relational layer (agents, routes, GPS, attempts).
- Phase 4: Spark + Sedona trajectory reconstruction and spatial features.
- Phase 5: feature engineering and GBT training/evaluation.
- Phase 6: FastAPI serving and React interfaces.
- Phase 7: end-to-end integration, testing and demonstration.
