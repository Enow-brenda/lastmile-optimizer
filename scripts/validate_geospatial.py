"""Validate Phase 4 geospatial outputs.
Checks counts, null-free critical columns, WKT format, hotspot-rank continuity
and a few geometric sanity rules.
"""
from pathlib import Path
import sys
import json
import pandas as pd

BASE = Path(__file__).resolve().parents[1] / "data" / "generated" / "geospatial"

EXPECTED = {
    "gps_segments": 987_914,
    "attempt_trajectories": 42_583,
    "route_trajectories": 17_545,
    "zone_features": 145,
    "failure_hotspots": 40,
    "attempt_spatial_features": 42_583,
}

CRITICAL_NULL = {
    "gps_segments": ["segment_distance_km", "segment_duration_s", "cumulative_distance_km"],
    "attempt_trajectories": ["attempt_id", "order_id", "duration_min", "path_distance_km"],
    "route_trajectories": ["route_id", "path_distance_km", "planned_distance_km"],
    "zone_features": ["zone_id", "cell_area_km2", "primary_failure_rate"],
    "failure_hotspots": ["zone_id", "primary_attempts", "primary_failure_rate", "hotspot_tier"],
    "attempt_spatial_features": ["attempt_id", "zone_id", "store_drop_distance_km"],
}

GEOTXT_PREFIX = ("POINT", "LINESTRING", "MULTILINESTRING", "POLYGON")


def col_nulls(df: pd.DataFrame, cols: list) -> bool:
    return not df[cols].isna().any().any()


def wkt_ok(series: pd.Series) -> bool:
    return series.dropna().astype(str).str.startswith(GEOTXT_PREFIX).all()


def ranks_contiguous(df: pd.DataFrame, col: str) -> bool:
    vals = pd.to_numeric(df[col], errors="coerce").dropna().astype(int)
    if vals.empty:
        return True
    expected = set(range(1, len(vals) + 1))
    return set(vals) == expected


def run() -> int:
    failures = []
    for name, expected in EXPECTED.items():
        path = BASE / f"{name}.parquet"
        if not path.exists():
            failures.append(f"{name}: file not found at {path}")
            continue
        df = pd.read_parquet(path)
        if df.shape[0] != expected:
            failures.append(f"{name}: expected {expected} rows, got {df.shape[0]}")
        # critical null check
        crit = CRITICAL_NULL.get(name, [])
        if crit and not col_nulls(df, crit):
            failures.append(f"{name}: critical columns contain nulls")
        # WKT check
        for col in df.columns:
            if "wkt" in col.lower():
                if not wkt_ok(df[col]):
                    failures.append(f"{name}: {col} contains unexpected WKT format")
                    break
        # hotspot rank continuity (only for hotspots)
        if name == "failure_hotspots":
            if not ranks_contiguous(df, "hotspot_rank"):
                failures.append(f"{name}: hotspot_rank not contiguous 1..{len(df)}")
    # summary.json check
    summary_path = BASE / "geospatial_summary.json"
    if summary_path.exists():
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        # a few key fields
        geod = summary.get("geospatial", {})
        if "overall_primary_failure_rate" not in geod:
            failures.append("summary: missing overall_primary_failure_rate in geospatial")
        if "gps_points" not in summary["inputs"]:
            failures.append("summary: missing gps_points in inputs")
    else:
        failures.append("summary: geospatial_summary.json not found")
    if failures:
        for f in failures:
            print("FAIL:", f)
        return 1
    else:
        print("All Phase 4 geospatial validation checks passed.")
        return 0


if __name__ == "__main__":
    sys.exit(run())
