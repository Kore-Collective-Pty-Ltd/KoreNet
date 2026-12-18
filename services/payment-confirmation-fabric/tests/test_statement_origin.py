"""Statement-origin authority: only bank-channel statement rows are evidence.

Migration imports (PG_MIGRATION) never prove a leg. Owner uploads
(OWNER_UPLOAD) can refute a claimed credit but never confirm one. The
adapter reads the production tables (settlement.inward_statement_entries,
railsync.reversal.original_payment_id) and reports unreadable sources.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pcf import mssql_source  # noqa: E402
from pcf.convergence import DeliveryLeg, LegState, evaluate_convergence  # noqa: E402
from pcf.profiles import PROFILES  # noqa: E402

UETR = "1819cd40-a549-476f-80c3-d62dbfe42683"
PAYMENT = {
    "id": "pay-1",
    "uetr": UETR,
    "kore_id": "K-1",
    "amount": "7777777.77",
    "receiving_account": "10277185279",
    "payee_account": "10277185279",
    "value_date_expected": "2026-10-02",
}
DEFAULT = PROFILES["default"]


def _entry(channel, side="C", **kw):
    row = {
        "id": 11,
        "statement_pk": 7,
        "credit_debit": side,
        "amount": "7777777.77",
        "uetr": UETR,
        "account": "10277185279",
        "account_servicer_reference": "STMT-SBSA-UETR-202610020924160518-V3",
        "value_date": "2026-10-02",
        "source_channel": channel,
    }
    row.update(kw)
    return row


OWNER_STATEMENT = {
    "id": 7,
    "statement_id": "SBSA-10277185279-20261010",
    "account": "10277185279",
    "period_from": "2026-07-12",
    "period_to": "2026-10-10",
    "source_channel": "OWNER_UPLOAD",
}


def _customer_leg(rows, owner_statements=()):
    ev = mssql_source.split_statement_entries(list(rows))
    ev["owner_statements"] = list(owner_statements)
    return evaluate_convergence(PAYMENT, ev, DEFAULT).legs[
        DeliveryLeg.CUSTOMER_LEDGER_POSTED
    ]


def test_split_routes_by_origin():
    out = mssql_source.split_statement_entries(
        [
            _entry("PG_MIGRATION", id=1),
            _entry(None, id=2),
            _entry("OWNER_UPLOAD", id=3),
            _entry("H2H_SFTP", id=4),
        ]
    )
    assert [r["id"] for r in out["imported_statement_entries"]] == [1, 2]
    assert [r["id"] for r in out["owner_statement_entries"]] == [3]
    assert [r["id"] for r in out["statement_entries"]] == [4]


def test_migration_import_credit_never_proves_customer_ledger():
    leg = _customer_leg([_entry("PG_MIGRATION")])
    assert leg.state == LegState.UNOBSERVED
    assert leg.evidence == []


def test_owner_upload_credit_never_confirms():
    leg = _customer_leg([_entry("OWNER_UPLOAD")], [OWNER_STATEMENT])
    assert leg.state == LegState.UNOBSERVED
    assert leg.evidence == [] and leg.counter_evidence == []


def test_owner_statement_without_matching_credit_refutes():
    small = _entry(
        "OWNER_UPLOAD", amount="50.00", uetr=None, account_servicer_reference="CASH DEP"
    )
    leg = _customer_leg([small], [OWNER_STATEMENT])
    assert leg.state == LegState.REFUTED
    assert leg.counter_evidence[0].source == "settlement.bank_statements"
    assert leg.counter_evidence[0].reference == "SBSA-10277185279-20261010"


def test_owner_statement_for_other_statement_pk_does_not_block_refutation():
    leg = _customer_leg([_entry("OWNER_UPLOAD", statement_pk=99)], [OWNER_STATEMENT])
    assert leg.state == LegState.REFUTED


def test_bank_channel_credit_proves_even_against_owner_statement():
    leg = _customer_leg([_entry("H2H_SFTP")], [OWNER_STATEMENT])
    assert leg.state == LegState.PROVEN


def test_no_owner_statement_means_unobserved_not_refuted():
    assert _customer_leg([]).state == LegState.UNOBSERVED


def test_production_schema_names():
    sql = (
        " ".join(mssql_source.READINESS_SQL)
        + " ".join(mssql_source.EVIDENCE_SQL.values())
        + mssql_source.RECENT_ENTRIES_SQL
    )
    # Runtime-verified 2026-12-04: settlement.inward_statements /
    # inward_statement_entries are the live bank.api evidence tables;
    # bank_statements/bank_statement_entries contain only PG_MIGRATION or
    # OWNER_UPLOAD rows and therefore cannot prove a bank leg.
    assert "settlement.inward_statement_entries" in sql
    assert "settlement.inward_statements" in sql
    assert "canonical_payment_id" not in sql
    assert "original_payment_id" in mssql_source.EVIDENCE_SQL["reversals"]
    assert "source_channel" in mssql_source.EVIDENCE_SQL["statement_entries"]


class _Cursor:
    def __init__(self, fail_kinds, rows):
        self.fail_kinds, self.rows = fail_kinds, rows
        self.description, self._data = None, []

    def execute(self, sql, *params):
        if "railsync.canonical_payment" in sql and "TOP 1" in sql:
            data = [dict(PAYMENT)]
        else:
            kind = next(k for k, v in mssql_source.EVIDENCE_SQL.items() if v == sql)
            if kind in self.fail_kinds:
                raise RuntimeError("Invalid object name")
            data = self.rows.get(kind, [])
        cols = sorted({c for r in data for c in r}) or ["x"]
        self.description = [(c,) for c in cols]
        self._data = [tuple(r.get(c) for c in cols) for r in data]

    def fetchall(self):
        return self._data

    def fetchone(self):
        return self._data[0] if self._data else None


class _Conn:
    def __init__(self, cur):
        self.cur = cur

    def cursor(self):
        return self.cur

    def rollback(self):
        pass

    def close(self):
        pass


def test_collect_splits_entries_and_reports_unavailable_sources():
    cur = _Cursor(
        {"reversals"},
        {"statement_entries": [_entry("PG_MIGRATION"), _entry("OWNER_UPLOAD", id=12)]},
    )
    payment, ev = mssql_source.collect(UETR, conn=_Conn(cur))
    assert ev["statement_entries"] == []
    assert len(ev["imported_statement_entries"]) == 1
    assert len(ev["owner_statement_entries"]) == 1
    assert ev["reversals"] == []
    assert ev["evidence_unavailable"] == [
        {"kind": "reversals", "reason": "EVIDENCE_SOURCE_UNAVAILABLE"}
    ]
