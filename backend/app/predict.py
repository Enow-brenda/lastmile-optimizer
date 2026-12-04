"""FastAPI service for GBT delivery-failure prediction.

Input features (in this order):
  store_drop_distance_km,
  zone_attempt_count,
  zone_primary_attempts,
  cell_area_km2,
  zone_attempt_density_per_km2,
  zone_primary_density_per_km2,
  route_stop_count,
  route_planned_distance_km,
  route_planned_duration_min,
  is_synthetic

Endpoints:
  GET  /health            service and model status
  GET  /predict           prediction from query parameters
  POST /predict           prediction from JSON body
  GET  /history           recent predictions stored in MongoDB

Response fields:
  probability_failure : float (0-1)
  risk_band           : str   ("Low", "Medium", "High")
"""
from __future__ import annotations

import os
import sys
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pyspark.ml.classification import GBTClassificationModel
from pyspark.sql import SparkSession

from app.demo import router as demo_router

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL_PATH = ROOT / "ml" / "models" / "gbt_phase5"
MODEL_PATH = Path(os.getenv("MODEL_PATH", str(DEFAULT_MODEL_PATH)))

FEATURE_NAMES = [
    "store_drop_distance_km",
    "zone_attempt_count",
    "zone_primary_attempts",
    "cell_area_km2",
    "zone_attempt_density_per_km2",
    "zone_primary_density_per_km2",
    "route_stop_count",
    "route_planned_distance_km",
    "route_planned_duration_min",
    "is_synthetic",
]

_spark: SparkSession | None = None
_model: GBTClassificationModel | None = None
_mongo_client = None


def _configure_windows_hadoop() -> None:
    """Expose the bundled winutils/hadoop.dll so Spark can read local files on Windows."""
    if os.name != "nt":
        return
    hadoop_home = ROOT / ".hadoop"
    if hadoop_home.exists():
        os.environ.setdefault("HADOOP_HOME", str(hadoop_home))
        bin_path = str(hadoop_home / "bin")
        if bin_path not in os.environ.get("PATH", ""):
            os.environ["PATH"] = bin_path + os.pathsep + os.environ.get("PATH", "")


def _configure_python_worker() -> None:
    """Pin Spark's Python workers to this interpreter (fixes Windows worker timeouts)."""
    python = sys.executable
    os.environ.setdefault("PYSPARK_PYTHON", python)
    os.environ.setdefault("PYSPARK_DRIVER_PYTHON", python)


def get_spark() -> SparkSession:
    """Create (once) a plain Spark session; no Sedona needed for inference."""
    global _spark
    if _spark is None:
        _configure_windows_hadoop()
        _configure_python_worker()
        _spark = (
            SparkSession.builder.master(os.getenv("SPARK_MASTER", "local[1]"))
            .appName("gbt-predictor")
            .config("spark.ui.enabled", "false")
            .config("spark.sql.shuffle.partitions", "1")
            .config("spark.pyspark.python", sys.executable)
            .config("spark.pyspark.driver.python", sys.executable)
            .getOrCreate()
        )
        _spark.sparkContext.setLogLevel("ERROR")
    return _spark


def get_model() -> GBTClassificationModel:
    global _model
    if _model is None:
        if not MODEL_PATH.exists():
            raise RuntimeError(f"Model not found at {MODEL_PATH}")
        _model = GBTClassificationModel.load(str(MODEL_PATH))
    return _model


def get_mongo_db():
    """Return the application database, or None when MongoDB is unavailable."""
    global _mongo_client
    uri = os.getenv("MONGO_URI")
    if not uri:
        return None
    if _mongo_client is None:
        try:
            from pymongo import MongoClient

            _mongo_client = MongoClient(uri, serverSelectionTimeoutMS=1500)
            _mongo_client.admin.command("ping")
        except Exception as exc:  # noqa: BLE001
            print(f"[mongo] unavailable, skipping history: {exc}")
            _mongo_client = None
            return None
    return _mongo_client[os.getenv("MONGO_DB", "lastmile")]


def get_mongo_collection():
    """Return the predictions collection, or None when MongoDB is unavailable."""
    db = get_mongo_db()
    return db["predictions"] if db is not None else None


def _store_prediction(features: dict, result: dict, context: dict | None = None) -> None:
    collection = get_mongo_collection()
    if collection is None:
        return
    document = {
        "features": features,
        "probability_failure": result["probability_failure"],
        "risk_band": result["risk_band"],
        "created_at": datetime.now(timezone.utc),
    }
    if context:
        for key in ("agent_id", "delivery_id", "order_id", "route_id", "zone_id"):
            if context.get(key) is not None:
                document[key] = context[key]
    try:
        collection.insert_one(document)
    except Exception as exc:  # noqa: BLE001
        print(f"[mongo] write skipped: {exc}")


