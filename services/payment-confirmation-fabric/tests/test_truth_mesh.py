"""Ledger Truth Mesh — deterministic discrepancy register and escalation."""

import os
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from pcf import ledger_recon as lr  # noqa: E402
from pcf import truth_mesh as tm  # noqa: E402
from pcf.ledger_truth import Conflict  # noqa: E402

K = tm.DiscrepancyKind


def _item(i, amount, uetr=None, kind="NORMAL", **kw):
    m = {"itemId": i, "amount": amount, "currency": "USD", "kind": kind, **kw}
    if uetr:
        m["uetr"] = uetr
    return lr.ReconItem.from_mapping(m)


def _run(expected, actual):
    return lr.ReconciliationEngine().run(expected, actual)


def _kinds(ds):
    return sorted(d.kind for d in ds)


def test_exact_match_raises_nothing():
    assert tm.assess(_run([_item("e1", "100", "u1")], [_item("a1", "100", "u1")])) == []


def test_duplicate_settlement_detected():
    ds = tm.assess(
        _run(
            [_item("e1", "100", "u1")],
            [_item("a1", "100", "u1"), _item("a2", "100", "u1")],
        )
    )
    assert _kinds(ds) == [K.DUPLICATE]
    assert ds[0].severity is tm.Severity.HIGH
    assert set(ds[0].references) == {"expected:e1", "actual:a1", "actual:a2"}


def test_orphan_and_missing_evidence_detected():
    ds = tm.assess(_run([_item("e1", "100", "u1")], [_item("a9", "55", "u9")]))
    assert _kinds(ds) == sorted([K.ORPHAN, K.MISSING_EVIDENCE])


def test_reversal_correlated_not_silently_matched():
    ds = tm.assess(
        _run(
            [_item("e1", "100", "u1")],
            [_item("a1", "100", "u1"), _item("r1", "100", "u1", kind="REVERSAL")],
        )
    )
    assert _kinds(ds) == [K.REVERSAL]


def test_amount_break_classified():
    assert _kinds(
        tm.assess(_run([_item("e1", "100", "u1")], [_item("a1", "180", "u1")]))
    ) == [K.BREAK]


def test_contradiction_from_ledger_truth_is_critical():
    dec = SimpleNamespace(
        conflicts=[Conflict("STATE_CONFLICT", "CREDITED vs RETURNED", ["ev2", "ev1"])],
        awaiting_authoritative_evidence=False,
        outstanding_evidence=[],
    )
    (d,) = tm.from_decision(dec, "uetr:u1")
    assert d.kind is K.CONTRADICTION and d.severity is tm.Severity.CRITICAL
    assert d.references == ("event:ev1", "event:ev2")


def test_ids_are_deterministic_across_runs():
    args = (
        [_item("e1", "100", "u1")],
        [_item("a1", "100", "u1"), _item("a2", "100", "u1")],
    )
    assert [d.discrepancy_id for d in tm.assess(_run(*args))] == [
        d.discrepancy_id for d in tm.assess(_run(*args))
    ]


def test_register_records_once_and_never_auto_resolves():
    reg = tm.DiscrepancyRegister()
    (d,) = tm.assess(
        _run(
            [_item("e1", "100", "u1")],
            [_item("a1", "100", "u1"), _item("a2", "100", "u1")],
        )
    )
    assert reg.record(d) is True
    assert reg.record(d) is False
    assert reg.list(status="OPEN")[0]["discrepancyId"] == d.discrepancy_id
    with pytest.raises(tm.ResolutionRejected):
        reg.resolve(
            d.discrepancy_id, actor="ops", reason="", evidence_reference="CASE-1"
        )
    reg.resolve(
        d.discrepancy_id,
        actor="ops",
        reason="bank confirmed duplicate recalled",
        evidence_reference="MT192-77",
    )
    assert reg.list(status="OPEN") == []
    with pytest.raises(tm.ResolutionRejected):
        reg.resolve(
            d.discrepancy_id, actor="ops", reason="again", evidence_reference="X"
        )


class _FakeCursor:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, sql, row):
        key = (sql.split("[")[2].split("]")[0], row[0])
        if key in self.rows:
            raise Exception("Violation of PRIMARY KEY constraint (2627)")
        self.rows.add(key)


