"""Verify that the Phase 2 infrastructure (MinIO + MongoDB) is reachable and usable."""

from __future__ import annotations

import io
import os
import sys

from dotenv import load_dotenv
from minio import Minio
from pymongo import MongoClient

load_dotenv()


def env(name: str, default: str) -> str:
    value = os.getenv(name, default)
    return value if value is not None else default


def check_minio() -> bool:
    endpoint = env("MINIO_ENDPOINT", "http://localhost:9000")
    host = endpoint.replace("http://", "").replace("https://", "")
    secure = endpoint.startswith("https://")
    client = Minio(
        host,
        access_key=env("MINIO_ROOT_USER", "minioadmin"),
        secret_key=env("MINIO_ROOT_PASSWORD", "minioadmin123"),
        secure=secure,
    )

    required = {
        env("MINIO_BUCKET_RAW", "raw"),
        env("MINIO_BUCKET_PROCESSED", "processed"),
        env("MINIO_BUCKET_MODELS", "models"),
    }
    buckets = {b.name for b in client.list_buckets()}
    missing = required - buckets
    print(f"[minio] buckets found: {sorted(buckets)}")
    if missing:
        print(f"[minio] FAIL missing buckets: {sorted(missing)}")
        return False

    probe_bucket = env("MINIO_BUCKET_RAW", "raw")
    object_name = "_healthcheck/probe.txt"
    payload = b"lastmile phase2 healthcheck"
    client.put_object(
        probe_bucket, object_name, io.BytesIO(payload), length=len(payload)
    )
    data = client.get_object(probe_bucket, object_name).read()
    client.remove_object(probe_bucket, object_name)
    if data != payload:
        print("[minio] FAIL probe object round-trip mismatch")
        return False
    print("[minio] PASS read/write probe object")
    return True


def check_mongo() -> bool:
    uri = env(
        "MONGO_URI",
        "mongodb://lastmile:lastmile123@localhost:27018/?authSource=admin",
    )
    client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    db = client[env("MONGO_DB", "lastmile")]
    collection = db["_healthcheck"]
    inserted = collection.insert_one({"phase": 2, "status": "ok"}).inserted_id
    found = collection.find_one({"_id": inserted})
    collection.delete_one({"_id": inserted})
    client.close()
    if not found:
        print("[mongo] FAIL probe document round-trip failed")
        return False
    print(f"[mongo] PASS connected, databases usable, probe {inserted} written/read/deleted")
    return True


def main() -> int:
    results = {"minio": False, "mongo": False}
    try:
        results["minio"] = check_minio()
    except Exception as exc:  # noqa: BLE001
        print(f"[minio] FAIL {type(exc).__name__}: {exc}")
    try:
        results["mongo"] = check_mongo()
    except Exception as exc:  # noqa: BLE001
        print(f"[mongo] FAIL {type(exc).__name__}: {exc}")

    print("\n=== Phase 2 infrastructure verification ===")
    for name, ok in results.items():
        print(f"{name:8} {'PASS' if ok else 'FAIL'}")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
