"""Phase 3 support - confirm Spark can read the processed datasets.

Usage:
    python scripts/spark_read_check.py            # read local Parquet
    python scripts/spark_read_check.py --minio    # read from MinIO over S3A

The MinIO mode downloads the Hadoop AWS connector through Spark's package
resolver, so it needs network access to Maven Central on first use.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from dotenv import load_dotenv
from pyspark.sql import SparkSession

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "data" / "generated"
load_dotenv(ROOT / ".env")

TABLES = ["deliveries_clean", "delivery_attempts", "agents", "routes", "gps_traces"]


def build_spark(use_minio: bool) -> SparkSession:
    builder = (
        SparkSession.builder.master("local[2]")
        .appName("lastmile-read-check")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
    )
    if use_minio:
        builder = (
            builder.config("spark.jars.packages", "org.apache.hadoop:hadoop-aws:3.3.4,com.amazonaws:aws-java-sdk-bundle:1.12.262")
            .config("spark.hadoop.fs.s3a.endpoint", os.getenv("MINIO_ENDPOINT", "http://localhost:9000"))
            .config("spark.hadoop.fs.s3a.access.key", os.getenv("MINIO_ROOT_USER", "minioadmin"))
            .config("spark.hadoop.fs.s3a.secret.key", os.getenv("MINIO_ROOT_PASSWORD", "minioadmin123"))
            .config("spark.hadoop.fs.s3a.path.style.access", "true")
            .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
            .config("spark.hadoop.fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem")
            .config(
                "spark.hadoop.fs.s3a.aws.credentials.provider",
                "org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider",
            )
        )
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--minio", action="store_true", help="read from MinIO instead of local disk")
    args = parser.parse_args()

    spark = build_spark(args.minio)
    base = "s3a://processed" if args.minio else str(GEN)
    try:
        for name in TABLES:
            path = f"{base}/{name}.parquet"
            frame = spark.read.parquet(path)
            print(f"{name}: rows={frame.count()}, columns={len(frame.columns)}")
        print("Spark read check PASSED against", "MinIO" if args.minio else "local Parquet")
        return 0
    except Exception as exc:  # noqa: BLE001
        print("Spark read check FAILED:", type(exc).__name__, str(exc)[:500])
        return 1
    finally:
        spark.stop()


if __name__ == "__main__":
    raise SystemExit(main())
