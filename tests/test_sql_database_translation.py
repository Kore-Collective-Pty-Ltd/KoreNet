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


def test_upsert_returning_uses_trigger_safe_key_lookup(database):
    sql, params = database._tsql(
        "INSERT INTO entity_accounts (account_id, bank_bic, account_number) "
        "VALUES (%s, %s, %s) "
        "ON CONFLICT (bank_bic, account_number) DO UPDATE SET "
        "account_id=EXCLUDED.account_id RETURNING account_id",
        ("ACCOUNT-1", "EVIDZAJJ", "123"),
    )

    assert "OUTPUT INSERTED." not in sql
    assert "RETURNING" not in sql
    assert params == ("ACCOUNT-1", "EVIDZAJJ", "123")
    assert database._pending_select == (
        "SELECT account_id FROM persistence.entity_accounts "
        "WHERE bank_bic = ? AND account_number = ?",
        ("EVIDZAJJ", "123"),
        False,
    )


@pytest.mark.parametrize(
    "action,rowcount,empty_result",
    [
        ("UPDATE SET account_id=EXCLUDED.account_id", 0, False),
        ("UPDATE SET account_id=EXCLUDED.account_id", 1, False),
        ("NOTHING", 0, True),
        ("NOTHING", 1, False),
    ],
)
def test_upsert_returning_executes_bound_lookup(
    database, action, rowcount, empty_result
):
    class Cursor:
        def __init__(self):
            self.rowcount = rowcount
            self.calls = []

        def execute(self, sql, params):
            self.calls.append((sql, params))

    cursor = Cursor()
    result = database._exec(
        cursor,
        "INSERT INTO entity_accounts (account_id, bank_bic, account_number) "
        "VALUES (%s, %s, %s) ON CONFLICT (bank_bic, account_number) DO "
        + action
        + " RETURNING account_id",
        ("ACCOUNT-1", "EVIDZAJJ", "123"),
    )

    assert result is cursor
    assert len(cursor.calls) == 2
    merge_sql, merge_params = cursor.calls[0]
    assert merge_sql.startswith("MERGE persistence.entity_accounts WITH (HOLDLOCK)")
    assert "OUTPUT INSERTED." not in merge_sql
    assert merge_params == ("ACCOUNT-1", "EVIDZAJJ", "123")
    lookup_sql, lookup_params = cursor.calls[1]
    expected_lookup = (
        "SELECT account_id FROM persistence.entity_accounts "
        "WHERE bank_bic = ? AND account_number = ?"
    )
    assert lookup_sql == expected_lookup + (" AND 1 = 0" if empty_result else "")
    assert lookup_params == ("EVIDZAJJ", "123")


@pytest.mark.parametrize(
    "schema",
    ["bad-name", "bad.name", "bad name", "1invalid", "x; DROP TABLE users"],
)
def test_invalid_schema_identifier_fails_closed(schema):
    with pytest.raises(ValueError, match="valid SQL identifier"):
        KoreNetSqlDatabase(connection_string="", database=schema)
