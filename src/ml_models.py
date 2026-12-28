"""
Machine Learning & Statistical Forecasting Engine for Pharma Planning.

1. QC Quarantine Delay Predictor (Scikit-Learn GradientBoostingClassifier & Regressor):
   Predicts the probability of Control de Calidad (QC) SLA breach and expected
   release days for raw material / packaging lots currently in CUARENTENA_CC.
2. Seasonal Demand Forecaster & Dynamic Safety Stock (Scikit-Learn Ridge + Fourier):
   Models SKU-level trend & Southern Hemisphere seasonality to forecast next-month
   demand and compute statistically calibrated safety stock.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import accuracy_score, mean_absolute_error, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.db import load_table


@dataclass
class QCModelArtifacts:
    clf_pipeline: Pipeline
    reg_pipeline: Pipeline
    metrics: dict[str, float]
    feature_importances: list[dict[str, Any]]


def train_qc_delay_models(qc_history: pd.DataFrame | None = None) -> QCModelArtifacts:
    if qc_history is None:
        qc_history = load_table("qc_history")

    feature_cols = [
        "category",
        "supplier_tier",
        "qc_assay_complexity",
        "urgent_flag",
        "prior_deviation_flag",
        "month_num",
        "sla_days",
    ]
    cat_cols = ["category", "supplier_tier", "qc_assay_complexity"]
    num_cols = ["urgent_flag", "prior_deviation_flag", "month_num", "sla_days"]

    X = qc_history[feature_cols]
    y_cls = qc_history["delayed_flag"]
    y_reg = qc_history["actual_qc_days"]

    X_train, X_test, yc_train, yc_test, yr_train, yr_test = train_test_split(
        X, y_cls, y_reg, test_size=0.22, random_state=42, stratify=y_cls
    )

    pre_cls = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
        ("num", "passthrough", num_cols),
    ])
    pre_reg = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
        ("num", "passthrough", num_cols),
    ])

    clf_pipeline = Pipeline([
        ("prep", pre_cls),
        ("model", GradientBoostingClassifier(n_estimators=120, max_depth=3, learning_rate=0.06, random_state=42)),
    ])
    reg_pipeline = Pipeline([
        ("prep", pre_reg),
        ("model", GradientBoostingRegressor(n_estimators=120, max_depth=3, learning_rate=0.06, random_state=42)),
    ])

    clf_pipeline.fit(X_train, yc_train)
    reg_pipeline.fit(X_train, yr_train)

    y_prob = clf_pipeline.predict_proba(X_test)[:, 1]
    y_pred_cls = (y_prob >= 0.5).astype(int)
    y_pred_reg = reg_pipeline.predict(X_test)

    metrics = {
        "roc_auc": round(float(roc_auc_score(yc_test, y_prob)), 3),
        "accuracy": round(float(accuracy_score(yc_test, y_pred_cls)), 3),
        "mae_days": round(float(mean_absolute_error(yr_test, y_pred_reg)), 2),
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
    }

    # Aggregate feature importances cleanly by human-readable feature name
    ohe_names = list(clf_pipeline.named_steps["prep"].named_transformers_["cat"].get_feature_names_out(cat_cols))
    all_names = ohe_names + num_cols
    raw_imp = clf_pipeline.named_steps["model"].feature_importances_

    grouped: dict[str, float] = {}
    label_map = {
        "category": "Categoría Material",
        "supplier_tier": "Tier Proveedor",
        "qc_assay_complexity": "Complejidad Ensayo CC",
        "urgent_flag": "Prioridad Urgente",
        "prior_deviation_flag": "Desvío Histórico Previo",
        "month_num": "Estacionalidad Mes",
        "sla_days": "SLA Base CC (días)",
    }
    for name, val in zip(all_names, raw_imp):
        base = name
        for c in cat_cols:
            if name.startswith(c + "_"):
                base = c
                break
        nice = label_map.get(base, base)
        grouped[nice] = grouped.get(nice, 0.0) + float(val)

    total_imp = sum(grouped.values()) or 1.0
    importances = sorted(
        [{"feature": k, "importance_pct": round(100.0 * v / total_imp, 1)} for k, v in grouped.items()],
        key=lambda x: x["importance_pct"],
        reverse=True,
    )

    return QCModelArtifacts(
        clf_pipeline=clf_pipeline,
        reg_pipeline=reg_pipeline,
        metrics=metrics,
        feature_importances=importances,
    )


def score_quarantine_lots(
    artifacts: QCModelArtifacts,
    lots_df: pd.DataFrame,
    materials_df: pd.DataFrame,
    extra_delay_days: float = 0.0,
    ref_month: int = 12,
) -> pd.DataFrame:
    qc_lots = lots_df[lots_df["gmp_status"] == "CUARENTENA_CC"].copy()
    if qc_lots.empty:
        return pd.DataFrame()

    merged = qc_lots.merge(
        materials_df[["material_id", "material_name", "category", "uom", "lead_time_cc_sla_dias", "criticidad_ven"]],
        on="material_id",
        how="left",
    )
    merged["sla_days"] = merged["lead_time_cc_sla_dias"]
    merged["month_num"] = ref_month

    X_pred = merged[[
        "category",
        "supplier_tier",
        "qc_assay_complexity",
        "urgent_flag",
        "prior_deviation_flag",
        "month_num",
        "sla_days",
    ]]

    prob_delay = artifacts.clf_pipeline.predict_proba(X_pred)[:, 1]
    pred_total_days = artifacts.reg_pipeline.predict(X_pred) + float(extra_delay_days)
    pred_total_days = np.maximum(pred_total_days, merged["days_in_quarantine"].values + 0.5)

    merged["prob_delay_pct"] = np.round(prob_delay * 100.0, 1)
    merged["pred_total_qc_days"] = np.round(pred_total_days, 1)
    merged["est_remaining_days"] = np.round(np.maximum(0.5, pred_total_days - merged["days_in_quarantine"]), 1)

    def _risk_band(row: pd.Series) -> str:
        if row["prob_delay_pct"] >= 70 or row["days_in_quarantine"] > row["sla_days"]:
            return "Crítico"
        if row["prob_delay_pct"] >= 45:
            return "Alto"
        if row["prob_delay_pct"] >= 25:
            return "Moderado"
        return "Bajo"

    merged["qc_risk_level"] = merged.apply(_risk_band, axis=1)
    return merged.sort_values(["prob_delay_pct", "days_in_quarantine"], ascending=[False, False]).reset_index(drop=True)


def run_demand_forecasting(
    demand_df: pd.DataFrame | None = None,
    products_df: pd.DataFrame | None = None,
    demand_multiplier: float = 1.0,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Fits a seasonal Fourier + trend Ridge regression per SKU over the 24-month history,
    evaluates backtest MAPE on the last 3 months, forecasts next month (month 25),
    and returns dynamic daily demand & safety stock parameters.
    """
    if demand_df is None:
        demand_df = load_table("demand_history")
    if products_df is None:
        products_df = load_table("products")

    results = []
    backtest_apes = []

    for sku_id, grp in demand_df.groupby("sku_id"):
        g = grp.sort_values("year_month").reset_index(drop=True)
        t = np.arange(len(g), dtype=float)
        m = g["month_num"].values.astype(float)

        X_all = np.column_stack([
            t,
            np.sin(2.0 * np.pi * m / 12.0),
            np.cos(2.0 * np.pi * m / 12.0),
            np.sin(4.0 * np.pi * m / 12.0),
            np.cos(4.0 * np.pi * m / 12.0),
        ])
        y_all = g["actual_units"].values.astype(float)

        # Holdout last 3 months for honest MAPE calculation
        X_tr, X_te = X_all[:-3], X_all[-3:]
        y_tr, y_te = y_all[:-3], y_all[-3:]

        pipe_eval = Pipeline([("scaler", StandardScaler()), ("ridge", Ridge(alpha=1.5))])
        pipe_eval.fit(X_tr, y_tr)
        y_te_hat = np.maximum(100.0, pipe_eval.predict(X_te))
        sku_mape = float(np.mean(np.abs(y_te - y_te_hat) / np.maximum(y_te, 1.0)) * 100.0)
        backtest_apes.append(sku_mape)

        # Refit on full 24 months for next-month prediction
        pipe_full = Pipeline([("scaler", StandardScaler()), ("ridge", Ridge(alpha=1.5))])
        pipe_full.fit(X_all, y_all)
        fitted = pipe_full.predict(X_all)
        resid_std = float(np.std(y_all - fitted, ddof=1))

        next_t = float(len(g))
        next_m = float((int(m[-1]) % 12) + 1)
        X_next = np.array([[
            next_t,
            np.sin(2.0 * np.pi * next_m / 12.0),
            np.cos(2.0 * np.pi * next_m / 12.0),
            np.sin(4.0 * np.pi * next_m / 12.0),
            np.cos(4.0 * np.pi * next_m / 12.0),
        ]])
        forecast_next = float(max(500.0, pipe_full.predict(X_next)[0])) * float(demand_multiplier)
        daily_forecast = forecast_next / 30.0
        daily_std = resid_std / np.sqrt(30.0)

        results.append({
            "sku_id": sku_id,
            "last_month_actual": int(y_all[-1]),
            "forecast_next_month": int(round(forecast_next)),
            "daily_forecast_units": round(daily_forecast, 2),
            "daily_demand_std": round(daily_std, 2),
            "backtest_mape_pct": round(sku_mape, 2),
            "history_series": g[["year_month", "actual_units", "forecast_baseline_units"]].to_dict(orient="records"),
        })

    fc_df = pd.DataFrame(results)
    summary_metrics = {
        "avg_backtest_mape_pct": round(float(np.mean(backtest_apes)), 2),
        "model_type": "Ridge + Fourier Cyclical Seasonality (k=1,2)",
        "horizon": "Mes +1 (30 días)",
    }
    return fc_df, summary_metrics
