"""Export a compact, real-data seed for the interactive demo."""

from __future__ import annotations

import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "data" / "generated"
GEO = GEN / "geospatial"
OUT = ROOT / "backend" / "app" / "demo_seed.json"

SELECTED_AGENTS = [
    "AGT0095",
    "AGT0050",
    "AGT0153",
    "AGT0098",
    "AGT0296",
    "AGT0252",
    "AGT0351",
    "AGT0048",
    "AGT0046",
    "AGT0152",
    "AGT0710",
    "AGT0956",
]

FEATURE_COLUMNS = [
    "store_drop_distance_km",
    "zone_attempt_count",
    "zone_primary_attempts",
    "cell_area_km2",
    "zone_attempt_density_per_km2",
    "zone_primary_density_per_km2",
    "route_stop_count",
    "route_planned_distance_km",
    "route_planned_duration_min",
    "is_synthetic",
]


def parse_linestring(value: str) -> list[list[float]]:
    if not isinstance(value, str) or "(" not in value:
        return []
    body = value[value.find("(") + 1 : value.rfind(")")]
    points = []
    for lon, lat in re.findall(r"(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)", body):
        points.append([round(float(lat), 6), round(float(lon), 6)])
    return points


def clean_number(value):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()
    if isinstance(value, (pd._libs.tslibs.timestamps.Timestamp,)):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    return value


