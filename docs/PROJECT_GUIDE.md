# LastMile Optimizer - Project Guide (Team Handover)

## 1. Project summary
**LastMile Optimizer** predicts last-mile delivery failure risk *before* a delivery attempt, so Operations/Driver can act (confirm address/phone, reschedule, reassign).

- **Course**: INF5049 - Cloud Computing & Virtualisation (Groupe 7)
- **Required stack (all used)**: Spark MLlib (GBT) + GeoSpark/Sedona + MinIO + MongoDB + React + Docker Compose
- **Repo**: https://github.com/Enow-brenda/lastmile-optimizer
- **Demo users**: Ops dispatcher and Driver (no real auth). 5 demo agents only:
  - `AG00075` (city_1), `AG00110` (city_2), `AG00149` (city_3), `AG00242` (city_5), `AG00287` (city_6)

## 2. What the system does (demo flow)
1. **Ops** selects an existing undelivered order and assigns it to a demo driver (no manual ML/weather/attempt inputs in Ops).
2. Assignment is stored in **MongoDB** via the API (browser `localStorage` is only a fallback).
3. **Driver** opens the assignment, sets context (weather/traffic/pickup hour), clicks **Predict failure risk**.
4. **API** builds the feature row, scores it with the exported **Spark GBT** scorer (+ calibration), returns `p_fail` + decision + rationale.
5. UI shows risk %, decision/reason, and map (zones + reconstructed route). **Stop GPS points are not changed**; route realism is path geometry between unchanged stops (curved fallback; optional OSRM when `OSRM_URL` is set).

## 3. Architecture (services)
| Service | Role | Port (host) |
|---|---|---|
| `web` | React + Tailwind + Leaflet UI (served by nginx) | 8080 |
| `api` | FastAPI scoring + assignments/orders/agents/zones/routes | 8000 |
| `mongo` | MongoDB (assignments + counters) | 27019 -> 27017 |
| `minio` | MinIO S3-compatible object store (artifacts/model/data) | 9002 (API), 9003 (console) |
| `minio-init` | One-shot init: creates bucket + syncs local artifacts to MinIO | internal |

**Data flow**
- Offline (batch): raw CSVs (`data/generated`) -> Spark/Sedona feature build -> curated artifacts -> Spark MLlib GBT train/export -> synced to MinIO bucket `lastmile`.
- Online (serving): Web -> API -> reads model/artifacts from MinIO (`ARTIFACT_STORE=minio`, local fallback) and reads/writes assignments in MongoDB.

## 4. Repository layout (important paths)
- `docker-compose.yml` - full stack orchestration (healthchecks, volumes, env).
- `.env.example` - runtime config template.
- `api/main.py` - FastAPI app (`/health /orders /agents /assignments /score /zones /routes`).
- `api/storage.py` - artifact store abstraction (local or MinIO/S3 via boto3); supports joblib/json/csv/parquet and Spark-parquet directory reads.
- `api/model_scorer.py` - lightweight pure-Python/numpy Spark-GBT tree scorer (no Spark at runtime).
- `api/requirements.txt` - pinned runtime deps (includes `scikit-learn==1.8.0`, `boto3`).
- `web/` - React app (`src/store.jsx` API+localStorage fallback, `src/demoAgents.js`, pages).
- `scripts/generate_data.py` + `config/generator.yaml` - synthetic data generator.
- `spark/jobs/build_features.py` - Spark + Sedona feature/zone/route builder.
- `scripts/train_gbt_spark.py` - Spark MLlib GBT train + calibration + lightweight export.
- `scripts/sync_artifacts_to_minio.py` - uploads datasets/curated/model to MinIO.
- `scripts/smoke_api.py` - end-to-end API smoke test (`--cleanup`).
- `data/generated/` - raw synthetic CSVs (note: `gps_points.csv` is large, not committed).
- `data/artifacts/curated/` - `features.parquet`, `zones.parquet`, `routes_geo.json`, `features_sample.csv`.
- `data/artifacts/model/` - `model.joblib`, `metrics.json`, feature/schema json.
- `docs/PROJECT_GUIDE.md` - this guide. `presentation/LastMile_Optimizer_Presentation.pptx` - slides.

