"""Phase 3 - clean the original Amazon delivery dataset.

Reads data and resources/amazon_delivery.csv, applies the documented cleaning
rules, and writes a standardised, typed deliveries table to data/generated/.

This stage does not drop rows. Invalid records are retained but flagged so that
later stages can decide whether to use them (for example, distance and GPS
generation require valid coordinates).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data and resources" / "amazon_delivery.csv"
OUT_DIR = ROOT / "data" / "generated"
OUT_DIR.mkdir(parents=True, exist_ok=True)

LAT_MIN, LAT_MAX = 6.0, 37.0
LON_MIN, LON_MAX = 68.0, 98.0
AGE_MIN, AGE_MAX = 18.0, 65.0
RATING_MIN, RATING_MAX = 1.0, 5.0
ZONE_GRID = 0.1


def haversine_km(lat1, lon1, lat2, lon2):
    radius = 6371.0
    p = np.pi / 180.0
    dlat = (lat2 - lat1) * p
    dlon = (lon2 - lon1) * p
    a = (
        np.sin(dlat / 2.0) ** 2
        + np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin(dlon / 2.0) ** 2
    )
    return 2.0 * radius * np.arcsin(np.sqrt(a))


def in_box(lat: pd.Series, lon: pd.Series) -> pd.Series:
    return (
        lat.between(LAT_MIN, LAT_MAX)
        & lon.between(LON_MIN, LON_MAX)
        & lat.notna()
        & lon.notna()
    )


def clean() -> pd.DataFrame:
    df = pd.read_csv(RAW)

    object_cols = df.select_dtypes(include="object").columns
    for col in object_cols:
        df[col] = df[col].astype("string").str.strip()
        df[col] = df[col].replace({"nan": pd.NA, "NaN": pd.NA, "None": pd.NA, "": pd.NA})

    df["Area"] = df["Area"].replace({"Metropolitian": "Metropolitan"})

    df["agent_age_invalid"] = (df["Agent_Age"] < AGE_MIN) | (df["Agent_Age"] > AGE_MAX)
    df["agent_rating_invalid"] = (
        df["Agent_Rating"].notna()
        & ((df["Agent_Rating"] < RATING_MIN) | (df["Agent_Rating"] > RATING_MAX))
    )
    df["agent_rating_missing"] = df["Agent_Rating"].isna()
    median_rating = float(df["Agent_Rating"].median())

    df["Agent_Age"] = df["Agent_Age"].clip(AGE_MIN, AGE_MAX)
    df["Agent_Rating"] = df["Agent_Rating"].clip(RATING_MIN, RATING_MAX).fillna(median_rating)

    df["weather_unknown"] = df["Weather"].isna()
    df["traffic_unknown"] = df["Traffic"].isna()
    df["Weather"] = df["Weather"].fillna("Unknown")
    df["Traffic"] = df["Traffic"].fillna("Unknown")

    store_valid = in_box(df["Store_Latitude"], df["Store_Longitude"])
    drop_valid = in_box(df["Drop_Latitude"], df["Drop_Longitude"])
    geo_valid = store_valid & drop_valid

    distance = haversine_km(
        df["Store_Latitude"], df["Store_Longitude"], df["Drop_Latitude"], df["Drop_Longitude"]
    )
    df["distance_km"] = distance.where(geo_valid, np.nan)

    zone_lat = (df["Drop_Latitude"] / ZONE_GRID).round()
    zone_lon = (df["Drop_Longitude"] / ZONE_GRID).round()
    zone = "Z" + zone_lat.astype("Int64").astype(str) + "_" + zone_lon.astype("Int64").astype(str)
    df["zone_id"] = zone.where(drop_valid, pd.NA)

    order_date = pd.to_datetime(df["Order_Date"], errors="coerce")
    order_time = pd.to_timedelta(df["Order_Time"].astype("string"), errors="coerce")
    pickup_time = pd.to_timedelta(df["Pickup_Time"].astype("string"), errors="coerce")

    order_dt = order_date + order_time
    pickup_dt = order_date + pickup_time
    order_dt = order_dt.fillna(pickup_dt - pd.Timedelta(minutes=10))
    overnight = pickup_dt < order_dt
    pickup_dt = pickup_dt.where(~overnight, pickup_dt + pd.Timedelta(days=1))
    delivery_dt = pickup_dt + pd.to_timedelta(df["Delivery_Time"], unit="m")

    out = pd.DataFrame(
        {
            "order_id": df["Order_ID"],
            "agent_age": df["Agent_Age"].astype(float),
            "agent_rating": df["Agent_Rating"].astype(float),
            "vehicle": df["Vehicle"],
            "weather": df["Weather"],
            "traffic": df["Traffic"],
            "area": df["Area"],
            "category": df["Category"],
            "store_lat": df["Store_Latitude"].astype(float),
            "store_lon": df["Store_Longitude"].astype(float),
            "drop_lat": df["Drop_Latitude"].astype(float),
            "drop_lon": df["Drop_Longitude"].astype(float),
            "order_datetime": order_dt,
            "pickup_datetime": pickup_dt,
            "delivery_datetime": delivery_dt,
            "delivery_minutes": df["Delivery_Time"].astype(int),
            "order_hour": order_dt.dt.hour.astype("Int64"),
            "day_of_week": order_dt.dt.dayofweek.astype("Int64"),
            "is_weekend": order_dt.dt.dayofweek.isin([5, 6]),
            "store_coord_valid": store_valid,
            "drop_coord_valid": drop_valid,
            "geo_valid": geo_valid,
            "agent_age_invalid": df["agent_age_invalid"],
            "agent_rating_invalid": df["agent_rating_invalid"],
            "agent_rating_missing": df["agent_rating_missing"],
            "weather_unknown": df["weather_unknown"],
            "traffic_unknown": df["traffic_unknown"],
            "distance_km": df["distance_km"].astype(float),
            "zone_id": df["zone_id"],
            "source": "original",
        }
    )

    report = {
        "input_rows": int(len(df)),
        "output_rows": int(len(out)),
        "geo_valid_rows": int(geo_valid.sum()),
        "invalid_store_coordinates": int((~store_valid).sum()),
        "invalid_drop_coordinates": int((~drop_valid).sum()),
        "agent_age_invalid_rows": int(df["agent_age_invalid"].sum()),
        "agent_rating_invalid_rows": int(df["agent_rating_invalid"].sum()),
        "agent_rating_missing_rows": int(df["agent_rating_missing"].sum()),
        "median_rating_used": median_rating,
        "weather_unknown_rows": int(df["weather_unknown"].sum()),
        "traffic_unknown_rows": int(df["traffic_unknown"].sum()),
        "distance_km": {
            "count": int(out["distance_km"].notna().sum()),
            "mean": round(float(out["distance_km"].mean()), 3),
            "median": round(float(out["distance_km"].median()), 3),
            "max": round(float(out["distance_km"].max()), 3),
        },
        "distinct_zones": int(out["zone_id"].nunique()),
        "date_range": [str(order_dt.min()), str(order_dt.max())],
    }
    return out, report


def main() -> None:
    cleaned, report = clean()
    cleaned.to_parquet(
        OUT_DIR / "deliveries_clean.parquet",
        index=False,
        coerce_timestamps="us",
        allow_truncated_timestamps=True,
    )
    cleaned.to_csv(OUT_DIR / "deliveries_clean.csv", index=False)
    (OUT_DIR / "cleaning_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("Cleaned deliveries:", cleaned.shape)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