def main() -> None:
    agents = pd.read_parquet(GEN / "agents.parquet")
    attempts = pd.read_parquet(GEN / "delivery_attempts.parquet")
    spatial = pd.read_parquet(GEO / "attempt_spatial_features.parquet")
    trajectories = pd.read_parquet(GEO / "attempt_trajectories.parquet")
    zones = pd.read_parquet(GEO / "zone_features.parquet")
    hotspots = pd.read_parquet(GEO / "failure_hotspots.parquet")
    summary = json.loads((GEO / "geospatial_summary.json").read_text())
    metrics = json.loads((ROOT / "ml" / "reports" / "metrics_5.json").read_text())

    zone_cols = [
        "zone_id",
        "centroid_lat",
        "centroid_lon",
        "cell_area_km2",
        "attempt_count",
        "primary_attempts",
        "primary_failure_rate",
        "failure_rate",
        "failure_lift",
        "hotspot_tier",
        "hotspot_rank",
    ]
    zone_lookup = zones[zone_cols].copy()
    zone_lookup["hotspot_tier"] = zone_lookup["hotspot_tier"].fillna("Normal")

    base = (
        attempts.merge(
            spatial[
                ["attempt_id", "zone_id"]
                + [column for column in FEATURE_COLUMNS if column in spatial.columns]
            ],
            on="attempt_id",
            how="inner",
            suffixes=("", "_feature"),
        )
        .merge(
            trajectories[
                [
                    "attempt_id",
                    "trajectory_wkt",
                    "path_distance_km",
                    "duration_min",
                    "start_timestamp",
                    "point_count",
                ]
            ],
            on="attempt_id",
            how="inner",
        )
    )

    base = base[
        base["geo_valid"]
        & base["route_id"].notna()
        & (base["attempt_number"] == 1)
        & base["trajectory_wkt"].notna()
    ].copy()

    deliveries = []
    for agent_id in SELECTED_AGENTS:
        rows = base[base["agent_id"] == agent_id].sort_values(
            ["attempt_datetime", "attempt_id"]
        )
        if rows.empty:
            continue
        indexes = sorted({0, len(rows) // 2, len(rows) - 1})
        for index in indexes:
            row = rows.iloc[index]
            route = parse_linestring(row["trajectory_wkt"])
            if len(route) < 2:
                continue
            zone = zone_lookup[zone_lookup["zone_id"] == row["zone_id"]]
            zone_data = zone.iloc[0].to_dict() if not zone.empty else {}
            features = {column: float(row[column]) for column in FEATURE_COLUMNS}
            deliveries.append(
                {
                    "delivery_id": row["attempt_id"],
                    "order_id": row["order_id"],
                    "route_id": row["route_id"],
                    "attempt_number": int(row["attempt_number"]),
                    "attempt_datetime": pd.Timestamp(row["attempt_datetime"]).isoformat(),
                    "source_agent_id": row["agent_id"],
                    "zone_id": row["zone_id"],
                    "store": {
                        "lat": round(float(row["store_lat"]), 6),
                        "lon": round(float(row["store_lon"]), 6),
                    },
                    "drop": {
                        "lat": round(float(row["drop_lat"]), 6),
                        "lon": round(float(row["drop_lon"]), 6),
                    },
                    "distance_km": round(float(row["store_drop_distance_km"]), 4),
                    "path_distance_km": round(float(row["path_distance_km"]), 4),
                    "duration_min": round(float(row["duration_min"]), 2),
                    "route_stop_count": int(row["route_stop_count"]),
                    "planned_distance_km": round(float(row["route_planned_distance_km"]), 4),
                    "planned_duration_min": round(float(row["route_planned_duration_min"]), 2),
                    "point_count": int(row["point_count"]),
                    "route": route,
                    "features": features,
                    "zone": {
                        "zone_id": row["zone_id"],
                        "centroid": [
                            round(float(zone_data.get("centroid_lat", row["drop_lat"])), 6),
                            round(float(zone_data.get("centroid_lon", row["drop_lon"])), 6),
                        ],
                        "attempt_count": clean_number(zone_data.get("attempt_count")),
                        "primary_attempts": clean_number(zone_data.get("primary_attempts")),
                        "primary_failure_rate": clean_number(
                            zone_data.get("primary_failure_rate")
                        ),
                        "failure_rate": clean_number(zone_data.get("failure_rate")),
                        "failure_lift": clean_number(zone_data.get("failure_lift")),
                        "hotspot_tier": zone_data.get("hotspot_tier", "Normal"),
                        "hotspot_rank": clean_number(zone_data.get("hotspot_rank")),
                    },
                }
            )

    delivery_ids = {row["delivery_id"] for row in deliveries}
    driver_rows = []
    for agent_id in SELECTED_AGENTS:
        agent = agents[agents["agent_id"] == agent_id].iloc[0]
        own = base[base["agent_id"] == agent_id]
        driver_rows.append(
            {
                "agent_id": agent_id,
                "agent_age": float(agent["agent_age"]),
                "agent_rating": round(float(agent["agent_rating"]), 2),
                "vehicle": agent["vehicle"],
                "experience_years": round(float(agent["experience_years"]), 2),
                "total_deliveries": int(len(own)),
                "route_count": int(own["route_id"].nunique()),
                "seed_deliveries": sum(
                    1 for delivery in deliveries if delivery["source_agent_id"] == agent_id
                ),
            }
        )

    hotspot_rows = []
    for row in hotspots.sort_values("hotspot_rank").to_dict("records"):
        hotspot_rows.append(
            {
                "zone_id": row["zone_id"],
                "tier": row["hotspot_tier"],
                "rank": int(row["hotspot_rank"]),
                "centroid": [
                    round(float(row["centroid_lat"]), 6),
                    round(float(row["centroid_lon"]), 6),
                ],
                "bounds": [
                    [round(float(row["min_lat"]), 6), round(float(row["min_lon"]), 6)],
                    [round(float(row["max_lat"]), 6), round(float(row["max_lon"]), 6)],
                ],
                "primary_attempts": int(row["primary_attempts"]),
                "primary_failures": int(row["primary_failures"]),
                "primary_failure_rate": round(float(row["primary_failure_rate"]), 4),
                "failure_lift": round(float(row["failure_lift"]), 4),
                "hotspot_score": round(float(row["hotspot_score"]), 4),
                "excess_primary_failures": round(
                    float(row["excess_primary_failures"]), 2
                ),
                "cell_area_km2": round(float(row["cell_area_km2"]), 2),
            }
        )

    payload = {
        "meta": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source": "data/generated/*.parquet",
            "note": "Compact real-data subset for the interactive demo. Tracking is a replay of stored GPS routes, not live telemetry.",
            "primary_failure_rate": summary["geospatial"][
                "overall_primary_failure_rate"
            ],
            "model_metrics": metrics,
            "data_validation_checks": 41,
        },
        "drivers": driver_rows,
        "deliveries": deliveries,
        "hotspots": hotspot_rows,
    }

    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {OUT}")
    print(
        f"drivers={len(driver_rows)} deliveries={len(deliveries)} "
        f"hotspots={len(hotspot_rows)} ids={len(delivery_ids)}"
    )
    print(f"size={OUT.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
