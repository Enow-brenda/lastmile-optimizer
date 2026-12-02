"""Phase 3 - validate the cleaned and synthetic datasets.

Runs structural, referential, temporal and geospatial checks and writes a JSON
report. Exits with a non-zero status if any check fails.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "data" / "generated"
LAT_MIN, LAT_MAX = 6.0, 37.0
LON_MIN, LON_MAX = 68.0, 98.0

results: list[dict] = []


def check(name: str, passed: bool, detail: str = "") -> None:
    results.append({"check": name, "passed": bool(passed), "detail": detail})


def haversine_km(lat1, lon1, lat2, lon2):
    radius = 6371.0
    p = np.pi / 180.0
    dlat = (lat2 - lat1) * p
    dlon = (lon2 - lon1) * p
    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin(dlon / 2.0) ** 2
    return 2.0 * radius * np.arcsin(np.sqrt(a))


def main() -> int:
    deliveries = pd.read_parquet(GEN / "deliveries_clean.parquet")
    agents = pd.read_parquet(GEN / "agents.parquet")
    attempts = pd.read_parquet(GEN / "delivery_attempts.parquet")
    routes = pd.read_parquet(GEN / "routes.parquet")
    gps = pd.read_parquet(GEN / "gps_traces.parquet")

    order_ids = set(deliveries["order_id"])
    agent_ids = set(agents["agent_id"])
    attempt_ids = set(attempts["attempt_id"])
    route_ids = set(routes["route_id"])

    # ------------------------------------------------------------ deliveries
    check("deliveries.row_count", len(deliveries) == 43739, f"rows={len(deliveries)}")
    check("deliveries.order_id_unique", deliveries["order_id"].is_unique)
    check(
        "deliveries.geo_valid_distance_present",
        deliveries.loc[deliveries["geo_valid"], "distance_km"].notna().all(),
    )
    check(
        "deliveries.invalid_geo_distance_absent",
        deliveries.loc[~deliveries["geo_valid"], "distance_km"].isna().all(),
    )

    # ---------------------------------------------------------------- agents
    check("agents.agent_id_unique", agents["agent_id"].is_unique)
    check("agents.no_nulls", not agents.isna().any().any())
    check("agents.age_range", agents["agent_age"].between(18, 65).all())
    check("agents.rating_range", agents["agent_rating"].between(1, 5).all())
    check(
        "agents.vehicle_values",
        agents["vehicle"].isin(["motorcycle", "scooter", "van", "bicycle"]).all(),
    )

    # -------------------------------------------------------------- attempts
    check("attempts.attempt_id_unique", attempts["attempt_id"].is_unique)
    check("attempts.order_reference", set(attempts["order_id"]).issubset(order_ids))
    check("attempts.agent_reference", set(attempts["agent_id"]).issubset(agent_ids))
    check("attempts.attempt_number_values", attempts["attempt_number"].isin([1, 2]).all())
    check(
        "attempts.one_primary_per_order",
        (attempts[attempts["attempt_number"] == 1].groupby("order_id").size() == 1).all(),
    )
    check(
        "attempts.unique_order_attempt",
        not attempts.duplicated(["order_id", "attempt_number"]).any(),
    )
    check("attempts.datetime_present", attempts["attempt_datetime"].notna().all())
    check(
        "attempts.failure_label_binary",
        attempts["delivery_failure"].isin([0, 1]).all(),
    )
    success_blank = attempts.loc[attempts["delivery_failure"] == 0, "failure_reason"].fillna("")
    failure_reason = attempts.loc[attempts["delivery_failure"] == 1, "failure_reason"].fillna("")
    check("attempts.success_has_no_reason", (success_blank == "").all())
    check("attempts.failure_has_reason", (failure_reason != "").all())

    first_attempts = attempts[attempts["attempt_number"] == 1].set_index("order_id")
    retries = attempts[attempts["attempt_number"] == 2]
    retry_parent_failed = first_attempts.loc[retries["order_id"], "delivery_failure"]
    check(
        "attempts.retry_follows_failure",
        bool((retry_parent_failed.to_numpy() == 1).all()),
        f"retries={len(retries)}",
    )
    check(
        "attempts.retry_after_primary",
        (
            pd.to_datetime(retries["attempt_datetime"]).to_numpy()
            > pd.to_datetime(first_attempts.loc[retries["order_id"], "attempt_datetime"]).to_numpy()
        ).all(),
    )

    geo_attempts = attempts[attempts["geo_valid"]]
    check(
        "attempts.geo_coordinates_in_box",
        geo_attempts["drop_lat"].between(LAT_MIN, LAT_MAX).all()
        and geo_attempts["drop_lon"].between(LON_MIN, LON_MAX).all()
        and geo_attempts["store_lat"].between(LAT_MIN, LAT_MAX).all()
        and geo_attempts["store_lon"].between(LON_MIN, LON_MAX).all(),
    )

    # ---------------------------------------------------------------- routes
    check("routes.route_id_unique", routes["route_id"].is_unique)
    check("routes.agent_reference", set(routes["agent_id"]).issubset(agent_ids))
    route_counts = geo_attempts.groupby("route_id").size()
    merged_counts = routes.set_index("route_id")["stop_count"]
    check(
        "routes.stop_count_matches_attempts",
        merged_counts.reindex(route_counts.index).eq(route_counts).all(),
    )
    check("routes.planned_distance_positive", (routes["planned_distance_km"] > 0).all())
    check("routes.actual_distance_positive", (routes["actual_distance_km"] > 0).all())
    check("routes.duration_positive", (routes["actual_duration_min"] > 0).all())

    # ------------------------------------------------------------------- GPS
    check("gps.gps_id_unique", gps["gps_id"].is_unique)
    check("gps.attempt_reference", set(gps["attempt_id"]).issubset(attempt_ids))
    check("gps.route_reference", set(gps["route_id"]).issubset(route_ids))
    check(
        "gps.coordinates_in_box",
        gps["latitude"].between(LAT_MIN, LAT_MAX).all()
        and gps["longitude"].between(LON_MIN, LON_MAX).all(),
    )
    check("gps.speed_range", gps["speed_kmh"].between(0, 120).all())
    check("gps.timestamp_present", gps["timestamp"].notna().all())

    points_per_attempt = gps.groupby("attempt_id").size()
    check("gps.min_points_per_attempt", (points_per_attempt >= 6).all())
    check("gps.covers_every_geo_attempt", set(geo_attempts["attempt_id"]) == set(points_per_attempt.index))

    gps_sorted = gps.sort_values(["attempt_id", "sequence_number"]).reset_index(drop=True)
    attempt_values = gps_sorted["attempt_id"].to_numpy()
    same_attempt = attempt_values[1:] == attempt_values[:-1]
    seq_values = gps_sorted["sequence_number"].to_numpy()
    check(
        "gps.sequence_monotonic",
        bool((seq_values[1:][same_attempt] > seq_values[:-1][same_attempt]).all()),
    )
    ts_values = pd.to_datetime(gps_sorted["timestamp"]).to_numpy()
    check(
        "gps.timestamp_monotonic",
        bool((ts_values[1:][same_attempt] > ts_values[:-1][same_attempt]).all()),
    )

    first = gps_sorted.groupby("attempt_id").first()
    last = gps_sorted.groupby("attempt_id").last()
    geo_indexed = geo_attempts.set_index("attempt_id")
    first_offset = haversine_km(
        first["latitude"].to_numpy(),
        first["longitude"].to_numpy(),
        geo_indexed.loc[first.index, "store_lat"].to_numpy(),
        geo_indexed.loc[first.index, "store_lon"].to_numpy(),
    )
    last_offset = haversine_km(
        last["latitude"].to_numpy(),
        last["longitude"].to_numpy(),
        geo_indexed.loc[last.index, "drop_lat"].to_numpy(),
        geo_indexed.loc[last.index, "drop_lon"].to_numpy(),
    )
    check("gps.starts_at_store", float(first_offset.max()) < 0.1, f"max={first_offset.max():.4f} km")
    check("gps.ends_at_drop", float(last_offset.max()) < 0.1, f"max={last_offset.max():.4f} km")

    # --------------------------------------------------------- class balance
    primary_rate = float(
        attempts.loc[attempts["attempt_number"] == 1, "delivery_failure"].mean()
    )
    check(
        "attempts.primary_failure_rate_reasonable",
        0.08 <= primary_rate <= 0.30,
        f"rate={primary_rate:.4f}",
    )

    passed = sum(1 for r in results if r["passed"])
    failed = [r for r in results if not r["passed"]]
    report = {
        "checks_total": len(results),
        "checks_passed": passed,
        "checks_failed": len(failed),
        "primary_failure_rate": round(primary_rate, 4),
        "failed_checks": failed,
        "checks": results,
    }
    (GEN / "validation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"Validation: {passed}/{len(results)} checks passed")
    if failed:
        for item in failed:
            print("FAIL:", item["check"], item["detail"])
    print(json.dumps({k: report[k] for k in ("checks_total", "checks_passed", "checks_failed", "primary_failure_rate")}, indent=2))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
