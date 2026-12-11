# LastMile Optimizer API

## Run (local)
```bash
pip install -r api/requirements.txt
uvicorn api.main:app --reload --port 8000
```

Env (optional): `ARTIFACT_DIR` (default `data/artifacts`), `MODEL_DIR`, `CURATED_DIR`.

## Endpoints
- `GET /health` - model status/tau
- `POST /predict` - failure probability + decision (JSON body = attempt features)
- `GET /zones?limit=5000` - zone risk cells (from curated parquet)
- `GET /routes?limit=200&city=city_3` - route GeoJSON
