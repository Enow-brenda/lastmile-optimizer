# LastMile Optimizer - Data Dictionary and Lineage

This document records every dataset used or produced in Phase 3, its columns and
types, its origin (original, derived or synthetic), and the cleaning and
generation rules applied.

## 1. Data lineage

```
data and resources/amazon_delivery.csv        (original, 43,739 rows)
        |
        |  scripts/clean_data.py
        v
data/generated/deliveries_clean.parquet       (cleaned, all rows flagged)
        |
        |  scripts/generate_synthetic.py
        v
agents, routes, delivery_attempts, gps_traces (synthetic complementary layer)
        |
        |  scripts/validate_data.py
        v
data/generated/validation_report.json         (41 checks)
        |
        |  scripts/upload_to_minio.py
        v
MinIO: raw/original, raw/synthetic, processed, raw/manifests
```

Original data is never modified. Synthetic records carry `is_synthetic = 1`.
Outcomes are documented as an experimental demonstration, not real-world proof.

## 2. Original dataset (`amazon_delivery.csv`)

| Column | Type | Notes |
| --- | --- | --- |
| Order_ID | string | Unique order identifier |
| Agent_Age | integer | 15-50 in source; values below 18 flagged |
| Agent_Rating | float | 1.0-6.0 in source; 54 missing; values above 5 flagged |
| Store_Latitude | float | Some coordinates invalid (including 3,505 at 0,0) |
| Store_Longitude | float | Some coordinates invalid |
| Drop_Latitude | float | Some coordinates invalid |
| Drop_Longitude | float | Some coordinates invalid |
| Order_Date | date | 2022-02-11 to 2022-04-06 |
| Order_Time | time | 91 records have no value |
| Pickup_Time | time | Always present; may roll past midnight |
| Weather | category | Sunny, Stormy, Sandstorms, Cloudy, Fog, Windy; 91 missing |
| Traffic | category | Low, Medium, High, Jam; 91 stored as the text "NaN" |
| Vehicle | category | motorcycle, scooter, van, bicycle |
| Area | category | Urban, Metropolitian (sic), Semi-Urban, Other |
| Delivery_Time | integer | Minutes; only known after delivery; never used as a feature |
| Category | category | 16 product categories |

## 3. Cleaning rules (`scripts/clean_data.py`)

| Rule | Action |
| --- | --- |
| Whitespace | Trim leading/trailing spaces in all text fields |
| Literal "NaN" | Map to missing in Weather and Traffic |
| Missing Weather / Traffic | Set to `Unknown` |
| Area spelling | Map `Metropolitian` to `Metropolitan` |
| Agent_rating out of range | Flag, then clip to [1, 5] |
| Agent_rating missing | Flag, then impute the median (4.7) |
| Agent_age out of range | Flag, then clip to [18, 65] |
| Store/Drop coordinates | Valid if latitude in [6, 37] and longitude in [68, 98] |
| Distance | Haversine store-to-drop, only where both coordinates are valid |
| Zone | Drop coordinates rounded to a 0.1 degree grid (`Z<lat>_<lon>`) |
| Datetimes | Combine date and time; add one day when pickup is after midnight |
| Rows | None dropped; invalid records are kept but flagged |

Result: 43,739 rows retained, 40,046 with valid geography.

## 4. Output tables

### 4.1 `deliveries_clean` (original, cleaned)

| Column | Type | Origin |
| --- | --- | --- |
| order_id | string | original |
| agent_age | float | cleaned original |
| agent_rating | float | cleaned original |
| vehicle | string | original |
| weather | string | cleaned original |
| traffic | string | cleaned original |
| area | string | cleaned original |
| category | string | original |
| store_lat / store_lon | float | original |
| drop_lat / drop_lon | float | original |
| order_datetime / pickup_datetime / delivery_datetime | datetime | derived |
| delivery_minutes | integer | original Delivery_Time (excluded from features) |
| order_hour, day_of_week, is_weekend | integer/bool | derived |
| store_coord_valid, drop_coord_valid, geo_valid | bool | derived |
| agent_age_invalid, agent_rating_invalid, agent_rating_missing | bool | derived |
| weather_unknown, traffic_unknown | bool | derived |
| distance_km | float | derived (valid geography only) |
| zone_id | string | derived |
| source | string | constant `original` |

### 4.2 `agents` (synthetic identity, derived attributes)

