"""
Synthetic Pharmaceutical Manufacturing & Supply Chain Dataset Generator.

Generates realistic GMP pharma plant data modeled after an Argentine
pharmaceutical manufacturing plant (Sólidos & No Sólidos) and populates
SQLite + CSV exports for reproducibility.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
REF_DATE = date(2026, 12, 28)


def get_project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def generate_dataset(db_path: Path | None = None, export_csv: bool = True) -> Path:
    rng = np.random.default_rng(SEED)
    root = get_project_root()
    if db_path is None:
        db_path = root / "data" / "pharma_control_tower.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    csv_dir = root / "data" / "csv"
    if export_csv:
        csv_dir.mkdir(parents=True, exist_ok=True)

    # 1. Plant Lines (Sólidos vs No Sólidos)
    plant_lines = pd.DataFrame([
        {
            "line_id": "SOL-COMP-01",
            "line_name": "Línea Compresión Alta Velocidad 1",
            "area_type": "Sólidos",
            "forma_farmaceutica": "Comprimidos",
            "weekly_capacity_hours": 110.0,
            "gmp_cleaning_hours_per_changeover": 6.5,
            "efficiency_oee": 0.84,
        },
        {
            "line_id": "SOL-REC-02",
            "line_name": "Línea Recubrimiento & Blíster 2",
            "area_type": "Sólidos",
            "forma_farmaceutica": "Comprimidos Recubiertos / Cápsulas",
            "weekly_capacity_hours": 100.0,
            "gmp_cleaning_hours_per_changeover": 7.0,
            "efficiency_oee": 0.82,
        },
        {
            "line_id": "SOL-SOB-03",
            "line_name": "Línea Polvos & Sobres Granulados",
            "area_type": "Sólidos",
            "forma_farmaceutica": "Sobres / Polvos",
            "weekly_capacity_hours": 80.0,
            "gmp_cleaning_hours_per_changeover": 5.0,
            "efficiency_oee": 0.86,
        },
        {
            "line_id": "NOSOL-LIQ-01",
            "line_name": "Línea Líquidos Orales & Jarabes",
            "area_type": "No Sólidos",
            "forma_farmaceutica": "Jarabes / Soluciones",
            "weekly_capacity_hours": 95.0,
            "gmp_cleaning_hours_per_changeover": 6.0,
            "efficiency_oee": 0.83,
        },
        {
            "line_id": "NOSOL-INY-02",
            "line_name": "Línea Estériles & Inyectables",
            "area_type": "No Sólidos",
            "forma_farmaceutica": "Inyectables",
            "weekly_capacity_hours": 85.0,
            "gmp_cleaning_hours_per_changeover": 9.0,
            "efficiency_oee": 0.78,
        },
        {
            "line_id": "NOSOL-SEM-03",
            "line_name": "Línea Semisólidos (Cremas & Geles)",
            "area_type": "No Sólidos",
            "forma_farmaceutica": "Cremas / Geles",
            "weekly_capacity_hours": 75.0,
            "gmp_cleaning_hours_per_changeover": 5.5,
            "efficiency_oee": 0.85,
        },
    ])

    # 2. Products (14 representative SKUs across Sólidos and No Sólidos)
    products_raw = [
        # Sólidos
        ("SKU-S01", "Enalapril 10mg x30 Comp.", "Cardiovascular", "Sólidos", "Comprimidos", "SOL-COMP-01", 25000, 14.0, 95000, 26000, 12000, "Vital", 4.20),
        ("SKU-S02", "Losartán 50mg x30 Comp.", "Cardiovascular", "Sólidos", "Comprimidos", "SOL-COMP-01", 25000, 15.0, 110000, 19000, 25000, "Vital", 5.10),
        ("SKU-S03", "Metformina 850mg x60 Comp.", "Metabólico", "Sólidos", "Comprimidos", "SOL-COMP-01", 20000, 16.0, 80000, 52000, 0, "Vital", 4.80),
        ("SKU-S04", "Amoxicilina + Clavulánico 875mg x14", "Antibiótico", "Sólidos", "Comprimidos Recubiertos", "SOL-REC-02", 18000, 18.0, 72000, 14000, 18000, "Vital", 9.60),
        ("SKU-S05", "Omeprazol 20mg x28 Cáps.", "Gastroenterología", "Sólidos", "Cápsulas", "SOL-REC-02", 22000, 14.5, 88000, 41000, 0, "Esencial", 5.90),
        ("SKU-S06", "Atorvastatina 20mg x30 Comp. Rec.", "Cardiovascular", "Sólidos", "Comprimidos Recubiertos", "SOL-REC-02", 20000, 15.5, 65000, 38000, 10000, "Esencial", 6.40),
        ("SKU-S07", "Paracetamol + Fenilefrina Sobres x10", "Respiratorio", "Sólidos", "Sobres", "SOL-SOB-03", 30000, 12.0, 90000, 61000, 0, "Esencial", 3.50),
        ("SKU-S08", "Sales Rehidratación Oral x10 Sobres", "Pediatría", "Sólidos", "Sobres", "SOL-SOB-03", 30000, 11.0, 60000, 45000, 0, "No Esencial", 2.90),
        # No Sólidos
        ("SKU-N01", "Salbutamol Solución Nebulizar 20ml", "Respiratorio", "No Sólidos", "Soluciones", "NOSOL-LIQ-01", 12000, 13.0, 48000, 8500, 12000, "Vital", 7.40),
        ("SKU-N02", "Ambroxol Jarabe Pediátrico 120ml", "Respiratorio", "No Sólidos", "Jarabes", "NOSOL-LIQ-01", 15000, 14.0, 60000, 29000, 0, "Esencial", 4.90),
        ("SKU-N03", "Ibuprofeno Suspensión 4% 90ml", "Analgésico", "No Sólidos", "Jarabes", "NOSOL-LIQ-01", 15000, 14.5, 75000, 21000, 15000, "Esencial", 4.60),
        ("SKU-N04", "Ceftriaxona 1g Inyectable IV", "Antibiótico", "No Sólidos", "Inyectables", "NOSOL-INY-02", 8000, 20.0, 32000, 4200, 8000, "Vital", 14.50),
        ("SKU-N05", "Dexametasona 4mg/ml Ampollas x5", "Corticosteroide", "No Sólidos", "Inyectables", "NOSOL-INY-02", 10000, 17.0, 30000, 19500, 0, "Vital", 11.20),
        ("SKU-N06", "Betametasona + Gentamicina Crema 30g", "Dermatología", "No Sólidos", "Cremas", "NOSOL-SEM-03", 14000, 12.5, 42000, 28000, 0, "No Esencial", 5.40),
    ]
    products = pd.DataFrame(
        products_raw,
        columns=[
            "sku_id", "product_name", "therapeutic_class", "area_type",
            "forma_farmaceutica", "line_id", "lote_estandar_unid", "horas_por_lote",
            "objetivo_mensual_unid", "stock_liberado_pt", "stock_cuarentena_pt",
            "criticidad_ven", "precio_unitario_usd",
        ],
    )

    # 3. Materials (APIs, Excipients, Primary & Secondary Packaging)
    materials_raw = [
        ("MAT-API-01", "Enalapril Maleato API", "API", "kg", 1, 1.8, 28, 7, 50.0, 18, 210.0, "Vital"),
        ("MAT-API-02", "Losartán Potásico API", "API", "kg", 1, 2.0, 35, 8, 100.0, 22, 185.0, "Vital"),
        ("MAT-API-03", "Metformina Clorhidrato API", "API", "kg", 1, 1.5, 21, 6, 500.0, 15, 48.0, "Vital"),
        ("MAT-API-04", "Amoxicilina Trihidrato + Clavulanato", "API", "kg", 1, 2.5, 40, 10, 150.0, 25, 320.0, "Vital"),
        ("MAT-API-05", "Omeprazol Pellets Gastrorresistentes", "API", "kg", 1, 2.2, 30, 8, 100.0, 18, 260.0, "Esencial"),
        ("MAT-API-06", "Atorvastatina Cálcica API", "API", "kg", 1, 1.8, 32, 8, 40.0, 20, 410.0, "Esencial"),
        ("MAT-API-07", "Paracetamol Granulado 90%", "API", "kg", 1, 1.5, 20, 5, 250.0, 15, 35.0, "Esencial"),
        ("MAT-API-08", "Salbutamol Sulfato Micronizado", "API", "kg", 1, 3.0, 45, 12, 10.0, 30, 920.0, "Vital"),
        ("MAT-API-09", "Ambroxol Clorhidrato API", "API", "kg", 1, 1.8, 25, 7, 40.0, 18, 155.0, "Esencial"),
        ("MAT-API-10", "Ibuprofeno Micronizado API", "API", "kg", 1, 1.6, 22, 6, 200.0, 16, 62.0, "Esencial"),
        ("MAT-API-11", "Ceftriaxona Sódica Estéril", "API", "kg", 1, 2.8, 42, 14, 80.0, 28, 490.0, "Vital"),
        ("MAT-API-12", "Dexametasona Fosfato Sódico", "API", "kg", 1, 2.5, 38, 12, 5.0, 25, 1150.0, "Vital"),
        ("MAT-API-13", "Betametasona Dipropionato + Gentamicina", "API", "kg", 1, 2.0, 28, 8, 15.0, 20, 540.0, "No Esencial"),
        ("MAT-EXC-01", "Celulosa Microcristalina PH102", "Excipiente", "kg", 1, 1.2, 14, 4, 400.0, 12, 11.5, "Esencial"),
        ("MAT-EXC-02", "Estearato de Magnesio Vegetal", "Excipiente", "kg", 1, 1.5, 12, 4, 50.0, 12, 16.0, "Esencial"),
        ("MAT-EXC-03", "Opadry Blanco Recubrimiento", "Excipiente", "kg", 1, 2.0, 18, 5, 100.0, 14, 42.0, "Esencial"),
        ("MAT-EXC-04", "Sorbitol 70% Solución USP", "Excipiente", "kg", 1, 1.4, 15, 5, 500.0, 12, 6.8, "Esencial"),
        ("MAT-EXC-05", "Agua Purificada / Inyectable (WFI)", "Excipiente", "L", 0, 0.5, 2, 2, 1000.0, 5, 1.2, "Vital"),
        ("MAT-EXC-06", "Vaselina Sólida / Base Emulsión", "Excipiente", "kg", 1, 1.5, 16, 4, 200.0, 14, 14.0, "No Esencial"),
        ("MAT-EMP-01", "Blíster PVC/PVDC Transparente", "Empaque Primario", "kg", 0, 2.5, 20, 3, 300.0, 15, 19.0, "Esencial"),
        ("MAT-EMP-02", "Foil Aluminio Impreso Blíster", "Empaque Primario", "kg", 0, 2.5, 22, 3, 200.0, 15, 27.0, "Esencial"),
        ("MAT-EMP-03", "Frasco Ámbar PET 120ml c/Tapa Seguridad", "Empaque Primario", "unid", 0, 1.0, 18, 3, 20000.0, 15, 0.42, "Esencial"),
        ("MAT-EMP-04", "Frasco Gotero LDPE 20ml Estéril", "Empaque Primario", "unid", 0, 1.5, 30, 5, 15000.0, 20, 0.65, "Vital"),
        ("MAT-EMP-05", "Vial Vidrio Tipo I + Tapón Butilo", "Empaque Primario", "unid", 0, 1.2, 35, 6, 15000.0, 22, 0.88, "Vital"),
        ("MAT-EMP-06", "Lámina Papel/Alu/PE para Sobres", "Empaque Primario", "kg", 0, 2.8, 20, 3, 250.0, 15, 24.0, "Esencial"),
        ("MAT-EMP-07", "Pomo Aluminio Laqueado 30g", "Empaque Primario", "unid", 0, 1.0, 22, 3, 15000.0, 15, 0.52, "No Esencial"),
        ("MAT-SEC-01", "Estuche Cartulina Genérico Sólidos", "Empaque Secundario", "unid", 0, 1.0, 15, 2, 30000.0, 12, 0.14, "No Esencial"),
        ("MAT-SEC-02", "Estuche Cartulina Líquidos / Estériles", "Empaque Secundario", "unid", 0, 1.0, 15, 2, 20000.0, 12, 0.18, "No Esencial"),
    ]
    materials = pd.DataFrame(
        materials_raw,
        columns=[
            "material_id", "material_name", "category", "uom",
            "requires_fractionation", "merma_fracc_pct", "lead_time_proveedor_dias",
            "lead_time_cc_sla_dias", "moq", "safety_stock_dias",
            "costo_unitario_usd", "criticidad_ven",
        ],
    )

    # 4. BOM (Bill of Materials per unit of finished product)
    bom_rows = [
        # SKU-S01 Enalapril
        ("SKU-S01", "MAT-API-01", 0.00030, 1.02),
        ("SKU-S01", "MAT-EXC-01", 0.00350, 1.01),
        ("SKU-S01", "MAT-EXC-02", 0.00015, 1.01),
        ("SKU-S01", "MAT-EMP-01", 0.00600, 1.03),
        ("SKU-S01", "MAT-EMP-02", 0.00300, 1.03),
        ("SKU-S01", "MAT-SEC-01", 1.00000, 1.01),
        # SKU-S02 Losartán
        ("SKU-S02", "MAT-API-02", 0.00150, 1.02),
        ("SKU-S02", "MAT-EXC-01", 0.00400, 1.01),
        ("SKU-S02", "MAT-EXC-02", 0.00020, 1.01),
        ("SKU-S02", "MAT-EMP-01", 0.00600, 1.03),
        ("SKU-S02", "MAT-EMP-02", 0.00300, 1.03),
        ("SKU-S02", "MAT-SEC-01", 1.00000, 1.01),
        # SKU-S03 Metformina
        ("SKU-S03", "MAT-API-03", 0.05100, 1.02),
        ("SKU-S03", "MAT-EXC-01", 0.00600, 1.01),
        ("SKU-S03", "MAT-EMP-01", 0.01100, 1.03),
        ("SKU-S03", "MAT-SEC-01", 1.00000, 1.01),
        # SKU-S04 Amoxi+Clav
        ("SKU-S04", "MAT-API-04", 0.01400, 1.03),
        ("SKU-S04", "MAT-EXC-01", 0.00400, 1.01),
        ("SKU-S04", "MAT-EXC-03", 0.00080, 1.02),
        ("SKU-S04", "MAT-EMP-02", 0.00450, 1.03),
        ("SKU-S04", "MAT-SEC-01", 1.00000, 1.01),
        # SKU-S05 Omeprazol
        ("SKU-S05", "MAT-API-05", 0.00480, 1.02),
        ("SKU-S05", "MAT-EXC-02", 0.00018, 1.01),
        ("SKU-S05", "MAT-EMP-01", 0.00550, 1.03),
        ("SKU-S05", "MAT-SEC-01", 1.00000, 1.01),
        # SKU-S06 Atorvastatina
        ("SKU-S06", "MAT-API-06", 0.00060, 1.02),
        ("SKU-S06", "MAT-EXC-01", 0.00380, 1.01),
        ("SKU-S06", "MAT-EXC-03", 0.00050, 1.02),
        ("SKU-S06", "MAT-EMP-01", 0.00600, 1.03),
        ("SKU-S06", "MAT-SEC-01", 1.00000, 1.01),
        # SKU-S07 Paracetamol Sobres
        ("SKU-S07", "MAT-API-07", 0.00550, 1.02),
        ("SKU-S07", "MAT-EXC-04", 0.00200, 1.01),
        ("SKU-S07", "MAT-EMP-06", 0.00800, 1.03),
        ("SKU-S07", "MAT-SEC-01", 1.00000, 1.01),
        # SKU-S08 Sales Rehidratación
        ("SKU-S08", "MAT-EXC-04", 0.00300, 1.01),
        ("SKU-S08", "MAT-EMP-06", 0.00750, 1.03),
        ("SKU-S08", "MAT-SEC-01", 1.00000, 1.01),
        # SKU-N01 Salbutamol
        ("SKU-N01", "MAT-API-08", 0.00012, 1.03),
        ("SKU-N01", "MAT-EXC-05", 0.02000, 1.01),
        ("SKU-N01", "MAT-EMP-04", 1.00000, 1.02),
        ("SKU-N01", "MAT-SEC-02", 1.00000, 1.01),
        # SKU-N02 Ambroxol
        ("SKU-N02", "MAT-API-09", 0.00040, 1.02),
        ("SKU-N02", "MAT-EXC-04", 0.03500, 1.01),
        ("SKU-N02", "MAT-EXC-05", 0.08000, 1.01),
        ("SKU-N02", "MAT-EMP-03", 1.00000, 1.01),
        ("SKU-N02", "MAT-SEC-02", 1.00000, 1.01),
        # SKU-N03 Ibuprofeno Susp
        ("SKU-N03", "MAT-API-10", 0.00360, 1.02),
        ("SKU-N03", "MAT-EXC-04", 0.03000, 1.01),
        ("SKU-N03", "MAT-EXC-05", 0.05500, 1.01),
        ("SKU-N03", "MAT-EMP-03", 1.00000, 1.01),
        ("SKU-N03", "MAT-SEC-02", 1.00000, 1.01),
        # SKU-N04 Ceftriaxona
        ("SKU-N04", "MAT-API-11", 0.00105, 1.03),
        ("SKU-N04", "MAT-EMP-05", 1.00000, 1.02),
        ("SKU-N04", "MAT-SEC-02", 1.00000, 1.01),
        # SKU-N05 Dexametasona
        ("SKU-N05", "MAT-API-12", 0.00004, 1.03),
        ("SKU-N05", "MAT-EXC-05", 0.01000, 1.01),
        ("SKU-N05", "MAT-EMP-05", 5.00000, 1.02),
        ("SKU-N05", "MAT-SEC-02", 1.00000, 1.01),
        # SKU-N06 Crema
        ("SKU-N06", "MAT-API-13", 0.00018, 1.02),
        ("SKU-N06", "MAT-EXC-06", 0.02500, 1.02),
        ("SKU-N06", "MAT-EMP-07", 1.00000, 1.01),
        ("SKU-N06", "MAT-SEC-02", 1.00000, 1.01),
    ]
    bom = pd.DataFrame(bom_rows, columns=["sku_id", "material_id", "qty_per_unit", "scrap_factor"])

    # 5. Inventory Lots (Carefully crafted GMP statuses to showcase real planning cases)
    # Specifically, some critical materials have low LIBERADO and high CUARENTENA_CC!
    lot_specs = [
        # MAT-API-01 Enalapril: healthy liberado + some fraccionado
        ("L-26101", "MAT-API-01", "Quimica Sur S.A.", "Tier 1", 42.0, "LIBERADO", 45, 540, 0, "HPLC", 0, 0),
        ("L-26102", "MAT-API-01", "Quimica Sur S.A.", "Tier 1", 12.0, "FRACCIONADO", 15, 520, 0, "HPLC", 0, 0),
        # MAT-API-02 Losartán: LOW LIBERADO, HUGE CUARENTENA_CC -> QC activation needed!
        ("L-26103", "MAT-API-02", "IndoPharma API", "Tier 2", 38.0, "LIBERADO", 60, 480, 0, "HPLC", 0, 0),
        ("L-26104", "MAT-API-02", "IndoPharma API", "Tier 2", 160.0, "CUARENTENA_CC", 9, 600, 9, "HPLC", 1, 1),
        # MAT-API-03 Metformina: good
        ("L-26105", "MAT-API-03", "ChemGlobal", "Tier 1", 4800.0, "LIBERADO", 30, 500, 0, "Fisicoquímico", 0, 0),
        ("L-26106", "MAT-API-03", "ChemGlobal", "Tier 1", 1100.0, "FRACCIONADO", 12, 490, 0, "Fisicoquímico", 0, 0),
        # MAT-API-04 Amoxi+Clav: CRITICAL SHORTAGE - tiny liberado, some blocked, large quarantine!
        ("L-26107", "MAT-API-04", "BioSynth Italia", "Tier 1", 180.0, "LIBERADO", 55, 420, 0, "Microbiología + HPLC", 0, 0),
        ("L-26108", "MAT-API-04", "BioSynth Italia", "Tier 1", 50.0, "BLOQUEADO", 40, 400, 0, "Microbiología + HPLC", 1, 0),
        ("L-26109", "MAT-API-04", "BioSynth Italia", "Tier 2", 620.0, "CUARENTENA_CC", 11, 550, 11, "Microbiología + HPLC", 1, 1),
        # MAT-API-05 Omeprazol
        ("L-26110", "MAT-API-05", "MedFine", "Tier 1", 520.0, "LIBERADO", 35, 510, 0, "HPLC", 0, 0),
        ("L-26111", "MAT-API-05", "MedFine", "Tier 1", 120.0, "CUARENTENA_CC", 4, 590, 4, "HPLC", 0, 0),
        # MAT-API-06 Atorvastatina
        ("L-26112", "MAT-API-06", "Quimica Sur S.A.", "Tier 1", 68.0, "LIBERADO", 28, 600, 0, "HPLC", 0, 0),
        # MAT-API-07 Paracetamol
        ("L-26113", "MAT-API-07", "ChemGlobal", "Tier 1", 820.0, "LIBERADO", 25, 450, 0, "Fisicoquímico", 0, 0),
        # MAT-API-08 Salbutamol: CRITICAL - almost zero liberado, lot stuck in QC (Tier 3 + Micro+HPLC)!
        ("L-26114", "MAT-API-08", "AeroActive Labs", "Tier 3", 1.8, "LIBERADO", 70, 390, 0, "Microbiología + HPLC", 0, 0),
        ("L-26115", "MAT-API-08", "AeroActive Labs", "Tier 3", 9.5, "CUARENTENA_CC", 13, 560, 13, "Microbiología + HPLC", 1, 1),
        # MAT-API-09 Ambroxol
        ("L-26116", "MAT-API-09", "MedFine", "Tier 2", 34.0, "LIBERADO", 40, 490, 0, "HPLC", 0, 0),
        ("L-26117", "MAT-API-09", "MedFine", "Tier 2", 25.0, "CUARENTENA_CC", 5, 580, 5, "HPLC", 0, 0),
        # MAT-API-10 Ibuprofeno
        ("L-26118", "MAT-API-10", "ChemGlobal", "Tier 1", 320.0, "LIBERADO", 30, 520, 0, "Fisicoquímico", 0, 0),
        ("L-26119", "MAT-API-10", "ChemGlobal", "Tier 1", 180.0, "FRACCIONADO", 8, 520, 0, "Fisicoquímico", 0, 0),
        # MAT-API-11 Ceftriaxona Estéril: CRITICAL - low liberado + quarantine!
        ("L-26120", "MAT-API-11", "SterileAPI GmbH", "Tier 2", 11.0, "LIBERADO", 65, 380, 0, "Microbiología + HPLC", 0, 0),
        ("L-26121", "MAT-API-11", "SterileAPI GmbH", "Tier 2", 48.0, "CUARENTENA_CC", 12, 540, 12, "Microbiología + HPLC", 0, 1),
        # MAT-API-12 Dexametasona
        ("L-26122", "MAT-API-12", "BioSynth Italia", "Tier 1", 3.4, "LIBERADO", 25, 600, 0, "Microbiología + HPLC", 0, 0),
        # MAT-API-13 Betametasona
        ("SKU-N06-L", "MAT-API-13", "MedFine", "Tier 2", 14.0, "LIBERADO", 32, 510, 0, "HPLC", 0, 0),
        # Excipientes & Packaging
        ("L-26124", "MAT-EXC-01", "ExcipientAR", "Tier 1", 2100.0, "LIBERADO", 20, 620, 0, "Fisicoquímico", 0, 0),
        ("L-26125", "MAT-EXC-01", "ExcipientAR", "Tier 1", 400.0, "FRACCIONADO", 6, 620, 0, "Fisicoquímico", 0, 0),
        ("L-26126", "MAT-EXC-02", "ExcipientAR", "Tier 1", 110.0, "LIBERADO", 24, 580, 0, "Fisicoquímico", 0, 0),
        ("L-26127", "MAT-EXC-03", "ColorCoat", "Tier 2", 140.0, "LIBERADO", 29, 480, 0, "Fisicoquímico", 0, 0),
        ("L-26128", "MAT-EXC-03", "ColorCoat", "Tier 2", 80.0, "CUARENTENA_CC", 6, 540, 6, "Fisicoquímico", 1, 0),
        ("L-26129", "MAT-EXC-04", "Quimica Sur S.A.", "Tier 1", 5200.0, "LIBERADO", 15, 420, 0, "Fisicoquímico", 0, 0),
        ("L-26130", "MAT-EXC-05", "Planta WFI Interna", "Tier 1", 25000.0, "LIBERADO", 1, 30, 0, "Microbiología + HPLC", 0, 0),
        ("L-26131", "MAT-EXC-06", "ExcipientAR", "Tier 1", 1600.0, "LIBERADO", 22, 540, 0, "Fisicoquímico", 0, 0),
        ("L-26132", "MAT-EMP-01", "PackFarma S.A.", "Tier 1", 3200.0, "LIBERADO", 18, 720, 0, "Fisicoquímico", 0, 0),
        ("L-26133", "MAT-EMP-02", "AluPrint Arg", "Tier 2", 950.0, "LIBERADO", 30, 720, 0, "Fisicoquímico", 0, 0),
        ("L-26134", "MAT-EMP-02", "AluPrint Arg", "Tier 2", 450.0, "CUARENTENA_CC", 4, 720, 4, "Fisicoquímico", 0, 1),
        ("L-26135", "MAT-EMP-03", "VidrioPlast", "Tier 1", 135000.0, "LIBERADO", 20, 900, 0, "Fisicoquímico", 0, 0),
        ("L-26136", "MAT-EMP-04", "PackFarma S.A.", "Tier 2", 26000.0, "LIBERADO", 28, 720, 0, "Microbiología + HPLC", 0, 0),
        ("L-26137", "MAT-EMP-04", "PackFarma S.A.", "Tier 2", 25000.0, "CUARENTENA_CC", 7, 720, 7, "Microbiología + HPLC", 0, 1),
        ("L-26138", "MAT-EMP-05", "Schott Vial Arg", "Tier 1", 110000.0, "LIBERADO", 25, 900, 0, "Microbiología + HPLC", 0, 0),
        ("L-26139", "MAT-EMP-06", "AluPrint Arg", "Tier 1", 1500.0, "LIBERADO", 19, 720, 0, "Fisicoquímico", 0, 0),
        ("L-26140", "MAT-EMP-07", "PackFarma S.A.", "Tier 1", 65000.0, "LIBERADO", 24, 720, 0, "Fisicoquímico", 0, 0),
        ("L-26141", "MAT-SEC-01", "Grafica Munro", "Tier 1", 580000.0, "LIBERADO", 12, 900, 0, "Fisicoquímico", 0, 0),
        ("L-26142", "MAT-SEC-02", "Grafica Munro", "Tier 1", 310000.0, "LIBERADO", 14, 900, 0, "Fisicoquímico", 0, 0),
    ]
    lots_rows = []
    for (lot_id, mat_id, sup, tier, qty, status, rec_days_ago, exp_days, q_days, assay, dev, urg) in lot_specs:
        lots_rows.append({
            "lot_id": lot_id if lot_id != "SKU-N06-L" else "L-26123",
            "material_id": mat_id,
            "supplier_name": sup,
            "supplier_tier": tier,
            "qty": qty,
            "gmp_status": status,
            "received_date": (REF_DATE - timedelta(days=rec_days_ago)).isoformat(),
            "expiry_date": (REF_DATE + timedelta(days=exp_days)).isoformat(),
            "days_in_quarantine": q_days,
            "qc_assay_complexity": assay,
            "prior_deviation_flag": dev,
            "urgent_flag": urg,
        })
    inventory_lots = pd.DataFrame(lots_rows)

    # 6. Purchase Orders & Requisitions
    po_specs = [
        ("OC-2026-881", "MAT-API-02", "REQ-4401", "IndoPharma API", 200.0, -25, 8, "EN_TRANSITO", "Crítica"),
        ("OC-2026-882", "MAT-API-04", "REQ-4405", "BioSynth Italia", 500.0, -18, 18, "OC_EMITIDA", "Crítica"),
        ("OC-2026-883", "MAT-API-08", "REQ-4409", "AeroActive Labs", 15.0, -10, 32, "OC_EMITIDA", "Crítica"),
        ("OC-2026-884", "MAT-API-11", "REQ-4412", "SterileAPI GmbH", 80.0, -20, 14, "EN_TRANSITO", "Crítica"),
        ("OC-2026-885", "MAT-API-01", "REQ-4418", "Quimica Sur S.A.", 60.0, -12, 12, "OC_EMITIDA", "Normal"),
        ("OC-2026-886", "MAT-EMP-02", "REQ-4422", "AluPrint Arg", 600.0, -14, 6, "RECIBIDO_CC", "Alta"),
        ("OC-2026-887", "MAT-EMP-04", "REQ-4425", "PackFarma S.A.", 30000.0, -8, 19, "OC_EMITIDA", "Alta"),
        ("REQ-4430", "MAT-API-09", "REQ-4430", "MedFine", 50.0, -2, 25, "REQUISICION", "Alta"),
        ("REQ-4431", "MAT-EXC-03", "REQ-4431", "ColorCoat", 150.0, -1, 18, "REQUISICION", "Normal"),
    ]
    purchase_orders = pd.DataFrame([
        {
            "po_id": po, "material_id": mat, "req_id": req, "supplier_name": sup,
            "qty_ordered": qty,
            "order_date": (REF_DATE + timedelta(days=od)).isoformat(),
            "eta_date": (REF_DATE + timedelta(days=eta)).isoformat(),
            "status": st, "priority_level": pr,
        }
        for (po, mat, req, sup, qty, od, eta, st, pr) in po_specs
    ])

    # 7. Historical QC Release Records (720 rows for ML Delay Prediction)
    qc_rows = []
    mat_ids = materials["material_id"].tolist()
    mat_cat = dict(zip(materials["material_id"], materials["category"]))
    mat_sla = dict(zip(materials["material_id"], materials["lead_time_cc_sla_dias"]))

    for _ in range(720):
        m_id = rng.choice(mat_ids)
        cat = mat_cat[m_id]
        sla = int(mat_sla[m_id])
        tier = rng.choice(["Tier 1", "Tier 2", "Tier 3"], p=[0.52, 0.33, 0.15])
        if cat == "API":
            assay = rng.choice(["HPLC", "Microbiología + HPLC", "Fisicoquímico"], p=[0.55, 0.30, 0.15])
        elif cat == "Empaque Primario":
            assay = rng.choice(["Fisicoquímico", "Microbiología + HPLC"], p=[0.70, 0.30])
        else:
            assay = rng.choice(["Fisicoquímico", "HPLC"], p=[0.82, 0.18])

        urgent = int(rng.random() < 0.25)
        prior_dev = int(rng.random() < (0.08 if tier == "Tier 1" else 0.22 if tier == "Tier 2" else 0.38))
        month_num = int(rng.integers(1, 13))

        # Structural DGP for actual QC release days
        base = float(sla)
        tier_eff = {"Tier 1": -0.8, "Tier 2": 1.6, "Tier 3": 4.2}[tier]
        assay_eff = {"Fisicoquímico": -0.6, "HPLC": 1.4, "Microbiología + HPLC": 4.8}[assay]
        dev_eff = 5.5 if prior_dev else 0.0
        urg_eff = -1.3 if urgent else 0.0
        season_eff = 1.4 if month_num in (1, 2, 7, 12) else 0.0  # vacation/peak months
        noise = rng.normal(0, 1.5)

        actual_days = max(1.0, round(base + tier_eff + assay_eff + dev_eff + urg_eff + season_eff + noise, 1))
        delayed = int(actual_days > sla + 1.0)
        qc_rows.append({
            "material_id": m_id,
            "category": cat,
            "supplier_tier": tier,
            "qc_assay_complexity": assay,
            "urgent_flag": urgent,
            "prior_deviation_flag": prior_dev,
            "month_num": month_num,
            "sla_days": sla,
            "actual_qc_days": actual_days,
            "delayed_flag": delayed,
        })
    qc_history = pd.DataFrame(qc_rows)

    # 8. Historical Demand (24 months: 2025-01 to 2026-12)
    demand_rows = []
    start_year, start_month = 2025, 1
    for _, p_row in products.iterrows():
        sku = p_row["sku_id"]
        tclass = p_row["therapeutic_class"]
        base_demand = p_row["objetivo_mensual_unid"] * 0.94

        for idx in range(24):
            y = start_year + (start_month - 1 + idx) // 12
            m = (start_month - 1 + idx) % 12 + 1
            ym = f"{y:04d}-{m:02d}"

            # Argentine Southern Hemisphere seasonality: winter peaks in Jun-Aug (m=6,7,8)
            if tclass in ("Respiratorio", "Antibiótico", "Analgésico"):
                seasonal = 1.0 + 0.28 * np.cos(2 * np.pi * (m - 7) / 12.0)
            elif tclass in ("Dermatología", "Pediatría"):
                seasonal = 1.0 + 0.16 * np.cos(2 * np.pi * (m - 1) / 12.0)
            else:
                seasonal = 1.0 + 0.05 * np.sin(2 * np.pi * m / 12.0)

            trend = 1.0 + 0.004 * idx
            expected = base_demand * seasonal * trend
            actual = int(max(1000, rng.normal(expected, expected * 0.07)))
            forecast_bl = int(round(expected * rng.uniform(0.96, 1.04)))
            demand_rows.append({
                "sku_id": sku,
                "year_month": ym,
                "month_num": m,
                "actual_units": actual,
                "forecast_baseline_units": forecast_bl,
            })
    demand_history = pd.DataFrame(demand_rows)

    # 9. Weekly Production Schedule (4 weeks of current monthly plan: Sem 1..Sem 4)
    # Designed so SOL-COMP-01 and NOSOL-INY-02 show high load / bottlenecks
    sched_specs = [
        ("OP-2601", "SKU-S02", "SOL-COMP-01", "Sem 1", 2, "EN_ELABORACION", 1),
        ("OP-2602", "SKU-S01", "SOL-COMP-01", "Sem 1", 2, "EN_FRACCIONAMIENTO", 2),
        ("OP-2603", "SKU-S03", "SOL-COMP-01", "Sem 1", 2, "PLANIFICADA", 4),
        ("OP-2604", "SKU-S02", "SOL-COMP-01", "Sem 2", 3, "PLANIFICADA", 1),
        ("OP-2605", "SKU-S01", "SOL-COMP-01", "Sem 2", 2, "PLANIFICADA", 2),
        ("OP-2606", "SKU-S03", "SOL-COMP-01", "Sem 3", 2, "PLANIFICADA", 3),
        ("OP-2607", "SKU-S02", "SOL-COMP-01", "Sem 4", 2, "PLANIFICADA", 2),

        ("OP-2608", "SKU-S04", "SOL-REC-02", "Sem 1", 2, "EN_FRACCIONAMIENTO", 1),
        ("OP-2609", "SKU-S05", "SOL-REC-02", "Sem 1", 2, "EN_ELABORACION", 3),
        ("OP-2610", "SKU-S06", "SOL-REC-02", "Sem 2", 2, "PLANIFICADA", 4),
        ("OP-2611", "SKU-S04", "SOL-REC-02", "Sem 2", 2, "PLANIFICADA", 1),
        ("OP-2612", "SKU-S05", "SOL-REC-02", "Sem 3", 2, "PLANIFICADA", 3),

        ("OP-2613", "SKU-S07", "SOL-SOB-03", "Sem 1", 2, "COMPLETADA", 3),
        ("OP-2614", "SKU-S08", "SOL-SOB-03", "Sem 2", 1, "PLANIFICADA", 5),
        ("OP-2615", "SKU-S07", "SOL-SOB-03", "Sem 3", 1, "PLANIFICADA", 4),

        ("OP-2616", "SKU-N01", "NOSOL-LIQ-01", "Sem 1", 2, "EN_FRACCIONAMIENTO", 1),
        ("OP-2617", "SKU-N03", "NOSOL-LIQ-01", "Sem 1", 2, "EN_ELABORACION", 2),
        ("OP-2618", "SKU-N02", "NOSOL-LIQ-01", "Sem 2", 2, "PLANIFICADA", 3),
        ("OP-2619", "SKU-N01", "NOSOL-LIQ-01", "Sem 2", 2, "PLANIFICADA", 1),
        ("OP-2620", "SKU-N03", "NOSOL-LIQ-01", "Sem 3", 3, "PLANIFICADA", 2),

        ("OP-2621", "SKU-N04", "NOSOL-INY-02", "Sem 1", 2, "EN_FRACCIONAMIENTO", 1),
        ("OP-2622", "SKU-N05", "NOSOL-INY-02", "Sem 1", 2, "EN_ELABORACION", 2),
        ("OP-2623", "SKU-N04", "NOSOL-INY-02", "Sem 2", 2, "PLANIFICADA", 1),
        ("OP-2624", "SKU-N05", "NOSOL-INY-02", "Sem 3", 1, "PLANIFICADA", 3),

        ("OP-2625", "SKU-N06", "NOSOL-SEM-03", "Sem 1", 2, "COMPLETADA", 4),
        ("OP-2626", "SKU-N06", "NOSOL-SEM-03", "Sem 3", 1, "PLANIFICADA", 5),
    ]
    prod_lookup = products.set_index("sku_id")
    po_rows = []
    for (oid, sku, line_id, wk, batches, status, prio) in sched_specs:
        lote_u = int(prod_lookup.loc[sku, "lote_estandar_unid"])
        hrs_b = float(prod_lookup.loc[sku, "horas_por_lote"])
        po_rows.append({
            "order_id": oid,
            "sku_id": sku,
            "line_id": line_id,
            "week_label": wk,
            "planned_batches": batches,
            "planned_units": batches * lote_u,
            "required_hours": round(batches * hrs_b, 1),
            "status": status,
            "priority_rank": prio,
        })
    production_orders = pd.DataFrame(po_rows)

    # Create DB and load all tables
    if db_path.exists():
        db_path.unlink()

    schema_sql = (root / "sql" / "schema.sql").read_text(encoding="utf-8")
    with sqlite3.connect(db_path) as conn:
        conn.executescript(schema_sql)
        plant_lines.to_sql("plant_lines", conn, if_exists="append", index=False)
        products.to_sql("products", conn, if_exists="append", index=False)
        materials.to_sql("materials", conn, if_exists="append", index=False)
        bom.to_sql("bom", conn, if_exists="append", index=False)
        inventory_lots.to_sql("inventory_lots", conn, if_exists="append", index=False)
        purchase_orders.to_sql("purchase_orders", conn, if_exists="append", index=False)
        qc_history.to_sql("qc_history", conn, if_exists="append", index=False)
        demand_history.to_sql("demand_history", conn, if_exists="append", index=False)
        production_orders.to_sql("production_orders", conn, if_exists="append", index=False)

    if export_csv:
        for name, df in [
            ("plant_lines", plant_lines),
            ("products", products),
            ("materials", materials),
            ("bom", bom),
            ("inventory_lots", inventory_lots),
            ("purchase_orders", purchase_orders),
            ("qc_history", qc_history),
            ("demand_history", demand_history),
            ("production_orders", production_orders),
        ]:
            df.to_csv(csv_dir / f"{name}.csv", index=False)

    return db_path


if __name__ == "__main__":
    out = generate_dataset()
    print(f"Database generated successfully at: {out}")
