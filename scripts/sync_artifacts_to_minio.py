#!/usr/bin/env python
"""Upload local datasets/artifacts/pipeline components to MinIO (S3).

This makes MinIO the artifact store for the demo:
- datasets/generated/*.csv
- artifacts/curated/* (features, zones, routes)
- artifacts/model/* (model + schema/metrics)
- pipeline/config + manifests
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import boto3
from botocore.config import Config


ROOT = Path(__file__).resolve().parents[1]


def client(endpoint: str, access_key: str, secret_key: str, region: str):
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=region,
        use_ssl=endpoint.startswith("https://"),
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def ensure_bucket(s3, bucket: str) -> None:
    try:
        s3.head_bucket(Bucket=bucket)
        return
    except Exception:
        pass
    try:
        s3.create_bucket(Bucket=bucket)
    except Exception:
        s3.head_bucket(Bucket=bucket)


def ct(path: Path) -> str:
    suf = path.suffix.lower()
    return {
        ".json": "application/json",
        ".csv": "text/csv",
        ".parquet": "application/octet-stream",
        ".joblib": "application/octet-stream",
        ".yaml": "text/yaml",
        ".yml": "text/yaml",
        ".md": "text/plain",
        ".txt": "text/plain",
    }.get(suf, "application/octet-stream")


def upload_file(s3, bucket: str, local: Path, key: str) -> None:
    s3.put_object(Bucket=bucket, Key=key, Body=local.read_bytes(), ContentType=ct(local))
    print(f"uploaded s3://{bucket}/{key}")


def upload_tree(s3, bucket: str, local_dir: Path, prefix: str) -> int:
    n = 0
    if not local_dir.exists():
        return 0
    for p in sorted(local_dir.rglob("*")):
        if p.is_file():
            key = f"{prefix}/{p.relative_to(local_dir).as_posix()}"
            upload_file(s3, bucket, p, key)
            n += 1
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--endpoint", default=os.getenv("S3_ENDPOINT", "http://localhost:9000"))
    ap.add_argument("--bucket", default=os.getenv("S3_BUCKET", "lastmile"))
    ap.add_argument("--access-key", default=os.getenv("S3_ACCESS_KEY", os.getenv("MINIO_ROOT_USER", "minioadmin")))
    ap.add_argument("--secret-key", default=os.getenv("S3_SECRET_KEY", os.getenv("MINIO_ROOT_PASSWORD", "minioadmin")))
    ap.add_argument("--region", default=os.getenv("S3_REGION", "us-east-1"))
    args = ap.parse_args()

    s3 = client(args.endpoint, args.access_key, args.secret_key, args.region)
    ensure_bucket(s3, args.bucket)
    print(f"bucket ok: {args.bucket}")

    total = 0
    total += upload_tree(s3, args.bucket, ROOT / "data" / "generated", "datasets/generated")
    total += upload_tree(s3, args.bucket, ROOT / "data" / "artifacts" / "curated", "artifacts/curated")
    total += upload_tree(s3, args.bucket, ROOT / "data" / "artifacts" / "model", "artifacts/model")
    total += upload_tree(s3, args.bucket, ROOT / "config", "pipeline/config")

    manifest = ROOT / "data" / "artifacts" / "generation_manifest.json"
    if manifest.exists():
        upload_file(s3, args.bucket, manifest, "pipeline/generation_manifest.json")
        total += 1

    print(f"SYNC_OK files={total}")


if __name__ == "__main__":
    main()