| Column | Type | Origin |
| --- | --- | --- |
| agent_id | string | synthetic, one per unique (age, rating, vehicle) combination |
| agent_age | float | original |
| agent_rating | float | original (cleaned) |
| vehicle | string | original |
| experience_years | float | synthetic, from age with controlled randomness |
| is_synthetic | integer | constant 1 |

1,017 agents. Agent identity is synthesised because the source has no driver ID;
the attributes are real combinations observed in the data.

### 4.3 `delivery_attempts` (synthetic outcomes)

| Column | Type | Origin |
| --- | --- | --- |
| attempt_id | string | synthetic |
| order_id | string | original reference |
| agent_id | string | synthetic reference to agents |
| attempt_number | integer | 1 primary, 2 reattempt |
| attempt_datetime | datetime | derived from pickup time |
| delivery_minutes | integer | primary from original, retry resampled |
| delivery_failure | integer | 0 success, 1 failure (synthetic target) |
| failure_reason | string | synthetic, set only for failures |
| route_id | string | synthetic, null when geography is invalid |
| store_lat / store_lon / drop_lat / drop_lon | float | original |
| distance_km | float | derived |
| zone_id | string | derived |
| geo_valid | bool | derived |
| is_synthetic | integer | constant 1 |

46,383 attempts: 43,739 primary attempts plus 2,644 reattempts (35% of failures).

Outcome generation: a logistic model combines traffic, weather, area, agent
rating, agent age, vehicle, distance, order hour, category and a latent
per-zone difficulty, then adds random noise. The intercept is calibrated for a
17% primary failure rate (observed 17.03%). Reattempts are calibrated at 12%.
Delivery time and all post-departure information are excluded. This is an
experimental demonstration.

### 4.4 `routes` (synthetic)

| Column | Type | Origin |
| --- | --- | --- |
| route_id | string | synthetic, one per agent per day |
| agent_id | string | reference |
| route_date | date | derived |
| stop_count | integer | number of attempts on the route |
| planned_distance_km | float | sum of store-to-drop haversine |
| planned_duration_min | float | sum of attempt durations |
| actual_distance_km | float | sum of generated GPS leg distances |
| actual_duration_min | float | sum of attempt durations |
| is_synthetic | integer | constant 1 |

17,545 routes.

### 4.5 `gps_traces` (synthetic)

| Column | Type | Origin |
| --- | --- | --- |
| gps_id | integer | sequential |
| route_id | string | reference |
| attempt_id | string | reference |
| agent_id | string | reference |
| sequence_number | integer | 1..n within an attempt |
| latitude / longitude | float | generated path |
| timestamp | datetime | generated, monotonic within an attempt |
| speed_kmh | float | derived from consecutive points, capped at 120 |
| is_synthetic | integer | constant 1 |

1,030,497 points across 42,583 geo-valid attempts. Paths interpolate from store
to drop with a controlled curve, small position noise and monotonic timestamps.
First and last points coincide with the store and drop.

## 5. Validation (`scripts/validate_data.py`)

41 checks covering row counts, uniqueness, referential integrity, label
structure, reattempt logic, coordinate ranges, route consistency, GPS coverage,
sequence and timestamp monotonicity, start/end alignment and class balance.
Result: 41/41 passed. Full results in `data/generated/validation_report.json`.

## 6. Spark compatibility

Parquet timestamps are written with `coerce_timestamps="us"` and
`allow_truncated_timestamps=True`. Pandas otherwise writes nanosecond
timestamps, which Spark 3.5 rejects with
`Illegal Parquet type: INT64 (TIMESTAMP(NANOS,false))`.

`scripts/spark_read_check.py` reads every processed table locally, and with
`--minio` reads the same tables from `s3a://processed/<table>.parquet`. On
Windows the S3A mode needs Hadoop winutils: run `scripts/setup_winutils.ps1`
and set `HADOOP_HOME` and `PATH` as printed. The Linux Spark containers used
from Phase 4 do not need this step.

## 7. MinIO layout

```
raw/original/amazon_delivery.csv
raw/synthetic/agents.csv
raw/synthetic/routes.csv
raw/synthetic/delivery_attempts.csv
raw/synthetic/gps_traces.csv
raw/schemas/DATA_DICTIONARY.md
raw/manifests/manifest.json
raw/manifests/cleaning_report.json
raw/manifests/validation_report.json
processed/deliveries_clean.parquet
processed/agents.parquet
processed/routes.parquet
processed/delivery_attempts.parquet
processed/gps_traces.parquet
```
