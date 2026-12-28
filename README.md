# Torre de Control MRP & Planeamiento Farmacéutico GMP (*Sólidos y No Sólidos*)

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Scikit-Learn](https://img.shields.io/badge/Scikit--Learn-Gradient%20Boosting%20%26%20Ridge-F7931E?logo=scikit-learn&logoColor=white)](https://scikit-learn.org/)
[![SQLite](https://img.shields.io/badge/SQL-SQLite%20CTEs%20%26%20Window%20Functions-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Sistema analítico, estadístico y predictivo **end-to-end** diseñado para la **Programación de la Producción y Gestión de la Cadena de Suministro (SCM)** en la industria farmacéutica bajo normativa **GMP** (*Good Manufacturing Practices*).

El proyecto integra un **modelo relacional en SQL**, un motor de **explosión MRP con estados de calidad GMP**, modelos de **Machine Learning supervisado y series temporales** en `scikit-learn`, y una **aplicación web interactiva en FastAPI** con simulador de escenarios *What-If*.

---

## 1. Planteamiento del Problema e Hipótesis de Trabajo

En una planta farmacéutica con líneas diferenciadas de **Sólidos** (comprimidos, cápsulas, sobres) y **No Sólidos** (jarabes, soluciones, inyectables, cremas), el planeamiento tradicional basado únicamente en el *stock contable* del ERP falla por tres restricciones críticas del sector:

1. **Disponibilidad GMP vs. Stock Físico:** Un principio activo (API) o material de empaque primario en `CUARENTENA_CC` o `BLOQUEADO` no puede ingresar a la **Unidad de Fraccionamiento** ni ser consumido en producción, aunque figure en depósito.
2. **Incertidumbre en Control de Calidad (CC):** Los ensayos analíticos (`HPLC`, `Microbiología + HPLC`) presentan variabilidad estacional y por *Tier* de proveedor. Detectar tarde un desvío de *SLA* genera quiebres de línea en productos críticos (`VEN`).
3. **Tiempos Improductivos por Cambio de Formato y Limpieza GMP:** La capacidad efectiva de planta depende tanto de las horas-máquina por lote como de las horas de limpieza validada entre órdenes (*changeover*) y del *OEE* de cada línea.

---

## 2. Arquitectura del Sistema y Modelo de Datos

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                     CAPA DE DATOS RELACIONAL (SQLite)                   │
│  plant_lines · products · materials · bom · inventory_lots ·            │
│  purchase_orders · qc_history (720) · demand_history (24m) · prod_orders│
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
         ┌──────────────────────┼──────────────────────┐
         ▼                      ▼                      ▼
┌─────────────────┐   ┌───────────────────┐   ┌───────────────────────────┐
│  Motor SQL      │   │ Modelos ML        │   │ Motor MRP & Capacidad     │
│  (CTEs & Window │   │ (Scikit-Learn)    │   │ (Explosión + OEE + WhatIf)│
│  Functions)     │   │ GBoost + Ridge    │   │ Fracc., DOS, MOQ, Líneas  │
└────────┬────────┘   └─────────┬─────────┘   └─────────────┬─────────────┘
         │                      │                           │
         └──────────────────────┼───────────────────────────┘
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│               API REST (FastAPI) + Torre de Control Web (SVG/JS)        │
│   Simulador What-If · 5 Módulos Operativos · Explorador SQL Read-Only   │
└─────────────────────────────────────────────────────────────────────────┘
```

El esquema relacional ([`sql/schema.sql`](sql/schema.sql)) modela **9 tablas normalizadas** con integridad referencial (`FOREIGN KEY`), restricciones de dominio (`CHECK` sobre áreas `Sólidos`/`No Sólidos`, estados GMP y criticidad sanitaria `VEN`) e índices compuestos para consultas analíticas.

---

## 3. Formulación Matemática y Modelos Analíticos

### 3.1. Explosión MRP con Merma de Fraccionamiento y Stock GMP (Módulo 1)
Para cada material $m$ y SKU terminado $p$, el requerimiento bruto mensual $R_m$ incorpora el factor de *scrap* en elaboración $s_{p,m}$ y la merma de pesada en la Unidad de Fraccionamiento $\delta_m$:

$$R_m = \sum_{p \in \text{BOM}(m)} \hat{D}_{p, t+1} \cdot q_{p,m} \cdot s_{p,m} \cdot \left(1 + \frac{\delta_m}{100}\right)$$

El inventario disponible real se calcula estrictamente sobre lotes en estado `LIBERADO` o `FRACCIONADO`:

$$I_m^{\text{real}} = \sum_{l \in \text{Lotes}(m)} \mathbb{I}(\text{estado}_l \in \{\text{LIBERADO}, \text{FRACCIONADO}\}) \cdot Q_l$$

Un SKU alcanza **100% de *Readiness* de Fraccionamiento** únicamente cuando $I_m^{\text{real}}$ cubre al menos un lote estándar de todos los materiales de su lista de materiales (BOM).

### 3.2. Predicción de Atrasos en Control de Calidad (Módulo 2 — Machine Learning)
Sobre un histórico sintético calibrado de $N = 720$ ensayos de recepción (`qc_history`), se entrenaron dos modelos `GradientBoosting` (`n_estimators=120`, `max_depth=3`, `learning_rate=0.06`) mediante *pipeline* con `OneHotEncoder` y partición estratificada (`78%` entrenamiento / `22%` evaluación):

- **Clasificador (`GradientBoostingClassifier`):** Estima $P(\text{atraso}_l > \text{SLA}_m + 1\text{d} \mid \mathbf{x}_l)$ considerando complejidad del ensayo, *Tier* del proveedor, desvíos previos, prioridad urgente y estacionalidad mensual.
- **Regresor (`GradientBoostingRegressor`):** Estima la duración total esperada en días hasta la liberación GMP.

| Métrica de Evaluación (Test Set, $n=159$) | Resultado |
| :--- | :---: |
| **ROC-AUC** (Clasificación de desvío de SLA) | **0.926** |
| **Accuracy** | **83.6%** |
| **MAE** (Error absoluto medio en días de liberación) | **1.27 días** |

### 3.3. Pronóstico Estacional de Demanda y Stock de Seguridad Dinámico (Módulo 3)
Para cada SKU $p$ con 24 meses de historia ($t = 0, \dots, 23$), la demanda mensual $D_{p,t}$ se modela mediante **Regresión Ridge** ($\alpha = 1.5$) sobre tendencia lineal y armónicos cíclicos de Fourier ($k = 1, 2$) para capturar la estacionalidad respiratoria/invernal del hemisferio sur:

$$\hat{D}_{p,t} = \beta_0 + \beta_1 t + \sum_{k=1}^{2} \left[ \gamma_k \sin\left(\frac{2\pi k \cdot \text{mes}_t}{12}\right) + \phi_k \cos\left(\frac{2\pi k \cdot \text{mes}_t}{12}\right) \right]$$

- **Validación *Out-of-Time* (últimos 3 meses):** **MAPE promedio = 6.29%** entre los 14 SKUs.
- **Stock de Seguridad Estadístico (nivel de servicio 95%, $z = 1.65$):**

$$SS_p = z \cdot \sigma_{p,\text{diaria}} \cdot \sqrt{L_{\text{ciclo}}}$$

- **Días de Cobertura (DOS) y Armado de Órdenes:** Se evalúan bajo escenario conservador (*Solo Liberado*) y escenario potencial (*Con Cuarentena CC*), proponiendo lotes de producción múltiplos del lote estándar y requisiciones de compra restringidas a $Q_{\text{OC}} \ge \text{MOQ}$.

### 3.4. Carga de Capacidad de Planta y Priorización Semanal (Módulo 4)
La utilización semanal $U_{j,w}$ de cada línea productiva $j$ en la semana $w$ incorpora las horas de limpieza y cambio de formato GMP ($h_{\text{chg}}$) por cada transición entre órdenes $N_{j,w}$:

$$U_{j,w} = \frac{\sum_{o \in (j,w)} h_o + \max(0, N_{j,w} - 1) \cdot h_{\text{chg}, j}}{H_{\text{base}, j} \cdot \text{OEE}_j} \times 100\%$$

Las líneas con $U_{j,w} \ge 90\%$ se señalan automáticamente como **cuellos de botella**, y las órdenes semanales se rankean mediante un *Score de Prioridad* ponderado por criticidad sanitaria (`VEN`: Vital > Esencial > No Esencial), déficit de cobertura y *Readiness* en fraccionamiento.

---

## 4. Vistas de la Aplicación (Dashboard Interactivo)

### Módulo 3 — Coberturas (DOS), Pronóstico Estacional y Matriz de Órdenes
![Coberturas y Forecast ML](docs/images/01_coberturas_demanda.png)

### Módulo 2 — Cola de Activación con Compras & Control de Calidad (ML)
![Compras y Calidad ML](docs/images/02_compras_calidad_ml.png)

### Módulo 1 — Explosión MRP, Estado GMP y Unidad de Fraccionamiento
![Abastecimiento y Fraccionamiento](docs/images/03_abastecimiento_mrp.png)

### Módulo 4 — Capacidad de Planta (*Sólidos vs. No Sólidos*) y Prioridades Semanales
![Capacidad de Planta](docs/images/04_capacidad_planta.png)

### Explorador SQL Analítico (*CTEs y Window Functions*)
![Explorador SQL](docs/images/05_explorador_sql.png)

---

## 5. Reproducibilidad y Pruebas Automatizadas

```bash
# 1. Clonar el repositorio e instalar dependencias
git clone https://github.com/emilianohtoro-dev/pharma-mrp-control-tower.git
cd pharma-mrp-control-tower
pip install -r requirements.txt

# 2. (Opcional) Regenerar la base de datos SQLite y archivos CSV (semilla fija SEED=42)
python3 data/generate_data.py

# 3. Ejecutar la suite de pruebas (SQL, invariantes MRP/ML y endpoints FastAPI)
pytest -v

# 4. Iniciar la Torre de Control
uvicorn app.main:app --reload --port 8000
```

Abrir `http://127.0.0.1:8000` en el navegador.

---

## 6. Estructura del Repositorio

- `app/main.py` — API REST en FastAPI (`/api/dashboard`, `/api/sql/presets`, `/api/sql/run`).
- `app/static/` — Frontend interactivo sin dependencias externas (HTML5, CSS3, JS Vanilla y gráficos SVG de precisión).
- `data/generate_data.py` — Generador determinístico (`SEED=42`) del dataset farmacéutico GMP en SQLite y CSV.
- `sql/schema.sql` y `sql/analytics_queries.sql` — DDL relacional y consultas analíticas con CTEs y *Window Functions*.
- `src/ml_models.py` — Modelos de `scikit-learn` (clasificación/regresión de atrasos en CC y forecast estacional).
- `src/mrp_engine.py` — Motor integrado de MRP, coberturas, prioridades y simulador *What-If*.
- `tests/test_mrp_and_ml.py` — Pruebas unitarias y de integración con `pytest`.
- `CV_GUIDE.md` — Síntesis de impacto técnico y guía de defensa para entrevistas en el sector farmacéutico.
