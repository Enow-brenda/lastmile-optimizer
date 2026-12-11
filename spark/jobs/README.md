# Spark / Sedona jobs

## Phase 4 — build features + geo artifacts (required)

This job is the course-required Spark + Sedona processing step.

**What Spark does**
- Reads `data/generated/*.csv` (attempts, routes, agents, deliveries, addresses)
- Joins to 1 row per attempt and computes no-leak, time-aware features
- Writes `features.parquet` (+ sample) used by the model and the /predict contract

**What Sedona does (geo)**
- Builds point geometry from lat/lon and snaps to a spatial grid to produce `zones.parquet` (heatmap)
- Builds route LineStrings (depot -> stops in stop order) and exports `routes_geo.json` ("reconstituer les tournées")

### Run locally (Windows, pyspark + sedona installed)

From the project root:

```powershell
python spark/jobs/build_features.py --input data/generated --out data/artifacts/curated
```

The script configures a local `SparkSession` and enables Sedona via `SedonaContext`.  
If Sedona jars are not cached, Spark will resolve them from the `spark.jars.packages` config
(see the package coords in the script). For an offline/cluster run use `spark-submit`:

```bash
spark-submit \
  --packages org.apache.sedona:sedona-spark-3.5_2.12:1.6.1,org.datasyslab:geotools-wrapper:1.6.1-28.2 \
  spark/jobs/build_features.py --input data/generated --out data/artifacts/curated
```

### Inputs (must exist)
`data/generated/attempts.csv, routes.csv, agents.csv, deliveries.csv, addresses.csv`  
(generate first with `python scripts/generate_data.py`, full run so gps/routes context is complete).

### Outputs
- `data/artifacts/curated/features.parquet`  (1 row per attempt, label=`failed`)
- `data/artifacts/curated/features_sample.csv`
- `data/artifacts/curated/zones.parquet`     (zone cells for heatmap)
- `data/artifacts/curated/routes_geo.json`   (route LineStrings)

### Notes
- No leakage: history features use only rows strictly before `attempt_ts` (Spark window, rowsBetween unboundedPreceding and -1). Banned cols (p, failure_reason/actor, delivery_time_min, global agent counters) are excluded.
- `routes_geo.json` is built from stop-sequence coordinates; when GPS is present it can be extended the same way.
