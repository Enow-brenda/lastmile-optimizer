from __future__ import annotations

import math
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict
from pymongo import ASCENDING, DESCENDING, MongoClient, ReturnDocument

from api.storage import store

ROOT = Path(__file__).resolve().parents[1]
ARTIFACT_DIR = Path(os.getenv("ARTIFACT_DIR", ROOT / "data" / "artifacts"))
CURATED_DIR = Path(os.getenv("CURATED_DIR", ARTIFACT_DIR / "curated"))
MODEL_DIR = Path(os.getenv("MODEL_DIR", ARTIFACT_DIR / "model"))
MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "lastmile")
MONGO_CLIENT: Optional[MongoClient] = None


class PredictRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    # Accept the core fields used by the model; any extra known feature is also allowed.
    attempt_number: Optional[int] = 1
    stop_seq: Optional[int] = None
    city: Optional[str] = None
    area: Optional[str] = None
    weather: Optional[str] = None
    traffic: Optional[str] = None
    n_stops: Optional[int] = None
    est_distance_km: Optional[float] = None
    route_start_hour: Optional[int] = None
    mins_since_route_start: Optional[float] = None
    primary_vehicle: Optional[str] = None
    agent_age: Optional[float] = None
    agent_rating_mean: Optional[float] = None
    category: Optional[str] = None
    delivery_area: Optional[str] = None
    store_lat: Optional[float] = None
    store_lon: Optional[float] = None
    drop_lat: Optional[float] = None
    drop_lon: Optional[float] = None
    delivery_distance_km: Optional[float] = None
    address_type: Optional[str] = None
    access_constraint: Optional[str] = None
    landmark_clarity: Optional[str] = None
    address_difficulty: Optional[str] = None
    attempt_hour: Optional[int] = None
    attempt_dayofweek: Optional[int] = None
    attempt_is_weekend: Optional[int] = None
    attempt_month: Optional[int] = None
    agent_prior_attempts: Optional[float] = 0
    agent_prior_failures: Optional[float] = 0
    agent_prior_fail_rate: Optional[float] = 0.0
    address_prior_attempts: Optional[float] = 0
    address_prior_failures: Optional[float] = 0
    address_prior_fail_rate: Optional[float] = 0.0


app = FastAPI(title="LastMile Optimizer API", version="0.1.0")
_cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

MODEL_BUNDLE: Dict[str, Any] = {}
ROUTE_CACHE: Dict[str, Any] = {"attempts": None, "deliveries": None, "routes": None}
SCORE_MODE = os.getenv("SCORE_MODE", "blended").lower()  # blended | model | heuristic
OSRM_URL = os.getenv("OSRM_URL", "").rstrip("/")  # optional, e.g. https://router.project-osrm.org
OSRM_CACHE_PATH = Path(os.getenv("OSRM_CACHE_PATH", CURATED_DIR / "osrm_cache.json"))
_OSRM_CACHE: Dict[str, Any] = {}


def _load_route_data() -> None:
    if ROUTE_CACHE["attempts"] is None:
        ap = ROOT / "data" / "generated" / "attempts.csv"
        dp = ROOT / "data" / "generated" / "deliveries.csv"
        rp = ROOT / "data" / "generated" / "routes.csv"
        if ap.exists():
            ROUTE_CACHE["attempts"] = pd.read_csv(ap, usecols=["order_id","route_id","stop_seq","attempt_number","failed","attempt_ts","agent_id","address_id"])
        if dp.exists():
            ROUTE_CACHE["deliveries"] = pd.read_csv(dp, usecols=["order_id","category","drop_lat","drop_lon","area","city","n_attempts","final_status","address_id"])
        if rp.exists():
            ROUTE_CACHE["routes"] = pd.read_csv(rp, usecols=["route_id","agent_id","route_date","city","area","weather","traffic","n_stops","est_distance_km","depot_lat","depot_lon","route_start_ts","route_end_ts"])


def _load_model() -> Dict[str, Any]:
    path = MODEL_DIR / "model.joblib"
    # compatibility for joblib-pickled SparkGBTNativeModel exported by scripts/train_gbt_spark.py
    try:
        import api.model_scorer as _ms
        import __main__ as _main
        if not hasattr(_main, "SparkGBTNativeModel"):
            setattr(_main, "SparkGBTNativeModel", _ms.SparkGBTNativeModel)
    except Exception:
        pass
    bundle = store.read_joblib("artifacts/model/model.joblib", path)
    # support either dict bundle (current) or bare pipeline
    if not isinstance(bundle, dict):
        bundle = {"pipeline": bundle, "calibrator": None, "schema": {}, "te_global_means": {}}
    return bundle


def _db():
    if MONGO_CLIENT is None:
        raise HTTPException(status_code=503, detail="MongoDB not initialized")
    return MONGO_CLIENT[MONGO_DB]


