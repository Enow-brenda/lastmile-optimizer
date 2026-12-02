"""Phase 3 - upload the original, synthetic and processed data to MinIO.

Raw data is stored exactly as generated (CSV) so it stays inspectable.
Processed data is stored as Parquet for efficient downstream reads.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from minio import Minio

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "data" / "generated"
RAW_ORIGINAL = ROOT / "data and resources" / "amazon_delivery.csv"
DICTIONARY = ROOT / "data" / "schemas" / "DATA_DICTIONARY.md"

load_dotenv(ROOT / ".env")

ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://localhost:9000")
BUCKET_RAW = os.getenv("MINIO_BUCKET_RAW", "raw")
BUCKET_PROCESSED = os.getenv("MINIO_BUCKET_PROCESSED", "processed")
BUCKET_MODELS = os.getenv("MINIO_BUCKET_MODELS", "models")

CONTENT_TYPES = {
    ".csv": "text/csv",
    ".parquet": "application/octet-stream",
    ".json": "application/json",
    ".md": "text/markdown",
}


def client() -> Minio:
    host = ENDPOINT.replace("http://", "").replace("https://", "")
    return Minio(
        host,
        access_key=os.getenv("MINIO_ROOT_USER", "minioadmin"),
        secret_key=os.getenv("MINIO_ROOT_PASSWORD", "minioadmin123"),
        secure=ENDPOINT.startswith("https://"),
    )


def uploads():
    return [
        (RAW_ORIGINAL, f"{BUCKET_RAW}/original/amazon_delivery.csv"),
        (GEN / "agents.csv", f"{BUCKET_RAW}/synthetic/agents.csv"),
        (GEN / "routes.csv", f"{BUCKET_RAW}/synthetic/routes.csv"),
        (GEN / "delivery_attempts.csv", f"{BUCKET_RAW}/synthetic/delivery_attempts.csv"),
        (GEN / "gps_traces.csv", f"{BUCKET_RAW}/synthetic/gps_traces.csv"),
        (DICTIONARY, f"{BUCKET_RAW}/schemas/DATA_DICTIONARY.md"),
        (GEN / "manifest.json", f"{BUCKET_RAW}/manifests/manifest.json"),
        (GEN / "cleaning_report.json", f"{BUCKET_RAW}/manifests/cleaning_report.json"),
        (GEN / "validation_report.json", f"{BUCKET_RAW}/manifests/validation_report.json"),
        (GEN / "deliveries_clean.parquet", f"{BUCKET_PROCESSED}/deliveries_clean.parquet"),
        (GEN / "agents.parquet", f"{BUCKET_PROCESSED}/agents.parquet"),
        (GEN / "routes.parquet", f"{BUCKET_PROCESSED}/routes.parquet"),
        (GEN / "delivery_attempts.parquet", f"{BUCKET_PROCESSED}/delivery_attempts.parquet"),
        (GEN / "gps_traces.parquet", f"{BUCKET_PROCESSED}/gps_traces.parquet"),
    ]


def main() -> None:
    minio = client()
    for bucket in (BUCKET_RAW, BUCKET_PROCESSED, BUCKET_MODELS):
        if not minio.bucket_exists(bucket):
            minio.make_bucket(bucket)
            print(f"created bucket {bucket}")

    total = 0
    for local, remote in uploads():
        if not local.exists():
            raise FileNotFoundError(f"missing local file: {local}")
        bucket, _, object_name = remote.partition("/")
        size = local.stat().st_size
        suffix = local.suffix.lower()
        minio.fput_object(
            bucket,
            object_name,
            str(local),
            content_type=CONTENT_TYPES.get(suffix, "application/octet-stream"),
        )
        total += size
        print(f"uploaded {remote} ({size / 1e6:.2f} MB)")

    print(f"\n{len(uploads())} objects uploaded, {total / 1e6:.2f} MB total")

    print("\nRemote object inventory:")
    for bucket in (BUCKET_RAW, BUCKET_PROCESSED):
        for obj in minio.list_objects(bucket, recursive=True):
            print(f"  {bucket}/{obj.object_name}  {obj.size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
