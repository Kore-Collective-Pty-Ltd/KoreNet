#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quick CRM payroll employee count diagnostic (Azure SQL, crm schema)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "Scripts"))

from _sql_env import connect as sql_connect  # noqa: E402
from _sql_env import try_sql_connection_string  # noqa: E402


def _sql_connection_string() -> str:
    """Resolve the Azure SQL (crm schema) connection string; never printed."""
    val = os.environ.get("KORENET_CRM_SQL_CONNECTION_STRING", "").strip()
    if val:
        return val
    val = try_sql_connection_string()
    if val:
        return val
    raise SystemExit(
        "Set KORENET_SQL_CONNECTION_STRING (or KORENET_CRM_SQL_CONNECTION_STRING) "
        "to the Azure SQL connection string (crm schema)."
    )


def main() -> None:
    conn = sql_connect(_sql_connection_string())
    n = conn.fetchval("SELECT COUNT_BIG(*) FROM crm.crm_payroll_employees")
    active = conn.fetchval(
        "SELECT COUNT_BIG(*) FROM crm.crm_payroll_employees WHERE status='ACTIVE'"
    )
    sample = conn.fetch(
        "SELECT TOP 5 employee_id, full_name, status "
        "FROM crm.crm_payroll_employees ORDER BY employee_id"
    )
    print("employee_count", n)
    print("active_count", active)
    for r in sample:
        print("sample", r["employee_id"], r["full_name"], r["status"])
    conn.close()


if __name__ == "__main__":
    main()
