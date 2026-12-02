#!/usr/bin/env python3
# scripts/run_phase5.py
import sys
from pathlib import Path

# Ensure the project root (parent of scripts/) is on the Python path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pathlib import Path
import json
from pyspark.sql import functions as F
from pyspark.ml.feature import VectorAssembler
from pyspark.ml.classification import GBTClassifier
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from spark.utils.spark_session import build_spark, read_processed, write_geospatial


def main():
    spark = build_spark("phase5-feature-engineering", master=None, use_s3a=False)
    try:
        # Load Phase 3/4 artifacts from MinIO or local
        attempts = read_processed(spark, "delivery_attempts", use_minio=False)
        gps      = read_processed(spark, "gps_traces",     use_minio=False)
        # We also need attempt_spatial_features built in Phase 4; read it
        # Read attempt_spatial_features parquet; use absolute Windows path to avoid URI issues
        attempt_spatial = spark.read.parquet(r"D:\Masters stuff\cloud computing and virtualisation\SN-Last Mile Optimizer\data\generated\geospatial\attempt_spatial_features.parquet")

        # Join delivery_failure label from attempts
        attempt_spatial_with_label = attempt_spatial.join(
            attempts.select("attempt_id", "delivery_failure"), "attempt_id", "left"
        )

        # Feature columns (pre‑departure only, no leakage).  These columns exist in
        # attempt_spatial_features after the zone_features join (see below).
        feature_cols = [
            "store_drop_distance_km",
            "zone_attempt_count",
            "zone_primary_attempts",
            "cell_area_km2",
            "zone_attempt_density_per_km2",
            "zone_primary_density_per_km2",
            "route_stop_count",
            "route_planned_distance_km",
            "route_planned_duration_min",
            "is_synthetic"
        ]

        assembler = VectorAssembler(inputCols=feature_cols, outputCol="features")
        labeled = assembler.transform(attempt_spatial_with_label).withColumn(
            "label", F.col("delivery_failure").cast("double")
        )

        # Split train/test (chronological split not enforced here for speed)
        train, test = labeled.randomSplit([0.8, 0.2], seed=42)

        # Train GBT
        gbt = GBTClassifier(labelCol="label", featuresCol="features", maxIter=20, maxDepth=5, seed=42)
        gbt_model = gbt.fit(train)

        # Evaluate
        predictions = gbt_model.transform(test)
        evaluator = BinaryClassificationEvaluator(labelCol="label", rawPredictionCol="rawPrediction", metricName="areaUnderPR")
        pr_auc = evaluator.evaluate(predictions)
        evaluator2 = BinaryClassificationEvaluator(labelCol="label", rawPredictionCol="rawPrediction", metricName="areaUnderROC")
        roc_auc = evaluator2.evaluate(predictions)

        # Persist metrics
        metrics = {"pr_auc": float(pr_auc), "roc_auc": float(roc_auc),
                   "trainRows": train.count(), "testRows": test.count()}
        (Path("ml/reports") / "metrics_5.json").parent.mkdir(parents=True, exist_ok=True)
        (Path("ml/reports") / "metrics_5.json").write_text(json.dumps(metrics, indent=2))

        # Save model (overwrite if already exists)
        model_path = Path("ml/models/gbt_phase5")
        model_path.parent.mkdir(parents=True, exist_ok=True)
        gbt_model.write().overwrite().save(str(model_path))

        # Persist training feature table (parquet) for future use
        train_parquet_path = Path("data/generated/geospatial/training_features.parquet")
        train.write.mode("overwrite").parquet(str(train_parquet_path))

        print(f"Training rows : {train.count()}")
        print(f"Test rows     : {test.count()}")
        print(f"PR-AUC        : {pr_auc:.3f}")
        print(f"ROC-AUC       : {roc_auc:.3f}")
        print(f"Model saved to {model_path}")
        print(f"Metrics written to {(Path('ml/reports') / 'metrics_5.json')}")
        print(f"Training features parquet written to {train_parquet_path}")
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
