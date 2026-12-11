# LastMile Optimizer (demo)

Delivery-failure risk scoring demo (Groupe 7 / INF5049): FastAPI scoring API + React/Tailwind operations UI.

## What it does
- **Operations**: browse undelivered orders (from dataset), assign an order to a demo driver, view risk-zone heatmap and reconstructed routes.
- **Driver**: see assigned orders, enter current weather/traffic/pickup hour, get failure-risk score before attempting delivery.
- **Scoring**: `/score` builds features from order + agent + address + driver context. It returns a transparent blended demo score (`model + operational signals`) because the trained model alone is weak on this dataset (see `data/artifacts/model/metrics.json`).
- **Assignments**: stored in SQLite (`data/app.db`) via API; UI falls back to browser localStorage only if API is offline.

## Quick start (Docker)
Prereqs: Docker + Docker Compose, and the `data/` artifacts present (already in this repo).

```bash
cp .env.example .env   # optional (defaults work)
docker compose up --build
```

- Web: http://localhost:8080
- API: http://localhost:8000 (`/health`, `/docs`)

`./data` is mounted into the API container, so `data/app.db` (assignments) persists.

## Local dev (without Docker)
API:
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r api/requirements.txt
uvicorn api.main:app --reload --port 8000
```

Web:
```bash
cd web
npm ci
npm run dev
```
Web dev default: http://localhost:5173. The web uses `VITE_API_URL` (default `http://localhost:8000`).

## Demo flow
1. Open web -> **Operations**.
2. Pick an **undelivered** order and assign it to a demo agent.
3. Open **Driver** for that agent.
4. Set weather/traffic/pickup hour -> **Predict failure risk**.
5. Mark handled when done.

## Smoke check (API)
With API running:
```bash
python scripts/smoke_api.py --base-url http://localhost:8000
```

## Configuration
- `.env.example` shows supported env vars.
- `CORS_ORIGINS` (API): comma-separated allowed origins.
- `VITE_API_URL` (web, build-time): API base URL baked into the web build (`docker compose` passes it as a build arg).
- `SCORE_MODE` (API): `blended` (default demo), `model`, or `heuristic`.
- `OSRM_URL` (API, optional): OSRM base URL for real-road polylines (e.g. `https://router.project-osrm.org`); empty = curved fallback. Cache: `OSRM_CACHE_PATH`.

## Troubleshooting
- **Assign button seems to do nothing / old state**: clear browser localStorage key `lmo_deliveries_v1` (old fallback state) and reload.
- **API not reachable**: confirm `http://localhost:8000/health` returns `"model_loaded": true`.
- **Web points to wrong API in Docker**: rebuild web with correct `VITE_API_URL` (`docker compose build --no-cache web`).
- **Ports busy**: change mappings in `docker-compose.yml`.

## Notes / limits
- Assignments are stored in MongoDB (`assignments` collection); API keeps a localStorage fallback only for browser resilience.
- Routes use real-road OSRM polylines when `OSRM_URL` is set; otherwise a reconstructed curved visual path over unchanged stop coordinates (no GPS-point changes).
- `score_mode` is configurable (`blended_demo_v1` default): blends the trained model with operational signals because raw model discrimination is weak (see `data/artifacts/model/metrics.json`).
- No real auth; demo drivers are fixed to 5 agents.

## Golden demo script (2 min)
- Agents: `AG00075` (city_1), `AG00110` (city_2), `AG00149` (city_3), `AG00242` (city_5), `AG00287` (city_6).
- Suggested undelivered orders: `libi732501950` (city_1), `ztel491150706` (city_2, 3 attempts), `nfya937262694` (city_5).
- Flow: Ops Dashboard -> pick undelivered order -> assign to matching city agent -> Driver page (select agent) -> choose assignment -> set context (e.g. Stormy/Jam/22:00) -> **Predict failure risk**.
- Smoke: `python scripts/smoke_api.py --base-url http://localhost:8000` (add `--cleanup` to delete smoke-created assignment).
