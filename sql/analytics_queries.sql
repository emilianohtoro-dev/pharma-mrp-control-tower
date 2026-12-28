-- ============================================================================
-- Analytical SQL Queries (CTEs, Window Functions, Aggregations)
-- Mapped to the 4 technical modules of Pharma Production Planning
-- ============================================================================

-- 1. MODULE 1: Stock Breakdown by GMP Status & Fractionation Readiness
-- Shows Released/Fractionated vs QC Quarantine vs Blocked per material.
-- name: material_gmp_stock_summary
WITH lot_agg AS (
    SELECT
        material_id,
        SUM(CASE WHEN gmp_status = 'LIBERADO' THEN qty ELSE 0 END) AS qty_liberado,
        SUM(CASE WHEN gmp_status = 'FRACCIONADO' THEN qty ELSE 0 END) AS qty_fraccionado,
        SUM(CASE WHEN gmp_status = 'CUARENTENA_CC' THEN qty ELSE 0 END) AS qty_cuarentena_cc,
        SUM(CASE WHEN gmp_status = 'BLOQUEADO' THEN qty ELSE 0 END) AS qty_bloqueado,
        MAX(CASE WHEN gmp_status = 'CUARENTENA_CC' THEN days_in_quarantine ELSE 0 END) AS max_days_qc
    FROM inventory_lots
    GROUP BY material_id
)
SELECT
    m.material_id,
    m.material_name,
    m.category,
    m.uom,
    m.criticidad_ven,
    m.requires_fractionation,
    ROUND(COALESCE(l.qty_liberado, 0), 2) AS qty_liberado,
    ROUND(COALESCE(l.qty_fraccionado, 0), 2) AS qty_fraccionado,
    ROUND(COALESCE(l.qty_liberado, 0) + COALESCE(l.qty_fraccionado, 0), 2) AS qty_disponible_real,
    ROUND(COALESCE(l.qty_cuarentena_cc, 0), 2) AS qty_cuarentena_cc,
    ROUND(COALESCE(l.qty_bloqueado, 0), 2) AS qty_bloqueado,
    COALESCE(l.max_days_qc, 0) AS max_days_in_qc
FROM materials m
LEFT JOIN lot_agg l ON m.material_id = l.material_id
ORDER BY
    CASE m.criticidad_ven WHEN 'Vital' THEN 1 WHEN 'Esencial' THEN 2 ELSE 3 END,
    qty_cuarentena_cc DESC;

-- 2. MODULE 2: Active QC Quarantine Queue & Historical SLA Breach Rate
-- Supports early QC activation and critical supplier follow-up.
-- name: qc_quarantine_bottlenecks
WITH supplier_qc_perf AS (
    SELECT
        material_id,
        supplier_tier,
        ROUND(AVG(actual_qc_days), 1) AS avg_hist_qc_days,
        ROUND(100.0 * AVG(delayed_flag), 1) AS hist_delay_rate_pct
    FROM qc_history
    GROUP BY material_id, supplier_tier
)
SELECT
    il.lot_id,
    il.material_id,
    m.material_name,
    m.category,
    m.criticidad_ven,
    il.supplier_name,
    il.supplier_tier,
    ROUND(il.qty, 2) AS qty,
    m.uom,
    il.days_in_quarantine,
    m.lead_time_cc_sla_dias AS sla_days,
    il.qc_assay_complexity,
    il.prior_deviation_flag,
    il.urgent_flag,
    COALESCE(sq.avg_hist_qc_days, m.lead_time_cc_sla_dias) AS avg_hist_qc_days,
    COALESCE(sq.hist_delay_rate_pct, 0.0) AS hist_delay_rate_pct
FROM inventory_lots il
JOIN materials m ON il.material_id = m.material_id
LEFT JOIN supplier_qc_perf sq
    ON il.material_id = sq.material_id AND il.supplier_tier = sq.supplier_tier
WHERE il.gmp_status = 'CUARENTENA_CC'
ORDER BY il.urgent_flag DESC, il.days_in_quarantine DESC;

-- 3. MODULE 3: Finished Goods Coverage & Monthly Target Progress
-- Compares current released PT stock against recent 3-month average daily demand.
-- name: sku_coverage_baseline
WITH recent_demand AS (
    SELECT
        sku_id,
        AVG(actual_units) AS avg_monthly_demand,
        MAX(CASE WHEN year_month = (SELECT MAX(year_month) FROM demand_history) THEN actual_units END) AS last_month_demand
    FROM (
        SELECT
            sku_id,
            year_month,
            actual_units,
            ROW_NUMBER() OVER (PARTITION BY sku_id ORDER BY year_month DESC) AS rn
        FROM demand_history
    )
    WHERE rn <= 3
    GROUP BY sku_id
)
SELECT
    p.sku_id,
    p.product_name,
    p.area_type,
    p.forma_farmaceutica,
    p.criticidad_ven,
    p.stock_liberado_pt,
    p.stock_cuarentena_pt,
    p.objetivo_mensual_unid,
    ROUND(rd.avg_monthly_demand / 30.0, 1) AS daily_demand_est,
    ROUND(p.stock_liberado_pt / NULLIF(rd.avg_monthly_demand / 30.0, 0), 1) AS coverage_days_liberado,
    ROUND((p.stock_liberado_pt + p.stock_cuarentena_pt) / NULLIF(rd.avg_monthly_demand / 30.0, 0), 1) AS coverage_days_con_qc
FROM products p
JOIN recent_demand rd ON p.sku_id = rd.sku_id
ORDER BY coverage_days_liberado ASC;

-- 4. MODULE 4: Plant Capacity Load & Monthly Goal Compliance (Sólidos vs No Sólidos)
-- Aggregates weekly production orders against effective line hours.
-- name: plant_capacity_utilization
WITH line_weekly_load AS (
    SELECT
        po.line_id,
        po.week_label,
        COUNT(*) AS num_orders,
        SUM(po.planned_batches) AS total_batches,
        SUM(po.planned_units) AS total_units,
        SUM(po.required_hours) AS prod_hours,
        MAX(0, COUNT(*) - 1) * pl.gmp_cleaning_hours_per_changeover AS changeover_hours
    FROM production_orders po
    JOIN plant_lines pl ON po.line_id = pl.line_id
    GROUP BY po.line_id, po.week_label
)
SELECT
    pl.area_type,
    pl.line_id,
    pl.line_name,
    pl.forma_farmaceutica,
    lwl.week_label,
    lwl.num_orders,
    lwl.total_batches,
    lwl.total_units,
    ROUND(lwl.prod_hours, 1) AS prod_hours,
    ROUND(lwl.changeover_hours, 1) AS changeover_hours,
    ROUND(lwl.prod_hours + lwl.changeover_hours, 1) AS total_loaded_hours,
    ROUND(pl.weekly_capacity_hours * pl.efficiency_oee, 1) AS effective_capacity_hours,
    ROUND(
        100.0 * (lwl.prod_hours + lwl.changeover_hours) / NULLIF(pl.weekly_capacity_hours * pl.efficiency_oee, 0),
        1
    ) AS utilization_pct
FROM line_weekly_load lwl
JOIN plant_lines pl ON lwl.line_id = pl.line_id
ORDER BY lwl.week_label, pl.area_type, utilization_pct DESC;