def test_mssql_writer_treats_duplicate_key_as_replay_and_fails_closed_otherwise():
    rows = set()
    w = tm.MssqlDiscrepancyWriter(
        lambda: SimpleNamespace(cursor=lambda: _FakeCursor(rows))
    )
    (d,) = tm.assess(_run([_item("e1", "100", "u1")], [_item("a9", "1", "u9")]))[:1]
    assert tm.DiscrepancyRegister(w).record(d) is True
    assert tm.DiscrepancyRegister(w).record(d) is False  # new process, same durable row

    def boom():
        raise RuntimeError("login failed")

    with pytest.raises(RuntimeError):
        tm.DiscrepancyRegister(tm.MssqlDiscrepancyWriter(boom)).record(d)


def test_reconcile_endpoint_escalates_once(monkeypatch):
    from fastapi.testclient import TestClient
    from pcf import app as app_mod
    from pcf import ledger_api
    from pcf import ledger_live as ll
    from pcf.events import LedgerOutbox

    monkeypatch.setattr(ledger_api, "STORE", ll.LedgerEventStore())
    monkeypatch.setattr(ledger_api, "OUTBOX", LedgerOutbox())
    from test_durable_outbox import Store
    from pcf.durable_outbox import DurableLedgerInbox

    store = Store()
    monkeypatch.setattr(
        ledger_api,
        "INBOX",
        DurableLedgerInbox(
            lambda: store,
            ledger_api._process_ingest,
            completion_processor=ledger_api._complete_reconciliation,
        ),
    )
    monkeypatch.setitem(
        app_mod.app.dependency_overrides,
        ledger_api._principal_dep,
        lambda: "synthetic-http-source",
    )
    monkeypatch.setattr(ledger_api, "DISCREPANCIES", tm.DiscrepancyRegister())
    monkeypatch.setattr(ledger_api, "_DECISIONS", {})
    monkeypatch.setattr(app_mod.watch, "start", lambda: None)
    monkeypatch.setattr(
        app_mod.OPERATIONAL_STATE,
        "store",
        lambda: SimpleNamespace(assert_ready=lambda: None),
    )
    registry = app_mod.dataestate.ProductionDataAuthorityRegistry(
        [
            app_mod.dataestate.DataAuthorityEntry(
                "test-domain", "OPERATIONAL", "SQL:test", "SQL:test", False
            )
        ],
        "test-config",
    )
    monkeypatch.setattr(
        app_mod.dataestate.ProductionDataAuthorityRegistry, "load", lambda: registry
    )
    c = TestClient(app_mod.app)
    body = {
        "expected": [
            {"itemId": "e1", "amount": "100", "currency": "USD", "uetr": "u1"}
        ],
        "actual": [
            {"itemId": "a1", "amount": "100", "currency": "USD", "uetr": "u1"},
            {"itemId": "a2", "amount": "100", "currency": "USD", "uetr": "u1"},
        ],
    }
    first = c.post("/ledger/reconcile", json=body).json()
    second = c.post("/ledger/reconcile", json=body).json()
    assert [d["kind"] for d in first["discrepancies"]] == ["DUPLICATE"]
    assert (
        len(first["discrepanciesRaised"]) == 1 and second["discrepanciesRaised"] == []
    )
    raised = [
        r for r in ledger_api.OUTBOX.pending() if r["eventName"] == tm.ESCALATION_EVENT
    ]
    assert len(raised) == 1
    did = first["discrepanciesRaised"][0]
    assert (
        c.get("/ledger/discrepancies", params={"status": "OPEN"}).json()[
            "discrepancies"
        ][0]["discrepancyId"]
        == did
    )

    app_mod.app.dependency_overrides[ledger_api._principal_dep] = lambda: "ops-officer"
    try:
        assert (
            c.post(
                f"/ledger/discrepancies/{did}/resolve", json={"reason": "x"}
            ).status_code
            == 409
        )
        ok = c.post(
            f"/ledger/discrepancies/{did}/resolve",
            json={"reason": "recall confirmed", "evidenceReference": "MT192-1"},
        )
        assert ok.status_code == 200 and ok.json()["actor"] == "ops-officer"
    finally:
        app_mod.app.dependency_overrides.clear()
    assert (
        c.get("/ledger/discrepancies", params={"status": "OPEN"}).json()[
            "discrepancies"
        ]
        == []
    )