## 5. Prerequisites
- Docker Desktop (with Compose v2) - recommended way to run everything.
- Python 3.11+ (for scripts/smoke/generation/training).
- (For Spark jobs) Java + PySpark + Sedona packages as used by the project scripts; internet access may be needed the first time Spark downloads Sedona jars.

## 6. Run the demo (recommended)
```powershell
# from repo root
Copy-Item .env.example .env   # optional (compose has defaults)
docker compose up --build
```
Open:
- Web UI: http://localhost:8080
- API health: http://localhost:8000/health
- API docs (Swagger): http://localhost:8000/docs
- MinIO console: http://localhost:9003 (user/pass: `minioadmin` / `minioadmin`)

Stop:
```powershell
docker compose down          # keep volumes
docker compose down -v       # also wipe mongo/minio volumes
```

## 7. Quick verification
```powershell
# API health (should show model_loaded true, artifact_store.mode=minio ok, mongo_ok true)
Invoke-RestMethod http://localhost:8000/health | ConvertTo-Json -Depth 6

# End-to-end smoke (creates+deletes a test assignment)
python scripts/smoke_api.py --base-url http://localhost:8000 --cleanup
# expect: SMOKE_OK
```

## 8. 2-minute demo script (talk track)
1. Show `docker compose ps` / `/health` -> model + MinIO + Mongo all OK (cloud stack running).
2. **Ops**: pick an undelivered order (e.g. `libi732501950`, city_1) -> assign to `AG00075`. Point out assignment persisted (Mongo) and list updates.
3. **Driver (AG00075)**: open assignment -> set **Stormy / Jam / 22:00** -> **Predict failure risk**.
4. Explain result: `p_fail` (risk %), model vs blended score, decision (prevent/allow) + reason; map shows zones and reconstructed route (stops unchanged).
5. Evidence: MinIO console bucket `lastmile` holds datasets/artifacts/model; Mongo holds assignments.

## 9. ML & data pipeline (how it was built)
### 9.1 Synthetic data
```powershell
python scripts/generate_data.py --config config/generator.yaml
```
Generates `data/generated/*.csv`. `gps_points.csv` is ~164MB and is intentionally **not committed** (regenerate it). `max_route_leg_km: 60` splits unrealistic cross-cluster route legs.

### 9.2 Feature engineering (Spark + Sedona/GeoSpark)
```powershell
python spark/jobs/build_features.py --input data/generated --out data/artifacts/curated
```
- Builds one row per delivery attempt (train/serve contract).
- **No leakage**: time-aware features use only past rows (`rowsBetween(Window.unboundedPreceding, -1)`); `failure_reason`/banned cols excluded.
- **Geo (Sedona)**: `ST_Point` + `ST_ReducePrecision` (~0.01 deg grid) + `ST_Centroid` -> `zones.parquet` (risk zones). Route LineStrings -> `routes_geo.json`. Stop GPS coords unchanged.
- Outputs: `features.parquet`, `zones.parquet`, `routes_geo.json`, `features_sample.csv`.

### 9.3 Train model (Spark MLlib GBT)
```powershell
python scripts/train_gbt_spark.py --input data/artifacts/curated/features.parquet --out data/artifacts/model
```
- `GBTClassifier` (Spark MLlib), time-based train/val/test split.
- Smoothed target encoding (train-only) for agent/address IDs; derived risk features.
- Isotonic calibration on validation; cost-aware threshold (`tau` from cost_fail/cost_prevent).
- Exports a **lightweight scorer** (`model.joblib` with trees + calibrator) so the API serves without Spark.

### 9.4 Sync artifacts to MinIO
```powershell
python scripts/sync_artifacts_to_minio.py --endpoint http://localhost:9002 --bucket lastmile
```
(Also runs automatically via `minio-init` on `docker compose up`.)

