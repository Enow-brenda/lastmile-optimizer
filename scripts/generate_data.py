#!/usr/bin/env python
"""LastMile Optimizer — synthetic data generator (Phase 2).

Reads the raw Kaggle CSV + config files and produces the 6 generated CSVs plus
artifacts/generation_manifest.json. Deterministic given (raw, config, seed).

Usage:
  python scripts/generate_data.py \
    --config config/generator.yaml \
    --raw data/raw/kaggle_dataset/amazon_delivery.csv \
    --out data/generated \
    --manifest data/artifacts/generation_manifest.json

Design notes (aligns with data/data_dictionary.txt v2.1):
- deliveries = static ORDER identity only (no pickup/weather/traffic/vehicle).
- routes     = per-run context (weather, traffic, route_start_ts = pickup/departure).
- attempts   = prediction unit; context via joins (vehicle<-agent, conditions<-route).
- agents     = single home of primary_vehicle.
- Reattempt conditions are date-conditioned with Markov persistence.
- failure_actor is a SIMULATED attribution (sampled by dominant contributors), not ground truth.
- stops_per_route is a CHUNKING BOUND: route size = actual assigned attempts for
  (agent, route_date, city), chunked to [min,max]; no invented/padded stops.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]


# ----------------------------- utilities --------------------------------- #

def load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def config_hash(cfg: dict) -> str:
    blob = json.dumps(cfg, sort_keys=True, ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dlat = np.radians(lat2 - lat1)
    dlon = np.radians(lon2 - lon1)
    a = np.sin(dlat / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlon / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


def mode_or_first(series: pd.Series):
    s = series.dropna()
    if s.empty:
        return np.nan
    m = s.mode()
    return m.iloc[0] if not m.empty else s.iloc[0]


def ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def sigmoid(x):
    x = np.clip(x, -30, 30)
    return 1.0 / (1.0 + np.exp(-x))


@dataclass
class RNG:
    """Deterministic per-stage RNGs derived from one master seed."""
    agents: np.random.Generator
    addresses: np.random.Generator
    sim: np.random.Generator
    routes: np.random.Generator
    gps: np.random.Generator

    @classmethod
    def from_seed(cls, seed: int) -> "RNG":
        ss = np.random.SeedSequence(seed)
        children = ss.spawn(5)
        return cls(*(np.random.default_rng(c) for c in children))


# ----------------------------- load & clean ------------------------------ #

def read_raw(raw_path: Path) -> pd.DataFrame:
    df = pd.read_csv(raw_path)
    # Trim whitespace from all string columns (raw has trailing spaces like "High ").
    for c in df.select_dtypes(include=["object", "string"]).columns:
        df[c] = df[c].astype("string").str.strip()
    # Normalize empty strings / literal NaN strings to NA.
    for c in df.select_dtypes(include=["string"]).columns:
        df[c] = df[c].replace({"": pd.NA, "NaN": pd.NA, "nan": pd.NA, "None": pd.NA})
    return df


def filter_valid_coords(df: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, dict]:
    lat_ok = df["Store_Latitude"].between(cfg["coord_valid_lat"][0], cfg["coord_valid_lat"][1])
    lon_ok = df["Store_Longitude"].between(cfg["coord_valid_lon"][0], cfg["coord_valid_lon"][1])
    dlat_ok = df["Drop_Latitude"].between(cfg["coord_valid_lat"][0], cfg["coord_valid_lat"][1])
    dlon_ok = df["Drop_Longitude"].between(cfg["coord_valid_lon"][0], cfg["coord_valid_lon"][1])
    valid = lat_ok & lon_ok & dlat_ok & dlon_ok
    stats = {
        "rows_total": int(len(df)),
        "rows_valid": int(valid.sum()),
        "rows_invalid": int((~valid).sum()),
        "rows_zero_store": int(((df["Store_Latitude"] == 0) & (df["Store_Longitude"] == 0)).sum()),
        "rows_neg_store_lat": int((df["Store_Latitude"] < 0).sum()),
        "rows_neg_store_lon": int((df["Store_Longitude"] < 0).sum()),
    }
    return df.loc[valid].copy(), stats


# ----------------------------- city assignment --------------------------- #

def load_city_centroids(root: Path, cfg: dict) -> pd.DataFrame:
    p = Path(cfg["city_bounds_file"])
    if not p.is_absolute():
        p = root / p
    data = load_yaml(p)
    rows = []
    for name, info in data["cities"].items():
        rows.append({"city": name, "centroid_lat": info["centroid"][0], "centroid_lon": info["centroid"][1]})
    return pd.DataFrame(rows)


def assign_city(df: pd.DataFrame, centroids: pd.DataFrame) -> pd.Series:
    # Nearest centroid by haversine on store coords (boxes may overlap).
    lat = df["Store_Latitude"].to_numpy(dtype=float)[:, None]
    lon = df["Store_Longitude"].to_numpy(dtype=float)[:, None]
    clat = centroids["centroid_lat"].to_numpy(dtype=float)[None, :]
    clon = centroids["centroid_lon"].to_numpy(dtype=float)[None, :]
    d = haversine_km(lat, lon, clat, clon)
    idx = np.argmin(d, axis=1)
    return pd.Series(centroids["city"].to_numpy()[idx], index=df.index, name="city")


# ----------------------------- addresses --------------------------------- #

def build_addresses(df: pd.DataFrame, rng: np.random.Generator) -> tuple[pd.DataFrame, pd.Series]:
    """Cluster drop points into recurring address_ids and synthesize attributes.

    Returns (addresses_df, address_id_series aligned to df.index).
    """
    # Round to ~110m grid to form a stable recurring-location key (deterministic).
    key_lat = df["Drop_Latitude"].astype(float).round(3)
    key_lon = df["Drop_Longitude"].astype(float).round(3)
    key = key_lat.astype(str) + "|" + key_lon.astype(str) + "|" + df["city"].astype(str)
    codes, _ = pd.factorize(key, sort=True)
    address_id = pd.Series(["ADDR" + str(int(c) + 1).zfill(6) for c in codes], index=df.index, name="address_id")

    tmp = df[["Drop_Latitude", "Drop_Longitude", "city", "Area"]].copy()
    tmp["address_id"] = address_id
    # Centroid per cluster (grouping/display). Exact per-order point stays on deliveries.
    agg = tmp.groupby("address_id", as_index=False).agg(
        lat=("Drop_Latitude", "mean"),
        lon=("Drop_Longitude", "mean"),
        city=("city", mode_or_first),
        area=("Area", mode_or_first),
    )

    n = len(agg)
    address_type = rng.choice(["house", "office", "apartment", "gated", "shop"], size=n,
                              p=[0.35, 0.15, 0.25, 0.15, 0.10])
    access_constraint = rng.choice(["none", "gate", "guarded", "limited_hours"], size=n,
                                   p=[0.55, 0.20, 0.15, 0.10])
    landmark_clarity = rng.choice(["good", "poor"], size=n, p=[0.65, 0.35])

    # address_difficulty: ruled score bucketed into low/medium/high (risk INPUT, not label).
    score = np.zeros(n, dtype=float)
    score += np.where(np.isin(address_type, ["gated", "apartment"]), 1.0, 0.0)
    score += np.where(address_type == "shop", -0.2, 0.0)
    score += np.where(access_constraint == "none", 0.0, 1.0)
    score += np.where(access_constraint == "guarded", 0.5, 0.0)
    score += np.where(landmark_clarity == "poor", 1.0, 0.0)
    area_lower = agg["area"].fillna("").astype(str).str.lower()
    score += np.where(area_lower.str.contains("metropolit"), 0.5, 0.0)
    score += np.where(area_lower.str.contains("semi-urban|semi urban"), 0.2, 0.0)
    score += rng.normal(0, 0.3, size=n)  # small noise, deterministic
    difficulty = pd.cut(score, bins=[-np.inf, 0.8, 2.0, np.inf], labels=["low", "medium", "high"]).astype(str)

    agg["address_type"] = address_type
    agg["access_constraint"] = access_constraint
    agg["landmark_clarity"] = landmark_clarity
    agg["address_difficulty"] = difficulty
    agg = agg.sort_values("address_id").reset_index(drop=True)
    # Round centroid for readability (exact order point remains on deliveries).
    agg["lat"] = agg["lat"].round(6)
    agg["lon"] = agg["lon"].round(6)
    return agg, address_id


# ----------------------------- agents ------------------------------------ #

def build_agents(df: pd.DataFrame, city: pd.Series, rng: np.random.Generator) -> tuple[pd.DataFrame, pd.Series]:
    """Create synthetic agents and assign each order to a primary agent.

    Vehicle is agent-owned (primary_vehicle). Returns (agents_df, agent_id_per_order).
    """
    parts = []
    agent_rows = []
    agent_counter = 0
    global_vehicle_mode = mode_or_first(df["Vehicle"])
    global_age = pd.to_numeric(df["Agent_Age"], errors="coerce")
    global_rating = pd.to_numeric(df["Agent_Rating"], errors="coerce")
    global_age_mean = int(round(float(global_age.mean()))) if global_age.notna().any() else 30
    global_rating_mean = float(global_rating.mean()) if global_rating.notna().any() else 4.5

    for city_name, g in df.groupby(city):
        n = len(g)
        n_agents = max(3, int(math.ceil(n / 120)))  # ~120 orders per agent per city
        agent_ids = [f"AG{agent_counter + i + 1:05d}" for i in range(n_agents)]
        agent_counter += n_agents

        assign = rng.integers(0, n_agents, size=n)
        assigned = pd.Series([agent_ids[i] for i in assign], index=g.index)
        parts.append(assigned)

        for aid in agent_ids:
            mask = assigned == aid
            orders = g.loc[mask]
            veh = orders["Vehicle"].dropna()
            primary_vehicle = mode_or_first(veh) if not veh.empty else global_vehicle_mode
            age_vals = pd.to_numeric(orders["Agent_Age"], errors="coerce")
            age = int(round(float(age_vals.mean()))) if age_vals.notna().any() else global_age_mean
            rat = pd.to_numeric(orders["Agent_Rating"], errors="coerce")
            rating_mean = float(rat.mean()) if rat.notna().any() else global_rating_mean
            agent_rows.append({
                "agent_id": aid,
                "base_city": city_name,
                "primary_vehicle": primary_vehicle,
                "age": age,
                "rating_mean": round(rating_mean, 2),
                # descriptive counters filled after simulation
                "n_orders": 0,
                "n_failed": 0,
                "success_rate": 1.0,
            })

    agent_of_order = pd.concat(parts).loc[df.index]
    agents = pd.DataFrame(agent_rows).sort_values("agent_id").reset_index(drop=True)
    return agents, agent_of_order


# ----------------------------- deliveries -------------------------------- #

def build_deliveries(df: pd.DataFrame, address_id: pd.Series, city: pd.Series) -> pd.DataFrame:
    d = pd.DataFrame({
        "order_id": df["Order_ID"].astype(str),
        "order_date": df["Order_Date"].astype(str),
        "order_time": df["Order_Time"].astype(str),
        "area": df["Area"].astype(str),
        "city": city.astype(str),
        "category": df["Category"].astype(str),
        "store_lat": pd.to_numeric(df["Store_Latitude"], errors="coerce"),
        "store_lon": pd.to_numeric(df["Store_Longitude"], errors="coerce"),
        "drop_lat": pd.to_numeric(df["Drop_Latitude"], errors="coerce"),
        "drop_lon": pd.to_numeric(df["Drop_Longitude"], errors="coerce"),
        "delivery_time_min": pd.to_numeric(df["Delivery_Time"], errors="coerce").astype("Int64"),
        "address_id": address_id.astype(str),
    })
    # filled after simulation
    d["final_status"] = pd.NA
    d["n_attempts"] = pd.NA
    return d


# ----------------------------- condition models -------------------------- #

WEATHER_CATS = ["Sunny", "Stormy", "Sandstorms", "Windy", "Cloudy", "Fog"]
TRAFFIC_CATS = ["Low", "Medium", "High", "Jam"]


def _norm_probs(counts: pd.Series, categories: list[str]) -> np.ndarray:
    vals = np.array([float(counts.get(c, 0.0)) for c in categories], dtype=float)
    vals = vals + 1.0  # laplace smoothing
    return vals / vals.sum()


def build_condition_models(df: pd.DataFrame) -> dict:
    p_weather_global = _norm_probs(df["Weather"].dropna().value_counts(), WEATHER_CATS)

    months = pd.to_datetime(df["Order_Date"], errors="coerce").dt.month
    p_weather_by_month = {}
    for m, g in df.groupby(months):
        if pd.isna(m):
            continue
        p_weather_by_month[int(m)] = _norm_probs(g["Weather"].dropna().value_counts(), WEATHER_CATS)

    dt = pd.to_datetime(df["Order_Date"], errors="coerce")
    hour = pd.to_datetime(df["Order_Time"], format="%H:%M:%S", errors="coerce").dt.hour
    # fallback parse for non-standard times
    hour2 = pd.to_datetime(df["Order_Time"], errors="coerce").dt.hour
    hour = hour.fillna(hour2)
    is_weekend = dt.dt.dayofweek.isin([5, 6])
    hb = pd.cut(hour.fillna(12), bins=[-1, 9, 16, 20, 24], labels=["morning", "midday", "evening", "night"])
    area = df["Area"].fillna("Unknown").astype(str)

    p_traffic = {}
    for (wk, hbb, ar), g in df.groupby([is_weekend, hb, area], observed=True):
        key = (bool(wk), str(hbb), str(ar))
        p_traffic[key] = _norm_probs(g["Traffic"].dropna().value_counts(), TRAFFIC_CATS)
    p_traffic_global = _norm_probs(df["Traffic"].dropna().value_counts(), TRAFFIC_CATS)

    return {
        "weather_cats": WEATHER_CATS,
        "traffic_cats": TRAFFIC_CATS,
        "p_weather_global": p_weather_global,
        "p_weather_by_month": p_weather_by_month,
        "p_traffic": p_traffic,
        "p_traffic_global": p_traffic_global,
    }


def sample_weather(prev_weather: str | None, month: int | None, models: dict, rng: np.random.Generator) -> str:
    cats = models["weather_cats"]
    base = models["p_weather_by_month"].get(month, models["p_weather_global"])
    if prev_weather in cats and rng.random() < 0.70:
        return prev_weather  # Markov persistence
    return str(rng.choice(cats, p=base))


def sample_traffic(prev_traffic: str | None, is_weekend: bool, hour: int | None, area: str,
                   models: dict, rng: np.random.Generator) -> str:
    cats = models["traffic_cats"]
    if hour is None:
        hbb = "midday"
    elif hour <= 9:
        hbb = "morning"
    elif hour <= 16:
        hbb = "midday"
    elif hour <= 20:
        hbb = "evening"
    else:
        hbb = "night"
    key = (bool(is_weekend), hbb, str(area))
    base = models["p_traffic"].get(key, models["p_traffic_global"])
    if prev_traffic in cats and rng.random() < 0.60:
        return prev_traffic
    return str(rng.choice(cats, p=base))


# ----------------------------- simulation -------------------------------- #
def _parse_date(s):
    dt = pd.to_datetime(s, errors="coerce")
    return None if pd.isna(dt) else dt.to_pydatetime()


def _parse_time(s):
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return None
    t = pd.to_datetime(str(s), format="%H:%M:%S", errors="coerce")
    if pd.isna(t):
        t = pd.to_datetime(str(s), format="%H:%M", errors="coerce")
    if pd.isna(t):
        t = pd.to_datetime(str(s), errors="coerce")
    if pd.isna(t):
        return None
    tt = t.to_pydatetime()
    return (tt.hour, tt.minute, tt.second)


def _combine(date_dt: datetime, time_str, default_h=9, default_m=0):
    t = _parse_time(time_str)
    if t is None:
        return date_dt.replace(hour=default_h, minute=default_m, second=0)
    return date_dt.replace(hour=t[0], minute=t[1], second=t[2])


def _hour_of(ts):
    if ts is None:
        return None
    try:
        return int(ts.hour)
    except Exception:
        return None

def compute_latent(row, attempt_number, agent_prior, addr_prior):
    score = 0.0
    traffic = str(row.get("traffic") or "")
    score += {"Low": -0.4, "Medium": 0.0, "High": 0.45, "Jam": 0.9}.get(traffic, 0.0)
    weather = str(row.get("weather") or "")
    score += {"Sunny": -0.2, "Cloudy": 0.0, "Windy": 0.15, "Fog": 0.4, "Stormy": 0.8, "Sandstorms": 0.7}.get(weather, 0.0)
    area = str(row.get("area") or "").lower()
    if "semi" in area:
        score += 0.35
    elif "metropolit" in area:
        score += 0.15
    score += {"low": -0.25, "medium": 0.1, "high": 0.6}.get(str(row.get("address_difficulty") or "medium"), 0.1)
    rating = row.get("agent_rating")
    if rating is not None and not (isinstance(rating, float) and np.isnan(rating)):
        score += (4.3 - float(rating)) * 0.35
    # time-aware priors (small weight to avoid runaway drift across reattempts)
    score += min(agent_prior, 0.5) * 0.8
    score += min(addr_prior, 0.5) * 0.9
    # mild attempt-number effect (retries are slightly harder, but don't dominate)
    score += (attempt_number - 1) * 0.10
    hour = row.get("hour")
    if hour is not None:
        if hour >= 20 or hour <= 6:
            score += 0.25
        elif 11 <= hour <= 14:
            score += 0.05
    dow = row.get("dow")
    if dow is not None and int(dow) >= 5:
        score += 0.1
    if traffic in ("High", "Jam") and str(row.get("address_difficulty")) == "high":
        score += 0.2
    return float(sigmoid(score))


def pick_reason_ctx(ctx: dict, agent_prior: float, addr_prior: float, reason_cfg: dict, rng: np.random.Generator):
    """Sample failure reason from taxonomy weights with a soft context bias.

    Base weights come from the taxonomy (so marginals stay close to config). A mild
    multiplier nudges toward dominant contributors (simulated attribution), without
    overriding the configured distribution.
    """
    traffic = str(ctx.get("traffic") or "")
    weather = str(ctx.get("weather") or "")
    diff = str(ctx.get("address_difficulty") or "medium")
    rating = ctx.get("agent_rating") or 4.5
    names = []
    weights = []
    for name, meta in reason_cfg["reasons"].items():
        w = float(meta["weight"])
        actor = meta["actor"]
        mult = 1.0
        if actor == "environment":
            if weather in ("Stormy", "Sandstorms", "Fog"):
                mult *= 1.6
            if traffic in ("High", "Jam"):
                mult *= 1.3
            if weather in ("Sunny", "Cloudy") and traffic in ("Low", "Medium"):
                mult *= 0.85
        elif actor == "address":
            if diff == "high":
                mult *= 1.6
            elif diff == "medium":
                mult *= 1.1
            else:
                mult *= 0.8
            if addr_prior > 0.2:
                mult *= 1.2
        elif actor == "agent":
            if agent_prior > 0.15:
                mult *= 1.6
            if float(rating) < 4.2:
                mult *= 1.2
            elif float(rating) >= 4.7:
                mult *= 0.85
        elif actor == "customer":
            mult *= 1.0
        elif actor == "ops":
            mult *= 1.0
        names.append(name)
        weights.append(w * mult)
    w = np.array(weights, dtype=float)
    w = w / w.sum()
    reason = str(rng.choice(names, p=w))
    actor = reason_cfg["reasons"][reason]["actor"]
    return reason, actor


# ----------------------------- main simulation --------------------------- #
def calibrate_intercept(base_scores: np.ndarray, target_rate: float) -> float:
    # Find b such that mean(sigmoid(logit(base_scores) + b)) ~= target_rate.
    # base_scores are in (0,1).
    eps = 1e-6
    p = np.clip(base_scores, eps, 1 - eps)
    logits = np.log(p / (1 - p))
    lo, hi = -10.0, 10.0
    for _ in range(60):
        mid = (lo + hi) / 2
        m = float(sigmoid(logits + mid).mean())
        if m < target_rate:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def simulate(df: pd.DataFrame, deliveries: pd.DataFrame, agents: pd.DataFrame, addresses: pd.DataFrame,
             agent_of_order: pd.Series, city: pd.Series, cfg: dict, reason_cfg: dict, cost_cfg: dict,
             rng: np.random.Generator, intercept_override: float | None = None):
    """Simulate attempts and build per-run routes.

    Returns (attempts_df, route_rows, agent_fail, agent_total, order_attempt_count, intercept).
    """
    models = build_condition_models(df)

    # Lookups
    addr = addresses.set_index("address_id")
    agent_info = agents.set_index("agent_id")
    # per-city list of agent_ids for reassignment
    city_agents = agents.groupby("base_city")["agent_id"].apply(list).to_dict()

    # Order-level static info
    order_rows = {}
    for idx, row in df.iterrows():
        oid = str(row["Order_ID"])
        odate = _parse_date(row["Order_Date"])
        otime = row["Order_Time"]
        pickup = row["Pickup_Time"]
        attempt1_ts = _combine(odate, otime, 9, 0) if odate is not None else datetime(2022, 1, 1, 9, 0)
        pickup_ts = _combine(odate, pickup, attempt1_ts.hour, min(attempt1_ts.minute + 15, 59)) if odate is not None else attempt1_ts
        # if pickup before order, nudge
        if pickup_ts < attempt1_ts:
            pickup_ts = attempt1_ts + timedelta(minutes=15)
        aid = agent_of_order.loc[idx]
        addr_id = str(deliveries.loc[idx, "address_id"])
        order_rows[oid] = {
            "order_id": oid,
            "order_date": odate,
            "order_time": row["Order_Time"],
            "pickup_time": row["Pickup_Time"],
            "area": row["Area"],
            "city": city.loc[idx],
            "category": row["Category"],
            "store_lat": float(row["Store_Latitude"]),
            "store_lon": float(row["Store_Longitude"]),
            "drop_lat": float(row["Drop_Latitude"]),
            "drop_lon": float(row["Drop_Longitude"]),
            "agent_id_init": aid,
            "address_id": addr_id,
            "attempt1_ts": attempt1_ts,
            "pickup1_ts": pickup_ts,
            # original (attempt-1) conditions from raw - used ONLY to seed attempt 1 route
            "weather0": row.get("Weather") if pd.notna(row.get("Weather")) else None,
            "traffic0": row.get("Traffic") if pd.notna(row.get("Traffic")) else None,
        }

    # Running priors (time-aware): counts before current attempt.
    agent_fail = {aid: 0 for aid in agents["agent_id"]}
    agent_total = {aid: 0 for aid in agents["agent_id"]}
    addr_fail = {aid: 0 for aid in addresses["address_id"]}
    addr_total = {aid: 0 for aid in addresses["address_id"]}
    # last seen conditions per (city) for persistence across reattempts
    last_weather_by_city = {}
    last_traffic_by_city = {}

    # Precompute base scores for calibration (attempt 1 context, priors=0).
    base_rate = float(cfg["base_rate"])
    olist = list(order_rows.values())
    # deterministic order: by attempt1_ts then order_id
    olist.sort(key=lambda r: (r["attempt1_ts"], r["order_id"]))

    base_scores = []
    for o in olist:
        ainfo = agent_info.loc[o["agent_id_init"]]
        adinfo = addr.loc[o["address_id"]]
        hour = _hour_of(o["attempt1_ts"])
        row_ctx = {
            "traffic": o["traffic0"] or "Medium",
            "weather": o["weather0"] or "Sunny",
            "area": o["area"],
            "address_difficulty": adinfo["address_difficulty"],
            "agent_rating": float(ainfo["rating_mean"]),
            "hour": hour,
            "dow": o["attempt1_ts"].weekday(),
        }
        base_scores.append(compute_latent(row_ctx, 1, 0.0, 0.0))
    intercept = calibrate_intercept(np.array(base_scores), base_rate)
    if intercept_override is not None:
        intercept = float(intercept_override)
    # When intercept_override is None (first pass), this is the attempt-1/prior-0 intercept;
    # main() may do a dry-run bisection and re-call with intercept_override to hit base_rate
    # over the FULL attempt mix (including reattempts + time-aware priors).

    # Helper to get calibrated p
    def calibrated_p(raw_p):
        eps = 1e-6
        p = np.clip(raw_p, eps, 1 - eps)
        logit = math.log(p / (1 - p))
        return float(sigmoid(logit + intercept))

    # Event queue: attempts to simulate, sorted by attempt_ts.
    # Each event: (attempt_ts, seq, order_id, attempt_number, agent_id, prev_weather, prev_traffic)
    import heapq
    heap = []
    seq = 0
    for o in olist:
        heapq.heappush(heap, (o["attempt1_ts"], seq, o["order_id"], 1, o["agent_id_init"], o["weather0"], o["traffic0"], o["pickup1_ts"]))
        seq += 1

    attempts = []
    # route assignment: key (agent_id, route_date_str, city) -> route_id + info
    route_map = {}
    route_rows = []
    route_counter = 0

    max_attempts = int(cfg["max_attempts"])
    retry_prob = float(cfg["retry_prob"])
    delay_choices = list(cfg.get("reattempt_delay_days", [1, 2]))
    reassign_agent = float(cfg["reassign_prob_agent_fault"])
    reassign_other = float(cfg["reassign_prob_other"])
    cost_fail = float(cost_cfg["cost_fail"])
    cost_prevent = float(cost_cfg["cost_prevent"])

    # We'll also need per-order attempt counters for finalization
    order_attempt_count = {o["order_id"]: 0 for o in olist}
    order_last_attempt_idx = {}

    while heap:
        attempt_ts, _, oid, attempt_number, agent_id, prev_weather, prev_traffic, pickup_ts = heapq.heappop(heap)
        o = order_rows[oid]
        ainfo = agent_info.loc[agent_id]
        adinfo = addr.loc[o["address_id"]]
        city_name = o["city"]
        route_date = attempt_ts.date()
        route_date_str = route_date.isoformat()
        month = attempt_ts.month
        hour = _hour_of(attempt_ts)
        is_weekend = attempt_ts.weekday() >= 5

        # Determine route conditions (per-run). Attempt 1 uses raw values if present;
        # reattempts (attempt_number>1) are date-conditioned with persistence.
        if attempt_number == 1:
            weather = str(prev_weather) if prev_weather and str(prev_weather) != "<NA>" else sample_weather(last_weather_by_city.get(city_name), month, models, rng)
            traffic = str(prev_traffic) if prev_traffic and str(prev_traffic) != "<NA>" else sample_traffic(last_traffic_by_city.get(city_name), is_weekend, hour, o["area"], models, rng)
        else:
            weather = sample_weather(prev_weather, month, models, rng)
            traffic = sample_traffic(prev_traffic, is_weekend, hour, o["area"], models, rng)

        # Update city-level last conditions (persistence source)
        last_weather_by_city[city_name] = weather
        last_traffic_by_city[city_name] = traffic

        # Route key: (agent, route_date, city) => one tour (chunking handled later)
        rkey = (agent_id, route_date_str, city_name)
        if rkey not in route_map:
            route_counter += 1
            route_id = f"R{route_counter:07d}"
            route_map[rkey] = {
                "route_id": route_id,
                "agent_id": agent_id,
                "route_date": route_date_str,
                "city": city_name,
                "area": o["area"],
                "depot_lat": o["store_lat"],
                "depot_lon": o["store_lon"],
                "weather": weather,
                "traffic": traffic,
                "route_start_ts": pickup_ts.isoformat(sep=" "),
                "route_end_ts": None,
                "stops": [],  # list of attempt indices
            }
            route_rows.append(route_map[rkey])
        route = route_map[rkey]
        # For attempt 1 on an existing route, keep route's conditions (tour-level, shared).
        # For a reattempt that lands on an existing route, also share route conditions.
        weather = route["weather"]
        traffic = route["traffic"]

        # Time-aware priors (before this attempt)
        at_total = agent_total.get(agent_id, 0)
        at_fail = agent_fail.get(agent_id, 0)
        agent_prior = (at_fail / at_total) if at_total > 0 else 0.0
        ad_total = addr_total.get(o["address_id"], 0)
        ad_fail = addr_fail.get(o["address_id"], 0)
        addr_prior = (ad_fail / ad_total) if ad_total > 0 else 0.0

        ctx = {
            "traffic": traffic, "weather": weather, "area": o["area"],
            "address_difficulty": adinfo["address_difficulty"],
            "agent_rating": float(ainfo["rating_mean"]),
            "hour": hour, "dow": attempt_ts.weekday(),
        }
        raw_p = compute_latent(ctx, attempt_number, agent_prior, addr_prior)
        p = calibrated_p(raw_p)

        failed = 1 if rng.random() < p else 0
        failure_reason = None
        failure_actor = None
        if failed == 1:
            # Simulated attribution: taxonomy-weighted with soft context bias (keeps marginals near config).
            failure_reason, failure_actor = pick_reason_ctx(ctx, agent_prior, addr_prior, reason_cfg, rng)

        attempt_id = f"AT{len(attempts)+1:08d}"
        rec = {
            "attempt_id": attempt_id,
            "order_id": oid,
            "attempt_number": attempt_number,
            "attempt_date": route_date_str,
            "attempt_ts": attempt_ts.isoformat(sep=" "),
            "agent_id": agent_id,
            "route_id": route["route_id"],
            "stop_seq": None,  # filled after chunking
            "address_id": o["address_id"],
            "failed": failed,
            "failure_reason": failure_reason,
            "failure_actor": failure_actor,
            "is_final": False,  # provisional
            "reassigned_next": False,
            "next_agent_id": None,
            "cost_fail": cost_fail if failed == 1 else 0.0,
            "cost_prevent": cost_prevent,
            # internal
            "_route_key": rkey,
            "_pickup_ts": pickup_ts,
            "_drop_lat": o["drop_lat"],
            "_drop_lon": o["drop_lon"],
            "_store_lat": o["store_lat"],
            "_store_lon": o["store_lon"],
        }
        attempts.append(rec)
        route["stops"].append(len(attempts) - 1)
        order_attempt_count[oid] += 1
        order_last_attempt_idx[oid] = len(attempts) - 1

        # Update priors AFTER outcome (time-aware for future attempts).
        agent_total[agent_id] = agent_total.get(agent_id, 0) + 1
        agent_fail[agent_id] = agent_fail.get(agent_id, 0) + failed
        addr_total[o["address_id"]] = addr_total.get(o["address_id"], 0) + 1
        addr_fail[o["address_id"]] = addr_fail.get(o["address_id"], 0) + failed

        # Schedule retry if failed
        if failed == 1 and attempt_number < max_attempts and rng.random() < retry_prob:
            delay = int(rng.choice(delay_choices))
            next_date = attempt_ts + timedelta(days=delay)
            # keep similar hour, small jitter; ensure reattempt is on a later calendar day
            jitter_min = int(rng.integers(-20, 40))
            next_ts = next_date + timedelta(minutes=jitter_min)
            if next_ts.date() <= attempt_ts.date():
                next_ts = (attempt_ts + timedelta(days=delay)).replace(hour=attempt_ts.hour, minute=attempt_ts.minute, second=0)
            # pickup for next run
            next_pickup = next_ts - timedelta(minutes=int(rng.integers(10, 40)))
            # reassignment
            next_agent = agent_id
            reassigned = False
            if failure_actor == "agent":
                p_reassign = reassign_agent
            else:
                p_reassign = reassign_other
            if rng.random() < p_reassign:
                candidates = [a for a in city_agents.get(city_name, []) if a != agent_id]
                if candidates:
                    next_agent = str(rng.choice(candidates))
                    reassigned = True
            # mark current
            rec["reassigned_next"] = reassigned
            rec["next_agent_id"] = next_agent if reassigned else None
            heapq.heappush(heap, (next_ts, seq, oid, attempt_number + 1, next_agent, weather, traffic, next_pickup))
            seq += 1
        else:
            rec["is_final"] = True

    # Any attempt not marked final but with no next scheduled (cap reached / no-retry) -> final
    for rec in attempts:
        # if it failed but no retry was scheduled and not marked final, fix
        if rec["failed"] == 1 and not rec["is_final"] and rec["reassigned_next"] is False and rec["next_agent_id"] is None:
            # could still be non-final only if we forgot; safe guard
            pass
    # mark finals: last attempt per order
    last_idx = {}
    for i, rec in enumerate(attempts):
        last_idx[rec["order_id"]] = i
    for oid, i in last_idx.items():
        attempts[i]["is_final"] = True

    # ensure earlier attempts of same order are not final
    seen_last = set(last_idx.values())
    for i, rec in enumerate(attempts):
        if i not in seen_last:
            rec["is_final"] = False

    attempts_df = pd.DataFrame(attempts)
    return attempts_df, route_rows, agent_fail, agent_total, order_attempt_count, intercept


# ----------------------------- route finalization ------------------------ #

def chunk_stops(indices: list[int], min_s: int, max_s: int, rng: np.random.Generator) -> list[list[int]]:
    """Split a list of stop indices into chunks within [min_s, max_s].

    stops_per_route is a CHUNKING BOUND: we never invent/pad stops.
    If the batch is smaller than min_s, keep it as one small route.
    """
    n = len(indices)
    if n == 0:
        return []
    if n <= max_s:
        return [indices]
    chunks = []
    i = 0
    while i < n:
        remaining = n - i
        if remaining <= max_s:
            # last chunk: take all remaining (may be < min_s, but avoids orphan tiny tail)
            chunks.append(indices[i:])
            break
        # choose a chunk size that leaves a valid remainder
        # ensure remainder is either 0 or >= min_s or will be merged as tail
        max_take = min(max_s, remaining - min_s)
        if max_take < min_s:
            # can't satisfy min for both; just take max_s
            take = min(max_s, remaining)
        else:
            take = int(rng.integers(min_s, max_take + 1))
        chunks.append(indices[i:i + take])
        i += take
    return chunks


def finalize_routes(attempts_df: pd.DataFrame, route_rows: list[dict], cfg: dict, rng: np.random.Generator):
    """Chunk routes, assign stop_seq, compute route metrics, return routes_df and updated attempts_df."""
    min_s, max_s = cfg.get("stops_per_route", [3, 12])
    min_s, max_s = int(min_s), int(max_s)
    new_routes = []
    # Map old route_id -> list of new route dicts
    for r in route_rows:
        indices = list(r["stops"])  # indices into attempts_df rows (positional)
        # sort stops by attempt_ts then order for stable tour order
        indices.sort(key=lambda i: (attempts_df.at[i, "attempt_ts"], attempts_df.at[i, "order_id"]))
        chunks = chunk_stops(indices, min_s, max_s, rng)
        if not chunks:
            chunks = [[]]
        for ci, chunk in enumerate(chunks):
            route_id = r["route_id"] if len(chunks) == 1 else f"{r['route_id']}_{ci+1}"
            # compute route_start/end and distance
            if chunk:
                start_ts = min(attempts_df.at[i, "_pickup_ts"] for i in chunk)
                # end: last attempt ts + 15 min buffer
                end_ts = max(pd.to_datetime(attempts_df.at[i, "attempt_ts"]) for i in chunk) + pd.Timedelta(minutes=15)
                # reorder by pickup/attempt ts within chunk
                chunk = sorted(chunk, key=lambda i: (pd.to_datetime(attempts_df.at[i, "_pickup_ts"]), attempts_df.at[i, "attempt_ts"]))
                # est distance: depot -> stop1 -> ... -> stopN
                lat_prev, lon_prev = r["depot_lat"], r["depot_lon"]
                dist = 0.0
                for seq_idx, i in enumerate(chunk, start=1):
                    lat_cur, lon_cur = float(attempts_df.at[i, "_drop_lat"]), float(attempts_df.at[i, "_drop_lon"])
                    dist += float(haversine_km(lat_prev, lon_prev, lat_cur, lon_cur))
                    lat_prev, lon_prev = lat_cur, lon_cur
                    attempts_df.at[i, "route_id"] = route_id
                    attempts_df.at[i, "stop_seq"] = seq_idx
                est_distance_km = dist * float(cfg.get("road_factor", 1.25))
                route_start_ts = start_ts
                route_end_ts = end_ts.isoformat(sep=" ")
            else:
                route_start_ts = r["route_start_ts"]
                route_end_ts = r["route_start_ts"]
                est_distance_km = 0.0
            new_routes.append({
                "route_id": route_id,
                "agent_id": r["agent_id"],
                "route_date": r["route_date"],
                "city": r["city"],
                "area": r["area"],
                "depot_lat": r["depot_lat"],
                "depot_lon": r["depot_lon"],
                "weather": r["weather"],
                "traffic": r["traffic"],
                "n_stops": len(chunk),
                "route_start_ts": route_start_ts,
                "route_end_ts": route_end_ts,
                "est_distance_km": round(est_distance_km, 3),
            })
    routes_df = pd.DataFrame(new_routes)
    # attempts with no route chunk assignment (should not happen) -> drop stop_seq NaN safely
    if "stop_seq" in attempts_df.columns:
        attempts_df["stop_seq"] = attempts_df["stop_seq"].astype("Int64")
    return routes_df, attempts_df


# ----------------------------- GPS generation ---------------------------- #

def traffic_speed_kmh(traffic: str, base: float, rng: np.random.Generator) -> float:
    # Slower in heavy traffic; base ~25 km/h urban scooter/moto.
    factor = {"Low": 1.1, "Medium": 0.9, "High": 0.65, "Jam": 0.4}.get(str(traffic), 0.85)
    v = base * factor + float(rng.normal(0, 2.0))
    return float(max(5.0, min(60.0, v)))


def build_gps_for_route(route: pd.Series, stops: pd.DataFrame, cfg: dict, rng: np.random.Generator) -> list[dict]:
    """Synthesize a GPS polyline for one route: depot -> stop1 -> ... -> stopN."""
    interval_s = int(cfg.get("gps_point_interval_s", 30))
    road_factor = float(cfg.get("road_factor", 1.25))
    rows = []
    seq = 0
    # start time
    start = pd.to_datetime(route["route_start_ts"], errors="coerce")
    if pd.isna(start):
        start = pd.to_datetime(route["route_date"]) + pd.Timedelta(hours=9)
    t = start.to_pydatetime()
    lat_prev = float(route["depot_lat"])
    lon_prev = float(route["depot_lon"])
    vehicle_base_speed = 25.0

    # depot point
    rows.append({
        "route_id": route["route_id"], "seq": seq, "ts": t.isoformat(sep=" "),
        "lat": round(lat_prev, 6), "lon": round(lon_prev, 6),
        "speed_kmh": 0.0, "leg_index": 0, "is_stop": True,
    })
    seq += 1

    for leg_index, (_, stop) in enumerate(stops.sort_values("stop_seq").iterrows(), start=0):
        lat_tgt = float(stop["_drop_lat"])
        lon_tgt = float(stop["_drop_lon"])
        # distance and travel time
        d_km = float(haversine_km(lat_prev, lon_prev, lat_tgt, lon_tgt)) * road_factor
        speed = traffic_speed_kmh(route.get("traffic"), vehicle_base_speed, rng)
        travel_hours = d_km / max(speed, 5.0)
        travel_s = max(interval_s, int(travel_hours * 3600))
        n_points = max(1, int(travel_s / interval_s))
        for k in range(1, n_points + 1):
            frac = k / n_points
            lat = lat_prev + (lat_tgt - lat_prev) * frac + float(rng.normal(0, 0.00015))
            lon = lon_prev + (lon_tgt - lon_prev) * frac + float(rng.normal(0, 0.00015))
            t = t + timedelta(seconds=interval_s)
            rows.append({
                "route_id": route["route_id"], "seq": seq, "ts": t.isoformat(sep=" "),
                "lat": round(lat, 6), "lon": round(lon, 6),
                "speed_kmh": round(traffic_speed_kmh(route.get("traffic"), vehicle_base_speed, rng), 2),
                "leg_index": leg_index, "is_stop": False,
            })
            seq += 1
        # stop point (delivery)
        t = t + timedelta(minutes=int(rng.integers(2, 8)))
        rows.append({
            "route_id": route["route_id"], "seq": seq, "ts": t.isoformat(sep=" "),
            "lat": round(lat_tgt, 6), "lon": round(lon_tgt, 6),
            "speed_kmh": 0.0, "leg_index": leg_index, "is_stop": True,
        })
        seq += 1
        lat_prev, lon_prev = lat_tgt, lon_tgt
    return rows


GPS_COLS = ["route_id", "seq", "ts", "lat", "lon", "speed_kmh", "leg_index", "is_stop"]


def build_gps(routes_df: pd.DataFrame, attempts_df: pd.DataFrame, cfg: dict, rng: np.random.Generator, out_path: Path) -> int:
    """Stream GPS rows to CSV to avoid holding millions of points in memory."""
    ensure_dir(out_path.parent)
    by_route = {rid: g for rid, g in attempts_df.groupby("route_id")}
    buf = []
    total = 0
    first = True

    def flush():
        nonlocal total, first, buf
        if not buf:
            return
        chunk = pd.DataFrame(buf, columns=GPS_COLS)
        chunk.to_csv(out_path, mode="w" if first else "a", header=first, index=False, encoding="utf-8")
        total += len(chunk)
        first = False
        buf = []

    for _, route in routes_df.iterrows():
        stops = by_route.get(route["route_id"])
        if stops is None or stops.empty:
            t = pd.to_datetime(route["route_start_ts"], errors="coerce")
            t = (t.to_pydatetime() if not pd.isna(t) else datetime(2022, 1, 1, 9, 0))
            buf.append({
                "route_id": route["route_id"], "seq": 0, "ts": t.isoformat(sep=" "),
                "lat": round(float(route["depot_lat"]), 6), "lon": round(float(route["depot_lon"]), 6),
                "speed_kmh": 0.0, "leg_index": 0, "is_stop": True,
            })
        else:
            buf.extend(build_gps_for_route(route, stops, cfg, rng))
        if len(buf) >= 200000:
            flush()
    flush()

    if first:
        pd.DataFrame(columns=GPS_COLS).to_csv(out_path, index=False, encoding="utf-8")
    return total


# ----------------------------- finalization & I/O ------------------------ #

def finalize_tables(deliveries: pd.DataFrame, agents: pd.DataFrame, attempts_df: pd.DataFrame):
    # deliveries final_status / n_attempts
    last = attempts_df.sort_values(["order_id", "attempt_number"]).groupby("order_id").tail(1)[["order_id", "failed", "attempt_number"]]
    last = last.rename(columns={"failed": "last_failed", "attempt_number": "n_attempts"})
    d = deliveries.drop(columns=["final_status", "n_attempts"]).merge(last, on="order_id", how="left")
    d["n_attempts"] = d["n_attempts"].astype("Int64")
    d["final_status"] = np.where(d["last_failed"] == 1, "failed_final", "delivered")
    d = d.drop(columns=["last_failed"])

    # agent descriptive counters (post-hoc, NOT used as features)
    per_order = attempts_df.groupby(["agent_id", "order_id"])["failed"].max().reset_index()
    ag = per_order.groupby("agent_id").agg(n_orders=("order_id", "nunique"), n_failed=("failed", "sum")).reset_index()
    agents2 = agents.drop(columns=["n_orders", "n_failed", "success_rate"]).merge(ag, on="agent_id", how="left")
    agents2["n_orders"] = agents2["n_orders"].fillna(0).astype(int)
    agents2["n_failed"] = agents2["n_failed"].fillna(0).astype(int)  # orders that ever failed
    agents2["success_rate"] = np.where(agents2["n_orders"] > 0, 1 - (agents2["n_failed"] / agents2["n_orders"]), 1.0).round(4)
    return d, agents2


def write_csv(df: pd.DataFrame, path: Path) -> None:
    ensure_dir(path.parent)
    df.to_csv(path, index=False, encoding="utf-8")


def build_manifest(run_cfg: dict, cfg_hash: str, files: dict, stats: dict) -> dict:
    return {
        "project": "LastMile Optimizer (Groupe 7)",
        "generated_at_utc": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "seed": run_cfg["seed"],
        "base_rate": run_cfg["base_rate"],
        "max_attempts": run_cfg["max_attempts"],
        "config_hash_sha256": cfg_hash,
        "config": run_cfg,
        "stats": stats,
        "files": files,
        "notes": [
            "Latent risk probability p is NOT stored in generated tables (anti-leak).",
            "failure_actor/failure_reason are simulated attributions (not observed ground truth).",
            "Reattempt weather/traffic rederived per route date with Markov persistence.",
            "Vehicle is agent-owned (agents.primary_vehicle); not duplicated on deliveries/routes.",
            "stops_per_route is a chunking bound; route size = actual assigned attempts.",
        ],
    }


# ----------------------------- main -------------------------------------- #

def parse_args():
    ap = argparse.ArgumentParser(description="Generate LastMile synthetic data (Phase 2).")
    ap.add_argument("--config", default="config/generator.yaml", help="Path to generator.yaml")
    ap.add_argument("--raw", default="data/raw/kaggle_dataset/amazon_delivery.csv", help="Raw Kaggle CSV")
    ap.add_argument("--out", default="data/generated", help="Output directory for generated CSVs")
    ap.add_argument("--manifest", default="data/artifacts/generation_manifest.json", help="Manifest output path")
    ap.add_argument("--skip-gps", action="store_true", help="Skip gps_points.csv generation (much faster)")
    return ap.parse_args()


def main():
    args = parse_args()
    root = ROOT
    cfg_path = (root / args.config) if not Path(args.config).is_absolute() else Path(args.config)
    raw_path = (root / args.raw) if not Path(args.raw).is_absolute() else Path(args.raw)
    out_dir = (root / args.out) if not Path(args.out).is_absolute() else Path(args.out)
    manifest_path = (root / args.manifest) if not Path(args.manifest).is_absolute() else Path(args.manifest)

    cfg = load_yaml(cfg_path)
    reason_cfg = load_yaml(root / "config/reason_taxonomy.yaml")
    cost_cfg = load_yaml(root / "config/cost_config.yaml")
    city_bounds = load_yaml(root / "config/city_bounds.yaml")

    # config hash over the full effective config set
    full_cfg = {
        "generator": cfg,
        "reason_taxonomy": reason_cfg,
        "cost_config": cost_cfg,
        "city_bounds": city_bounds,
    }
    cfg_hash = config_hash(full_cfg)

    rng = RNG.from_seed(int(cfg["seed"]))

    print(f"[1/7] Reading raw: {raw_path}")
    df = read_raw(raw_path)
    df, coord_stats = filter_valid_coords(df, cfg)
    print(f"      valid rows: {coord_stats['rows_valid']} / {coord_stats['rows_total']} (excluded {coord_stats['rows_invalid']})")

    print("[2/7] Assigning cities (nearest centroid)")
    centroids = load_city_centroids(root, cfg)
    city = assign_city(df, centroids)
    df = df.copy()
    df["city"] = city.values

    print("[3/7] Building addresses")
    addresses, address_id = build_addresses(df, rng.addresses)

    print("[4/7] Building agents")
    agents, agent_of_order = build_agents(df, city, rng.agents)

    print("[5/7] Building deliveries")
    deliveries = build_deliveries(df, address_id, city)

    print("[6/7] Simulating attempts + routes")
    # Fast calibration: bisection on a deterministic SAMPLE, then one full run.
    base_rate_target = float(cfg["base_rate"])
    sample_n = min(6000, len(df))
    samp_idx = df.sample(n=sample_n, random_state=int(cfg["seed"])).index
    df_s = df.loc[samp_idx]
    deliveries_s = deliveries.loc[samp_idx]
    agent_of_order_s = agent_of_order.loc[samp_idx]
    city_s = city.loc[samp_idx]
    probe = simulate(df_s, deliveries_s, agents, addresses, agent_of_order_s, city_s, cfg, reason_cfg, cost_cfg,
                     np.random.default_rng(int(cfg["seed"]) + 99991))
    intercept = probe[-1]
    lo, hi = intercept - 2.0, intercept + 0.5
    best_intercept, best_err = intercept, 1.0
    for _ in range(8):
        mid = (lo + hi) / 2
        probe = simulate(df_s, deliveries_s, agents, addresses, agent_of_order_s, city_s, cfg, reason_cfg, cost_cfg,
                         np.random.default_rng(int(cfg["seed"]) + 99991), intercept_override=mid)
        rate = float(probe[0]["failed"].mean())
        err = abs(rate - base_rate_target)
        if err < best_err:
            best_err, best_intercept = err, mid
        if rate < base_rate_target:
            lo = mid
        else:
            hi = mid
    print(f"      calibrated intercept (sample full-mix): {best_intercept:.4f} (probe err~{best_err:.4f})")

    attempts_df, route_rows, agent_fail, agent_total, order_attempt_count, intercept = simulate(
        df, deliveries, agents, addresses, agent_of_order, city, cfg, reason_cfg, cost_cfg, rng.sim,
        intercept_override=best_intercept
    )
    print(f"      raw attempts (pre-chunk): {len(attempts_df)}  intercept={intercept:.4f}  fail_rate={attempts_df['failed'].mean():.4f}")

    routes_df, attempts_df = finalize_routes(attempts_df, route_rows, cfg, rng.routes)
    print(f"      routes after chunking: {len(routes_df)}")

    # Finalize deliveries/agents
    deliveries, agents = finalize_tables(deliveries, agents, attempts_df)

    # Drop internal cols from attempts
    internal = [c for c in attempts_df.columns if c.startswith("_")]
    attempts_out = attempts_df.drop(columns=internal).copy()
    # order columns
    attempts_out = attempts_out[[
        "attempt_id", "order_id", "attempt_number", "attempt_date", "attempt_ts",
        "agent_id", "route_id", "stop_seq", "address_id",
        "failed", "failure_reason", "failure_actor",
        "is_final", "reassigned_next", "next_agent_id",
        "cost_fail", "cost_prevent",
    ]]

    routes_out = routes_df[[
        "route_id", "agent_id", "route_date", "city", "area",
        "depot_lat", "depot_lon", "weather", "traffic",
        "n_stops", "route_start_ts", "route_end_ts", "est_distance_km",
    ]]

    ensure_dir(out_dir)
    files = {
        "deliveries": out_dir / "deliveries.csv",
        "agents": out_dir / "agents.csv",
        "routes": out_dir / "routes.csv",
        "attempts": out_dir / "attempts.csv",
        "gps_points": out_dir / "gps_points.csv",
        "addresses": out_dir / "addresses.csv",
    }

    if args.skip_gps:
        print("[7/7] Skipping GPS traces (--skip-gps)")
        pd.DataFrame(columns=GPS_COLS).to_csv(files["gps_points"], index=False, encoding="utf-8")
        gps_count = 0
    else:
        print("[7/7] Building GPS traces (streamed, this can take a while)")
        gps_count = build_gps(
            routes_out,
            attempts_df[["route_id", "stop_seq", "_drop_lat", "_drop_lon", "_pickup_ts", "attempt_ts", "order_id"]],
            cfg,
            rng.gps,
            files["gps_points"],
        )
        print(f"      gps points: {gps_count}")

    # Write
    write_csv(deliveries, files["deliveries"])
    write_csv(agents, files["agents"])
    write_csv(routes_out, files["routes"])
    write_csv(attempts_out, files["attempts"])
    write_csv(addresses, files["addresses"])

    # Manifest
    file_meta = {}
    for name, p in files.items():
        file_meta[name] = {
            "path": str(p.relative_to(root)).replace("\\", "/"),
            "rows": int(sum(1 for _ in p.open("r", encoding="utf-8")) - 1),
            "sha256": sha256_file(p),
        }
    stats = {
        **coord_stats,
        "n_orders": int(len(deliveries)),
        "n_agents": int(len(agents)),
        "n_routes": int(len(routes_out)),
        "n_attempts": int(len(attempts_out)),
        "n_gps_points": int(gps_count),
        "n_addresses": int(len(addresses)),
        "attempt_fail_rate": float(attempts_out["failed"].mean()),
        "final_failed_rate": float((deliveries["final_status"] == "failed_final").mean()),
        "avg_attempts_per_order": float(attempts_out.groupby("order_id").size().mean()),
        "calibration_intercept": float(intercept),
    }
    manifest = build_manifest(cfg, cfg_hash, file_meta, stats)
    ensure_dir(manifest_path.parent)
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\nDone.")
    print(json.dumps(stats, indent=2))
    print(f"Manifest: {manifest_path}")


if __name__ == "__main__":
    main()
