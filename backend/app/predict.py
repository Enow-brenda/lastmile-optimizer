"""FastAPI endpoint for GBT classification prediction.

Expected input JSON fields (in this order):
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

Returns JSON with:
  probability_failure : float  (0‑1)
  risk_band            : str   ("Low", "Medium", "High")
"""
from pathlib import Path
from fastapi import FastAPI, Query, HTTPException
from pydantic import BaseModel
from pyspark.ml.linalg import Vectors
from pyspark.ml.classification import GBTClassificationModel
from pyspark.sql import SparkSession, Row
from spark.utils.spark_session import build_spark

app = FastAPI(title="LastMile Predictor")

# ------------------------------------------------------------------
# Load model once at start‑up
# ------------------------------------------------------------------
_MODEL_PATH = Path(__file__).resolve().parents[2] / "ml" / "models" / "gbt_phase5"
_ spark = build_spark("gbt-predictor", master="local[1]", use_s3a=False)
_model = GBTClassificationModel.load(str(_MODEL_PATH))

# ------------------------------------------------------------------
# Pydantic model for the request body
# ------------------------------------------------------------------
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


@app.get("/predict")
def predict(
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
):
    """Return failure probability and risk band."""
    # Build a Spark Row with a dense vector of the 10 features
    features = Vectors.dense(
        [
            store_drop_distance_km,
            zone_attempt_count,
            zone_primary_attempts,
            cell_area_km2,
            zone_attempt_density_per_km2,
            zone_primary_density_per_km2,
            route_stop_count,
            route_planned_distance_km,
            route_planned_duration_min,
            is_synthetic,
        ]
    )
    row = Row(features=features)
    df = _spark.createDataFrame([row])
    pred_df = _model.transform(df)
    # The model adds a 'probability' column (vector) and a 'prediction' column (0/1)
    # We take the probability for class 1 (failure).  GBTClassificationModel
    # orders classes sorted by label; label 1 is the failure class because we
    # trained on delivery_failure=1.
    prob_vector = pred_df.select("probability").collect()[0][0]
    # prob_vector is of type double[]; element [1] is the probability for label 1
    # (if there are only two labels).  If the model has >2 labels, we grab the
    # second element safely.
    probability_failure = float(prob_vector[1]) if len(prob_vector) > 1 else float(prob_vector[0])

    # Map probability to a risk band
    if probability_failure < 0.30:
        risk_band = "Low"
    elif probability_failure < 0.60:
        risk_band = "Medium"
    else:
        risk_band = "High"

    return {
        "probability_failure": round(probability_failure, 4),
        "risk_band": risk_band,
    }
