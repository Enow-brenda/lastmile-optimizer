from __future__ import annotations

import io
import json
import os
from pathlib import Path
from typing import Any, Optional

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


class ArtifactStore:
    """Read/write artifacts from local disk or MinIO/S3.

    MinIO mode makes the object store the source of truth for datasets, curated
    features, model artifacts, and pipeline components. Local paths are used as
    fallback for dev when ARTIFACT_STORE=local.
    """

    def __init__(self) -> None:
        self.mode = os.getenv("ARTIFACT_STORE", "local").lower()  # local | minio
        self.bucket = os.getenv("S3_BUCKET", "lastmile")
        self.endpoint = os.getenv("S3_ENDPOINT", "http://localhost:9000")
        self.access_key = os.getenv("S3_ACCESS_KEY", os.getenv("MINIO_ROOT_USER", "minioadmin"))
        self.secret_key = os.getenv("S3_SECRET_KEY", os.getenv("MINIO_ROOT_PASSWORD", "minioadmin"))
        self.region = os.getenv("S3_REGION", "us-east-1")
        self.use_ssl = os.getenv("S3_USE_SSL", "false").lower() == "true"
        self.prefix = os.getenv("S3_PREFIX", "").strip("/")
        self._s3 = None

    @property
    def enabled(self) -> bool:
        return self.mode == "minio"

    def _client(self):
        if self._s3 is None:
            import boto3
            from botocore.config import Config

            self._s3 = boto3.client(
                "s3",
                endpoint_url=self.endpoint,
                aws_access_key_id=self.access_key,
                aws_secret_access_key=self.secret_key,
                region_name=self.region,
                use_ssl=self.use_ssl,
                config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
            )
        return self._s3

    def _key(self, key: str) -> str:
        key = key.lstrip("/")
        return f"{self.prefix}/{key}" if self.prefix else key

    def health(self) -> dict[str, Any]:
        info: dict[str, Any] = {"mode": self.mode, "bucket": self.bucket, "endpoint": self.endpoint}
        if not self.enabled:
            info["ok"] = True
            return info
        try:
            self._client().head_bucket(Bucket=self.bucket)
            info["ok"] = True
        except Exception as e:
            info["ok"] = False
            info["error"] = str(e)
        return info

    def ensure_bucket(self) -> None:
        if not self.enabled:
            return
        c = self._client()
        try:
            c.head_bucket(Bucket=self.bucket)
        except Exception:
            try:
                c.create_bucket(Bucket=self.bucket)
            except Exception:
                # bucket may already exist / race
                c.head_bucket(Bucket=self.bucket)

    def exists(self, key: str, local_path: Optional[Path] = None) -> bool:
        if self.enabled:
            try:
                self._client().head_object(Bucket=self.bucket, Key=self._key(key))
                return True
            except Exception:
                return local_path.exists() if local_path else False
        return local_path.exists() if local_path else False

    def read_bytes(self, key: str, local_path: Optional[Path] = None) -> bytes:
        if self.enabled:
            try:
                obj = self._client().get_object(Bucket=self.bucket, Key=self._key(key))
                return obj["Body"].read()
            except Exception:
                if local_path and local_path.exists():
                    return local_path.read_bytes()
                raise
        if local_path and local_path.exists():
            return local_path.read_bytes()
        raise FileNotFoundError(f"Artifact not found: {local_path or key}")

    def read_text(self, key: str, local_path: Optional[Path] = None, encoding: str = "utf-8") -> str:
        return self.read_bytes(key, local_path).decode(encoding)

    def read_json(self, key: str, local_path: Optional[Path] = None) -> Any:
        return json.loads(self.read_text(key, local_path))

    def read_csv(self, key: str, local_path: Optional[Path] = None, **kwargs) -> pd.DataFrame:
        data = self.read_bytes(key, local_path)
        return pd.read_csv(io.BytesIO(data), **kwargs)

    def read_parquet(self, key: str, local_path: Optional[Path] = None, **kwargs) -> pd.DataFrame:
        # Spark may write parquet as a directory/prefix (part files) in MinIO; handle both.
        if self.enabled:
            try:
                c = self._client(); b = self.bucket
                prefix = key.rstrip('/') + '/'
                resp = c.list_objects_v2(Bucket=b, Prefix=prefix, MaxKeys=1)
                if resp.get('KeyCount', 0) > 0:
                    import tempfile, shutil
                    tmp = Path(tempfile.mkdtemp(prefix='lmo_parquet_'))
                    try:
                        paginator = c.get_paginator('list_objects_v2')
                        for pg in paginator.paginate(Bucket=b, Prefix=prefix):
                            for obj in pg.get('Contents', []):
                                k = obj['Key']
                                rel = k[len(prefix):]
                                if not rel or rel.endswith('/'):
                                    continue
                                dest = tmp / rel
                                dest.parent.mkdir(parents=True, exist_ok=True)
                                c.download_file(b, k, str(dest))
                        return pd.read_parquet(tmp, **kwargs)
                    finally:
                        shutil.rmtree(tmp, ignore_errors=True)
            except Exception:
                pass
            try:
                data = self.read_bytes(key, local_path=None)
                return pd.read_parquet(io.BytesIO(data), **kwargs)
            except Exception:
                if local_path and local_path.exists():
                    return pd.read_parquet(local_path, **kwargs)
                raise
        if local_path and local_path.exists():
            return pd.read_parquet(local_path, **kwargs)
        raise FileNotFoundError(f"Missing artifact: {key} ({local_path})")

    def write_bytes(self, key: str, data: bytes, local_path: Optional[Path] = None, content_type: str = "application/octet-stream") -> str:
        if local_path:
            local_path.parent.mkdir(parents=True, exist_ok=True)
            local_path.write_bytes(data)
        if self.enabled:
            self._client().put_object(Bucket=self.bucket, Key=self._key(key), Body=data, ContentType=content_type)
            return f"s3://{self.bucket}/{self._key(key)}"
        return str(local_path) if local_path else key

    def upload_file(self, local_path: Path, key: str, content_type: Optional[str] = None) -> str:
        data = local_path.read_bytes()
        ct = content_type or "application/octet-stream"
        if local_path.suffix.lower() == ".json":
            ct = "application/json"
        elif local_path.suffix.lower() == ".csv":
            ct = "text/csv"
        elif local_path.suffix.lower() in {".parquet", ".joblib"}:
            ct = "application/octet-stream"
        elif local_path.suffix.lower() in {".md", ".txt"}:
            ct = "text/plain"
        return self.write_bytes(key, data, local_path=None, content_type=ct)

    def read_joblib(self, key: str, local_path: Optional[Path] = None):
        import joblib
        # compatibility: models pickled when class was defined in __main__
        try:
            import __main__ as _main
            from api.model_scorer import SparkGBTNativeModel as _SG
            if not hasattr(_main, "SparkGBTNativeModel"):
                setattr(_main, "SparkGBTNativeModel", _SG)
        except Exception:
            pass

        if self.enabled:
            try:
                data = self.read_bytes(key, local_path=None)
                return joblib.load(io.BytesIO(data))
            except Exception:
                if local_path and local_path.exists():
                    return joblib.load(local_path)
                raise
        if local_path and local_path.exists():
            return joblib.load(local_path)
        raise FileNotFoundError(f"Artifact not found: {local_path or key}")


store = ArtifactStore()