def _init_db() -> None:
    global MONGO_CLIENT
    try:
        MONGO_CLIENT = MongoClient(MONGO_URL, serverSelectionTimeoutMS=5000)
        MONGO_CLIENT.admin.command("ping")
        db = _db()
        db["assignments"].create_index([("agent_id", ASCENDING)])
        db["assignments"].create_index([("order_id", ASCENDING)])
        db["assignments"].create_index([("status", ASCENDING)])
        db["assignments"].create_index([("created_at", DESCENDING)])
        counters = db["counters"]
        if counters.find_one({"_id": "assignments"}) is None:
            last = db["assignments"].find_one(sort=[("id", DESCENDING)], projection={"id": 1})
            start = int((last or {}).get("id") or 0)
            counters.insert_one({"_id": "assignments", "seq": start})
    except Exception as e:
        # Keep API up (model/score/orders still usable); assignment endpoints will return 503.
        MONGO_CLIENT = None
        print(f"[warn] MongoDB init failed ({MONGO_URL}): {e}")


def _next_assignment_id() -> int:
    doc = _db()["counters"].find_one_and_update(
        {"_id": "assignments"},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return int(doc["seq"])


def _row_to_assignment(doc: Dict[str, Any]) -> Dict[str, Any]:
    if not doc:
        return {}
    d = dict(doc)
    d.pop("_id", None)
    # keep stable field names for frontend
    for k in ("context", "prediction", "order"):
        d.setdefault(k, None)
    return d


def _bend_route_coords(coords: List[List[float]], seed: str) -> List[List[float]]:
    """Densify straight stop-to-stop segments into a visible curved path.

    Keeps original stop endpoints unchanged. Deterministic per route/segment.
    No road network exists in the dataset; this is a visual reconstruction aid.
    """
    if not coords or len(coords) < 2:
        return coords
    out: List[List[float]] = []
    rng = abs(hash(seed))
    for i in range(len(coords) - 1):
        lon1, lat1 = float(coords[i][0]), float(coords[i][1])
        lon2, lat2 = float(coords[i + 1][0]), float(coords[i + 1][1])
        dx, dy = lon2 - lon1, lat2 - lat1
        dist = math.sqrt(dx * dx + dy * dy)
        if dist < 1e-9:
            if not out or out[-1] != [lon1, lat1]:
                out.append([round(lon1, 6), round(lat1, 6)])
            continue
        steps = max(8, min(28, int(dist / 0.008) + 8))
        # Per-segment deterministic variation so routes don't look uniform.
        seg_rng = (rng + i * 131542391) & 0xFFFFFFFF
        sign = 1 if (seg_rng % 2 == 0) else -1
        # Make bend clearly visible (15-28% of segment length), capped for long hops.
        frac = 0.15 + ((seg_rng >> 3) % 14) / 100.0  # 0.15..0.28
        mag = min(0.035, max(0.003, dist * frac)) * sign
        # Slight secondary wobble for longer segments to avoid a perfect arc.
        mag2 = mag * (0.18 if dist > 0.03 else 0.0) * (1 if ((seg_rng >> 5) % 2 == 0) else -1)
        px, py = (-dy / dist, dx / dist)
        for s in range(steps):
            t = s / steps
            # Main quadratic bend + small sine wobble.
            bend = 4 * t * (1 - t)
            wobble = math.sin(t * math.pi * 2) * bend
            bx = lon1 + dx * t + px * (mag * bend + mag2 * wobble)
            by = lat1 + dy * t + py * (mag * bend + mag2 * wobble)
            out.append([round(bx, 6), round(by, 6)])
    # exact original end anchor
    out.append([round(float(coords[-1][0]), 6), round(float(coords[-1][1]), 6)])
    return out



def _load_osrm_cache() -> Dict[str, Any]:
    global _OSRM_CACHE
    if _OSRM_CACHE:
        return _OSRM_CACHE
    if OSRM_CACHE_PATH.exists():
        try:
            import json
            _OSRM_CACHE = json.loads(OSRM_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            _OSRM_CACHE = {}
    return _OSRM_CACHE


def _save_osrm_cache() -> None:
    try:
        import json
        OSRM_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        OSRM_CACHE_PATH.write_text(json.dumps(_OSRM_CACHE), encoding="utf-8")
    except Exception:
        pass


def _osrm_route(coords: List[List[float]], route_id: str) -> Optional[List[List[float]]]:
    """Try OSRM route for stop coordinates (lon,lat). Returns polyline coords or None."""
    if not OSRM_URL or len(coords) < 2:
        return None
    cache = _load_osrm_cache()
    key = route_id or ("_".join(f"{c[0]:.4f},{c[1]:.4f}" for c in coords[:6]))
    if key in cache:
        return cache[key]
    coord_str = ";".join(f"{float(c[0])},{float(c[1])}" for c in coords)
    url = f"{OSRM_URL}/route/v1/driving/{coord_str}?overview=full&geometries=geojson"
    try:
        import urllib.request, json as _json
        req = urllib.request.Request(url, headers={"User-Agent": "LastMileOptimizerDemo/1.0"})
        with urllib.request.urlopen(req, timeout=6) as r:
            payload = _json.loads(r.read().decode("utf-8"))
        routes = payload.get("routes") or []
        if payload.get("code") == "Ok" and routes:
            geom = (routes[0].get("geometry") or {}).get("coordinates")
            if isinstance(geom, list) and len(geom) >= 2:
                cache[key] = geom
                _OSRM_CACHE.update(cache)
                _save_osrm_cache()
                return geom
    except Exception:
        return None
    return None


def _shape_routes(data: Dict[str, Any]) -> Dict[str, Any]:
    feats = []
    for f in data.get("features", []):
        geom = dict(f.get("geometry") or {})
        coords = geom.get("coordinates") or []
        props = dict(f.get("properties") or {})
        rid = props.get("route_id") or ""
        n_stops = int(props.get("n_stops") or 0)
        # Skip if already densified/bent (baked artifact or previous pass).
        already_bent = props.get("path_mode") in {"curved_reconstruction", "osrm_road"} or len(coords) > max(6, (n_stops + 1) * 2)
        if geom.get("type") == "LineString" and len(coords) >= 2 and not already_bent:
            osrm_geom = _osrm_route(coords, rid)
            if osrm_geom:
                geom["coordinates"] = osrm_geom
                props["path_mode"] = "osrm_road"
            else:
                geom["coordinates"] = _bend_route_coords(coords, rid)
                props["path_mode"] = "curved_reconstruction"
        feats.append({**f, "geometry": geom, "properties": props})
    return {**data, "features": feats}

def _add_derived_features(row: Dict[str, Any], schema: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(row)
    # target-encoded ids: caller won't know these; fall back to global means from training
    te_means = schema.get("te_global_means") or {}
    for name, col in (("agent_id", "agent_id_te"), ("address_id", "address_id_te")):
        if col in schema.get("feature_columns", []) and out.get(col) is None:
            out[col] = float(te_means.get(name, 0.0))

    attempt_number = float(out.get("attempt_number") or 1)
    out.setdefault("is_reattempt", int(attempt_number > 1))

    n_stops = float(out.get("n_stops") or 0) or None
    dist = out.get("delivery_distance_km")
    dist = float(dist) if dist is not None else None
    if dist is not None and n_stops:
        out.setdefault("distance_per_stop", dist / n_stops)
        out.setdefault("stops_per_km", n_stops / dist if dist else 0.0)
    elif dist is not None:
        out.setdefault("distance_per_stop", dist)
        out.setdefault("stops_per_km", 0.0)
    else:
        out.setdefault("distance_per_stop", 0.0)
        out.setdefault("stops_per_km", 0.0)

    diff = str(out.get("address_difficulty") or "").lower()
    out.setdefault("high_difficulty", int(diff == "high"))

    mins = float(out.get("mins_since_route_start") or 0.0)
    out.setdefault("late_in_route", (mins / n_stops) if n_stops else 0.0)

    apr = float(out.get("agent_prior_fail_rate") or 0.0)
    dpr = float(out.get("address_prior_fail_rate") or 0.0)
    out.setdefault("combined_prior_risk", apr + dpr)
    out.setdefault("max_prior_risk", max(apr, dpr))
    out.setdefault("reattempt_addr_risk", float(out.get("is_reattempt") or 0) * dpr)

    hour = out.get("attempt_hour")
    hour = float(hour) if hour is not None else 12.0
    traf = str(out.get("traffic") or "").lower()
    rush = int(hour in {8, 9, 10, 17, 18, 19, 20})
    high_traf = int(traf in {"high", "very high", "jam", "heavy"})
    out.setdefault("rush_hour", rush)
    out.setdefault("high_traffic_flag", high_traf)
    out.setdefault("rush_x_traffic", rush * high_traf)
    out.setdefault("night_hour", int(hour >= 20 or hour <= 6))

    rating = out.get("agent_rating_mean")
    out.setdefault("low_agent_rating", int((float(rating) if rating is not None else 5.0) < 4.0))

    weather = str(out.get("weather") or "").lower()
    bad_weather = int(weather in {"stormy", "rainy", "fog", "sandstorms"})
    out.setdefault("bad_weather_hard_addr", int(bad_weather * int(out.get("high_difficulty") or 0)))
    return out


def _heuristic_risk(row: Dict[str, Any]) -> float:
    # Transparent demo risk score (0-1). Used to stabilize/augment weak calibrated model output.
    r = 0.06
    attempts = int(float(row.get("attempt_number") or 1))
    if attempts >= 2: r += 0.10 + min(0.18, (attempts - 2) * 0.05)
    r += min(0.18, float(row.get("address_prior_fail_rate") or 0.0) * 0.9)
    r += min(0.12, float(row.get("agent_prior_fail_rate") or 0.0) * 0.8)
    weather = str(row.get("weather") or "").lower()
    traffic = str(row.get("traffic") or "").lower()
    r += {"sunny": 0.0, "cloudy": 0.01, "windy": 0.03, "fog": 0.05, "stormy": 0.10, "sandstorms": 0.10}.get(weather, 0.01)
    r += {"low": 0.0, "medium": 0.03, "high": 0.06, "jam": 0.10}.get(traffic, 0.02)
    diff = str(row.get("address_difficulty") or "").lower()
    r += {"low": 0.0, "medium": 0.04, "high": 0.10}.get(diff, 0.02)
    access = str(row.get("access_constraint") or "").lower()
    if access in {"gate", "guard", "code", "restricted"}: r += 0.04
    if str(row.get("landmark_clarity") or "").lower() == "poor": r += 0.04
    hour = int(float(row.get("attempt_hour") or 12))
    if hour >= 20 or hour <= 7: r += 0.05
    dist = float(row.get("delivery_distance_km") or 0.0)
    if dist > 20: r += min(0.06, (dist - 20) / 200)
    if str(row.get("final_status_hint") or "") == "failed_final": r += 0.10
    return float(max(0.01, min(0.95, r)))


def _score(row: Dict[str, Any]) -> Dict[str, Any]:
    bundle = MODEL_BUNDLE
    pipeline = bundle["pipeline"]
    calibrator = bundle.get("calibrator")
    schema = bundle.get("schema") or {}
    cols: List[str] = schema.get("feature_columns") or []
    if not cols:
        raise HTTPException(status_code=500, detail="Model schema missing feature_columns")

    enriched = _add_derived_features(row, schema)
    data = {c: enriched.get(c, None) for c in cols}
    X = pd.DataFrame([data], columns=cols)

    p_raw = float(pipeline.predict_proba(X)[:, 1][0])
    if calibrator is not None:
        p_model = float(np.clip(calibrator.predict([p_raw])[0], 0.0, 1.0))
    else:
        p_model = float(np.clip(p_raw, 0.0, 1.0))

    p_heur = _heuristic_risk(enriched)
    mode = SCORE_MODE if SCORE_MODE in {"model", "blended", "heuristic"} else "blended"
    if mode == "model":
        p_fail = p_model
        tau = float(schema.get("tau", 0.5))
        score_mode = "model_v1"
    elif mode == "heuristic":
        p_fail = p_heur
        tau = 0.35
        score_mode = "heuristic_v1"
    else:
        p_fail = float(np.clip(0.45 * p_model + 0.55 * p_heur, 0.0, 1.0))
        tau = 0.35  # demo decision threshold for blended score
        score_mode = "blended_demo_v1"

    cost_fail = float(schema.get("cost_fail", 17.2))
    cost_prevent = float(schema.get("cost_prevent", 8.6))
    expected_fail_cost = p_fail * cost_fail
    prevent_recommended = p_fail >= tau
    decision = "prevent" if prevent_recommended else "deliver"
    return {
        "p_fail": round(p_fail, 6),
        "p_fail_model": round(p_model, 6),
        "p_fail_heuristic": round(p_heur, 6),
        "p_fail_raw": round(p_raw, 6),
        "decision": decision,
        "prevent_recommended": prevent_recommended,
        "tau": tau,
        "cost_fail": cost_fail,
        "cost_prevent": cost_prevent,
        "expected_fail_cost": round(expected_fail_cost, 4),
        "model": schema.get("model"),
        "calibration": schema.get("calibration"),
        "score_mode": score_mode,
    }


@app.on_event("startup")
def _startup() -> None:
    MODEL_BUNDLE.clear()
    MODEL_BUNDLE.update(_load_model())
    _init_db()


@app.get("/health")
def health() -> Dict[str, Any]:
    schema = (MODEL_BUNDLE.get("schema") or {})
    mode = SCORE_MODE if SCORE_MODE in {"model", "blended", "heuristic"} else "blended"
    mongo_ok = False
    try:
        if MONGO_CLIENT is not None:
            MONGO_CLIENT.admin.command("ping")
            mongo_ok = True
    except Exception:
        mongo_ok = False
    store_health = store.health()
    return {
        "status": "ok",
        "model_loaded": bool(MODEL_BUNDLE.get("pipeline") is not None),
        "model": schema.get("model"),
        "calibration": schema.get("calibration"),
        "score_mode": mode,
        "tau": float(schema.get("tau", 0.5)) if mode == "model" else 0.35,
        "n_features": len(schema.get("feature_columns") or []),
        "osrm_enabled": bool(OSRM_URL),
        "db": "mongodb",
        "mongo_ok": mongo_ok,
        "mongo_db": MONGO_DB,
        "artifact_store": store_health,
    }


@app.post("/predict")
def predict(req: PredictRequest) -> Dict[str, Any]:
    if not MODEL_BUNDLE.get("pipeline"):
        raise HTTPException(status_code=503, detail="Model not loaded")
    return _score(req.model_dump(exclude_none=False))


@app.get("/zones")
def zones(limit: int = Query(5000, ge=1, le=50000)) -> List[Dict[str, Any]]:
    path = CURATED_DIR / "zones.parquet"
    try:
        df = store.read_parquet("artifacts/curated/zones.parquet", path)
    except Exception:
        if not path.exists():
            raise HTTPException(status_code=404, detail=f"zones.parquet not found at {path}")
        df = pd.read_parquet(path)
    df = df.head(limit)
    # ensure plain python types
    return df.to_dict(orient="records")


@app.get("/routes")
def routes(
    limit: int = Query(200, ge=1, le=5000),
    city: Optional[str] = None,
    agent_id: Optional[str] = None,
    route_date: Optional[str] = None,
) -> Dict[str, Any]:
    path = CURATED_DIR / "routes_geo.json"
    try:
        data = store.read_json("artifacts/curated/routes_geo.json", path)
    except Exception:
        if not path.exists():
            raise HTTPException(status_code=404, detail=f"routes_geo.json not found at {path}")
        import json
        data = json.loads(path.read_text(encoding="utf-8"))
    feats = data.get("features", [])
    if city:
        feats = [f for f in feats if (f.get("properties") or {}).get("city") == city]
    if agent_id:
        feats = [f for f in feats if (f.get("properties") or {}).get("agent_id") == agent_id]
    if route_date:
        feats = [f for f in feats if (f.get("properties") or {}).get("route_date") == route_date]
    feats = feats[:limit]
    shaped = _shape_routes({"type": "FeatureCollection", "features": feats})
    shaped["count"] = len(shaped.get("features", []))
    return shaped


@app.get("/agents")
def agents(
    q: Optional[str] = None,
    city: Optional[str] = None,
    limit: int = Query(500, ge=1, le=5000),
) -> List[Dict[str, Any]]:
    path = ROOT / "data" / "generated" / "agents.csv"
    try:
        df = store.read_csv("datasets/generated/agents.csv", path)
    except Exception:
        if not path.exists():
            raise HTTPException(status_code=404, detail=f"agents.csv not found at {path}")
        df = pd.read_csv(path)
    cols = [c for c in ["agent_id", "base_city", "primary_vehicle", "age", "rating_mean", "n_orders", "n_failed", "success_rate"] if c in df.columns]
    df = df[cols]
    if city:
        df = df[df["base_city"] == city]
    if q:
        ql = q.lower()
        mask = df.apply(lambda r: ql in str(r.get("agent_id", "")).lower() or ql in str(r.get("base_city", "")).lower(), axis=1)
        df = df[mask]
    df = df.head(limit)
    return df.where(pd.notnull(df), None).to_dict(orient="records")


@app.get("/routes/{route_id}")
def route_detail(route_id: str) -> Dict[str, Any]:
    import json
    geo_path = CURATED_DIR / "routes_geo.json"
    try:
        data = store.read_json("artifacts/curated/routes_geo.json", geo_path)
    except Exception:
        if not geo_path.exists():
            raise HTTPException(status_code=404, detail=f"routes_geo.json not found at {geo_path}")
        data = json.loads(geo_path.read_text(encoding="utf-8"))
    feat = next((f for f in data.get("features", []) if (f.get("properties") or {}).get("route_id") == route_id), None)
    if feat is None:
        raise HTTPException(status_code=404, detail=f"Route {route_id} not found")

    _load_route_data()
    attempts = ROUTE_CACHE.get("attempts")
    deliveries = ROUTE_CACHE.get("deliveries")
    routes_df = ROUTE_CACHE.get("routes")

    route_meta = {}
    if routes_df is not None:
        rr = routes_df[routes_df["route_id"] == route_id]
        if not rr.empty:
            route_meta = rr.iloc[0].where(pd.notnull(rr.iloc[0]), None).to_dict()

    stops: List[Dict[str, Any]] = []
    if attempts is not None and deliveries is not None:
        s = attempts[attempts["route_id"] == route_id].merge(deliveries, on="order_id", how="left", suffixes=("", "_del"))
        if "address_id" in s.columns and "address_id_del" in s.columns:
            s["address_id"] = s["address_id"].fillna(s["address_id_del"])
        s = s.sort_values(["stop_seq", "attempt_number"])
        for _, row in s.iterrows():
            item = {k: (None if pd.isna(v) else (v.item() if hasattr(v, "item") else v)) for k, v in row.to_dict().items()}
            stops.append(item)

    props = {**(feat.get("properties") or {}), **route_meta}
    # normalize types
    for k, v in list(props.items()):
        if hasattr(v, "item"):
            props[k] = v.item()
    geom = dict(feat.get("geometry") or {})
    coords = geom.get("coordinates") or []
    n_stops = int(props.get("n_stops") or 0)
    already_bent = props.get("path_mode") in {"curved_reconstruction", "osrm_road"} or len(coords) > max(6, (n_stops + 1) * 2)
    if geom.get("type") == "LineString" and len(coords) >= 2 and not already_bent:
        osrm_geom = _osrm_route(coords, route_id)
        if osrm_geom:
            geom["coordinates"] = osrm_geom
            props["path_mode"] = "osrm_road"
        else:
            geom["coordinates"] = _bend_route_coords(coords, route_id)
            props["path_mode"] = "curved_reconstruction"
    return {
        "route_id": route_id,
        "properties": props,
        "geometry": geom,
        "stops": stops,
    }


@app.get("/orders")
def orders(
    limit: int = Query(200, ge=1, le=2000),
    city: Optional[str] = None,
    status: Optional[str] = None,
    undelivered_only: bool = False,
    q: Optional[str] = None,
) -> List[Dict[str, Any]]:
    p = ROOT / "data" / "generated" / "deliveries.csv"
    cols=["order_id","order_date","order_time","area","city","category","store_lat","store_lon","drop_lat","drop_lon","address_id","n_attempts","final_status"]
    try:
        df = store.read_csv("datasets/generated/deliveries.csv", p, usecols=cols)
    except Exception:
        if not p.exists():
            raise HTTPException(status_code=404, detail=f"deliveries.csv not found at {p}")
        df = pd.read_csv(p, usecols=cols)
    if undelivered_only:
        df = df[df["final_status"] != "delivered"]
    if city:
        df = df[df["city"] == city]
    if status:
        df = df[df["final_status"] == status]
    if q:
        ql = q.lower()
        df = df[df["order_id"].str.lower().str.contains(ql) | df["address_id"].astype(str).str.lower().str.contains(ql)]
    df = df.sort_values(["order_date", "order_time"], ascending=[False, False]).head(limit)
    return df.where(pd.notnull(df), None).to_dict(orient="records")


@app.get("/orders/{order_id}")
def order_detail(order_id: str) -> Dict[str, Any]:
    p = ROOT / "data" / "generated" / "deliveries.csv"
    try:
        df = store.read_csv("datasets/generated/deliveries.csv", p)
    except Exception:
        if not p.exists():
            raise HTTPException(status_code=404, detail=f"deliveries.csv not found at {p}")
        df = pd.read_csv(p)
    row = df[df["order_id"] == order_id]
    if row.empty:
        raise HTTPException(status_code=404, detail="Order not found")
    return row.iloc[0].where(pd.notnull(row.iloc[0]), None).to_dict()


@app.post("/score")
def score_assignment(payload: Dict[str, Any]) -> Dict[str, Any]:
    # Score using an order + assigned agent + driver-provided context (weather/traffic/time).
    if not MODEL_BUNDLE.get("pipeline"):
        raise HTTPException(status_code=503, detail="Model not loaded")
    order_id = payload.get("order_id")
    agent_id = payload.get("agent_id")
    if not order_id or not agent_id:
        raise HTTPException(status_code=400, detail="order_id and agent_id are required")

    orders_p = ROOT / "data" / "generated" / "deliveries.csv"
    agents_p = ROOT / "data" / "generated" / "agents.csv"
    addr_p = ROOT / "data" / "generated" / "addresses.csv"
    try:
        odf = store.read_csv("datasets/generated/deliveries.csv", orders_p)
        adf = store.read_csv("datasets/generated/agents.csv", agents_p)
    except Exception:
        if not orders_p.exists() or not agents_p.exists():
            raise HTTPException(status_code=404, detail="Required data files missing")
        odf = pd.read_csv(orders_p)
        # agents loaded above
    orow = odf[odf["order_id"] == order_id]
    if orow.empty:
        raise HTTPException(status_code=404, detail="Order not found")
    order = orow.iloc[0].to_dict()

    adf = pd.read_csv(agents_p)
    arow = adf[adf["agent_id"] == agent_id]
    if arow.empty:
        raise HTTPException(status_code=404, detail="Agent not found")
    agent = arow.iloc[0].to_dict()

    addr = {}
    if addr_p.exists() and order.get("address_id"):
        addf = pd.read_csv(addr_p)
        a2 = addf[addf["address_id"] == order.get("address_id")]
        if not a2.empty:
            addr = a2.iloc[0].to_dict()

    try:
        slat, slon = float(order.get("store_lat")), float(order.get("store_lon"))
        dlat, dlon = float(order.get("drop_lat")), float(order.get("drop_lon"))
        import math
        r=6371.0
        p1,p2=math.radians(slat),math.radians(dlat)
        dp=math.radians(dlat-slat); dl=math.radians(dlon-slon)
        aa=math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
        hav=2*r*math.asin(math.sqrt(aa))
        dist_km = round(hav*1.25, 3)
    except Exception:
        dist_km = float(payload.get("delivery_distance_km") or 10.0)

    # Attempt history comes from the order itself.
    base_attempts = int(order.get("n_attempts") or 0)
    attempt_number = int(payload.get("attempt_number") or (base_attempts + 1) or 1)
    hour = int(payload.get("attempt_hour") or pd.Timestamp.now().hour)
    route_start = int(payload.get("route_start_hour") or max(6, hour - 1))
    n_stops = int(payload.get("n_stops") or 12)
    stop_seq = int(payload.get("stop_seq") or max(1, min(n_stops, 3)))
    mins_since = float(payload.get("mins_since_route_start") or max(0, (hour - route_start) * 60))

    feat = {
        "attempt_number": attempt_number,
        "stop_seq": stop_seq,
        "city": order.get("city"),
        "area": order.get("area"),
        "weather": payload.get("weather") or "Sunny",
        "traffic": payload.get("traffic") or "Low",
        "n_stops": n_stops,
        "est_distance_km": float(payload.get("est_distance_km") or dist_km),
        "route_start_hour": route_start,
        "mins_since_route_start": mins_since,
        "primary_vehicle": agent.get("primary_vehicle"),
        "agent_age": agent.get("age"),
        "agent_rating_mean": agent.get("rating_mean"),
        "category": order.get("category"),
        "delivery_area": order.get("area"),
        "store_lat": order.get("store_lat"),
        "store_lon": order.get("store_lon"),
        "drop_lat": order.get("drop_lat"),
        "drop_lon": order.get("drop_lon"),
        "delivery_distance_km": dist_km,
        "address_type": addr.get("address_type") or payload.get("address_type") or "home",
        "access_constraint": addr.get("access_constraint") or payload.get("access_constraint") or "none",
        "landmark_clarity": addr.get("landmark_clarity") or payload.get("landmark_clarity") or "clear",
        "address_difficulty": addr.get("address_difficulty") or payload.get("address_difficulty") or "low",
        "attempt_hour": hour,
        "attempt_dayofweek": int(payload.get("attempt_dayofweek") or pd.Timestamp.now().dayofweek),
        "attempt_is_weekend": int(payload.get("attempt_is_weekend") or (1 if pd.Timestamp.now().dayofweek >= 5 else 0)),
        "attempt_month": int(payload.get("attempt_month") or pd.Timestamp.now().month),
        "agent_prior_attempts": float(agent.get("n_orders") or 0),
        "agent_prior_failures": float(agent.get("n_failed") or 0),
        "agent_prior_fail_rate": float((agent.get("n_failed") or 0) / max(1, (agent.get("n_orders") or 1))),
        "address_prior_attempts": float(base_attempts),
        "address_prior_failures": float(max(0, base_attempts - (1 if str(order.get("final_status")) == "delivered" else 0))),
        "address_prior_fail_rate": float((max(0, base_attempts - (1 if str(order.get("final_status")) == "delivered" else 0))) / max(1, base_attempts)) if base_attempts else 0.0,
        "final_status_hint": str(order.get("final_status") or ""),
    }
    result = _score(feat)
    mode = SCORE_MODE if SCORE_MODE in {"model", "blended", "heuristic"} else "blended"
    expl = {
        "model": "Calibrated model risk score from order, agent, address and driver context.",
        "heuristic": "Operational heuristic risk score from order, agent, address and driver context.",
        "blended": "Blended risk score (model + operational signals) from order, agent, address and driver context.",
    }[mode]
    return {**result, "order_id": order_id, "agent_id": agent_id, "features_used": feat, "explanation": expl}


# -------------------- Assignments (MongoDB demo state) --------------------

@app.get("/assignments")
def list_assignments(agent_id: Optional[str] = None, status: Optional[str] = None, limit: int = Query(500, ge=1, le=2000)) -> List[Dict[str, Any]]:
    q: Dict[str, Any] = {}
    if agent_id:
        q["agent_id"] = agent_id
    if status:
        q["status"] = status
    rows = _db()["assignments"].find(q).sort("id", DESCENDING).limit(limit)
    return [_row_to_assignment(r) for r in rows]


@app.post("/assignments")
def create_assignment(payload: Dict[str, Any]) -> Dict[str, Any]:
    order_id = payload.get("order_id")
    agent_id = payload.get("agent_id")
    if not order_id or not agent_id:
        raise HTTPException(status_code=400, detail="order_id and agent_id are required")

    # fetch order snapshot
    orders_p = ROOT / "data" / "generated" / "deliveries.csv"
    order = payload.get("order")
    if not order:
        try:
            odf = store.read_csv("datasets/generated/deliveries.csv", orders_p)
        except Exception:
            odf = pd.read_csv(orders_p) if orders_p.exists() else None
        if odf is not None:
            row = odf[odf["order_id"] == order_id]
            if not row.empty:
                order = row.iloc[0].where(pd.notnull(row.iloc[0]), None).to_dict()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    now = datetime.utcnow().isoformat()
    col = _db()["assignments"]
    existing = col.find_one({"order_id": order_id, "status": {"$ne": "handled"}}, sort=[("id", DESCENDING)])
    if existing:
        raise HTTPException(status_code=409, detail=f"Order {order_id} is already assigned to {existing.get('agent_id')} (assignment #{existing.get('id')})")
    doc = {
        "id": _next_assignment_id(),
        "order_id": order_id,
        "agent_id": agent_id,
        "status": "assigned",
        "created_at": now,
        "updated_at": now,
        "context": None,
        "prediction": None,
        "order": order,
    }
    col.insert_one(doc)
    return _row_to_assignment(doc)


@app.patch("/assignments/{assignment_id}")
def update_assignment(assignment_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
    col = _db()["assignments"]
    row = col.find_one({"id": assignment_id})
    if not row:
        raise HTTPException(status_code=404, detail="Assignment not found")
    current = _row_to_assignment(row)
    update = {
        "status": payload.get("status", current.get("status")),
        "context": payload.get("context", current.get("context")),
        "prediction": payload.get("prediction", current.get("prediction")),
        "order": payload.get("order", current.get("order")),
        "updated_at": datetime.utcnow().isoformat(),
    }
    doc = col.find_one_and_update({"id": assignment_id}, {"$set": update}, return_document=ReturnDocument.AFTER)
    return _row_to_assignment(doc)


@app.delete("/assignments/{assignment_id}")
def delete_assignment(assignment_id: int) -> Dict[str, Any]:
    col = _db()["assignments"]
    row = col.find_one({"id": assignment_id})
    if not row:
        raise HTTPException(status_code=404, detail="Assignment not found")
    col.delete_one({"id": assignment_id})
    return {"deleted": True, "id": assignment_id}


@app.get("/metadata")
def metadata() -> Dict[str, Any]:
    sample_path = CURATED_DIR / "features_sample.csv"
    out: Dict[str, Any] = {
        "cities": [],
        "areas": [],
        "weather": ["Sunny", "Cloudy", "Windy", "Fog", "Stormy", "Sandstorms"],
        "traffic": ["Low", "Medium", "High", "Jam"],
        "vehicle": ["motorcycle", "scooter", "van", "bicycle"],
        "address_type": ["home", "apartment", "office", "shop", "other"],
        "access_constraint": ["none", "gate", "guard", "code", "restricted"],
        "landmark_clarity": ["clear", "moderate", "poor"],
        "address_difficulty": ["low", "medium", "high"],
        "categories": [],
    }
    if sample_path.exists():
        df = pd.read_csv(sample_path)
        for key, col in [("cities", "city"), ("areas", "area"), ("categories", "category"), ("vehicle", "primary_vehicle")]:
            if col in df.columns:
                vals = sorted([v for v in df[col].dropna().unique().tolist() if str(v).strip()])
                if vals:
                    out[key] = vals
        # make sure canonical options are present
        for key, col in [("weather", "weather"), ("traffic", "traffic"), ("address_type", "address_type"), ("access_constraint", "access_constraint"), ("landmark_clarity", "landmark_clarity"), ("address_difficulty", "address_difficulty")]:
            if col in df.columns:
                vals = sorted([v for v in df[col].dropna().unique().tolist() if str(v).strip()])
                if vals:
                    out[key] = vals
    agents_path = ROOT / "data" / "generated" / "agents.csv"
    adf = None
    try:
        adf = store.read_csv("datasets/generated/agents.csv", agents_path, usecols=lambda c: c in ["agent_id", "base_city", "primary_vehicle"])
    except Exception:
        if agents_path.exists():
            adf = pd.read_csv(agents_path, usecols=lambda c: c in ["agent_id", "base_city", "primary_vehicle"])
    if adf is not None:
        if "base_city" in adf.columns:
            out["cities"] = sorted(adf["base_city"].dropna().unique().tolist())
        if "primary_vehicle" in adf.columns:
            out["vehicle"] = sorted(adf["primary_vehicle"].dropna().unique().tolist())
    return out
