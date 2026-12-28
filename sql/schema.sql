-- ============================================================================
-- Pharma MRP & Production Control Tower - Relational Schema (SQLite)
-- Domain: GMP Pharmaceutical Manufacturing (Sólidos & No Sólidos)
-- ============================================================================

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS production_orders;
DROP TABLE IF EXISTS demand_history;
DROP TABLE IF EXISTS qc_history;
DROP TABLE IF EXISTS purchase_orders;
DROP TABLE IF EXISTS inventory_lots;
DROP TABLE IF EXISTS bom;
DROP TABLE IF EXISTS materials;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS plant_lines;

CREATE TABLE plant_lines (
    line_id TEXT PRIMARY KEY,
    line_name TEXT NOT NULL,
    area_type TEXT NOT NULL CHECK (area_type IN ('Sólidos', 'No Sólidos')),
    forma_farmaceutica TEXT NOT NULL,
    weekly_capacity_hours REAL NOT NULL,
    gmp_cleaning_hours_per_changeover REAL NOT NULL,
    efficiency_oee REAL NOT NULL
);

CREATE TABLE products (
    sku_id TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    therapeutic_class TEXT NOT NULL,
    area_type TEXT NOT NULL CHECK (area_type IN ('Sólidos', 'No Sólidos')),
    forma_farmaceutica TEXT NOT NULL,
    line_id TEXT NOT NULL REFERENCES plant_lines(line_id),
    lote_estandar_unid INTEGER NOT NULL,
    horas_por_lote REAL NOT NULL,
    objetivo_mensual_unid INTEGER NOT NULL,
    stock_liberado_pt INTEGER NOT NULL,
    stock_cuarentena_pt INTEGER NOT NULL,
    criticidad_ven TEXT NOT NULL CHECK (criticidad_ven IN ('Vital', 'Esencial', 'No Esencial')),
    precio_unitario_usd REAL NOT NULL
);

CREATE TABLE materials (
    material_id TEXT PRIMARY KEY,
    material_name TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('API', 'Excipiente', 'Empaque Primario', 'Empaque Secundario')),
    uom TEXT NOT NULL,
    requires_fractionation INTEGER NOT NULL CHECK (requires_fractionation IN (0, 1)),
    merma_fracc_pct REAL NOT NULL,
    lead_time_proveedor_dias INTEGER NOT NULL,
    lead_time_cc_sla_dias INTEGER NOT NULL,
    moq REAL NOT NULL,
    safety_stock_dias INTEGER NOT NULL,
    costo_unitario_usd REAL NOT NULL,
    criticidad_ven TEXT NOT NULL CHECK (criticidad_ven IN ('Vital', 'Esencial', 'No Esencial'))
);

CREATE TABLE bom (
    sku_id TEXT NOT NULL REFERENCES products(sku_id),
    material_id TEXT NOT NULL REFERENCES materials(material_id),
    qty_per_unit REAL NOT NULL,
    scrap_factor REAL NOT NULL DEFAULT 1.0,
    PRIMARY KEY (sku_id, material_id)
);

CREATE TABLE inventory_lots (
    lot_id TEXT PRIMARY KEY,
    material_id TEXT NOT NULL REFERENCES materials(material_id),
    supplier_name TEXT NOT NULL,
    supplier_tier TEXT NOT NULL CHECK (supplier_tier IN ('Tier 1', 'Tier 2', 'Tier 3')),
    qty REAL NOT NULL,
    gmp_status TEXT NOT NULL CHECK (gmp_status IN ('LIBERADO', 'FRACCIONADO', 'CUARENTENA_CC', 'BLOQUEADO')),
    received_date TEXT NOT NULL,
    expiry_date TEXT NOT NULL,
    days_in_quarantine INTEGER NOT NULL DEFAULT 0,
    qc_assay_complexity TEXT NOT NULL CHECK (qc_assay_complexity IN ('Fisicoquímico', 'HPLC', 'Microbiología + HPLC')),
    prior_deviation_flag INTEGER NOT NULL CHECK (prior_deviation_flag IN (0, 1)),
    urgent_flag INTEGER NOT NULL CHECK (urgent_flag IN (0, 1))
);

CREATE TABLE purchase_orders (
    po_id TEXT PRIMARY KEY,
    material_id TEXT NOT NULL REFERENCES materials(material_id),
    req_id TEXT NOT NULL,
    supplier_name TEXT NOT NULL,
    qty_ordered REAL NOT NULL,
    order_date TEXT NOT NULL,
    eta_date TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('REQUISICION', 'OC_EMITIDA', 'EN_TRANSITO', 'RECIBIDO_CC')),
    priority_level TEXT NOT NULL CHECK (priority_level IN ('Crítica', 'Alta', 'Normal'))
);

CREATE TABLE qc_history (
    qc_record_id INTEGER PRIMARY KEY AUTOINCREMENT,
    material_id TEXT NOT NULL REFERENCES materials(material_id),
    category TEXT NOT NULL,
    supplier_tier TEXT NOT NULL,
    qc_assay_complexity TEXT NOT NULL,
    urgent_flag INTEGER NOT NULL,
    prior_deviation_flag INTEGER NOT NULL,
    month_num INTEGER NOT NULL,
    sla_days INTEGER NOT NULL,
    actual_qc_days REAL NOT NULL,
    delayed_flag INTEGER NOT NULL CHECK (delayed_flag IN (0, 1))
);

CREATE TABLE demand_history (
    sku_id TEXT NOT NULL REFERENCES products(sku_id),
    year_month TEXT NOT NULL,
    month_num INTEGER NOT NULL,
    actual_units INTEGER NOT NULL,
    forecast_baseline_units INTEGER NOT NULL,
    PRIMARY KEY (sku_id, year_month)
);

CREATE TABLE production_orders (
    order_id TEXT PRIMARY KEY,
    sku_id TEXT NOT NULL REFERENCES products(sku_id),
    line_id TEXT NOT NULL REFERENCES plant_lines(line_id),
    week_label TEXT NOT NULL,
    planned_batches INTEGER NOT NULL,
    planned_units INTEGER NOT NULL,
    required_hours REAL NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PLANIFICADA', 'EN_FRACCIONAMIENTO', 'EN_ELABORACION', 'COMPLETADA')),
    priority_rank INTEGER NOT NULL
);

CREATE INDEX idx_lots_material_status ON inventory_lots(material_id, gmp_status);
CREATE INDEX idx_po_material_status ON purchase_orders(material_id, status);
CREATE INDEX idx_demand_sku_ym ON demand_history(sku_id, year_month);
CREATE INDEX idx_prod_orders_line_week ON production_orders(line_id, week_label);
