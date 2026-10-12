import datetime as dt
import json
import sys
import uuid
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import crm_parity  # noqa: E402

TABLE = "crm_payments"
COLUMNS = ["id", "amount", "created_at", "wrap_mt103", "payment_ref"]


def _pg_row(**overrides):
    row = {
        "id": uuid.UUID("0f0e0d0c-0b0a-0908-0706-050403020100"),
        "amount": Decimal("10.50"),
        "created_at": dt.datetime(2026, 10, 3, 20, 10, 0, 123456, tzinfo=dt.timezone(dt.timedelta(hours=2))),
        "wrap_mt103": True,
        "payment_ref": "PAY-1",
    }
    row.update(overrides)
    return row


def _sql_row(**overrides):
    row = {
        "id": "0F0E0D0C-0B0A-0908-0706-050403020100",
        "amount": Decimal("10.5000"),
        "created_at": dt.datetime(2026, 10, 3, 18, 10, 0, 123456),
        "wrap_mt103": 1,
        "payment_ref": "PAY-1",
    }
    row.update(overrides)
    return row


def _compare(pg_rows, sql_rows):
    pg = crm_parity.snapshot(pg_rows, TABLE, COLUMNS)
    sql = crm_parity.snapshot(sql_rows, TABLE, COLUMNS)
    contract = set(crm_parity.CONTRACT[TABLE])
    return crm_parity.compare(TABLE, pg, sql, contract, contract)


def test_equivalent_postgres_and_sql_values_match_exactly():
    result = _compare([_pg_row()], [_sql_row()])
    assert result["status"] == "PASS" and result["delta"] == {"insertIntoSql": 0, "updateInSql": 0, "onlyInSql": 0}


def test_value_instant_and_key_differences_are_reported_not_corrected():
    result = _compare(
        [_pg_row(), _pg_row(id=uuid.UUID(int=2), payment_ref="PAY-2")],
        [_sql_row(amount=Decimal("10.51")), _sql_row(id=str(uuid.UUID(int=3)), payment_ref="PAY-3")],
    )
    assert result["status"] == "FAIL"
    assert result["delta"] == {"insertIntoSql": 1, "updateInSql": 1, "onlyInSql": 1}
    assert result["sample"]["insertIntoSql"] == [str(uuid.UUID(int=2))]
    shifted = _compare([_pg_row()], [_sql_row(created_at=dt.datetime(2026, 10, 3, 20, 10, 0, 123456))])
    assert shifted["delta"]["updateInSql"] == 1


def test_json_and_array_text_normalize_across_engines():
    spec = {"json": True, "sourceType": "JSONB"}
    assert crm_parity.normalize('{"b": 1, "a": [1, 2]}', spec) == crm_parity.normalize('{"a":[1,2],"b":1}', spec)
    array = {"json": False, "sourceType": "TEXT[]"}
    assert crm_parity.normalize(["SWIFT", "SEPA"], array) == crm_parity.normalize('["SWIFT","SEPA"]', array)


def test_null_zero_and_duplicates_are_distinguished():
    assert crm_parity.normalize(None, None) is None
    assert crm_parity.normalize(Decimal("0.00"), None) == "0"
    result = _compare([_pg_row(), _pg_row()], [_sql_row()])
    assert result["pgDuplicateKeys"] == 1 and result["status"] == "FAIL"


def test_sql_only_mode_is_unknown_never_pass():
    sql = crm_parity.snapshot([_sql_row()], TABLE, COLUMNS)
    result = crm_parity.compare(TABLE, None, sql, None, set(crm_parity.CONTRACT[TABLE]))
    assert result["status"] == "UNKNOWN"


def test_missing_sql_contract_columns_fail_parity():
    contract = set(crm_parity.CONTRACT[TABLE])
    pg = crm_parity.snapshot([_pg_row()], TABLE, COLUMNS)
    sql = crm_parity.snapshot([_sql_row()], TABLE, COLUMNS)
    result = crm_parity.compare(TABLE, pg, sql, contract, contract - {"uetr"})
    assert result["contractColumnsMissingInSql"] == ["uetr"] and result["status"] == "FAIL"


@pytest.mark.parametrize(
    "conninfo, expected",
    [
        ("Host=pg.example.postgres.database.azure.com;Port=5432;Database=korenet_crm;Username=reader;Password=p;Ssl Mode=Require;",
         {"host": "pg.example.postgres.database.azure.com", "port": "5432", "dbname": "korenet_crm", "user": "reader", "password": "p", "sslmode": "require"}),
        ("Server=h;Database=d;User Id=u;Ssl Mode=VerifyFull",
         {"host": "h", "dbname": "d", "user": "u", "sslmode": "verify-full"}),
    ],
)
def test_npgsql_connection_strings_are_translated(conninfo, expected):
    assert crm_parity.pg_params(conninfo) == expected


def test_libpq_uri_connection_strings_are_accepted():
    params = crm_parity.pg_params("postgresql://reader@pg.example:5432/korenet_crm?sslmode=require")
    assert params["host"] == "pg.example" and params["dbname"] == "korenet_crm" and params["user"] == "reader"

def test_absent_sql_table_is_reported_without_querying():
    from unittest.mock import MagicMock

    connection = MagicMock()
    connection.cursor.return_value.execute.return_value.fetchall.return_value = []
    rows, columns = crm_parity.sql_rows(connection, "crm_pnr_go_live_state")
    assert rows == [] and columns == set()
    assert connection.cursor.return_value.execute.call_count == 1
    contract = set(crm_parity.CONTRACT["crm_pnr_go_live_state"])
    pg = crm_parity.snapshot([{"id": 1, "go_live_status": "ARMED"}], "crm_pnr_go_live_state", [])
    result = crm_parity.compare("crm_pnr_go_live_state", pg, crm_parity.snapshot([], "crm_pnr_go_live_state", []), contract, set())
    assert result["status"] == "FAIL" and result["delta"]["insertIntoSql"] == 1
    assert sorted(result["contractColumnsMissingInSql"]) == sorted(contract)

def test_changed_columns_report_names_and_driver_types_only():
    result = _compare([_pg_row()], [_sql_row(amount=Decimal("99.00"), payment_ref="PAY-X")])
    assert result["changedColumns"] == {
        "amount": {"rows": 1, "types": ["Decimal->Decimal"]},
        "payment_ref": {"rows": 1, "types": ["str->str"]},
    }
    assert "99" not in json.dumps(result) and "PAY-X" not in json.dumps(result)

def test_timestamp_differences_report_offset_distribution():
    two_hours = dt.timedelta(hours=2)
    result = _compare([_pg_row()], [_sql_row(created_at=dt.datetime(2026, 10, 3, 18, 10, 0, 123456) - two_hours)])
    created = result["changedColumns"]["created_at"]
    assert created["rows"] == 1 and created["pgMinusSqlSeconds"]["top"] == [(7200.0, 1)]
    assert created["pgMinusSqlSeconds"]["distinct"] == 1