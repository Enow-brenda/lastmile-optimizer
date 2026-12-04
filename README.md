# LastMile Optimizer

Geospatial analytics and machine-learning system for last-mile delivery risk prediction.

Current status: **Phase 7 complete — all services containerised, integrated and verified**.

## Layout

```
infrastructure/     Docker Compose, MinIO bootstrap and Spark job image
data/samples/       Sample raw and generated records
data/schemas/       Agreed data schemas
data and resources/ Lecturer-provided dataset and Phase 1 documents
spark/jobs/         PySpark / Sedona processing jobs
spark/utils/        Shared Spark helpers
ml/models/          Saved model artifacts (baked into the backend image)
ml/reports/         Training metrics
backend/app/        FastAPI application
frontend/           React driver and operations interfaces
docs/architecture/  Architecture notes
docs/journal/       Project journal generator and Word document
scripts/            Pipeline, setup and verification scripts
```

## Quick start

Docker Desktop must be running. Then, from the repository root:

```powershell
Copy-Item .env.example .env
docker compose --env-file .env -f infrastructure/docker-compose.yml up --build -d
```

Services:

| Service | URL | Notes |
| --- | --- | --- |
| React frontend | http://localhost:3001 | nginx, proxies `/api` to the backend |
| FastAPI backend | http://localhost:8000 | interactive docs at `/docs` |
| MinIO API | http://localhost:9000 | credentials from `.env` |
| MinIO console | http://localhost:9001 | credentials from `.env` |
| MongoDB | localhost:27018 | credentials from `.env` |
| Spark UI | http://localhost:8080 | only with the `processing` profile |

The `FRONTEND_PORT` in `.env` controls the published frontend port (default 3001).
MinIO buckets `raw`, `processed` and `models` are created on startup, and
`model-init` copies the trained model into the `models` bucket.

### Try the live prediction

```powershell
curl.exe http://localhost:8000/health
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
curl.exe "http://localhost:8000/history?limit=5"
```

The same ten features can be passed to `GET /predict` as query parameters.

## Full data pipeline

The backend ships with the trained model, so the pipeline is optional for the demo.
Run it with the `processing` profile:

```powershell
# Start the Spark cluster (optional - the job can run Spark locally in its container)
docker compose --env-file .env -f infrastructure/docker-compose.yml --profile processing up -d spark-master spark-worker

# Run Phase 3 -> Phase 4 -> Phase 5 in one one-shot container
docker compose --env-file .env -f infrastructure/docker-compose.yml --profile processing up spark-jobs
```

The job container defaults to `SPARK_MASTER=local[4]`. To execute on the cluster set
`SPARK_JOB_MASTER=spark://spark-master:7077` in `.env` (or the environment).

Individual phases can also be run from the host:

```powershell
python scripts/run_phase3.py                          # clean, generate, validate, upload
python spark/jobs/geospatial_processing.py --local    # Phase 4 geospatial features
python scripts/validate_geospatial.py                 # Phase 4 validation
python scripts/run_phase5.py                          # Phase 5 training and metrics
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000   # from backend/
```

On Windows, Spark needs the Hadoop winutils helper for S3A and local Parquet:

```powershell
./scripts/setup_winutils.ps1
$env:HADOOP_HOME = (Resolve-Path .\.hadoop).Path
$env:PATH = "$env:HADOOP_HOME\bin;$env:PATH"
```

## Data products

```
data/generated/    cleaned, synthetic, geospatial and training tables (git-ignored)
data/samples/      small committed samples of every table
data/schemas/      DATA_DICTIONARY.md with lineage and rules
ml/models/gbt_phase5/   trained GBT model (about 0.07 MB)
ml/reports/metrics_5.json   PR-AUC 0.214, ROC-AUC 0.573
```

MinIO layout: `raw/original`, `raw/synthetic`, `raw/schemas`, `raw/manifests`,
`processed/*.parquet`, `processed/geospatial/*`, and `models/gbt_phase5`.
Synthetic records carry `is_synthetic = 1`; original data is never modified.

## Documentation

`docs/PROJECT_JOURNAL.docx` records every phase: what was required, what was done,
decisions, problems, deliverables, verification evidence and defence notes. It covers
Phases 1-7 and the appendices. Regenerate the base document with:

```powershell
python docs/journal/build_journal.py
```

(That script rebuilds Phases 1-3 only; the committed journal already includes the
Phase 4-7 sections.) See `docs/architecture/overview.md` for the system design.
