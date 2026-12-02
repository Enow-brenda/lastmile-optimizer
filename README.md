# LastMile Optimizer

Geospatial analytics and machine-learning system for last-mile delivery risk prediction.

Current status: **Phase 2 — project setup and infrastructure foundation**.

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

## Documentation

`docs/PROJECT_JOURNAL.docx` records every phase: what was required, what was done,
decisions, problems, deliverables, verification evidence and defence notes.
Regenerate it with:

```powershell
python docs/journal/build_journal.py
```

See `docs/architecture/overview.md` for the system design.
