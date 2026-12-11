#!/usr/bin/env python
"""Train failure-risk model for LastMile Optimizer (Phase 5).

- time-based split (train/val/test) to avoid leakage
- smoothed target encoding for high-cardinality IDs (train-only)
- compares regularized HGBT vs LogisticRegression, selects best on val (PR-AUC)
- isotonic calibration on val for reliable probabilities
- reports cost-aware threshold + top-k capacity policy

Usage:
  python scripts/train_model.py \
    --features data/artifacts/curated/features.parquet \
    --out data/artifacts/model \
    --cost-config config/cost_config.yaml
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import yaml
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    precision_recall_fscore_support,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

RANDOM_STATE = 42

DROP_COLS = {
    "attempt_id",
    "order_id",
    "attempt_ts",
    "attempt_date",
    "route_id",
    "route_start_ts",
    "failed",
}

# Low/medium cardinality categoricals.
CAT_COLS = [
    "city",
    "area",
    "weather",
    "traffic",
    "primary_vehicle",
    "category",
    "delivery_area",
    "address_type",
    "access_constraint",
    "landmark_clarity",
    "address_difficulty",
]

# High-cardinality IDs: target-encoded (train-only) as numeric features.
TE_COLS = ["agent_id", "address_id"]


def load_cost_config(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cost_fail = float(cfg["cost_fail"])
    cost_prevent = float(cfg["cost_prevent"])
    tau = float(cfg.get("tau", cost_prevent / cost_fail))
    return {"cost_fail": cost_fail, "cost_prevent": cost_prevent, "tau": tau}


def time_split_3(df: pd.DataFrame, ts_col: str = "attempt_ts", train_frac=0.7, val_frac=0.15):
    df = df.sort_values(ts_col).reset_index(drop=True)
    n = len(df)
    i_train = int(n * train_frac)
    i_val = int(n * (train_frac + val_frac))
    cut_train = df.loc[i_train, ts_col]
    cut_val = df.loc[i_val, ts_col]
    train = df[df[ts_col] < cut_train].copy()
    val = df[(df[ts_col] >= cut_train) & (df[ts_col] < cut_val)].copy()
    test = df[df[ts_col] >= cut_val].copy()
    if min(len(train), len(val), len(test)) == 0:
        train = df.iloc[:i_train].copy()
        val = df.iloc[i_train:i_val].copy()
        test = df.iloc[i_val:].copy()
        cut_train = df.loc[i_train, ts_col]
        cut_val = df.loc[min(i_val, n - 1), ts_col]
    return train, val, test, cut_train, cut_val


def add_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "attempt_number" in out.columns:
        out["is_reattempt"] = (pd.to_numeric(out["attempt_number"], errors="coerce").fillna(1) > 1).astype(int)
    if {"delivery_distance_km", "n_stops"}.issubset(out.columns):
        denom = pd.to_numeric(out["n_stops"], errors="coerce").replace(0, np.nan)
        dist = pd.to_numeric(out["delivery_distance_km"], errors="coerce")
        out["distance_per_stop"] = (dist / denom).fillna(dist)
        out["stops_per_km"] = (pd.to_numeric(out["n_stops"], errors="coerce") / dist.replace(0, np.nan)).fillna(0.0)
    if "address_difficulty" in out.columns:
        out["high_difficulty"] = (out["address_difficulty"].astype(str).str.lower() == "high").astype(int)
    if {"mins_since_route_start", "n_stops"}.issubset(out.columns):
        denom = pd.to_numeric(out["n_stops"], errors="coerce").replace(0, np.nan)
        out["late_in_route"] = (pd.to_numeric(out["mins_since_route_start"], errors="coerce").fillna(0) / denom).fillna(0.0)
    if {"agent_prior_fail_rate", "address_prior_fail_rate"}.issubset(out.columns):
        apr = pd.to_numeric(out["agent_prior_fail_rate"], errors="coerce").fillna(0)
        dpr = pd.to_numeric(out["address_prior_fail_rate"], errors="coerce").fillna(0)
        out["combined_prior_risk"] = apr + dpr
        out["max_prior_risk"] = np.maximum(apr, dpr)
        if "is_reattempt" in out.columns:
            out["reattempt_addr_risk"] = out["is_reattempt"] * dpr
    if {"attempt_hour", "traffic"}.issubset(out.columns):
        hour = pd.to_numeric(out["attempt_hour"], errors="coerce").fillna(12)
        traf = out["traffic"].astype(str).str.lower()
        out["rush_hour"] = hour.isin([8, 9, 10, 17, 18, 19, 20]).astype(int)
        out["high_traffic_flag"] = traf.isin(["high", "very high", "jam", "heavy"]).astype(int)
        out["rush_x_traffic"] = out["rush_hour"] * out["high_traffic_flag"]
        out["night_hour"] = ((hour >= 20) | (hour <= 6)).astype(int)
    if "agent_rating_mean" in out.columns:
        out["low_agent_rating"] = (pd.to_numeric(out["agent_rating_mean"], errors="coerce").fillna(5) < 4.0).astype(int)
    if {"weather", "high_difficulty"}.issubset(out.columns):
        bad_weather = out["weather"].astype(str).str.lower().isin(["stormy", "rainy", "fog", "sandstorms"]).astype(int)
        out["bad_weather_hard_addr"] = (bad_weather * out["high_difficulty"]).astype(int)
    return out


def smoothed_target_encode(
    train: pd.DataFrame, val: pd.DataFrame, test: pd.DataFrame, col: str, target: str, m: float = 30.0
):
    global_mean = float(train[target].mean())
    stats = train.groupby(col)[target].agg(["mean", "count"])
    smooth = (stats["count"] * stats["mean"] + m * global_mean) / (stats["count"] + m)
    out_name = f"{col}_te"
    for frame in (train, val, test):
        frame[out_name] = frame[col].map(smooth).fillna(global_mean).astype(float)
    return out_name, global_mean


def build_hgbt_pipeline(cat_cols: list[str], num_cols: list[str]) -> Pipeline:
    cat_pipe = Pipeline(
        steps=[
            ("impute", SimpleImputer(strategy="most_frequent")),
            ("ord", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)),
        ]
    )
    num_pipe = Pipeline(steps=[("impute", SimpleImputer(strategy="median"))])
    pre = ColumnTransformer(
        transformers=[("cat", cat_pipe, cat_cols), ("num", num_pipe, num_cols)],
        remainder="drop",
        verbose_feature_names_out=False,
    )
    clf = HistGradientBoostingClassifier(
        learning_rate=0.04,
        max_depth=4,
        max_iter=350,
        min_samples_leaf=60,
        l2_regularization=3.0,
        max_features=0.8,
        random_state=RANDOM_STATE,
        early_stopping=True,
        validation_fraction=0.1,
        n_iter_no_change=20,
    )
    return Pipeline(steps=[("preprocess", pre), ("model", clf)])


def build_lr_pipeline(cat_cols: list[str], num_cols: list[str]) -> Pipeline:
    cat_pipe = Pipeline(
        steps=[
            ("impute", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", min_frequency=10)),
        ]
    )
    num_pipe = Pipeline(
        steps=[
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
        ]
    )
    pre = ColumnTransformer(
        transformers=[("cat", cat_pipe, cat_cols), ("num", num_pipe, num_cols)],
        remainder="drop",
        verbose_feature_names_out=False,
    )
    clf = LogisticRegression(max_iter=2000, C=0.2, solver="lbfgs", random_state=RANDOM_STATE)
    return Pipeline(steps=[("preprocess", pre), ("model", clf)])


def fit_calibrator(p_raw: np.ndarray, y_true: np.ndarray):
    p_raw = np.asarray(p_raw, dtype=float)
    y_true = np.asarray(y_true, dtype=int)
    if len(np.unique(p_raw)) < 5 or len(np.unique(y_true)) < 2:
        return None
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
    iso.fit(p_raw, y_true)
    return iso


def apply_calibrator(calibrator, p_raw: np.ndarray) -> np.ndarray:
    p_raw = np.asarray(p_raw, dtype=float)
    if calibrator is None:
        return np.clip(p_raw, 0.0, 1.0)
    return np.clip(calibrator.predict(p_raw), 0.0, 1.0)


def cost_at_tau(y_true, p_fail, tau: float, cost_fail: float, cost_prevent: float) -> float:
    y_pred = (np.asarray(p_fail) >= tau).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return float((tp + fp) * cost_prevent + fn * cost_fail)


def select_tau(y_true, p_fail, cost_fail: float, cost_prevent: float, grid=None) -> dict:
    tau_theory = float(cost_prevent / cost_fail)
    if grid is None:
        grid = np.linspace(0.01, 0.99, 99)
    baseline = float((np.asarray(y_true) == 1).sum()) * cost_fail
    best_tau = tau_theory
    best_cost = baseline
    for t in grid:
        c = cost_at_tau(y_true, p_fail, float(t), cost_fail, cost_prevent)
        if c < best_cost:
            best_cost = c
            best_tau = float(t)
    y_true_arr = np.asarray(y_true, dtype=int)
    p_arr = np.asarray(p_fail, dtype=float)
    order = np.argsort(-p_arr)
    topk = {}
    for k in (0.05, 0.1, 0.15, 0.2):
        m = max(1, int(round(len(y_true_arr) * k)))
        flagged = np.zeros(len(y_true_arr), dtype=int)
        flagged[order[:m]] = 1
        tn, fp, fn, tp = confusion_matrix(y_true_arr, flagged, labels=[0, 1]).ravel()
        c = float((tp + fp) * cost_prevent + fn * cost_fail)
        topk[f"top_{int(k*100)}pct"] = {"k_pct": k, "n_flagged": int(m), "policy_total_cost": c, "savings_vs_do_nothing": float(baseline - c)}
    return {
        "tau_theory": tau_theory,
        "tau_selected_val_cost": float(best_tau),
        "tau_best_cost": float(best_cost),
        "tau_theory_cost": float(cost_at_tau(y_true, p_fail, tau_theory, cost_fail, cost_prevent)),
        "baseline_cost": float(baseline),
        "topk_val_costs": topk,
    }


def eval_block(y_true, p_fail, tau: float, cost_fail: float, cost_prevent: float) -> dict:
    y_true = np.asarray(y_true, dtype=int)
    p_fail = np.asarray(p_fail, dtype=float)
    y_pred = (p_fail >= tau).astype(int)
    precision, recall, f1, _ = precision_recall_fscore_support(y_true, y_pred, average="binary", zero_division=0)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    total_cost = (tp + fp) * cost_prevent + fn * cost_fail
    baseline_cost = int((y_true == 1).sum()) * cost_fail
    return {
        "n": int(len(y_true)),
        "base_rate": float(np.mean(y_true)),
        "roc_auc": float(roc_auc_score(y_true, p_fail)) if len(np.unique(y_true)) > 1 else None,
        "pr_auc": float(average_precision_score(y_true, p_fail)) if len(np.unique(y_true)) > 1 else None,
        "brier": float(brier_score_loss(y_true, p_fail)),
        "tau": float(tau),
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "tp": int(tp),
        "fp": int(fp),
        "tn": int(tn),
        "fn": int(fn),
        "cost_fail": float(cost_fail),
        "cost_prevent": float(cost_prevent),
        "policy_total_cost": float(total_cost),
        "baseline_do_nothing_cost": float(baseline_cost),
        "cost_savings_vs_do_nothing": float(baseline_cost - total_cost),
    }


def topk_report(y_true, p_fail, ks=(0.05, 0.1, 0.2)) -> dict:
    y_true = np.asarray(y_true, dtype=int)
    p_fail = np.asarray(p_fail, dtype=float)
    n = len(y_true)
    order = np.argsort(-p_fail)
    base = float(y_true.mean()) if n else 0.0
    out = {}
    for k in ks:
        m = max(1, int(round(n * k)))
        idx = order[:m]
        prec = float(y_true[idx].mean())
        rec = float(y_true[idx].sum() / y_true.sum()) if y_true.sum() > 0 else 0.0
        out[f"top_{int(k*100)}pct"] = {
            "k_pct": k, "n_flagged": m, "precision": prec, "recall": rec,
            "lift": float(prec / base) if base > 0 else None,
        }
    return out


def calibration_bins(y_true, p_fail, n_bins=10) -> list[dict]:
    y_true = np.asarray(y_true, dtype=float)
    p_fail = np.asarray(p_fail, dtype=float)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    out = []
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        mask = (p_fail >= lo) & (p_fail < hi if i < n_bins - 1 else p_fail <= hi)
        if mask.sum() == 0:
            continue
        out.append({"bin_lo": float(lo), "bin_hi": float(hi), "count": int(mask.sum()), "mean_pred": float(p_fail[mask].mean()), "frac_pos": float(y_true[mask].mean())})
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--features", default="data/artifacts/curated/features.parquet")
    ap.add_argument("--out", default="data/artifacts/model")
    ap.add_argument("--cost-config", default="config/cost_config.yaml")
    ap.add_argument("--train-frac", type=float, default=0.70)
    ap.add_argument("--val-frac", type=float, default=0.15)
    args = ap.parse_args()

    features_path = Path(args.features)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    cost = load_cost_config(Path(args.cost_config))

    df = pd.read_parquet(features_path)
    if "failed" not in df.columns or "attempt_ts" not in df.columns:
        raise ValueError("features.parquet must contain 'failed' and 'attempt_ts'")

    df["attempt_ts"] = pd.to_datetime(df["attempt_ts"], utc=False)
    df = df.sort_values("attempt_ts").reset_index(drop=True)
    df = add_derived_features(df)

    train_df, val_df, test_df, cut_train, cut_val = time_split_3(
        df, "attempt_ts", train_frac=args.train_frac, val_frac=args.val_frac
    )

    te_cols_out = []
    te_maps = {}
    for col in TE_COLS:
        if col in df.columns:
            out_name, gmean = smoothed_target_encode(train_df, val_df, test_df, col, "failed", m=30.0)
            te_cols_out.append(out_name)
            te_maps[col] = {"global_mean": gmean}

    # drop raw high-card IDs; keep TE numeric signals
    feature_cols = [c for c in df.columns if c not in DROP_COLS and c not in TE_COLS]
    for c in te_cols_out:
        if c not in feature_cols:
            feature_cols.append(c)

    cat_cols = [c for c in CAT_COLS if c in feature_cols]
    num_cols = [c for c in feature_cols if c not in cat_cols]

    X_train = train_df[feature_cols]
    y_train = train_df["failed"].astype(int).to_numpy()
    X_val = val_df[feature_cols]
    y_val = val_df["failed"].astype(int).to_numpy()
    X_test = test_df[feature_cols]
    y_test = test_df["failed"].astype(int).to_numpy()

    candidates = {
        "hist_gradient_boosting": build_hgbt_pipeline(cat_cols, num_cols),
        "logistic_regression": build_lr_pipeline(cat_cols, num_cols),
    }

    best_name = None
    best_pipe = None
    best_cal = None
    best_val_pr = -1.0
    candidate_scores = {}

    for name, pipe in candidates.items():
        pipe.fit(X_train, y_train)
        p_val_raw = pipe.predict_proba(X_val)[:, 1]
        cal = fit_calibrator(p_val_raw, y_val)
        p_val_cal = apply_calibrator(cal, p_val_raw)
        pr = float(average_precision_score(y_val, p_val_cal)) if len(np.unique(y_val)) > 1 else 0.0
        auc = float(roc_auc_score(y_val, p_val_cal)) if len(np.unique(y_val)) > 1 else 0.0
        candidate_scores[name] = {"val_pr_auc_calibrated": pr, "val_roc_auc_calibrated": auc}
        if pr > best_val_pr:
            best_val_pr = pr
            best_name = name
            best_pipe = pipe
            best_cal = cal

    p_train_raw = best_pipe.predict_proba(X_train)[:, 1]
    p_val_raw = best_pipe.predict_proba(X_val)[:, 1]
    p_test_raw = best_pipe.predict_proba(X_test)[:, 1]
    p_train = apply_calibrator(best_cal, p_train_raw)
    p_val = apply_calibrator(best_cal, p_val_raw)
    p_test = apply_calibrator(best_cal, p_test_raw)

    tau_info = select_tau(y_val, p_val, cost_fail=cost["cost_fail"], cost_prevent=cost["cost_prevent"])
    chosen_tau = float(tau_info["tau_theory"])  # calibrated -> theoretical cost-optimal

    metrics = {
        "model": best_name,
        "model_selection": {"metric": "val_pr_auc_calibrated", "candidates": candidate_scores, "selected": best_name},
        "random_state": RANDOM_STATE,
        "n_total": int(len(df)),
        "n_train": int(len(train_df)),
        "n_val": int(len(val_df)),
        "n_test": int(len(test_df)),
        "split": {"train_frac": args.train_frac, "val_frac": args.val_frac, "test_frac": round(1 - args.train_frac - args.val_frac, 4)},
        "cutoff_train_end": str(cut_train),
        "cutoff_val_end": str(cut_val),
        "train_time_min": str(train_df["attempt_ts"].min()),
        "train_time_max": str(train_df["attempt_ts"].max()),
        "val_time_min": str(val_df["attempt_ts"].min()),
        "val_time_max": str(val_df["attempt_ts"].max()),
        "test_time_min": str(test_df["attempt_ts"].min()),
        "test_time_max": str(test_df["attempt_ts"].max()),
        "n_features_input": len(feature_cols),
        "cat_features": cat_cols,
        "num_features": num_cols,
        "target_encoded": te_cols_out,
        "calibration": {"method": "isotonic" if best_cal is not None else "none"},
        "threshold": tau_info,
        "chosen_policy": {
            "tau": chosen_tau,
            "rationale": "calibrated probabilities; theoretical cost-optimal tau=cost_prevent/cost_fail; top-k capacity policy also reported",
        },
        "train": eval_block(y_train, p_train, tau=chosen_tau, cost_fail=cost["cost_fail"], cost_prevent=cost["cost_prevent"]),
        "val": eval_block(y_val, p_val, tau=chosen_tau, cost_fail=cost["cost_fail"], cost_prevent=cost["cost_prevent"]),
        "test": eval_block(y_test, p_test, tau=chosen_tau, cost_fail=cost["cost_fail"], cost_prevent=cost["cost_prevent"]),
        "test_raw_uncalibrated": eval_block(y_test, p_test_raw, tau=cost["tau"], cost_fail=cost["cost_fail"], cost_prevent=cost["cost_prevent"]),
        "topk_test": topk_report(y_test, p_test),
        "calibration_bins_test": calibration_bins(y_test, p_test),
        "cost_config": cost,
        "data_source": str(features_path).replace("\\", "/"),
    }

    schema = {
        "label": "failed",
        "feature_columns": feature_cols,
        "cat_features": cat_cols,
        "num_features": num_cols,
        "dtypes": {c: str(train_df[c].dtype) for c in feature_cols},
        "tau": chosen_tau,
        "tau_theory": float(tau_info["tau_theory"]),
        "tau_selected_val_cost": float(tau_info["tau_selected_val_cost"]),
        "cost_fail": cost["cost_fail"],
        "cost_prevent": cost["cost_prevent"],
        "target_encoded": te_cols_out,
        "te_global_means": {k: v["global_mean"] for k, v in te_maps.items()},
        "calibration": "isotonic" if best_cal is not None else "none",
        "model": best_name,
    }

    artifact = {
        "pipeline": best_pipe,
        "calibrator": best_cal,
        "schema": schema,
        "te_cols": TE_COLS,
        "te_global_means": {k: v["global_mean"] for k, v in te_maps.items()},
    }
    joblib.dump(artifact, out_dir / "model.joblib")
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (out_dir / "feature_schema.json").write_text(json.dumps(schema, indent=2), encoding="utf-8")

    t = metrics["test"]
    tr = metrics["test_raw_uncalibrated"]
    print(f"[select] candidates={json.dumps(candidate_scores)} -> {best_name}")
    print(f"[train] rows total={metrics['n_total']} train={metrics['n_train']} val={metrics['n_val']} test={metrics['n_test']}")
    print(f"[train] cut_train_end={metrics['cutoff_train_end']} cut_val_end={metrics['cutoff_val_end']}")
    print(f"[test-cal]  AUC={t['roc_auc']:.4f} PR-AUC={t['pr_auc']:.4f} Brier={t['brier']:.4f} base={t['base_rate']:.4f}")
    print(f"[test-raw]  AUC={tr['roc_auc']:.4f} PR-AUC={tr['pr_auc']:.4f} Brier={tr['brier']:.4f}")
    print(f"[test-cal]  tau={t['tau']:.2f} P={t['precision']:.3f} R={t['recall']:.3f} F1={t['f1']:.3f} tp={t['tp']} fp={t['fp']} fn={t['fn']} tn={t['tn']}")
    print(f"[test-cal]  cost policy={t['policy_total_cost']:.2f} vs do_nothing={t['baseline_do_nothing_cost']:.2f} (save {t['cost_savings_vs_do_nothing']:.2f})")
    print(f"[topk-test] {json.dumps(metrics['topk_test'])}")
    print(f"[write] {out_dir / 'model.joblib'}")
    print(f"[write] {out_dir / 'metrics.json'}")
    print(f"[write] {out_dir / 'feature_schema.json'}")


if __name__ == "__main__":
    main()