def _predict(features: dict, context: dict | None = None) -> dict:
    values = [float(features[name]) for name in FEATURE_NAMES]
    try:
        spark = get_spark()
        model = get_model()
        # Score directly on the JVM. This avoids Spark Python workers (slow/flaky
        # on Windows) and is sufficient for single-row scoring.
        gateway = spark._sc._gateway
        java_array = gateway.new_array(gateway.jvm.double, len(values))
        for index, value in enumerate(values):
            java_array[index] = value
        java_vector = spark._jvm.org.apache.spark.ml.linalg.Vectors.dense(java_array)
        prob_vector = model._java_obj.predictProbability(java_vector)
        probs = [float(prob_vector.apply(i)) for i in range(prob_vector.size())]
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"Prediction unavailable: {exc}") from exc

    probability_failure = probs[1] if len(probs) > 1 else probs[0]
    if probability_failure < 0.30:
        risk_band = "Low"
    elif probability_failure < 0.60:
        risk_band = "Medium"
    else:
        risk_band = "High"

    result = {
        "probability_failure": round(probability_failure, 4),
        "risk_band": risk_band,
    }
    _store_prediction(features, result, context)
    return result


def score_features(features: dict, context: dict | None = None) -> dict:
    """Public scoring helper used by the interactive demo endpoints."""
    return _predict(features, context)


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        get_spark()
        get_model()
        print(f"[startup] model loaded from {MODEL_PATH}")
    except Exception as exc:  # noqa: BLE001
        print(f"[startup] warm-up skipped: {exc}")
    yield


app = FastAPI(title="LastMile Predictor", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(demo_router)


class PredictInput(BaseModel):
    store_drop_distance_km: float
    zone_attempt_count: float
    zone_primary_attempts: float
    cell_area_km2: float
    zone_attempt_density_per_km2: float
    zone_primary_density_per_km2: float
    route_stop_count: float
    route_planned_distance_km: float
    route_planned_duration_min: float
    is_synthetic: float


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "model_path": str(MODEL_PATH),
        "model_loaded": _model is not None,
        "spark_ready": _spark is not None,
    }


@app.get("/predict")
def predict_get(
    store_drop_distance_km: float = Query(...),
    zone_attempt_count: float = Query(...),
    zone_primary_attempts: float = Query(...),
    cell_area_km2: float = Query(...),
    zone_attempt_density_per_km2: float = Query(...),
    zone_primary_density_per_km2: float = Query(...),
    route_stop_count: float = Query(...),
    route_planned_distance_km: float = Query(...),
    route_planned_duration_min: float = Query(...),
    is_synthetic: float = Query(...),
) -> dict:
    return _predict(
        {
            "store_drop_distance_km": store_drop_distance_km,
            "zone_attempt_count": zone_attempt_count,
            "zone_primary_attempts": zone_primary_attempts,
            "cell_area_km2": cell_area_km2,
            "zone_attempt_density_per_km2": zone_attempt_density_per_km2,
            "zone_primary_density_per_km2": zone_primary_density_per_km2,
            "route_stop_count": route_stop_count,
            "route_planned_distance_km": route_planned_distance_km,
            "route_planned_duration_min": route_planned_duration_min,
            "is_synthetic": is_synthetic,
        }
    )


@app.post("/predict")
def predict_post(payload: PredictInput) -> dict:
    return _predict(payload.model_dump())


@app.get("/history")
def history(limit: int = Query(20, ge=1, le=100)) -> dict:
    collection = get_mongo_collection()
    if collection is None:
        return {"available": False, "items": []}
    items = []
    for doc in collection.find().sort("created_at", -1).limit(limit):
        items.append(
            {
                "probability_failure": doc.get("probability_failure"),
                "risk_band": doc.get("risk_band"),
                "agent_id": doc.get("agent_id"),
                "delivery_id": doc.get("delivery_id"),
                "order_id": doc.get("order_id"),
                "route_id": doc.get("route_id"),
                "zone_id": doc.get("zone_id"),
                "created_at": doc.get("created_at").isoformat()
                if isinstance(doc.get("created_at"), datetime)
                else str(doc.get("created_at")),
            }
        )
    return {"available": True, "items": items}
