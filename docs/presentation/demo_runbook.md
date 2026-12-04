# LastMile Optimizer - Live Demo Runbook

**Rule:** demonstrate the running system; do not run the heavy pipeline live.

## Before the presentation

From the repository root:

```powershell
docker compose --env-file .env -f infrastructure/docker-compose.yml ps
curl.exe http://localhost:8000/health
```

Expected health response:

```json
{"status":"ok","model_loaded":true,"spark_ready":true}
```

Open these tabs in advance:

- Application: <http://localhost:3001>
- API docs: <http://localhost:8000/docs>
- MinIO console: <http://localhost:9001>
- Spark UI (only if the processing profile is running): <http://localhost:8080>

Check that the four core services are healthy: frontend, backend, MinIO and MongoDB.

## Demo flow - about 3 minutes

### 1. Platform

```powershell
docker compose --env-file .env -f infrastructure/docker-compose.yml ps
```

Say: the application path is always on. Spark is a separate profile so the demo does not depend on a heavy cluster.

Then show:

```powershell
curl.exe http://localhost:8000/health
```

Point out `model_loaded` and `spark_ready`.

### 2. Object storage

Open <http://localhost:9001> and show the buckets:

- `raw` - original CSV, schemas and manifests, about 112 MB
- `processed` - typed Parquet and geospatial outputs, about 201 MB
- `models` - the Spark MLlib artifact, about 180 KB

Open the model prefix and show the Spark MLlib directory structure. Do not upload or delete anything.

### 3. Application state

Open <http://localhost:8000/history?limit=5> and show the recent prediction records.

Say: FastAPI writes every prediction to MongoDB in `lastmile.predictions`. MongoDB is application state, not the analytics lake.

### 4. Processing layer - optional

If Spark is running, open <http://localhost:8080> and show the master UI. If it is not running, say:

> The batch artifacts already exist in MinIO. Spark is only needed to reproduce the pipeline, not to serve the demo.

Do not start the pipeline now.

### 5. Decision path

Open <http://localhost:3001>, submit a prediction, and show:

- the probability of failure
- the risk band
- the new row in prediction history

A previous verification returned:

```json
{"probability_failure":0.2181,"risk_band":"Low"}
```

Then show history again so the audience sees the write round-trip.

## Optional API call

Only if the UI is slow:

```powershell
curl.exe -X POST http://localhost:8000/predict -H "Content-Type: application/json" -d '{
  "store_drop_distance_km": 9.7,
  "zone_attempt_count": 312,
  "zone_primary_attempts": 55,
  "cell_area_km2": 119.9,
  "zone_attempt_density_per_km2": 2.6,
  "zone_primary_density_per_km2": 0.46,
  "route_stop_count": 4,
  "route_planned_distance_km": 8.7,
  "route_planned_duration_min": 25.0,
  "is_synthetic": 1
}'
```

Then refresh history.

## Fallbacks

| Problem | Response |
| --- | --- |
| Frontend does not load | Show the API at `:8000/docs` and the pre-existing history. |
| API is unhealthy | Show `docker compose ps`, then explain which layer is down. Do not restart everything live unless it is quick and safe. |
| MinIO console slow | Describe the buckets and show `/health`; do not wait silently. |
| Spark is not running | State that it is optional for the demo and that batch artifacts already exist. |
| A prediction fails | Show `/health` and `/history`. Explain the model path without retrying repeatedly. |

## Do not do live

- Do not run `spark-jobs`.
- Do not rebuild images.
- Do not delete volumes or buckets.
- Do not change `.env` ports or credentials.
- Do not open the project journal or debug logs on screen.

## Reset after the demo

If a test prediction was written, leave it in history. It is valid evidence that the write path works.
