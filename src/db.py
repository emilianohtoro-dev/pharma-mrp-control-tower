"""
Database access and SQL query runner for Pharma MRP Control Tower.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

from data.generate_data import generate_dataset


def get_project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def get_db_path() -> Path:
    db_path = get_project_root() / "data" / "pharma_control_tower.db"
    if not db_path.exists():
        generate_dataset(db_path=db_path, export_csv=True)
    return db_path


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def load_table(table_name: str) -> pd.DataFrame:
    allowed_tables = {
        "plant_lines",
        "products",
        "materials",
        "bom",
        "inventory_lots",
        "purchase_orders",
        "qc_history",
        "demand_history",
        "production_orders",
    }
    if table_name not in allowed_tables:
        raise ValueError(f"Table '{table_name}' is not allowed.")
    with get_connection() as conn:
        return pd.read_sql_query(f"SELECT * FROM {table_name}", conn)


def parse_named_queries() -> dict[str, str]:
    sql_path = get_project_root() / "sql" / "analytics_queries.sql"
    content = sql_path.read_text(encoding="utf-8")
    pattern = re.compile(r"--\s*name:\s*([a-zA-Z0-9_]+)\s*\n(.*?)(?=\n--\s*\d+\.|\Z)", re.DOTALL)
    queries: dict[str, str] = {}
    for match in pattern.finditer(content):
        q_name = match.group(1).strip()
        q_sql = match.group(2).strip().rstrip(";")
        queries[q_name] = q_sql
    return queries


def run_named_query(name: str) -> pd.DataFrame:
    queries = parse_named_queries()
    if name not in queries:
        raise KeyError(f"Named query '{name}' not found. Available: {list(queries.keys())}")
    with get_connection() as conn:
        return pd.read_sql_query(queries[name], conn)


def run_readonly_sql(sql: str) -> list[dict[str, Any]]:
    cleaned = sql.strip().rstrip(";")
    upper = cleaned.upper()
    if not (upper.startswith("SELECT") or upper.startswith("WITH")):
        raise ValueError("Solo se permiten consultas de lectura (SELECT o WITH).")
    forbidden = ("INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "ATTACH", "PRAGMA")
    tokens = set(re.findall(r"\b[A-Z_]+\b", upper))
    if tokens.intersection(forbidden):
        raise ValueError("Consulta bloqueada: contiene palabras clave de escritura o DDL.")
    with get_connection() as conn:
        df = pd.read_sql_query(cleaned, conn)
    return df.fillna("").to_dict(orient="records")
