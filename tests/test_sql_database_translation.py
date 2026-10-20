from __future__ import annotations

import pytest

from korenet_infrastructure.persistence.sql_database import KoreNetSqlDatabase


@pytest.fixture
def database() -> KoreNetSqlDatabase:
    return KoreNetSqlDatabase(connection_string="", database="persistence")


def test_select_limit_becomes_top_and_moves_bound_parameter(database):
    sql, params = database._tsql(
        "SELECT * FROM transactions WHERE status = %s ORDER BY updated_at DESC LIMIT %s",
        ("PENDING", 25),
    )

    assert sql.startswith("SELECT TOP (?)")
    assert "FROM persistence.transactions" in sql
    assert "LIMIT" not in sql
    assert params == (25, "PENDING")


def test_upsert_becomes_schema_qualified_merge(database):
    sql, params = database._tsql(
        "INSERT INTO transactions (kore_id, status, updated_at) "
        "VALUES (%s, %s, %s) "
        "ON CONFLICT (kore_id) DO UPDATE SET "
        "status=EXCLUDED.status, updated_at=EXCLUDED.updated_at",
        ("KORE-1", "PENDING", "2026-10-14T00:00:00+00:00"),
    )

    assert sql.startswith("MERGE persistence.transactions WITH (HOLDLOCK)")
    assert "WHEN MATCHED THEN UPDATE SET status = s.status" in sql
    assert "WHEN NOT MATCHED THEN INSERT" in sql
    assert params == ("KORE-1", "PENDING", "2026-10-14T00:00:00+00:00")


def test_returning_becomes_output_inserted(database):
    sql, _ = database._tsql(
        "INSERT INTO entity_accounts (account_id, bank_bic, account_number) "
        "VALUES (%s, %s, %s) "
        "ON CONFLICT (bank_bic, account_number) DO UPDATE SET "
        "account_id=EXCLUDED.account_id RETURNING account_id",
        ("ACCOUNT-1", "EVIDZAJJ", "123"),
    )

    assert "OUTPUT INSERTED.account_id" in sql
    assert "RETURNING" not in sql


@pytest.mark.parametrize(
    "schema",
    ["bad-name", "bad.name", "bad name", "1invalid", "x; DROP TABLE users"],
)
def test_invalid_schema_identifier_fails_closed(schema):
    with pytest.raises(ValueError, match="valid SQL identifier"):
        KoreNetSqlDatabase(connection_string="", database=schema)
