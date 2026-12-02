# LastMile Optimizer

Geospatial analytics and machine-learning system for last-mile delivery risk prediction.

Current status: **Phase 3 complete — data preparation, synthetic layer and ingestion**.

## Layout

```
infrastructure/     Docker Compose and MinIO configuration
data/samples/       Sample raw and generated records
data/schemas/       Agreed data schemas
spark/jobs/         PySpark / Sedona processing jobs
spark/utils/        Shared Spark helpers
ml/training/        Model training code
ml/evaluation/      Evaluation and threshold analysis
ml/models/          Saved model artifacts
backend/app/        FastAPI application
frontend/           React driver and manager interfaces
docs/architecture/  Architecture notes
docs/journal/       Project journal generator and Word document
scripts/            Setup and verification scripts
data and resources/ Lecturer-provided dataset and Phase 1 documents
```

## Quick start

```powershell
Copy-Item .env.example .env
docker compose --env-file .env -f infrastructure/docker-compose.yml up -d
python scripts/verify_infra.py
```

Services:

| Service | URL | Credentials |
| --- | --- | --- |
| MinIO API | http://localhost:9000 | from `.env` |
| MinIO console | http://localhost:9001 | from `.env` |
| MongoDB | localhost:27018 | from `.env` |

MinIO buckets created on startup: `raw`, `processed`, `models`.

Profiles keep later-phase services inactive until needed:

```powershell
docker compose -f infrastructure/docker-compose.yml --profile processing up -d
docker compose -f infrastructure/docker-compose.yml --profile app up -d
docker compose -f infrastructure/docker-compose.yml --profile web up -d
```

## Phase 3 data pipeline

Runs cleaning, synthetic generation, validation and MinIO upload in order:

```powershell
python scripts/run_phase3.py
```

Individual steps:

```powershell
python scripts/clean_data.py          # clean the original dataset
python scripts/generate_synthetic.py  # agents, routes, attempts, GPS traces
python scripts/validate_data.py       # 41 structural/geospatial checks
python scripts/upload_to_minio.py     # raw + processed data to MinIO
python scripts/spark_read_check.py    # Spark reads local Parquet
python scripts/spark_read_check.py --minio
```

On Windows, `--minio` needs the Hadoop winutils helper:

```powershell
./scripts/setup_winutils.ps1
$env:HADOOP_HOME = (Resolve-Path .\.hadoop).Path
$env:PATH = "$env:HADOOP_HOME\bin;$env:PATH"
```

Outputs:

```
data/generated/    cleaned, synthetic and processed tables (git-ignored)
data/samples/      small committed samples of every table
data/schemas/      DATA_DICTIONARY.md with lineage and rules
```

MinIO layout: `raw/original`, `raw/synthetic`, `raw/schemas`, `raw/manifests`,
and `processed/*.parquet`. Synthetic records carry `is_synthetic = 1`; original
data is never modified.

## Documentation

`docs/PROJECT_JOURNAL.docx` records every phase: what was required, what was done,
decisions, problems, deliverables, verification evidence and defence notes.
Regenerate it with:

```powershell
python docs/journal/build_journal.py
```

See `docs/architecture/overview.md` for the system design.
