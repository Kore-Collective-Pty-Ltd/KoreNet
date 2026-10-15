"""SQL Server connections must normalize to the canonical Azure SQL host."""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    KORENET_SQL_HOST,
    normalize_sql_connection_string,
    normalize_sql_host,
)


def test_normalize_legacy_pgbouncer_host():
    assert normalize_sql_host("pgbouncer.kip-system.svc.cluster.local") == KORENET_SQL_HOST


def test_normalize_private_ip():
    assert normalize_sql_host("10.0.80.160") == KORENET_SQL_HOST


def test_normalize_ado_connection_string():
    raw = (
        "Host=pgbouncer.kip-system.svc;Database=korenet_persistence;"
        "Username=bryanadmin;Password=x;SSL Mode=Require"
    )
    out = normalize_sql_connection_string(raw)
    assert KORENET_SQL_HOST in out
    assert "pgbouncer" not in out.lower()


def test_normalize_edge_pg_host():
    assert (
        normalize_sql_host("pg-korenet-edge-absa-bank-uganda.postgres.database.azure.com")
        == KORENET_SQL_HOST
    )


def test_postgresql_url_connection_string_is_rejected():
    # Fail-closed: postgres:// inputs are no longer normalized — they are refused.
    raw = "postgresql://user:pass@postgres-primary.kip-system:5432/korenet_fabric?sslmode=require"
    try:
        normalize_sql_connection_string(raw)
    except ValueError:
        return
    raise AssertionError("postgresql:// connection string must be rejected")
