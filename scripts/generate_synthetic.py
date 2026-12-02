"""Phase 3 - generate the synthetic complementary dataset.

The original dataset has no driver identities, routes, GPS traces or delivery
outcomes. This script builds those layers from the cleaned deliveries so the
rest of the system (geospatial reconstruction and failure prediction) can be
demonstrated.

Design principles (from the Phase 1 specification):
  * Synthetic records are clearly marked with is_synthetic = 1.
  * Outcomes are generated from several plausible factors plus controlled
    randomness, never from a single rate that is later reused as a feature.
  * A per-zone latent difficulty is used only in generation; the model can only
    observe aggregated *historical* outcomes, which is legitimate.
  * GPS traces follow plausible paths with monotonic timestamps.

Run after scripts/clean_data.py.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "data" / "generated"
SAMPLES = ROOT / "data" / "samples"
SAMPLES.mkdir(parents=True, exist_ok=True)

SEED = 42
TARGET_PRIMARY_FAILURE = 0.17
TARGET_REATTEMPT_FAILURE = 0.12
REATTEMPT_PROBABILITY = 0.35

TRAFFIC_SEVERITY = {"Low": 0.0, "Medium": 0.35, "High": 0.6, "Jam": 1.0, "Unknown": 0.3}
WEATHER_SEVERITY = {
    "Sunny": 0.0,
    "Windy": 0.1,
    "Cloudy": 0.2,
    "Fog": 0.5,
    "Sandstorms": 0.6,
    "Stormy": 0.7,
    "Unknown": 0.2,
}
AREA_SEVERITY = {"Urban": 0.0, "Metropolitan": 0.15, "Other": 0.35, "Semi-Urban": 0.6}
VEHICLE_RISK = {"motorcycle": 0.1, "scooter": 0.15, "van": 0.0, "bicycle": 0.5}
CATEGORY_RISK = {"Electronics": 0.15, "Jewelry": 0.2, "Grocery": 0.15, "Skincare": 0.1}
FAILURE_REASONS = np.array(
    [
        "Customer unavailable",
        "Address not found",
        "Access restricted",
        "Payment or ID issue",
        "Vehicle issue",
    ]
)


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def calibrate_intercept(raw: np.ndarray, target_rate: float) -> float:
    low, high = -20.0, 20.0
    for _ in range(80):
        mid = (low + high) / 2.0
        rate = float(sigmoid(raw + mid).mean())
        if rate < target_rate:
            low = mid
        else:
            high = mid
    return (low + high) / 2.0


def haversine_km(lat1, lon1, lat2, lon2):
    radius = 6371.0
    p = np.pi / 180.0
    dlat = (lat2 - lat1) * p
    dlon = (lon2 - lon1) * p
    a = (
        np.sin(dlat / 2.0) ** 2
        + np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin(dlon / 2.0) ** 2
    )
    return 2.0 * radius * np.arcsin(np.sqrt(a))


def build_outcome_components(df: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    traffic = df["traffic"].map(TRAFFIC_SEVERITY).fillna(0.3).to_numpy()
    weather = df["weather"].map(WEATHER_SEVERITY).fillna(0.2).to_numpy()
    area = df["area"].map(AREA_SEVERITY).fillna(0.15).to_numpy()
    vehicle = df["vehicle"].map(VEHICLE_RISK).fillna(0.1).to_numpy()
    category = df["category"].map(CATEGORY_RISK).fillna(0.0).to_numpy()

    rating_risk = ((5.0 - df["agent_rating"].clip(1, 5)) / 4.0).to_numpy()
    age = df["agent_age"].to_numpy()
    age_risk = np.select([age < 20, age < 25, age >= 45], [0.5, 0.25, 0.15], default=0.0)

    distance = df["distance_km"]
    distance_filled = distance.fillna(distance.median()).to_numpy()
    distance_risk = np.clip(distance_filled / 40.0, 0.0, 1.0)

    hour = df["order_hour"].fillna(12).to_numpy()
    hour_risk = np.select(
        [hour < 6, (hour >= 18) & (hour <= 21), hour >= 22], [0.5, 0.3, 0.4], default=0.0
    )

    zones = df["zone_id"].fillna("ZUNK")
    unique_zones = sorted(zones.unique())
    zone_latent = {zone: rng.normal(0.0, 0.35) for zone in unique_zones}
    latent = zones.map(zone_latent).to_numpy()

    raw = (
        0.90 * traffic
        + 1.00 * weather
        + 0.80 * area
        + 0.90 * rating_risk
        + 0.50 * age_risk
        + 0.40 * vehicle
        + 0.70 * distance_risk
        + 0.40 * hour_risk
        + 0.20 * category
        + latent
    )
    return pd.DataFrame({"raw_logit": raw, "latent_difficulty": latent})


def assign_failure_reasons(y: np.ndarray, weather: pd.Series, traffic: pd.Series, rng):
    n = len(y)
    r = rng.random(n)
    reasons = np.where(
        y == 1, FAILURE_REASONS[rng.integers(0, len(FAILURE_REASONS), n)], ""
    )
    severe_weather = weather.isin(["Stormy", "Sandstorms", "Fog"]).to_numpy()
    heavy_traffic = traffic.isin(["Jam", "High"]).to_numpy()
    reasons = np.where(
        (y == 1) & severe_weather & (r < 0.50), "Weather disruption", reasons
    )
    reasons = np.where(
        (y == 1) & heavy_traffic & (r < 0.35), "Traffic delay", reasons
    )
    return reasons


def generate() -> None:
    rng = np.random.default_rng(SEED)
    deliveries = pd.read_parquet(GEN / "deliveries_clean.parquet")

    # ------------------------------------------------------------- agents
    combo_cols = ["agent_age", "agent_rating", "vehicle"]
    combos = (
        deliveries[combo_cols]
        .drop_duplicates()
        .sort_values(combo_cols)
        .reset_index(drop=True)
    )
    combos["agent_id"] = [f"AGT{i:04d}" for i in range(1, len(combos) + 1)]
    agents = combos.copy()
    agents["experience_years"] = (
        (agents["agent_age"] - 18.0) * rng.uniform(0.08, 0.45, len(agents))
    ).clip(0.0, 25.0).round(1)
    agents["is_synthetic"] = 1
    agents = agents[
        ["agent_id", "agent_age", "agent_rating", "vehicle", "experience_years", "is_synthetic"]
    ]

    df = deliveries.merge(combos, on=combo_cols, how="left")

    # ------------------------------------------------- primary attempts
    components = build_outcome_components(df, rng)
    raw = components["raw_logit"].to_numpy()
    intercept = calibrate_intercept(raw, TARGET_PRIMARY_FAILURE)
    p_fail = sigmoid(raw + intercept)
    y_primary = (rng.random(len(df)) < p_fail).astype(int)
    reasons_primary = assign_failure_reasons(y_primary, df["weather"], df["traffic"], rng)

    primary = pd.DataFrame(
        {
            "order_id": df["order_id"].to_numpy(),
            "agent_id": df["agent_id"].to_numpy(),
            "attempt_number": 1,
            "attempt_datetime": df["pickup_datetime"].to_numpy(),
            "delivery_minutes": df["delivery_minutes"].to_numpy(),
            "delivery_failure": y_primary,
            "failure_reason": reasons_primary,
            "store_lat": df["store_lat"].to_numpy(),
            "store_lon": df["store_lon"].to_numpy(),
            "drop_lat": df["drop_lat"].to_numpy(),
            "drop_lon": df["drop_lon"].to_numpy(),
            "distance_km": df["distance_km"].to_numpy(),
            "zone_id": df["zone_id"].to_numpy(),
            "geo_valid": df["geo_valid"].to_numpy(),
            "is_synthetic": 1,
        }
    )
    primary["_raw"] = raw

    # ------------------------------------------------------- reattempts
    failed = df.loc[y_primary == 1].copy()
    failed["_raw"] = raw[y_primary == 1]
    retry_mask = rng.random(len(failed)) < REATTEMPT_PROBABILITY
    failed = failed.loc[retry_mask]
    raw_retry = failed["_raw"].to_numpy() - 0.6
    intercept_retry = calibrate_intercept(raw_retry, TARGET_REATTEMPT_FAILURE)
    y_retry = (rng.random(len(failed)) < sigmoid(raw_retry + intercept_retry)).astype(int)
    reasons_retry = assign_failure_reasons(y_retry, failed["weather"], failed["traffic"], rng)
    retry_minutes = np.clip(
        failed["delivery_minutes"].to_numpy() + rng.normal(0.0, 15.0, len(failed)), 10, 300
    ).round().astype(int)

    retries = pd.DataFrame(
        {
            "order_id": failed["order_id"].to_numpy(),
            "agent_id": failed["agent_id"].to_numpy(),
            "attempt_number": 2,
            "attempt_datetime": (
                pd.to_datetime(failed["pickup_datetime"]) + pd.Timedelta(days=1)
            ).to_numpy(),
            "delivery_minutes": retry_minutes,
            "delivery_failure": y_retry,
            "failure_reason": reasons_retry,
            "store_lat": failed["store_lat"].to_numpy(),
            "store_lon": failed["store_lon"].to_numpy(),
            "drop_lat": failed["drop_lat"].to_numpy(),
            "drop_lon": failed["drop_lon"].to_numpy(),
            "distance_km": failed["distance_km"].to_numpy(),
            "zone_id": failed["zone_id"].to_numpy(),
            "geo_valid": failed["geo_valid"].to_numpy(),
            "is_synthetic": 1,
        }
    )
    retries["_raw"] = np.nan

    attempts = pd.concat([primary, retries], ignore_index=True)
    attempts = attempts.sort_values(
        ["attempt_datetime", "order_id", "attempt_number"]
    ).reset_index(drop=True)
    attempts["attempt_id"] = [f"ATT{i:06d}" for i in range(1, len(attempts) + 1)]
    attempts["route_id"] = pd.NA

    # ----------------------------------------------------------- routes
    geo_mask = attempts["geo_valid"] & attempts["attempt_datetime"].notna()
    geo = attempts.loc[geo_mask].copy()
    geo["route_date"] = pd.to_datetime(geo["attempt_datetime"]).dt.normalize()
    route_keys = (
        geo[["agent_id", "route_date"]]
        .drop_duplicates()
        .sort_values(["agent_id", "route_date"])
        .reset_index(drop=True)
    )
    route_keys["route_id"] = [f"RTE{i:05d}" for i in range(1, len(route_keys) + 1)]
    route_lookup = {
        (row.agent_id, row.route_date): row.route_id for row in route_keys.itertuples()
    }
    geo["route_id"] = [
        route_lookup[(agent, date)] for agent, date in zip(geo["agent_id"], geo["route_date"])
    ]
    attempts.loc[geo.index, "route_id"] = geo["route_id"].to_numpy()

    # -------------------------------------------------------------- GPS
    legs = geo.reset_index(drop=True)
    n_points = np.clip(np.round(legs["delivery_minutes"].to_numpy() / 5.0) + 2, 6, 30).astype(int)
    total = int(n_points.sum())

    gps_lat = np.empty(total, dtype=float)
    gps_lon = np.empty(total, dtype=float)
    gps_ts = np.empty(total, dtype="datetime64[ns]")
    gps_seq = np.empty(total, dtype=np.int32)
    gps_attempt_idx = np.empty(total, dtype=np.int32)
    leg_distance = np.zeros(len(legs), dtype=float)

    cursor = 0
    for i, row in legs.iterrows():
        n = int(n_points[i])
        lat1, lon1 = float(row["store_lat"]), float(row["store_lon"])
        lat2, lon2 = float(row["drop_lat"]), float(row["drop_lon"])
        duration = float(row["delivery_minutes"])
        start = np.datetime64(pd.Timestamp(row["attempt_datetime"]).to_datetime64())

        weights = rng.uniform(0.6, 1.4, n)
        weights[0] = weights[-1] = 1.0
        cumulative = np.cumsum(weights)
        t = (cumulative - cumulative[0]) / (cumulative[-1] - cumulative[0])

        dlat, dlon = lat2 - lat1, lon2 - lon1
        separation = np.hypot(dlat, dlon)
        if separation < 1e-9:
            separation = 1e-9
        perp_lat, perp_lon = -dlon / separation, dlat / separation
        amplitude = min(float(row["distance_km"]), 30.0) / 111.0 * 0.10
        curve = np.sin(np.pi * t)

        lat = lat1 + dlat * t + perp_lat * amplitude * curve + rng.normal(0, 0.0004, n)
        lon = lon1 + dlon * t + perp_lon * amplitude * curve + rng.normal(0, 0.0004, n)
        lat[0], lon[0], lat[-1], lon[-1] = lat1, lon1, lat2, lon2

        seconds = (t * duration * 60.0).astype("timedelta64[s]")
        ts = start + seconds

        seg_dist = haversine_km(lat[:-1], lon[:-1], lat[1:], lon[1:])
        seg_hours = np.diff(ts).astype("timedelta64[s]").astype(float) / 3600.0
        seg_hours[seg_hours <= 0] = 1e-6
        leg_distance[i] = float(seg_dist.sum())

        gps_lat[cursor : cursor + n] = lat
        gps_lon[cursor : cursor + n] = lon
        gps_ts[cursor : cursor + n] = ts
        gps_seq[cursor : cursor + n] = np.arange(1, n + 1, dtype=np.int32)
        gps_attempt_idx[cursor : cursor + n] = i
        cursor += n

    seg_dist_all = haversine_km(gps_lat[:-1], gps_lon[:-1], gps_lat[1:], gps_lon[1:])
    seg_hours_all = np.diff(gps_ts).astype("timedelta64[s]").astype(float) / 3600.0
    seg_hours_all[seg_hours_all <= 0] = 1e-6
    seg_speed = np.clip(seg_dist_all / seg_hours_all, 0.0, 120.0)
    speed = np.empty(total, dtype=float)
    speed[0] = seg_speed[0]
    speed[1:] = seg_speed
    same_leg = gps_attempt_idx[1:] == gps_attempt_idx[:-1]
    speed[1:] = np.where(same_leg, speed[1:], 0.0)

    gps = pd.DataFrame(
        {
            "gps_id": np.arange(1, total + 1, dtype=np.int64),
            "route_id": legs["route_id"].to_numpy()[gps_attempt_idx],
            "attempt_id": legs["attempt_id"].to_numpy()[gps_attempt_idx],
            "agent_id": legs["agent_id"].to_numpy()[gps_attempt_idx],
            "sequence_number": gps_seq,
            "latitude": gps_lat,
            "longitude": gps_lon,
            "timestamp": gps_ts,
            "speed_kmh": np.round(speed, 2),
            "is_synthetic": 1,
        }
    )

    legs["actual_distance_km"] = np.round(leg_distance, 3)
    legs["actual_duration_min"] = legs["delivery_minutes"]

    routes = (
        legs.groupby("route_id", as_index=False)
        .agg(
            agent_id=("agent_id", "first"),
            route_date=("route_date", "first"),
            stop_count=("attempt_id", "count"),
            planned_distance_km=("distance_km", "sum"),
            planned_duration_min=("delivery_minutes", "sum"),
            actual_distance_km=("actual_distance_km", "sum"),
            actual_duration_min=("actual_duration_min", "sum"),
        )
        .sort_values("route_id")
    )
    routes["planned_distance_km"] = routes["planned_distance_km"].round(3)
    routes["actual_distance_km"] = routes["actual_distance_km"].round(3)
    routes["route_date"] = pd.to_datetime(routes["route_date"]).dt.date.astype(str)
    routes["is_synthetic"] = 1

    attempt_cols = [
        "attempt_id",
        "order_id",
        "agent_id",
        "attempt_number",
        "attempt_datetime",
        "delivery_minutes",
        "delivery_failure",
        "failure_reason",
        "route_id",
        "store_lat",
        "store_lon",
        "drop_lat",
        "drop_lon",
        "distance_km",
        "zone_id",
        "geo_valid",
        "is_synthetic",
    ]
    attempts_out = attempts[attempt_cols].copy()

    # ------------------------------------------------------------ write
    tables = {
        "agents": agents,
        "routes": routes,
        "delivery_attempts": attempts_out,
        "gps_traces": gps,
    }
    for name, frame in tables.items():
        frame.to_parquet(
            GEN / f"{name}.parquet",
            index=False,
            coerce_timestamps="us",
            allow_truncated_timestamps=True,
        )
        frame.to_csv(GEN / f"{name}.csv", index=False)
        frame.head(200).to_csv(SAMPLES / f"sample_{name}.csv", index=False)

    deliveries.head(200).to_csv(SAMPLES / "sample_deliveries_clean.csv", index=False)

    primary_rate = float(primary["delivery_failure"].mean())
    retry_rate = float(retries["delivery_failure"].mean()) if len(retries) else 0.0
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "source_dataset": "data and resources/amazon_delivery.csv",
        "synthetic_tables": {
            "agents": {
                "rows": int(len(agents)),
                "description": "Driver profiles derived from unique (age, rating, vehicle) combinations in the original data.",
                "generation_basis": "Attribute combinations observed in the source; experience_years synthesised.",
            },
            "routes": {
                "rows": int(len(routes)),
                "description": "One route per agent per day, grouping that agent's delivery attempts.",
                "generation_basis": "Grouped synthetic attempts; planned distance from store-drop haversine, actual distance from generated GPS.",
            },
            "delivery_attempts": {
                "rows": int(len(attempts_out)),
                "description": "One primary attempt per order plus a synthetic reattempt for a subset of failures.",
                "generation_basis": "Logistic outcome model from traffic, weather, area, rating, age, vehicle, distance, hour, category and a per-zone latent, plus random noise.",
            },
            "gps_traces": {
                "rows": int(len(gps)),
                "description": "Timestamped store-to-drop traces for geo-valid attempts.",
                "generation_basis": "Interpolated plausible paths with controlled curve, position noise and monotonic timestamps.",
            },
        },
        "outcome_model": {
            "target_primary_failure_rate": TARGET_PRIMARY_FAILURE,
            "actual_primary_failure_rate": round(primary_rate, 4),
            "target_reattempt_failure_rate": TARGET_REATTEMPT_FAILURE,
            "actual_reattempt_failure_rate": round(retry_rate, 4),
            "reattempt_probability": REATTEMPT_PROBABILITY,
            "factors": [
                "traffic",
                "weather",
                "area",
                "agent_rating",
                "agent_age",
                "vehicle",
                "distance_km",
                "order_hour",
                "category",
                "attempt_number",
                "per_zone_latent_difficulty",
                "random_noise",
            ],
            "leakage_notes": "Delivery_Time and any post-departure information are not used. Zone difficulty is latent; only historical outcomes are observable downstream.",
        },
        "geospatial": {
            "geo_valid_attempts": int(attempts_out["geo_valid"].sum()),
            "gps_attempts": int(len(legs)),
            "distinct_zones": int(attempts_out["zone_id"].nunique()),
            "route_date_range": [str(routes["route_date"].min()), str(routes["route_date"].max())],
        },
        "is_experimental": True,
        "disclaimer": "Synthetic outcomes demonstrate the pipeline. They are not evidence of real-world predictive performance.",
    }
    (GEN / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print("agents:", len(agents))
    print("routes:", len(routes))
    print("delivery_attempts:", len(attempts_out), "primary failure rate:", round(primary_rate, 4))
    print("gps_traces:", len(gps), "points across", len(legs), "attempts")
    print(json.dumps(manifest["geospatial"], indent=2))


if __name__ == "__main__":
    generate()
