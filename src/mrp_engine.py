"""
Pharma MRP, Coverage, QC Activation & Plant Capacity Engine.

Integrates all 4 technical modules:
  - Module 1: Abastecimiento & Unidad de Fraccionamiento (BOM explosion + GMP stock check)
  - Module 2: Compras & Control de Calidad (ML delay risk + critical SKU prioritization)
  - Module 3: Coberturas & Armado de Órdenes (DOS, dynamic safety stock, order proposals)
  - Module 4: Capacidad de Planta (Sólidos vs No Sólidos weekly load & monthly targets)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from src.db import load_table
from src.ml_models import (
    QCModelArtifacts,
    run_demand_forecasting,
    score_quarantine_lots,
    train_qc_delay_models,
)

REF_DATE = date(2026, 12, 28)

VEN_WEIGHT = {"Vital": 3.0, "Esencial": 2.0, "No Esencial": 1.0}


@dataclass
class SimulationParams:
    demand_multiplier: float = 1.0
    qc_extra_delay_days: float = 0.0
    include_qc_in_coverage: bool = False
    area_filter: str = "ALL"  # "ALL", "Sólidos", "No Sólidos"
    service_level_z: float = 1.65  # 95% service level


class ControlTowerEngine:
    def __init__(self) -> None:
        self.plant_lines = load_table("plant_lines")
        self.products = load_table("products")
        self.materials = load_table("materials")
        self.bom = load_table("bom")
        self.inventory_lots = load_table("inventory_lots")
        self.purchase_orders = load_table("purchase_orders")
        self.qc_history = load_table("qc_history")
        self.demand_history = load_table("demand_history")
        self.production_orders = load_table("production_orders")

        # Train ML models once at startup
        self.qc_artifacts: QCModelArtifacts = train_qc_delay_models(self.qc_history)

    def run_simulation(self, params: SimulationParams | None = None) -> dict[str, Any]:
        if params is None:
            params = SimulationParams()

        # 1. Demand Forecasting (Data Science Module)
        fc_df, fc_metrics = run_demand_forecasting(
            self.demand_history,
            self.products,
            demand_multiplier=params.demand_multiplier,
        )

        # Filter products by area if requested
        prods = self.products.copy()
        if params.area_filter in ("Sólidos", "No Sólidos"):
            prods = prods[prods["area_type"] == params.area_filter].copy()

        prods = prods.merge(fc_df, on="sku_id", how="left")

        # 2. QC Quarantine ML Scoring (Module 2)
        qc_scored = score_quarantine_lots(
            self.qc_artifacts,
            self.inventory_lots,
            self.materials,
            extra_delay_days=params.qc_extra_delay_days,
            ref_month=REF_DATE.month,
        )

        # 3. Aggregate Material Inventory by GMP Status (Module 1)
        lot_pivot = (
            self.inventory_lots.groupby(["material_id", "gmp_status"])["qty"]
            .sum()
            .unstack(fill_value=0.0)
            .reset_index()
        )
        for col in ["LIBERADO", "FRACCIONADO", "CUARENTENA_CC", "BLOQUEADO"]:
            if col not in lot_pivot.columns:
                lot_pivot[col] = 0.0

        mat_df = self.materials.merge(lot_pivot, on="material_id", how="left").fillna(0.0)
        mat_df["disponible_real"] = mat_df["LIBERADO"] + mat_df["FRACCIONADO"]
        mat_df["stock_con_cc"] = mat_df["disponible_real"] + mat_df["CUARENTENA_CC"]

        # Open Purchase Orders aggregation
        po_open = self.purchase_orders.copy()
        po_open["eta_days"] = (
            pd.to_datetime(po_open["eta_date"]) - pd.Timestamp(REF_DATE)
        ).dt.days
        po_agg = (
            po_open.groupby("material_id")
            .agg(qty_en_orden=("qty_ordered", "sum"), next_po_eta_days=("eta_days", "min"))
            .reset_index()
        )
        mat_df = mat_df.merge(po_agg, on="material_id", how="left")
        mat_df["qty_en_orden"] = mat_df["qty_en_orden"].fillna(0.0)
        mat_df["next_po_eta_days"] = mat_df["next_po_eta_days"].fillna(999)

        # 4. BOM Explosion for Next-Month Forecasted Demand (Module 1 & 3)
        # Note: Explode across ALL products so shared excipients/packaging reflect true plant demand
        all_prods_fc = self.products.merge(fc_df, on="sku_id", how="left")
        bom_exp = self.bom.merge(
            all_prods_fc[["sku_id", "product_name", "area_type", "forecast_next_month", "daily_forecast_units", "lote_estandar_unid"]],
            on="sku_id",
            how="left",
        ).merge(
            self.materials[["material_id", "merma_fracc_pct"]],
            on="material_id",
            how="left",
        )
        bom_exp["effective_factor"] = (
            bom_exp["qty_per_unit"] * bom_exp["scrap_factor"] * (1.0 + bom_exp["merma_fracc_pct"] / 100.0)
        )
        bom_exp["monthly_req_qty"] = bom_exp["forecast_next_month"] * bom_exp["effective_factor"]
        bom_exp["daily_req_qty"] = bom_exp["daily_forecast_units"] * bom_exp["effective_factor"]
        bom_exp["batch_req_qty"] = bom_exp["lote_estandar_unid"] * bom_exp["effective_factor"]

        mat_demand = (
            bom_exp.groupby("material_id")
            .agg(
                monthly_gross_req=("monthly_req_qty", "sum"),
                daily_consumption=("daily_req_qty", "sum"),
                used_in_skus=("sku_id", "count"),
            )
            .reset_index()
        )
        mat_df = mat_df.merge(mat_demand, on="material_id", how="left").fillna(0.0)

        # Material Coverage Days & Order Proposals (Module 3)
        mat_df["effective_stock"] = np.where(
            params.include_qc_in_coverage,
            mat_df["stock_con_cc"],
            mat_df["disponible_real"],
        )
        mat_df["coverage_days_liberado"] = np.where(
            mat_df["daily_consumption"] > 0,
            np.round(mat_df["disponible_real"] / mat_df["daily_consumption"], 1),
            999.0,
        )
        mat_df["coverage_days_con_cc"] = np.where(
            mat_df["daily_consumption"] > 0,
            np.round(mat_df["stock_con_cc"] / mat_df["daily_consumption"], 1),
            999.0,
        )
        mat_df["total_lead_time_dias"] = mat_df["lead_time_proveedor_dias"] + mat_df["lead_time_cc_sla_dias"] + params.qc_extra_delay_days
        mat_df["reorder_point_qty"] = mat_df["daily_consumption"] * (mat_df["total_lead_time_dias"] + mat_df["safety_stock_dias"])

        # Net Requirement = Reorder Point - (Available + Quarantine + Open POs)
        mat_df["net_shortage_qty"] = np.maximum(
            0.0,
            mat_df["reorder_point_qty"] - (mat_df["stock_con_cc"] + mat_df["qty_en_orden"]),
        )
        mat_df["suggested_po_qty"] = np.where(
            mat_df["net_shortage_qty"] > 0,
            np.maximum(mat_df["moq"], np.ceil(mat_df["net_shortage_qty"] / 5.0) * 5.0),
            0.0,
        )

        # Material Risk Classification
        def _mat_status(row: pd.Series) -> str:
            cov = row["coverage_days_con_cc"] if params.include_qc_in_coverage else row["coverage_days_liberado"]
            if cov < row["safety_stock_dias"] * 0.65:
                return "Quiebre Inminente"
            if cov < row["safety_stock_dias"]:
                return "Alerta Cobertura"
            if row["CUARENTENA_CC"] > 0 and row["coverage_days_liberado"] < row["safety_stock_dias"]:
                return "Bloqueado en CC"
            return "OK"

        mat_df["material_status"] = mat_df.apply(_mat_status, axis=1)

        # 5. SKU Coverage, Dynamic Safety Stock & Fraccionamiento Readiness (Modules 1 & 3)
        mat_lookup = mat_df.set_index("material_id")
        sku_records = []
        for _, p in prods.iterrows():
            sku = p["sku_id"]
            sku_bom = bom_exp[bom_exp["sku_id"] == sku]
            ready_count = 0
            blocking_mats = []
            qc_blocked_mats = []

            for _, b_row in sku_bom.iterrows():
                m_id = b_row["material_id"]
                req_1_batch = float(b_row["batch_req_qty"])
                m_info = mat_lookup.loc[m_id]
                avail = float(m_info["stock_con_cc"] if params.include_qc_in_coverage else m_info["disponible_real"])
                if avail >= req_1_batch:
                    ready_count += 1
                else:
                    blocking_mats.append(m_info["material_name"])
                    if float(m_info["CUARENTENA_CC"]) > 0:
                        qc_blocked_mats.append(m_info["material_name"])

            total_bom = max(1, len(sku_bom))
            fracc_readiness_pct = round(100.0 * ready_count / total_bom, 1)

            pt_stock = float(p["stock_liberado_pt"] + (p["stock_cuarentena_pt"] if params.include_qc_in_coverage else 0))
            daily_fc = float(p["daily_forecast_units"])
            dos_liberado = round(float(p["stock_liberado_pt"]) / max(daily_fc, 0.1), 1)
            dos_con_qc = round(float(p["stock_liberado_pt"] + p["stock_cuarentena_pt"]) / max(daily_fc, 0.1), 1)
            dos_active = dos_con_qc if params.include_qc_in_coverage else dos_liberado

            # Dynamic Safety Stock (14-day effective replenishment cycle)
            dyn_ss_units = int(round(params.service_level_z * float(p["daily_demand_std"]) * math.sqrt(14.0)))
            target_cover_units = int(round(p["forecast_next_month"] + dyn_ss_units))
            net_prod_gap = max(0, target_cover_units - int(pt_stock))
            lote_std = int(p["lote_estandar_unid"])
            suggested_batches = int(math.ceil(net_prod_gap / lote_std)) if net_prod_gap > 0 else 0

            # Scheduled units in current monthly plan
            sku_sched = self.production_orders[self.production_orders["sku_id"] == sku]
            scheduled_units = int(sku_sched["planned_units"].sum())
            monthly_target = int(p["objetivo_mensual_unid"])
            target_compliance_pct = round(min(130.0, 100.0 * scheduled_units / max(monthly_target, 1)), 1)

            if dos_active < 10:
                cov_status = "Crítico (<10d)"
            elif dos_active < 20:
                cov_status = "Bajo (10-20d)"
            elif dos_active > 45:
                cov_status = "Sobrestock (>45d)"
            else:
                cov_status = "Saludable"

            sku_records.append({
                "sku_id": sku,
                "product_name": p["product_name"],
                "therapeutic_class": p["therapeutic_class"],
                "area_type": p["area_type"],
                "forma_farmaceutica": p["forma_farmaceutica"],
                "line_id": p["line_id"],
                "criticidad_ven": p["criticidad_ven"],
                "stock_liberado_pt": int(p["stock_liberado_pt"]),
                "stock_cuarentena_pt": int(p["stock_cuarentena_pt"]),
                "last_month_actual": int(p["last_month_actual"]),
                "forecast_next_month": int(p["forecast_next_month"]),
                "daily_forecast_units": round(daily_fc, 1),
                "dynamic_safety_stock": dyn_ss_units,
                "dos_liberado": dos_liberado,
                "dos_con_qc": dos_con_qc,
                "dos_active": dos_active,
                "cov_status": cov_status,
                "fracc_readiness_pct": fracc_readiness_pct,
                "blocking_materials": blocking_mats,
                "qc_blocked_materials": qc_blocked_mats,
                "lote_estandar_unid": lote_std,
                "suggested_batches": suggested_batches,
                "suggested_units": suggested_batches * lote_std,
                "objetivo_mensual_unid": monthly_target,
                "scheduled_units": scheduled_units,
                "target_compliance_pct": target_compliance_pct,
                "backtest_mape_pct": float(p["backtest_mape_pct"]),
                "history_series": p["history_series"],
            })

        sku_df = pd.DataFrame(sku_records).sort_values(["dos_active", "fracc_readiness_pct"]).reset_index(drop=True)

        # 6. Module 4: Plant Capacity (Sólidos vs No Sólidos) & Weekly Priority Queue
        lines = self.plant_lines.copy()
        if params.area_filter in ("Sólidos", "No Sólidos"):
            lines = lines[lines["area_type"] == params.area_filter].copy()

        orders = self.production_orders.merge(
            self.products[["sku_id", "product_name", "area_type", "criticidad_ven"]],
            on="sku_id",
            how="left",
        ).merge(
            sku_df[["sku_id", "dos_active", "fracc_readiness_pct"]],
            on="sku_id",
            how="inner",
        )

        # Calculate automated priority score for weekly scheduling
        orders["auto_priority_score"] = np.round(
            orders["criticidad_ven"].map(VEN_WEIGHT) * 30.0
            + np.maximum(0.0, 30.0 - orders["dos_active"]) * 2.0
            + orders["fracc_readiness_pct"] * 0.25,
            1,
        )

        line_cap_rows = []
        weeks = ["Sem 1", "Sem 2", "Sem 3", "Sem 4"]
        for _, ln in lines.iterrows():
            lid = ln["line_id"]
            eff_cap = float(ln["weekly_capacity_hours"]) * float(ln["efficiency_oee"])
            for wk in weeks:
                wk_orders = orders[(orders["line_id"] == lid) & (orders["week_label"] == wk)]
                n_ord = int(len(wk_orders))
                batches = int(wk_orders["planned_batches"].sum())
                units = int(wk_orders["planned_units"].sum())
                prod_h = float(wk_orders["required_hours"].sum())
                chg_h = max(0, n_ord - 1) * float(ln["gmp_cleaning_hours_per_changeover"])
                total_h = round(prod_h + chg_h, 1)
                util_pct = round(100.0 * total_h / max(eff_cap, 1.0), 1)
                line_cap_rows.append({
                    "area_type": ln["area_type"],
                    "line_id": lid,
                    "line_name": ln["line_name"],
                    "forma_farmaceutica": ln["forma_farmaceutica"],
                    "week_label": wk,
                    "num_orders": n_ord,
                    "total_batches": batches,
                    "total_units": units,
                    "prod_hours": round(prod_h, 1),
                    "changeover_hours": round(chg_h, 1),
                    "total_loaded_hours": total_h,
                    "effective_capacity_hours": round(eff_cap, 1),
                    "utilization_pct": util_pct,
                    "bottleneck_flag": util_pct >= 90.0,
                })

        cap_df = pd.DataFrame(line_cap_rows)

        # Area summary (Sólidos vs No Sólidos)
        area_summary = []
        for area in ["Sólidos", "No Sólidos"]:
            sub_sku = sku_df[sku_df["area_type"] == area]
            sub_cap = cap_df[cap_df["area_type"] == area]
            if sub_sku.empty:
                continue
            target_sum = int(sub_sku["objetivo_mensual_unid"].sum())
            sched_sum = int(sub_sku["scheduled_units"].sum())
            area_summary.append({
                "area_type": area,
                "sku_count": int(len(sub_sku)),
                "objetivo_mensual_unid": target_sum,
                "scheduled_units": sched_sum,
                "cumplimiento_mensual_pct": round(100.0 * sched_sum / max(target_sum, 1), 1),
                "avg_utilization_pct": round(float(sub_cap["utilization_pct"].mean()), 1) if not sub_cap.empty else 0.0,
                "peak_utilization_pct": round(float(sub_cap["utilization_pct"].max()), 1) if not sub_cap.empty else 0.0,
                "bottleneck_weeks": int(sub_cap["bottleneck_flag"].sum()) if not sub_cap.empty else 0,
            })

        # 7. Module 2 Unified Action Queue (QC Activation + Purchase Requisitions)
        qc_actions = []
        for _, q in qc_scored.iterrows():
            qc_actions.append({
                "action_type": "Activación CC (Cuarentena)",
                "reference_id": q["lot_id"],
                "material_id": q["material_id"],
                "material_name": q["material_name"],
                "criticidad_ven": q["criticidad_ven"],
                "qty_label": f"{q['qty']:,.1f} {q['uom']}",
                "risk_or_status": f"{q['qc_risk_level']} ({q['prob_delay_pct']}% atraso)",
                "eta_or_wait": f"{q['days_in_quarantine']}d en CC / +{q['est_remaining_days']}d est.",
                "urgency_score": round(
                    VEN_WEIGHT.get(q["criticidad_ven"], 1.0) * 30.0
                    + float(q["prob_delay_pct"]) * 0.6
                    + (15.0 if q["urgent_flag"] else 0.0),
                    1,
                ),
                "recommended_action": f"Escalar ensayo {q['qc_assay_complexity']} con Control de Calidad",
            })

        for _, m in mat_df[mat_df["suggested_po_qty"] > 0].iterrows():
            qc_actions.append({
                "action_type": "Armar Requisición / OC",
                "reference_id": f"NEW-REQ-{m['material_id'][-2:]}",
                "material_id": m["material_id"],
                "material_name": m["material_name"],
                "criticidad_ven": m["criticidad_ven"],
                "qty_label": f"{m['suggested_po_qty']:,.0f} {m['uom']}",
                "risk_or_status": m["material_status"],
                "eta_or_wait": f"Cob. lib: {m['coverage_days_liberado']}d (LT: {int(m['total_lead_time_dias'])}d)",
                "urgency_score": round(
                    VEN_WEIGHT.get(m["criticidad_ven"], 1.0) * 28.0
                    + max(0.0, 25.0 - float(m["coverage_days_liberado"])) * 2.5,
                    1,
                ),
                "recommended_action": f"Emitir compra ≥ MOQ ({m['moq']:,.0f} {m['uom']}) y priorizar ingreso",
            })

        action_queue = sorted(qc_actions, key=lambda x: x["urgency_score"], reverse=True)

        # 8. Executive KPIs
        critical_skus = int((sku_df["dos_active"] < 15).sum())
        blocked_fracc_skus = int((sku_df["fracc_readiness_pct"] < 100.0).sum())
        qc_high_risk_lots = int((qc_scored["qc_risk_level"].isin(["Crítico", "Alto"])).sum()) if not qc_scored.empty else 0
        quarantine_value_usd = float(
            (mat_df["CUARENTENA_CC"] * mat_df["costo_unitario_usd"]).sum()
        )
        overall_target = int(sku_df["objetivo_mensual_unid"].sum())
        overall_sched = int(sku_df["scheduled_units"].sum())
        overall_compliance = round(100.0 * overall_sched / max(overall_target, 1), 1)

        kpis = {
            "total_skus": int(len(sku_df)),
            "critical_coverage_skus": critical_skus,
            "blocked_fraccionamiento_skus": blocked_fracc_skus,
            "qc_high_risk_lots": qc_high_risk_lots,
            "quarantine_value_usd": round(quarantine_value_usd, 0),
            "suggested_purchase_orders": int((mat_df["suggested_po_qty"] > 0).sum()),
            "suggested_prod_batches": int(sku_df["suggested_batches"].sum()),
            "monthly_compliance_pct": overall_compliance,
        }

        return {
            "params": {
                "demand_multiplier": params.demand_multiplier,
                "qc_extra_delay_days": params.qc_extra_delay_days,
                "include_qc_in_coverage": params.include_qc_in_coverage,
                "area_filter": params.area_filter,
            },
            "kpis": kpis,
            "ml_metrics": {
                "qc_model": self.qc_artifacts.metrics,
                "qc_feature_importances": self.qc_artifacts.feature_importances,
                "demand_model": fc_metrics,
            },
            "skus": sku_df.to_dict(orient="records"),
            "materials": mat_df.sort_values(["coverage_days_liberado", "criticidad_ven"]).to_dict(orient="records"),
            "qc_lots": qc_scored.to_dict(orient="records") if not qc_scored.empty else [],
            "purchase_orders": po_open.merge(
                self.materials[["material_id", "material_name", "uom", "criticidad_ven"]],
                on="material_id",
                how="left",
            ).to_dict(orient="records"),
            "action_queue": action_queue,
            "plant_capacity": cap_df.to_dict(orient="records"),
            "area_summary": area_summary,
            "weekly_schedule": orders.sort_values(["week_label", "auto_priority_score"], ascending=[True, False]).to_dict(orient="records"),
        }
