#!/usr/bin/env python
"""Phase 4 - Build ML features + geo artifacts with Spark + Sedona.

Outputs (curated):
- features.parquet        (1 row per attempt, label=failed, no-leak)
- features_sample.csv
- zones.parquet           (spatial grid zones: density/fail rate for heatmap)
- routes_geo.json         (route LineStrings: "reconstituer les tournees")

Run (local):
  python spark/jobs/build_features.py --input data/generated --out data/artifacts/curated

Run (spark-submit):
  spark-submit --packages org.apache.sedona:sedona-spark-3.5_2.12:1.6.1,org.datasyslab:geotools-wrapper:1.6.1-28.2 \
    spark/jobs/build_features.py --input data/generated --out data/artifacts/curated
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F


BANNED_FEATURE_COLS = {
    "p", "probability", "risk_score", "latent_p",
    "failure_reason", "failure_actor",
    "delivery_time_min",  # post-hoc duration, EDA only
    "final_status",
    "n_orders", "n_failed", "success_rate",  # global/descriptive agent counters (leaky)
    "reassigned_next", "next_agent_id",
    "cost_fail", "cost_prevent",
}


def build_spark(app_name: str) -> SparkSession:
    """Create a local SparkSession with Sedona enabled."""
    import os
    from sedona.spark import SedonaContext

    # Local Windows Hadoop bin (winutils) for Spark file staging.
    project_root = Path(__file__).resolve().parents[2]
    hadoop_home = project_root / ".hadoop"
    if (hadoop_home / "bin" / "winutils.exe").exists():
        os.environ.setdefault("HADOOP_HOME", str(hadoop_home))
        os.environ.setdefault("hadoop.home.dir", str(hadoop_home))
        os.environ["PATH"] = str(hadoop_home / "bin") + os.pathsep + os.environ.get("PATH", "")

    ivy = Path.home() / ".ivy2" / "jars"
    sedona_jars = sorted(ivy.glob("*sedona*spark*shaded*3.5_2.12*.jar"))
    geotools_jars = sorted(ivy.glob("*geotools-wrapper*.jar"))
    extra_jars = [str(p) for p in (sedona_jars + geotools_jars) if p.exists()]

    builder = (
        SedonaContext.builder()
        .appName(app_name)
        .master("local[*]")
        .config("spark.sql.session.timeZone", "UTC")
    )
    if extra_jars:
        # Prefer already-downloaded local jars (avoids broken local maven cache / Ivy resolution).
        builder = builder.config("spark.jars", ",".join(extra_jars))
        print(f"[spark] using local Sedona jars: {extra_jars}")
    else:
        # Fall back to packages (needs healthy maven cache / internet).
        builder = builder.config(
            "spark.jars.packages",
            "org.apache.sedona:sedona-spark-3.5_2.12:1.6.1,"
            "org.datasyslab:geotools-wrapper:1.6.1-28.2",
        )
        print("[spark] local Sedona jars not found; resolving via spark.jars.packages")

    spark = SedonaContext.create(builder.getOrCreate())
    return spark


def read_csv(spark: SparkSession, path: Path):
    return spark.read.csv(str(path), header=True, inferSchema=True)


def haversine_km_expr(lat1, lon1, lat2, lon2):
    r = F.lit(6371.0)
    lat1r = F.radians(lat1)
    lat2r = F.radians(lat2)
    dlat = F.radians(lat2 - lat1)
    dlon = F.radians(lon2 - lon1)
    a = F.pow(F.sin(dlat / 2), 2) + F.cos(lat1r) * F.cos(lat2r) * F.pow(F.sin(dlon / 2), 2)
    return F.lit(2.0) * r * F.asin(F.sqrt(a))


def add_time_features(df):
    ts = F.to_timestamp("attempt_ts")
    pickup = F.to_timestamp("route_start_ts")
    return (
        df.withColumn("attempt_ts_ts", ts)
        .withColumn("attempt_hour", F.hour(ts))
        .withColumn("attempt_dayofweek", F.dayofweek(ts))  # 1=Sun..7=Sat
        .withColumn("attempt_is_weekend", F.dayofweek(ts).isin([1, 7]).cast("int"))
        .withColumn("attempt_month", F.month(ts))
        .withColumn("route_start_hour", F.hour(pickup))
        .withColumn("mins_since_route_start", (F.col("attempt_ts_ts").cast("long") - pickup.cast("long")) / F.lit(60.0))
    )


def add_distance_features(df, road_factor: float):
    dist = haversine_km_expr(F.col("store_lat"), F.col("store_lon"), F.col("drop_lat"), F.col("drop_lon"))
    return df.withColumn("delivery_distance_km", dist * F.lit(float(road_factor)))


def add_time_aware_priors(df):
    # Past-only history (NO LEAK): exclude current row via rowsBetween.
    w_agent = (
        Window.partitionBy("agent_id")
        .orderBy(F.col("attempt_ts_ts").cast("long"), F.col("attempt_id"))
        .rowsBetween(Window.unboundedPreceding, -1)
    )
    w_addr = (
        Window.partitionBy("address_id")
        .orderBy(F.col("attempt_ts_ts").cast("long"), F.col("attempt_id"))
        .rowsBetween(Window.unboundedPreceding, -1)
    )

    df = df.withColumn("agent_prior_attempts", F.count(F.lit(1)).over(w_agent))
    df = df.withColumn("agent_prior_failures", F.sum("failed").over(w_agent))
    df = df.withColumn("agent_prior_fail_rate", F.col("agent_prior_failures") / F.col("agent_prior_attempts"))

    df = df.withColumn("address_prior_attempts", F.count(F.lit(1)).over(w_addr))
    df = df.withColumn("address_prior_failures", F.sum("failed").over(w_addr))
    df = df.withColumn("address_prior_fail_rate", F.col("address_prior_failures") / F.col("address_prior_attempts"))

    for c in ["agent_prior_attempts", "agent_prior_failures", "address_prior_attempts", "address_prior_failures"]:
        df = df.withColumn(c, F.coalesce(F.col(c), F.lit(0)))
    for c in ["agent_prior_fail_rate", "address_prior_fail_rate"]:
        df = df.withColumn(c, F.coalesce(F.col(c), F.lit(0.0)))
    return df


def build_feature_table(spark: SparkSession, input_dir: Path, road_factor: float):
    attempts = read_csv(spark, input_dir / "attempts.csv")
    routes = read_csv(spark, input_dir / "routes.csv")
    agents = read_csv(spark, input_dir / "agents.csv")
    deliveries = read_csv(spark, input_dir / "deliveries.csv")
    addresses = read_csv(spark, input_dir / "addresses.csv")

    routes_sel = routes.select(
        "route_id", "agent_id", "route_date", "city", "area", "depot_lat", "depot_lon",
        "weather", "traffic", "n_stops", "route_start_ts", "route_end_ts", "est_distance_km",
    )
    agents_sel = agents.select(
        F.col("agent_id").alias("agent_id_dim"),
        F.col("base_city").alias("agent_base_city"),
        "primary_vehicle",
        F.col("age").alias("agent_age"),
        F.col("rating_mean").alias("agent_rating_mean"),
        # intentionally exclude n_orders/n_failed/success_rate (global/leaky)
    )
    deliveries_sel = deliveries.select(
        F.col("order_id").alias("order_id_dim"),
        F.col("order_date").alias("order_date"),
        F.col("order_time").alias("order_time"),
        F.col("category").alias("category"),
        F.col("area").alias("delivery_area"),
        F.col("city").alias("delivery_city"),
        "store_lat", "store_lon", "drop_lat", "drop_lon",
        F.col("address_id").alias("delivery_address_id"),
        # delivery_time_min intentionally excluded (post-hoc/EDA only)
    )
    addresses_sel = addresses.select(
        F.col("address_id").alias("address_id_dim"),
        F.col("lat").alias("address_lat_centroid"),
        F.col("lon").alias("address_lon_centroid"),
        "address_type", "access_constraint", "landmark_clarity", "address_difficulty",
    )

    df = attempts.alias("at")
    df = df.join(routes_sel.alias("rt"), F.col("at.route_id") == F.col("rt.route_id"), "left").drop(F.col("rt.agent_id")).drop(F.col("rt.route_id"))
    df = df.join(agents_sel.alias("ag"), F.col("at.agent_id") == F.col("ag.agent_id_dim"), "left")
    df = df.join(deliveries_sel.alias("dl"), F.col("at.order_id") == F.col("dl.order_id_dim"), "left")
    df = df.join(addresses_sel.alias("ad"), F.col("at.address_id") == F.col("ad.address_id_dim"), "left")

    df = add_time_features(df)
    df = add_distance_features(df, road_factor=road_factor)
    df = add_time_aware_priors(df)

    feature_cols = [
        # identifiers / label
        "attempt_id", "order_id", "attempt_number", "attempt_ts", "attempt_date", "failed",
        # run context (route/agent, known before attempt)
        "agent_id", "route_id", "stop_seq", "address_id",
        "city", "area", "weather", "traffic",
        "n_stops", "est_distance_km",
        "route_start_ts", "route_start_hour", "mins_since_route_start",
        "primary_vehicle", "agent_age", "agent_rating_mean",
        # order/static
        "category", "delivery_area", "store_lat", "store_lon", "drop_lat", "drop_lon", "delivery_distance_km",
        # address risk attributes (centroid excluded as model dup of drop coords)
        "address_type", "access_constraint", "landmark_clarity", "address_difficulty",
        # time
        "attempt_hour", "attempt_dayofweek", "attempt_is_weekend", "attempt_month",
        # time-aware priors (past only)
        "agent_prior_attempts", "agent_prior_failures", "agent_prior_fail_rate",
        "address_prior_attempts", "address_prior_failures", "address_prior_fail_rate",
    ]

    banned_present = [c for c in feature_cols if c in BANNED_FEATURE_COLS]
    if banned_present:
        raise ValueError(f"Banned columns in feature set: {banned_present}")

    out = df.select(*[F.col(c) for c in feature_cols])
    return out, df


def build_zones(spark: SparkSession, features_df):
    """Sedona spatial aggregation: snap drop points to a ~0.01° grid (zone cells)."""
    pts = features_df.select("attempt_id", "failed", "drop_lat", "drop_lon").where(
        F.col("drop_lat").isNotNull() & F.col("drop_lon").isNotNull()
    )
    # Sedona: create geometry point, snap to grid via ST_ReducePrecision, derive zone id + centroid.
    pts = pts.withColumn("pt", F.expr("ST_Point(cast(drop_lon as double), cast(drop_lat as double))"))
    pts = pts.withColumn("cell", F.expr("ST_ReducePrecision(pt, 2)"))  # ~0.01 deg grid
    pts = pts.withColumn("zone_id", F.expr("ST_AsText(cell)"))
    pts = pts.withColumn("zone_centroid", F.expr("ST_Centroid(cell)"))
    pts = pts.withColumn("zone_lat", F.expr("ST_Y(zone_centroid)"))
    pts = pts.withColumn("zone_lon", F.expr("ST_X(zone_centroid)"))

    zones = (
        pts.groupBy("zone_id", "zone_lat", "zone_lon")
        .agg(
            F.count("*").alias("n_attempts"),
            F.sum("failed").alias("n_failed"),
            F.avg("failed").alias("fail_rate"),
        )
        .orderBy(F.desc("n_attempts"))
    )
    return zones


def build_routes_geojson(spark: SparkSession, input_dir: Path, out_path: Path):
    """Build route LineStrings (depot -> stops in stop_seq) using Sedona, write GeoJSON."""
    routes = read_csv(spark, input_dir / "routes.csv")
    attempts = read_csv(spark, input_dir / "attempts.csv")
    deliveries = read_csv(spark, input_dir / "deliveries.csv")

    stops = (
        attempts.select("route_id", "order_id", "stop_seq")
        .join(deliveries.select("order_id", "drop_lat", "drop_lon"), on="order_id", how="left")
        .where(F.col("stop_seq").isNotNull() & F.col("drop_lat").isNotNull() & F.col("drop_lon").isNotNull())
    )
    stops = stops.withColumn("pt", F.expr("ST_Point(cast(drop_lon as double), cast(drop_lat as double))"))

    # Order points per route by stop_seq then build a line with Sedona ST_MakeLine.
    stops_ord = stops.select("route_id", F.struct(F.col("stop_seq").cast("int"), F.col("pt")).alias("s"))
    agg = stops_ord.groupBy("route_id").agg(F.sort_array(F.collect_list("s")).alias("seq_pts"))
    agg = agg.withColumn("pts", F.expr("transform(seq_pts, x -> x.pt)"))
    # ST_MakeLine requires >=2 points; filter to valid routes
    agg = agg.filter(F.size("pts") >= 2)
    agg = agg.withColumn("line", F.expr("ST_MakeLine(pts)"))
    agg = agg.withColumn("line_wkt", F.expr("ST_AsText(line)"))
    agg = agg.withColumn("n_points", F.size("pts"))

    joined = routes.select(
        "route_id", "agent_id", "route_date", "city", "area", "weather", "traffic", "n_stops", "est_distance_km",
        "depot_lat", "depot_lon",
    ).join(agg.select("route_id", "line_wkt", "n_points"), on="route_id", how="left")

    # Collect to driver for GeoJSON (small: ~13k routes) for the web map.
    rows = joined.collect()
    features = []
    for r in rows:
        coords = []
        if r["depot_lon"] is not None and r["depot_lat"] is not None:
            coords.append([float(r["depot_lon"]), float(r["depot_lat"])])
        wkt = r["line_wkt"]
        if wkt and isinstance(wkt, str) and wkt.startswith("LINESTRING"):
            inner = wkt[wkt.find("(") + 1 : wkt.rfind(")")]
            if inner:
                for part in inner.split(","):
                    part = part.strip()
                    if not part:
                        continue
                    xy = part.split()
                    if len(xy) >= 2:
                        coords.append([float(xy[0]), float(xy[1])])
        if len(coords) < 2:
            continue
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "route_id": r["route_id"],
                    "agent_id": r["agent_id"],
                    "route_date": str(r["route_date"]),
                    "city": r["city"],
                    "area": r["area"],
                    "weather": r["weather"],
                    "traffic": r["traffic"],
                    "n_stops": int(r["n_stops"]) if r["n_stops"] is not None else None,
                    "est_distance_km": float(r["est_distance_km"]) if r["est_distance_km"] is not None else None,
                },
                "geometry": {"type": "LineString", "coordinates": coords},
            }
        )

    geojson = {"type": "FeatureCollection", "features": features}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(geojson), encoding="utf-8")
    return len(features)


def validate(features_df, attempts_count: int):
    n = features_df.count()
    distinct_ids = features_df.select("attempt_id").distinct().count()
    cols = set(features_df.columns)
    banned = sorted(cols & BANNED_FEATURE_COLS)
    failed_nulls = features_df.filter(F.col("failed").isNull()).count()
    print(f"[validate] rows={n} attempts_source={attempts_count} distinct_attempt_id={distinct_ids}")
    print(f"[validate] failed_nulls={failed_nulls} banned_present={banned}")
    # leak smell: first attempt per agent should have 0 prior
    w = Window.partitionBy("agent_id").orderBy(F.col("attempt_ts").cast("timestamp").asc(), F.col("attempt_id").asc())
    firsts = features_df.withColumn("rn", F.row_number().over(w)).filter(F.col("rn") == 1)
    bad = firsts.filter(F.col("agent_prior_attempts") != 0).count()
    print(f"[validate] first-attempt-per-agent with prior!=0: {bad}")
    if n != attempts_count:
        print("[validate] WARNING: row count != attempts count")
    if distinct_ids != n:
        print("[validate] WARNING: duplicate attempt_id rows")
    if banned:
        print("[validate] WARNING: banned columns present")
    if bad != 0:
        print("[validate] WARNING: prior-leak signal")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data/generated", help="Input directory with generated CSVs")
    ap.add_argument("--out", default="data/artifacts/curated", help="Output curated directory")
    ap.add_argument("--road-factor", type=float, default=1.25)
    ap.add_argument("--sample-rows", type=int, default=5000)
    args = ap.parse_args()

    input_dir = Path(args.input)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    spark = build_spark("lastmile-build-features")
    spark.sparkContext.setLogLevel("WARN")

    attempts_count = read_csv(spark, input_dir / "attempts.csv").count()
    features_df, _full = build_feature_table(spark, input_dir, road_factor=args.road_factor)

    # cache: reused for zones/validation/write
    features_df = features_df.cache()
    validate(features_df, attempts_count)

    features_path = str(out_dir / "features.parquet")
    features_df.write.mode("overwrite").parquet(features_path)
    print(f"[write] {features_path}")

    sample_path = out_dir / "features_sample.csv"
    sample_n = min(args.sample_rows, features_df.count())
    features_df.limit(sample_n).toPandas().to_csv(sample_path, index=False)
    print(f"[write] {sample_path} rows={sample_n}")

    zones_df = build_zones(spark, features_df)
    zones_path = str(out_dir / "zones.parquet")
    zones_df.write.mode("overwrite").parquet(zones_path)
    print(f"[write] {zones_path} rows={zones_df.count()}")

    routes_geo_path = out_dir / "routes_geo.json"
    n_routes = build_routes_geojson(spark, input_dir, routes_geo_path)
    print(f"[write] {routes_geo_path} routes={n_routes}")

    spark.stop()
    print("Done.")


if __name__ == "__main__":
    main()
