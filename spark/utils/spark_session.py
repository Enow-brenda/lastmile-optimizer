"""LastMile Optimizer Spark and Sedona helpers."""

from __future__ import annotations

import json
import os
from pathlib import Path

from dotenv import load_dotenv
from minio import Minio
from pyspark.sql import DataFrame, SparkSession

ROOT = Path(__file__).resolve().parents[2]
PROCESSED_BUCKET = "processed"
GEOSPATIAL_PREFIX = "geospatial"
GEOSPATIAL_DIR = ROOT / "data" / "generated" / GEOSPATIAL_PREFIX

SEDONA_VERSION = "1.6.1"
GEOTOOLS_VERSION = "1.6.1-28.2"
HADOOP_AWS_VERSION = "3.3.4"
AWS_SDK_VERSION = "1.12.262"

SEDONA_PACKAGES = [
    f"org.apache.sedona:sedona-spark-shaded-3.5_2.12:{SEDONA_VERSION}",
    f"org.datasyslab:geotools-wrapper:{GEOTOOLS_VERSION}",
]

# S3A-only dependencies. Keeping these out of local runs avoids downloading the
# large AWS SDK bundle when reading/writing local Parquet.
S3A_PACKAGES = [
    f"org.apache.hadoop:hadoop-aws:{HADOOP_AWS_VERSION}",
    f"com.amazonaws:aws-java-sdk-bundle:{AWS_SDK_VERSION}",
]


def _configure_windows_hadoop() -> None:
    """Point Hadoop at the git-ignored winutils folder when running on Windows."""
    if os.name != "nt":
        return
    hadoop_home = ROOT / ".hadoop"
    if hadoop_home.exists():
        os.environ["HADOOP_HOME"] = str(hadoop_home)
        os.environ["PATH"] = str(hadoop_home / "bin") + os.pathsep + os.environ.get("PATH", "")
    else:
        print(
            "Windows note: run ./scripts/setup_winutils.ps1 before using Spark with S3A."
        )


def _minio_settings() -> dict[str, str]:
    load_dotenv(ROOT / ".env")
    endpoint = os.getenv("MINIO_ENDPOINT", "http://localhost:9000")
    return {
        "endpoint": endpoint,
        "access_key": os.getenv("MINIO_ROOT_USER", "minioadmin"),
        "secret_key": os.getenv("MINIO_ROOT_PASSWORD", "minioadmin123"),
    }


def minio_client() -> Minio:
    settings = _minio_settings()
    endpoint = settings["endpoint"].replace("http://", "").replace("https://", "")
    return Minio(
        endpoint,
        access_key=settings["access_key"],
        secret_key=settings["secret_key"],
        secure=settings["endpoint"].startswith("https://"),
    )


def build_spark(
    app_name: str,
    master: str | None = None,
    use_s3a: bool = True,
    shuffle_partitions: int = 8,
) -> SparkSession:
    """Create a Spark session with Sedona SQL functions registered."""
    _configure_windows_hadoop()
    load_dotenv(ROOT / ".env")

    packages = SEDONA_PACKAGES + (S3A_PACKAGES if use_s3a else [])
    builder = (
        SparkSession.builder.master(master or os.getenv("SPARK_MASTER", "local[2]"))
        .appName(app_name)
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", str(shuffle_partitions))
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.jars.packages", ",".join(packages))
    )

    if use_s3a:
        settings = _minio_settings()
        builder = (
            builder.config("spark.hadoop.fs.s3a.endpoint", settings["endpoint"])
            .config("spark.hadoop.fs.s3a.access.key", settings["access_key"])
            .config("spark.hadoop.fs.s3a.secret.key", settings["secret_key"])
            .config("spark.hadoop.fs.s3a.path.style.access", "true")
            .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
            .config("spark.hadoop.fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem")
            .config(
                "spark.hadoop.fs.s3a.aws.credentials.provider",
                "org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider",
            )
            .config("spark.hadoop.mapreduce.fileoutputcommitter.algorithm.version", "2")
        )

    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")

    try:
        from sedona.spark import SedonaContext
    except ModuleNotFoundError:
        # The Sedona jars are on the classpath but the optional Python package is
        # not installed. Register the SQL functions directly on the JVM; the job
        # only uses ST_* functions through Spark SQL, so this is sufficient.
        spark._jvm.org.apache.sedona.sql.utils.SedonaSQLRegistrator.registerAll(
            spark._jsparkSession
        )
        return spark

    return SedonaContext.create(spark)


def processed_path(name: str, use_minio: bool = True) -> str:
    if use_minio:
        return f"s3a://{PROCESSED_BUCKET}/{name}.parquet"
    return str(ROOT / "data" / "generated" / f"{name}.parquet")


def geospatial_path(name: str, use_minio: bool = True) -> str:
    if use_minio:
        return f"s3a://{PROCESSED_BUCKET}/{GEOSPATIAL_PREFIX}/{name}.parquet"
    return str(GEOSPATIAL_DIR / f"{name}.parquet")


def read_processed(spark: SparkSession, name: str, use_minio: bool = True) -> DataFrame:
    return spark.read.parquet(processed_path(name, use_minio))


def write_geospatial(
    frame: DataFrame,
    name: str,
    use_minio: bool = True,
    coalesce: int | None = None,
) -> None:
    if not use_minio:
        GEOSPATIAL_DIR.mkdir(parents=True, exist_ok=True)
    if coalesce:
        frame = frame.coalesce(coalesce)
    frame.write.mode("overwrite").parquet(geospatial_path(name, use_minio))


def write_summary(summary: dict, use_minio: bool = True) -> Path:
    GEOSPATIAL_DIR.mkdir(parents=True, exist_ok=True)
    local_path = GEOSPATIAL_DIR / "geospatial_summary.json"
    local_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    if use_minio:
        minio_client().fput_object(
            PROCESSED_BUCKET,
            f"{GEOSPATIAL_PREFIX}/geospatial_summary.json",
            str(local_path),
            content_type="application/json",
        )
    return local_path


def upload_json(payload: dict, object_name: str, use_minio: bool = True) -> Path:
    GEOSPATIAL_DIR.mkdir(parents=True, exist_ok=True)
    local_path = GEOSPATIAL_DIR / object_name
    local_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if use_minio:
        minio_client().fput_object(
            PROCESSED_BUCKET,
            f"{GEOSPATIAL_PREFIX}/{object_name}",
            str(local_path),
            content_type="application/json",
        )
    return local_path


def read_json(object_name: str, use_minio: bool = True) -> dict:
    if not use_minio:
        return json.loads((GEOSPATIAL_DIR / object_name).read_text(encoding="utf-8"))
    response = minio_client().get_object(
        PROCESSED_BUCKET, f"{GEOSPATIAL_PREFIX}/{object_name}"
    )
    try:
        return json.loads(response.read().decode("utf-8"))
    finally:
        response.close()
        response.release_conn()
