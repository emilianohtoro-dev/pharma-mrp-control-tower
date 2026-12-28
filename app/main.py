"""
FastAPI Backend for Pharma MRP & Production Control Tower.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src.db import parse_named_queries, run_named_query, run_readonly_sql
from src.mrp_engine import ControlTowerEngine, SimulationParams

APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"

app = FastAPI(
    title="Pharma MRP & Production Control Tower",
    description="API de Planeamiento Farmacéutico GMP: MRP, Cuarentena CC (ML), Coberturas y Capacidad Sólidos/No Sólidos.",
    version="1.0.0",
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

engine = ControlTowerEngine()

AREA_MAP = {
    "ALL": "ALL",
    "SOLIDOS": "Sólidos",
    "Sólidos": "Sólidos",
    "NO_SOLIDOS": "No Sólidos",
    "No Sólidos": "No Sólidos",
}


class SqlRequest(BaseModel):
    sql: str


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    return Response(status_code=204)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/dashboard")
def get_dashboard(
    demand_pct: float = Query(0.0, ge=-40.0, le=80.0),
    qc_extra_delay: float = Query(0.0, ge=0.0, le=30.0),
    include_qc: bool = Query(False),
    area: str = Query("ALL"),
) -> dict[str, Any]:
    mapped_area = AREA_MAP.get(area)
    if mapped_area is None:
        raise HTTPException(status_code=400, detail="area must be ALL, SOLIDOS, or NO_SOLIDOS")
    params = SimulationParams(
        demand_multiplier=1.0 + demand_pct / 100.0,
        qc_extra_delay_days=qc_extra_delay,
        include_qc_in_coverage=include_qc,
        area_filter=mapped_area,
    )
    return engine.run_simulation(params)


@app.get("/api/sql/presets")
def list_sql_presets() -> dict[str, str]:
    return parse_named_queries()


@app.get("/api/sql/preset/{name}")
def execute_sql_preset(name: str) -> dict[str, Any]:
    try:
        df = run_named_query(name)
        queries = parse_named_queries()
        return {
            "name": name,
            "sql": queries[name],
            "columns": list(df.columns),
            "rows": df.fillna("").to_dict(orient="records"),
        }
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/sql/run")
def execute_custom_sql(payload: SqlRequest) -> dict[str, Any]:
    try:
        rows = run_readonly_sql(payload.sql)
        columns = list(rows[0].keys()) if rows else []
        return {"columns": columns, "rows": rows}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