## 10. Model details & honest metrics
- Model: `spark_gbt_native_v1` (Spark GBT), calibrated (isotonic), loaded from MinIO by API.
- Current metrics (`data/artifacts/model/metrics.json`, synthetic data): **AUC 0.5751, PR-AUC 0.1166, Brier 0.0854**, base fail 9.51% (modest discrimination - synthetic/limited signal).
- Serving modes (`SCORE_MODE`): `blended` (default, demo-stable, mixes model + operational signals, tau 0.35), `model`, `heuristic`. API returns `p_fail`, `p_fail_model`, `p_fail_heuristic`, `p_fail_raw`, decision/cost fields.
- Decision is cost-aware (prevent vs fail cost). Be transparent about metrics; this is a course demo on synthetic data.

## 11. Configuration (env vars)
See `.env.example`. Key ones:
- `ARTIFACT_STORE=minio|local` (default minio in compose), `S3_ENDPOINT_URL`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_BUCKET`, `S3_PREFIX`
- `MONGO_URL`, `MONGO_DB`
- `SCORE_MODE`, `DECISION_TAU`, `COST_FAIL`, `COST_PREVENT`
- `OSRM_URL` (optional; empty = curved fallback). `VITE_API_BASE` for web build.

## 12. Cloud/tech concepts to explain (for defence)
- **Containers & Docker Compose**: each component isolated; compose wires network, env, healthchecks, startup order; one command reproducible deploy.
- **Object storage (MinIO/S3)**: decouples storage from compute; artifacts versioned in a bucket; API reads over S3 API (cloud-portable pattern).
- **NoSQL (MongoDB)**: flexible document model for assignments; easy to evolve; persisted via volume.
- **Batch vs online serving**: heavy Spark/Sedona/GBT runs offline; API serves a small exported scorer (low latency, no Spark dependency) - classic Lambda-ish separation.
- **Stateless services + stateful data**: web/api stateless; state in Mongo/MinIO volumes.
- **GeoSpark/Sedona**: distributed spatial ops (point/grid/centroid/line) in Spark.
- **MLlib GBT**: gradient-boosted trees; calibration; cost-aware thresholding; leakage-safe features.

## 13. Troubleshooting
- **Docker engine 500 / pipe error**: restart Docker Desktop; then `docker compose up -d` and re-check `/health`.
- **API model not loaded**: check `/health` (`artifact_store`, `model_path`); ensure minio-init finished and bucket `lastmile` has `artifacts/model/model.joblib`. Run sync script manually.
- **Mongo connection failed**: confirm mongo healthy on 27019; check `MONGO_URL` in env.
- **Web loads but no data**: confirm API on 8000; CORS/origin; browser console; web uses localStorage fallback for assignments.
- **Port conflict**: edit ports in `docker-compose.yml` (current set avoids common defaults).
- **`gps_points.csv` missing**: regenerate with `python scripts/generate_data.py --config config/generator.yaml` (large file, not in git).
- **Sklearn pickle warning**: rebuild API image so it bakes `scikit-learn==1.8.0` (`docker compose build --no-cache api`).
- **Reset demo data**: `docker compose down -v` (wipes mongo/minio volumes) then `up --build`.

## 14. Security / hygiene notes
- No real auth (demo only). Do not expose publicly as-is.
- Secrets/config via `.env` (not committed); `.env.example` is safe template.
- `.gitignore` excludes `.env`, `data/minio/`, local DB, `node_modules/`, `__pycache__`, and the large `gps_points.csv`.

## 15. Known limits / next steps
- Synthetic data -> modest model lift; validate/tune on real data.
- 5 demo agents; no auth/RBAC; no HTTPS.
- `gps_points.csv` excluded from git (size); regenerate.
- Next: real data features, CI/tests, monitoring, streaming (Kafka), auth, Kubernetes/cloud deploy.
