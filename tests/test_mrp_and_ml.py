"""Automated tests for SQL queries, ML models, MRP engine, and FastAPI endpoints."""

from fastapi.testclient import TestClient

from app.main import app
from src.db import parse_named_queries, run_named_query, run_readonly_sql
from src.mrp_engine import ControlTowerEngine, SimulationParams


def test_named_sql_queries_execute():
    queries = parse_named_queries()
    assert len(queries) == 4
    for name in queries:
        df = run_named_query(name)
        assert not df.empty, f"Named query {name} returned empty DataFrame"


def test_readonly_sql_blocks_mutation():
    try:
        run_readonly_sql("DROP TABLE products;")
        assert False, "Expected ValueError for DROP statement"
    except ValueError:
        pass


def test_mrp_and_ml_simulation():
    engine = ControlTowerEngine()
    base = engine.run_simulation(SimulationParams())
    assert base["ml_metrics"]["qc_model"]["roc_auc"] > 0.80
    assert base["ml_metrics"]["demand_model"]["avg_backtest_mape_pct"] < 15.0
    assert len(base["area_summary"]) == 2

    # What-If: +25% demand surge should not decrease suggested batches or critical SKUs
    surge = engine.run_simulation(SimulationParams(demand_multiplier=1.25))
    assert surge["kpis"]["suggested_prod_batches"] >= base["kpis"]["suggested_prod_batches"]

    # What-If: Including QC quarantine stock should increase or preserve coverage days
    with_qc = engine.run_simulation(SimulationParams(include_qc_in_coverage=True))
    assert with_qc["kpis"]["blocked_fraccionamiento_skus"] <= base["kpis"]["blocked_fraccionamiento_skus"]


def test_fastapi_endpoints():
    client = TestClient(app)
    assert client.get("/api/health").status_code == 200
    assert client.get("/favicon.ico").status_code == 204
    r_dash = client.get("/api/dashboard?area=SOLIDOS&demand_pct=10")
    assert r_dash.status_code == 200
    payload = r_dash.json()
    assert len(payload["skus"]) == 8
    assert all(s["area_type"] == "Sólidos" for s in payload["skus"])

    r_nosol = client.get("/api/dashboard?area=NO_SOLIDOS&include_qc=true&qc_extra_delay=10")
    assert r_nosol.status_code == 200
    nosol_payload = r_nosol.json()
    assert len(nosol_payload["skus"]) == 6
    assert all(s["area_type"] == "No Sólidos" for s in nosol_payload["skus"])

    r_sql = client.post("/api/sql/run", json={"sql": "SELECT COUNT(*) AS n FROM products"})
    assert r_sql.status_code == 200
    assert r_sql.json()["rows"][0]["n"] == 14
