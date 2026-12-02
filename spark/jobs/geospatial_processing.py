"""Phase 4 - Geospatial processing with Spark and Sedona.

Loads the Phase 3 Parquet datasets, converts coordinates into Sedona points,
reconstructs attempt and route trajectories, calculates segment and straight-line
distances, builds zone density and failure-hotspot features, and writes the
geospatial datasets back to MinIO.

Run:
    python spark/jobs/geospatial_processing.py            # MinIO input/output
    python spark/jobs/geospatial_processing.py --local    # local generated data
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from pyspark.sql import Column, DataFrame, Window  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402

from spark.utils.spark_session import (  # noqa: E402
    build_spark,
    read_processed,
    write_geospatial,
    write_summary,
)

POINT_SRID = 4326
HOTSPOT_RADIUS_M = 5_000
MIN_PRIMARY_ATTEMPTS_FOR_HOTSPOT = 10


def point_expr(lat_col: str, lon_col: str) -> Column:
    return F.expr(f"ST_SetSRID(ST_Point({lon_col}, {lat_col}), {POINT_SRID})")


def distance_km(left: str, right: str) -> Column:
    return F.expr(f"ST_DistanceSpheroid({left}, {right}) / 1000.0")


def wkt(column: str) -> Column:
    return F.expr(f"ST_AsText({column})")


def order_struct(*columns: str) -> Column:
    return F.struct(*[F.col(column) for column in columns])


def build_segments(gps: DataFrame) -> DataFrame:
    window = Window.partitionBy("attempt_id").orderBy(
        F.col("timestamp").asc(), F.col("sequence_number").asc()
    )
    segments = (
        gps.withColumn("prev_point", F.lag("point").over(window))
        .withColumn("prev_lat", F.lag("latitude").over(window))
        .withColumn("prev_lon", F.lag("longitude").over(window))
        .withColumn("prev_timestamp", F.lag("timestamp").over(window))
        .withColumn("segment_distance_km", distance_km("prev_point", "point"))
        .withColumn(
            "segment_duration_s",
            F.unix_timestamp("timestamp") - F.unix_timestamp("prev_timestamp"),
        )
        .withColumn(
            "segment_speed_kmh",
            F.when(
                F.col("segment_duration_s") > 0,
                F.col("segment_distance_km") / (F.col("segment_duration_s") / 3600.0),
            ),
        )
        .withColumn("bearing_rad", F.expr("ST_Azimuth(prev_point, point)"))
        .withColumn(
            "bearing_deg",
            F.when(
                F.col("bearing_rad").isNotNull(),
                (F.degrees("bearing_rad") + 360.0) % 360.0,
            ),
        )
        .withColumn(
            "cumulative_distance_km",
            F.sum("segment_distance_km").over(
                window.rowsBetween(Window.unboundedPreceding, Window.currentRow)
            ),
        )
        .filter(F.col("prev_point").isNotNull())
        .withColumn("segment_wkt", F.expr("ST_AsText(ST_MakeLine(prev_point, point))"))
        .select(
            "attempt_id",
            "route_id",
            "agent_id",
            "sequence_number",
            F.col("prev_lat").alias("from_lat"),
            F.col("prev_lon").alias("from_lon"),
            F.col("latitude").alias("to_lat"),
            F.col("longitude").alias("to_lon"),
            F.col("prev_timestamp").alias("from_timestamp"),
            F.col("timestamp").alias("to_timestamp"),
            "segment_distance_km",
            "segment_duration_s",
            F.round(F.col("segment_duration_s") / 60.0, 4).alias("segment_duration_min"),
            "segment_speed_kmh",
            "bearing_deg",
            "cumulative_distance_km",
            "segment_wkt",
            "is_synthetic",
        )
    )
    return segments


def build_attempt_trajectories(
    gps: DataFrame, attempts: DataFrame, segments: DataFrame
) -> DataFrame:
    point_stats = (
        gps.groupBy("attempt_id", "route_id", "agent_id")
        .agg(
            F.count("*").alias("point_count"),
            F.min("latitude").alias("min_lat"),
            F.max("latitude").alias("max_lat"),
            F.min("longitude").alias("min_lon"),
            F.max("longitude").alias("max_lon"),
            F.min_by("latitude", order_struct("timestamp", "sequence_number", "gps_id")).alias("start_lat"),
            F.min_by("longitude", order_struct("timestamp", "sequence_number", "gps_id")).alias("start_lon"),
            F.max_by("latitude", order_struct("timestamp", "sequence_number", "gps_id")).alias("end_lat"),
            F.max_by("longitude", order_struct("timestamp", "sequence_number", "gps_id")).alias("end_lon"),
            F.min("timestamp").alias("first_timestamp"),
            F.max("timestamp").alias("last_timestamp"),
        )
        .withColumn("start_point", point_expr("start_lat", "start_lon"))
        .withColumn("end_point", point_expr("end_lat", "end_lon"))
        .withColumn("straight_line_km", distance_km("start_point", "end_point"))
    )

    ordered_points = F.array_sort(
        F.collect_list(
            F.struct(
                F.col("timestamp").alias("ts"),
                F.col("sequence_number").alias("seq"),
                F.col("gps_id").alias("gid"),
                F.col("point").alias("pt"),
            )
        )
    )
    trajectory = (
        gps.groupBy("attempt_id")
        .agg(ordered_points.alias("ordered_points"))
        .withColumn("point_array", F.transform("ordered_points", lambda item: item["pt"]))
        .withColumn(
            "trajectory_wkt",
            F.expr("ST_AsText(ST_MakeLine(point_array))"),
        )
        .select("attempt_id", "trajectory_wkt")
    )

    segment_stats = (
        segments.groupBy("attempt_id")
        .agg(
            F.count("*").alias("segment_count"),
            F.sum("segment_distance_km").alias("path_distance_km"),
            F.sum("segment_duration_s").alias("moving_duration_s"),
            F.max("segment_speed_kmh").alias("max_speed_kmh"),
        )
        .withColumn(
            "moving_avg_speed_kmh",
            F.when(
                F.col("moving_duration_s") > 0,
                F.col("path_distance_km") / (F.col("moving_duration_s") / 3600.0),
            ),
        )
    )

    attempt_meta = attempts.select(
        "attempt_id",
        "order_id",
        "attempt_number",
        "delivery_failure",
        "zone_id",
        "geo_valid",
        "is_synthetic",
    )

    return (
        point_stats.join(segment_stats, "attempt_id", "left")
        .join(trajectory, "attempt_id", "left")
        .join(attempt_meta, "attempt_id", "left")
        .withColumn(
            "duration_min",
            (
                F.unix_timestamp("last_timestamp")
                - F.unix_timestamp("first_timestamp")
            )
            / 60.0,
        )
        .withColumn(
            "avg_speed_kmh",
            F.when(
                F.col("duration_min") > 0,
                F.col("path_distance_km") / (F.col("duration_min") / 60.0),
            ),
        )
        .withColumn(
            "detour_ratio",
            F.when(
                F.col("straight_line_km") > 0,
                F.col("path_distance_km") / F.col("straight_line_km"),
            ),
        )
        .withColumn("start_wkt", wkt("start_point"))
        .withColumn("end_wkt", wkt("end_point"))
        .select(
            "attempt_id",
            "order_id",
            "attempt_number",
            "delivery_failure",
            "agent_id",
            "route_id",
            "zone_id",
            "geo_valid",
            "point_count",
            "segment_count",
            F.col("first_timestamp").alias("start_timestamp"),
            F.col("last_timestamp").alias("end_timestamp"),
            F.round("duration_min", 3).alias("duration_min"),
            F.round("path_distance_km", 4).alias("path_distance_km"),
            F.round("straight_line_km", 4).alias("straight_line_km"),
            F.round("detour_ratio", 4).alias("detour_ratio"),
            F.round("avg_speed_kmh", 3).alias("avg_speed_kmh"),
            F.round("moving_avg_speed_kmh", 3).alias("moving_avg_speed_kmh"),
            F.round("max_speed_kmh", 3).alias("max_speed_kmh"),
            "min_lat",
            "max_lat",
            "min_lon",
            "max_lon",
            F.round("start_lat", 7).alias("start_lat"),
            F.round("start_lon", 7).alias("start_lon"),
            F.round("end_lat", 7).alias("end_lat"),
            F.round("end_lon", 7).alias("end_lon"),
            "start_wkt",
            "end_wkt",
            "trajectory_wkt",
            "is_synthetic",
        )
    )


def build_route_trajectories(
    routes: DataFrame, attempt_trajectories: DataFrame
) -> DataFrame:
    """Aggregate attempt trajectories into a route-day activity reconstruction.

    A route in this project is an agent-day grouping of independent delivery
    attempts. The route output therefore stores the union of attempt lines and
    summed movement statistics, not a single continuous vehicle path.
    """
    route_meta = routes.select(
        "route_id",
        "route_date",
        "stop_count",
        "planned_distance_km",
        "planned_duration_min",
        "is_synthetic",
    )
    route_stats = (
        attempt_trajectories.groupBy("route_id", "agent_id")
        .agg(
            F.count("*").alias("attempt_count"),
            F.sum("segment_count").alias("segment_count"),
            F.sum("point_count").alias("point_count"),
            F.sum("path_distance_km").alias("path_distance_km"),
            F.sum("duration_min").alias("total_attempt_duration_min"),
            F.avg("path_distance_km").alias("avg_attempt_distance_km"),
            F.avg("detour_ratio").alias("avg_detour_ratio"),
            F.max("max_speed_kmh").alias("max_speed_kmh"),
            F.min("start_timestamp").alias("first_attempt_start"),
            F.max("end_timestamp").alias("last_attempt_end"),
            F.min("min_lat").alias("min_lat"),
            F.max("max_lat").alias("max_lat"),
            F.min("min_lon").alias("min_lon"),
            F.max("max_lon").alias("max_lon"),
            F.collect_list(
                F.expr("ST_GeomFromWKT(trajectory_wkt)")
            ).alias("attempt_lines"),
        )
        .withColumn(
            "route_activity_wkt",
            F.expr("ST_AsText(ST_Union(attempt_lines))"),
        )
    )

    return (
        route_stats.join(route_meta, "route_id", "left")
        .withColumn(
            "activity_span_min",
            (
                F.unix_timestamp("last_attempt_end")
                - F.unix_timestamp("first_attempt_start")
            )
            / 60.0,
        )
        .withColumn(
            "distance_delta_km",
            F.col("path_distance_km") - F.col("planned_distance_km"),
        )
        .withColumn(
            "distance_ratio_vs_planned",
            F.when(
                F.col("planned_distance_km") > 0,
                F.col("path_distance_km") / F.col("planned_distance_km"),
            ),
        )
        .withColumn(
            "duration_delta_min",
            F.col("total_attempt_duration_min") - F.col("planned_duration_min"),
        )
        .select(
            "route_id",
            "agent_id",
            "route_date",
            "stop_count",
            "attempt_count",
            "segment_count",
            "point_count",
            "first_attempt_start",
            "last_attempt_end",
            F.round("activity_span_min", 3).alias("activity_span_min"),
            F.round("path_distance_km", 4).alias("path_distance_km"),
            F.round("planned_distance_km", 4).alias("planned_distance_km"),
            F.round("distance_delta_km", 4).alias("distance_delta_km"),
            F.round("distance_ratio_vs_planned", 4).alias("distance_ratio_vs_planned"),
            F.round("total_attempt_duration_min", 3).alias(
                "total_attempt_duration_min"
            ),
            F.round("planned_duration_min", 3).alias("planned_duration_min"),
            F.round("duration_delta_min", 3).alias("duration_delta_min"),
            F.round("avg_attempt_distance_km", 4).alias("avg_attempt_distance_km"),
            F.round("avg_detour_ratio", 4).alias("avg_detour_ratio"),
            F.round("max_speed_kmh", 3).alias("max_speed_kmh"),
            "min_lat",
            "max_lat",
            "min_lon",
            "max_lon",
            "route_activity_wkt",
            "is_synthetic",
        )
    )


def build_zone_features(
    attempts: DataFrame, attempt_trajectories: DataFrame
) -> tuple[DataFrame, DataFrame, float]:
    geo_attempts = attempts.filter(F.col("geo_valid")).withColumn(
        "drop_point", point_expr("drop_lat", "drop_lon")
    )
    trajectory_stats = attempt_trajectories.select(
        "attempt_id",
        "path_distance_km",
        "straight_line_km",
        "detour_ratio",
        "duration_min",
        "max_speed_kmh",
    )
    zone_input = geo_attempts.join(trajectory_stats, "attempt_id", "left")

    zones = (
        zone_input.groupBy("zone_id")
        .agg(
            F.count("*").alias("attempt_count"),
            F.countDistinct("order_id").alias("order_count"),
            F.sum(F.when(F.col("attempt_number") == 1, 1).otherwise(0)).alias(
                "primary_attempts"
            ),
            F.sum(F.when(F.col("attempt_number") == 2, 1).otherwise(0)).alias("reattempts"),
            F.sum(
                F.when(
                    (F.col("attempt_number") == 1) & (F.col("delivery_failure") == 1), 1
                ).otherwise(0)
            ).alias("primary_failures"),
            F.sum(
                F.when(
                    (F.col("attempt_number") == 2) & (F.col("delivery_failure") == 1), 1
                ).otherwise(0)
            ).alias("reattempt_failures"),
            F.sum("delivery_failure").alias("failure_count"),
            F.countDistinct("agent_id").alias("unique_agents"),
            F.countDistinct("route_id").alias("unique_routes"),
            F.avg("path_distance_km").alias("avg_path_distance_km"),
            F.avg("straight_line_km").alias("avg_straight_line_km"),
            F.avg("detour_ratio").alias("avg_detour_ratio"),
            F.avg("duration_min").alias("avg_duration_min"),
            F.sum("path_distance_km").alias("total_path_distance_km"),
            F.min("drop_lat").alias("min_lat"),
            F.max("drop_lat").alias("max_lat"),
            F.min("drop_lon").alias("min_lon"),
            F.max("drop_lon").alias("max_lon"),
            F.avg("drop_lat").alias("centroid_lat"),
            F.avg("drop_lon").alias("centroid_lon"),
        )
        .withColumn(
            "failure_rate",
            F.when(F.col("attempt_count") > 0, F.col("failure_count") / F.col("attempt_count")),
        )
        .withColumn(
            "primary_failure_rate",
            F.when(
                F.col("primary_attempts") > 0,
                F.col("primary_failures") / F.col("primary_attempts"),
            ),
        )
        .withColumn(
            "reattempt_failure_rate",
            F.when(
                F.col("reattempts") > 0,
                F.col("reattempt_failures") / F.col("reattempts"),
            ),
        )
    )

    zones = (
        zones.withColumn(
            "zone_lat_int",
            F.regexp_extract("zone_id", r"^Z(-?\d+)_(-?\d+)$", 1).cast("int"),
        )
        .withColumn(
            "zone_lon_int",
            F.regexp_extract("zone_id", r"^Z(-?\d+)_(-?\d+)$", 2).cast("int"),
        )
        .withColumn("cell_min_lat", F.col("zone_lat_int") / 10.0 - 0.05)
        .withColumn("cell_max_lat", F.col("zone_lat_int") / 10.0 + 0.05)
        .withColumn("cell_min_lon", F.col("zone_lon_int") / 10.0 - 0.05)
        .withColumn("cell_max_lon", F.col("zone_lon_int") / 10.0 + 0.05)
        .withColumn(
            "cell",
            F.expr(
                "ST_PolygonFromEnvelope(cell_min_lon, cell_min_lat, cell_max_lon, cell_max_lat)"
            ),
        )
        .withColumn("cell_area_km2", F.expr("ST_AreaSpheroid(cell) / 1e6"))
        .withColumn("cell_wkt", wkt("cell"))
        .withColumn(
            "centroid_point", F.expr("ST_SetSRID(ST_Point(centroid_lon, centroid_lat), 4326)")
        )
        .withColumn("centroid_wkt", wkt("centroid_point"))
        .withColumn(
            "attempt_density_per_km2",
            F.when(F.col("cell_area_km2") > 0, F.col("attempt_count") / F.col("cell_area_km2")),
        )
        .withColumn(
            "primary_density_per_km2",
            F.when(
                F.col("cell_area_km2") > 0, F.col("primary_attempts") / F.col("cell_area_km2")
            ),
        )
        .withColumn(
            "failure_density_per_km2",
            F.when(F.col("cell_area_km2") > 0, F.col("primary_failures") / F.col("cell_area_km2")),
        )
    )

    overall = zones.agg(
        F.sum("primary_attempts").alias("primary_attempts"),
        F.sum("primary_failures").alias("primary_failures"),
    ).first()
    overall_rate = float(overall["primary_failures"]) / float(overall["primary_attempts"])

    neighbours = (
        zones.select(
            "zone_id", "centroid_point", "primary_attempts", "primary_failures"
        )
        .alias("a")
        .join(
            zones.select(
                F.col("zone_id").alias("neighbour_id"),
                F.col("centroid_point").alias("neighbour_point"),
                F.col("primary_attempts").alias("neighbour_primary_attempts"),
                F.col("primary_failures").alias("neighbour_primary_failures"),
            ).alias("b"),
            F.expr(
                f"ST_DistanceSpheroid(a.centroid_point, b.neighbour_point) <= {HOTSPOT_RADIUS_M} "
                "AND a.zone_id <> b.neighbour_id"
            ),
            "inner",
        )
        .groupBy(F.col("a.zone_id").alias("zone_id"))
        .agg(
            F.count("*").alias("neighbour_count"),
            F.sum("b.neighbour_primary_attempts").alias("neighbour_primary_attempts"),
            F.sum("b.neighbour_primary_failures").alias("neighbour_primary_failures"),
        )
    )

    zones = zones.join(neighbours, "zone_id", "left").fillna(
        0,
        subset=[
            "neighbour_count",
            "neighbour_primary_attempts",
            "neighbour_primary_failures",
        ],
    )
    zones = (
        zones.withColumn(
            "local_primary_attempts",
            F.col("primary_attempts") + F.col("neighbour_primary_attempts"),
        )
        .withColumn(
            "local_primary_failures",
            F.col("primary_failures") + F.col("neighbour_primary_failures"),
        )
        .withColumn(
            "local_primary_failure_rate",
            F.when(
                F.col("local_primary_attempts") > 0,
                F.col("local_primary_failures") / F.col("local_primary_attempts"),
            ),
        )
        .withColumn(
            "failure_lift",
            F.when(F.col("primary_failure_rate").isNotNull(), F.col("primary_failure_rate") / overall_rate),
        )
        .withColumn(
            "local_failure_lift",
            F.when(
                F.col("local_primary_failure_rate").isNotNull(),
                F.col("local_primary_failure_rate") / overall_rate,
            ),
        )
        .withColumn(
            "excess_primary_failures",
            F.col("primary_failures") - F.col("primary_attempts") * overall_rate,
        )
        .withColumn(
            "hotspot_score",
            F.when(
                F.col("primary_failure_rate").isNotNull(),
                (F.col("primary_failure_rate") - overall_rate) * F.sqrt(F.col("primary_attempts")),
            ),
        )
        .withColumn(
            "is_hotspot",
            (F.col("primary_attempts") >= MIN_PRIMARY_ATTEMPTS_FOR_HOTSPOT)
            & (F.col("primary_failure_rate") >= overall_rate * 1.15)
            & (F.col("local_primary_failure_rate") >= overall_rate * 1.10),
        )
        .withColumn(
            "hotspot_tier",
            F.when(
                F.col("primary_attempts") < MIN_PRIMARY_ATTEMPTS_FOR_HOTSPOT,
                "Insufficient data",
            )
            .when(F.col("primary_failure_rate") >= overall_rate * 1.5, "Critical")
            .when(F.col("primary_failure_rate") >= overall_rate * 1.15, "High")
            .when(F.col("primary_failure_rate") >= overall_rate * 1.05, "Watch")
            .otherwise("Normal"),
        )
    )

    ranked_hotspots = (
        zones.filter(F.col("is_hotspot"))
        .withColumn(
            "hotspot_rank",
            F.row_number().over(Window.orderBy(F.col("hotspot_score").desc())),
        )
        .select("zone_id", "hotspot_rank")
    )
    zones = zones.join(ranked_hotspots, "zone_id", "left")

    output_columns = [
        "zone_id",
        "centroid_lat",
        "centroid_lon",
        "centroid_wkt",
        "cell_wkt",
        "cell_area_km2",
        "attempt_count",
        "order_count",
        "primary_attempts",
        "reattempts",
        "primary_failures",
        "reattempt_failures",
        "failure_count",
        "failure_rate",
        "primary_failure_rate",
        "reattempt_failure_rate",
        "unique_agents",
        "unique_routes",
        "avg_path_distance_km",
        "avg_straight_line_km",
        "avg_detour_ratio",
        "avg_duration_min",
        "total_path_distance_km",
        "min_lat",
        "max_lat",
        "min_lon",
        "max_lon",
        "attempt_density_per_km2",
        "primary_density_per_km2",
        "failure_density_per_km2",
        "neighbour_count",
        "neighbour_primary_attempts",
        "neighbour_primary_failures",
        "local_primary_attempts",
        "local_primary_failures",
        "local_primary_failure_rate",
        "failure_lift",
        "local_failure_lift",
        "excess_primary_failures",
        "hotspot_score",
        "is_hotspot",
        "hotspot_tier",
        "hotspot_rank",
    ]

    zone_features = zones.select(
        *[
            F.round(F.col(column), 4).alias(column)
            if column
            in {
                "centroid_lat",
                "centroid_lon",
                "cell_area_km2",
                "failure_rate",
                "primary_failure_rate",
                "reattempt_failure_rate",
                "avg_path_distance_km",
                "avg_straight_line_km",
                "avg_detour_ratio",
                "avg_duration_min",
                "total_path_distance_km",
                "attempt_density_per_km2",
                "primary_density_per_km2",
                "failure_density_per_km2",
                "local_primary_failure_rate",
                "failure_lift",
                "local_failure_lift",
                "excess_primary_failures",
                "hotspot_score",
            }
            else F.col(column)
            for column in output_columns
        ]
    )

    hotspots = (
        zone_features.filter(F.col("is_hotspot"))
        .orderBy(F.col("hotspot_score").desc())
        .select(*output_columns)
    )

    return zone_features, hotspots, overall_rate


def build_attempt_spatial_features(
    attempts: DataFrame, routes: DataFrame, zone_features: DataFrame
) -> DataFrame:
    zone_columns = zone_features.select(
        "zone_id",
        F.col("attempt_count").alias("zone_attempt_count"),
        F.col("primary_attempts").alias("zone_primary_attempts"),
        "cell_area_km2",
        F.col("attempt_density_per_km2").alias("zone_attempt_density_per_km2"),
        F.col("primary_density_per_km2").alias("zone_primary_density_per_km2"),
    )
    route_columns = routes.select(
        "route_id",
        F.col("stop_count").alias("route_stop_count"),
        F.col("planned_distance_km").alias("route_planned_distance_km"),
        F.col("planned_duration_min").alias("route_planned_duration_min"),
    )

    return (
        attempts.filter(F.col("geo_valid"))
        .withColumn("store_point", point_expr("store_lat", "store_lon"))
        .withColumn("drop_point", point_expr("drop_lat", "drop_lon"))
        .withColumn("store_drop_distance_km", distance_km("store_point", "drop_point"))
        .withColumn("store_wkt", wkt("store_point"))
        .withColumn("drop_wkt", wkt("drop_point"))
        .join(route_columns, "route_id", "left")
        .join(zone_columns, "zone_id", "left")
        .select(
            "attempt_id",
            "order_id",
            "agent_id",
            "route_id",
            "attempt_number",
            "zone_id",
            "store_lat",
            "store_lon",
            "drop_lat",
            "drop_lon",
            "store_wkt",
            "drop_wkt",
            F.round("store_drop_distance_km", 4).alias("store_drop_distance_km"),
            "route_stop_count",
            "route_planned_distance_km",
            "route_planned_duration_min",
            "zone_attempt_count",
            "zone_primary_attempts",
            "cell_area_km2",
            "zone_attempt_density_per_km2",
            "zone_primary_density_per_km2",
            "is_synthetic",
        )
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--local", action="store_true", help="read and write local generated data instead of MinIO"
    )
    parser.add_argument("--master", default=None, help="Spark master, e.g. local[4]")
    args = parser.parse_args()
    use_minio = not args.local

    spark = build_spark("lastmile-geospatial", master=args.master, use_s3a=use_minio)
    try:
        gps = read_processed(spark, "gps_traces", use_minio).withColumn(
            "point", point_expr("latitude", "longitude")
        )
        attempts = read_processed(spark, "delivery_attempts", use_minio)
        routes = read_processed(spark, "routes", use_minio)

        gps_count = gps.count()
        attempts_count = attempts.count()
        routes_count = routes.count()
        geo_valid_attempts = attempts.filter(F.col("geo_valid")).count()

        print(f"Loaded {gps_count:,} GPS points, {attempts_count:,} attempts, {routes_count:,} routes")

        segments = build_segments(gps)
        segments_count = segments.count()
        print(f"Built {segments_count:,} GPS segments")
        write_geospatial(segments, "gps_segments", use_minio, coalesce=8)

        attempt_trajectories = build_attempt_trajectories(gps, attempts, segments)
        trajectory_count = attempt_trajectories.count()
        print(f"Built {trajectory_count:,} attempt trajectories")
        write_geospatial(attempt_trajectories, "attempt_trajectories", use_minio, coalesce=8)

        route_trajectories = build_route_trajectories(routes, attempt_trajectories)
        route_trajectory_count = route_trajectories.count()
        print(f"Built {route_trajectory_count:,} route trajectories")
        write_geospatial(route_trajectories, "route_trajectories", use_minio, coalesce=4)

        zone_features, hotspots, overall_rate = build_zone_features(
            attempts, attempt_trajectories
        )
        zone_count = zone_features.count()
        hotspot_count = hotspots.count()
        print(
            f"Built {zone_count:,} zone features; {hotspot_count:,} hotspots; "
            f"overall primary failure rate {overall_rate:.4f}"
        )
        write_geospatial(zone_features, "zone_features", use_minio, coalesce=1)
        write_geospatial(hotspots, "failure_hotspots", use_minio, coalesce=1)

        spatial_features = build_attempt_spatial_features(attempts, routes, zone_features)
        spatial_count = spatial_features.count()
        print(f"Built {spatial_count:,} pre-departure spatial feature rows")
        write_geospatial(spatial_features, "attempt_spatial_features", use_minio, coalesce=4)

        segment_summary = segments.agg(
            F.sum("segment_distance_km").alias("total_distance_km"),
            F.avg("segment_distance_km").alias("avg_segment_km"),
            F.max("segment_distance_km").alias("max_segment_km"),
            F.max("segment_speed_kmh").alias("max_speed_kmh"),
        ).first()
        trajectory_summary = attempt_trajectories.agg(
            F.avg("path_distance_km").alias("avg_path_km"),
            F.avg("detour_ratio").alias("avg_detour_ratio"),
        ).first()

        summary = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "engine": {"spark": "3.5.1", "sedona": "1.6.1"},
            "inputs": {
                "gps_points": int(gps_count),
                "delivery_attempts": int(attempts_count),
                "geo_valid_attempts": int(geo_valid_attempts),
                "routes": int(routes_count),
            },
            "outputs": {
                "gps_segments": int(segments_count),
                "attempt_trajectories": int(trajectory_count),
                "route_trajectories": int(route_trajectory_count),
                "zone_features": int(zone_count),
                "failure_hotspots": int(hotspot_count),
                "attempt_spatial_features": int(spatial_count),
            },
            "geospatial": {
                "overall_primary_failure_rate": round(float(overall_rate), 4),
                "total_segment_distance_km": round(float(segment_summary["total_distance_km"]), 2),
                "avg_segment_distance_km": round(float(segment_summary["avg_segment_km"]), 4),
                "max_segment_distance_km": round(float(segment_summary["max_segment_km"]), 4),
                "max_segment_speed_kmh": round(float(segment_summary["max_speed_kmh"]), 2),
                "avg_attempt_path_km": round(float(trajectory_summary["avg_path_km"]), 4),
                "avg_detour_ratio": round(float(trajectory_summary["avg_detour_ratio"]), 4),
                "hotspot_radius_km": HOTSPOT_RADIUS_M / 1000.0,
                "minimum_primary_attempts_for_hotspot": MIN_PRIMARY_ATTEMPTS_FOR_HOTSPOT,
            },
            "notes": [
                "gps_segments contains consecutive-point distances, durations, speeds and bearings.",
                "attempt_trajectories and route_trajectories are post-attempt reconstructions, not pre-departure features.",
                "attempt_spatial_features contains only pre-departure geometry, planned route and zone-density fields; labels are joined separately in Phase 5.",
                "zone_features and failure_hotspots are descriptive all-time statistics for geospatial analysis and the operations dashboard.",
            ],
        }
        summary_path = write_summary(summary, use_minio)
        print(f"Wrote summary to {summary_path}")
        print("Phase 4 geospatial processing completed successfully.")
        return 0
    finally:
        spark.stop()


if __name__ == "__main__":
    raise SystemExit(main())
