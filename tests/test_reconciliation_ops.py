"""Tests for the Reconciliation & Operational Excellence engine (Top-50 #41–#50).

Covers five-layer reconciliation (#41), exception workbench (#42), automated break
resolution (#43), treasury event fabric (#44), telemetry (#45), recovery framework
(#46), migration/rollback (#47), payment evidence (#48), regulatory reporting (#49)
and operational readiness (#50). Pure, deterministic, offline.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import reconciliation_ops as ro  # noqa: E402
from reconciliation_ops import (  # noqa: E402
    AgingBucket,
    BreakType,
    CaseStatus,
    ExceptionWorkbench,
    MigrationError,
    ReadinessError,
    ReconciliationOpsEngine,
    RecoveryError,
    ReportType,
    Severity,
    TreasuryDomain,
)


class _Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 7, 22, 9, 0, 0, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        self.now += timedelta(seconds=1)
        return self.now


def _engine(**kw) -> ReconciliationOpsEngine:
    return ReconciliationOpsEngine(clock=_Clock(), **kw)


# ----------------------------------------------------------- #41 five-layer recon
def _balanced_layers():
    layers = {}
    for layer in ("BANK", "SETTLEMENT", "LEDGER", "LIQUIDITY", "INFRASTRUCTURE"):
        layers[layer] = [
            {"reference": "TXN-1", "amount": "100.00"},
            {"reference": "TXN-2", "amount": "50.00"},
        ]
    return layers


def test_recon_balanced_no_breaks():
    e = _engine()
    r = e.reconciliation.reconcile("EOD-2026-07-22", _balanced_layers())
    assert r.balanced is True
    assert r.break_count if False else len(r.breaks) == 0
    assert r.reconciles_to_zero is True
    assert set(r.matched) == {"TXN-1", "TXN-2"}


def test_recon_amount_mismatch_break():
    e = _engine()
    layers = _balanced_layers()
    layers["LEDGER"][0] = {"reference": "TXN-1", "amount": "100.05"}
    r = e.reconciliation.reconcile("S1", layers)
    assert r.balanced is False
    types = {b.break_type for b in r.breaks}
    assert BreakType.AMOUNT_MISMATCH in types


def test_recon_missing_and_orphan_breaks():
    e = _engine()
    layers = _balanced_layers()
    # Remove TXN-2 from LEDGER -> MISSING; add orphan only in BANK.
    layers["LEDGER"] = [{"reference": "TXN-1", "amount": "100.00"}]
    layers["BANK"].append({"reference": "ORPH-9", "amount": "5.00"})
    r = e.reconciliation.reconcile("S2", layers)
    types = {b.break_type for b in r.breaks}
    assert BreakType.MISSING in types
    assert BreakType.ORPHAN in types


def test_recon_tolerance_absorbs_rounding():
    e = _engine(amount_tolerance="0.01")
    layers = _balanced_layers()
    layers["LEDGER"][0] = {"reference": "TXN-1", "amount": "100.01"}
    r = e.reconciliation.reconcile("S3", layers)
    assert all(b.break_type != BreakType.AMOUNT_MISMATCH for b in r.breaks)


def test_recon_status_mismatch():
    e = _engine()
    layers = {
        "BANK": [{"reference": "T", "amount": "10", "status": "SETTLED"}],
        "LEDGER": [{"reference": "T", "amount": "10", "status": "PENDING"}],
    }
    r = e.reconciliation.reconcile("S4", layers)
    assert any(b.break_type == BreakType.STATUS_MISMATCH for b in r.breaks)


def test_recon_rejects_duplicate_reference():
    e = _engine()
    with pytest.raises(ro.ReconError):
        e.reconciliation.reconcile(
            "S5",
            {
                "BANK": [
                    {"reference": "X", "amount": "1"},
                    {"reference": "X", "amount": "2"},
                ]
            },
        )


# ----------------------------------------------------------- #42 workbench
def test_workbench_lifecycle():
    e = _engine()
    case = e.workbench.open_case(
        kind="AMOUNT_MISMATCH", severity="HIGH", reference="R1"
    )
    e.workbench.assign(case.id, "alice")
    e.workbench.investigate(case.id, "alice", "checking bank feed")
    resolved = e.workbench.resolve(case.id, "alice", "bank feed corrected")
    assert resolved.status == CaseStatus.RESOLVED
    assert resolved.assignee == "alice"


def test_workbench_terminal_guard():
    e = _engine()
    case = e.workbench.open_case(kind="ORPHAN", severity="LOW", reference="R2")
    e.workbench.wontfix(case.id, "bob", "known test transaction")
    with pytest.raises(ro.ExceptionError):
        e.workbench.resolve(case.id, "bob", "too late")


def test_workbench_search():
    e = _engine()
    e.workbench.open_case(kind="MISSING", severity="CRITICAL", reference="R3")
    e.workbench.open_case(kind="ORPHAN", severity="LOW", reference="R4")
    crit = e.workbench.search(severity="CRITICAL")
    assert len(crit) == 1 and crit[0].reference == "R3"


# ----------------------------------------------------------- #42 aging + SLA escalation
class _FixedClock:
    """Non-advancing clock so case age is fully caller-controlled."""

    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now


_HOURLY = (timedelta(hours=1), timedelta(hours=3), timedelta(hours=7))
_T0 = datetime(2026, 7, 22, 9, 0, 0, tzinfo=timezone.utc)


def test_aging_bucket_classify_default_thresholds():
    assert AgingBucket.classify(timedelta(hours=0)) is AgingBucket.FRESH
    assert AgingBucket.classify(timedelta(hours=25)) is AgingBucket.AGING
    assert AgingBucket.classify(timedelta(days=4)) is AgingBucket.OVERDUE
    assert AgingBucket.classify(timedelta(days=8)) is AgingBucket.CRITICAL


def test_workbench_aging_report_buckets_and_excludes_terminal():
    clk = _FixedClock(_T0)
    wb = ExceptionWorkbench(clock=clk)
    fresh = wb.open_case(kind="ORPHAN", severity="LOW", reference="F")
    aging = wb.open_case(kind="MISSING", severity="LOW", reference="A")
    resolved = wb.open_case(kind="ORPHAN", severity="LOW", reference="R")
    wb.resolve(resolved.id, "ops", "handled")
    # aging-case was opened at T0; make it 4h old, fresh-case stays 0h old by
    # backdating the aging case's created_at.
    wb.get(aging.id).created_at = _T0 - timedelta(hours=4)
    clk.now = _T0
    report = wb.aging_report(thresholds=_HOURLY)
    assert report["open_total"] == 2  # resolved excluded
    assert report["buckets"][AgingBucket.FRESH.value] == 1
    assert report["buckets"][AgingBucket.OVERDUE.value] == 1
    assert report["oldest_case_id"] == aging.id


def test_workbench_escalate_stale_is_idempotent_and_skips_terminal():
    clk = _FixedClock(_T0)
    wb = ExceptionWorkbench(clock=clk)
    stale = wb.open_case(kind="MISSING", severity="LOW", reference="S")
    fresh = wb.open_case(kind="ORPHAN", severity="LOW", reference="N")
    done = wb.open_case(kind="ORPHAN", severity="LOW", reference="D")
    wb.resolve(done.id, "ops", "handled")
    wb.get(stale.id).created_at = _T0 - timedelta(hours=5)

    escalated = wb.escalate_stale(threshold=timedelta(hours=3))
    assert [c.id for c in escalated] == [stale.id]
    assert wb.get(stale.id).status is CaseStatus.ESCALATED
    assert wb.get(stale.id).severity is Severity.HIGH  # bumped
    assert wb.get(fresh.id).status is CaseStatus.OPEN
    assert wb.get(done.id).status is CaseStatus.RESOLVED  # terminal untouched

    # second sweep escalates nothing (idempotent, no note churn)
    notes_before = len(wb.get(stale.id).notes)
    assert wb.escalate_stale(threshold=timedelta(hours=3)) == []
    assert len(wb.get(stale.id).notes) == notes_before


def test_escalate_stale_rejects_nonpositive_threshold():
    wb = ExceptionWorkbench(clock=_FixedClock(_T0))
    with pytest.raises(ro.ExceptionError):
        wb.escalate_stale(threshold=timedelta(0))


# ----------------------------------------------------------- #43 auto resolver
def test_auto_resolver_rounding():
    e = _engine()
    case = e.workbench.open_case(
        kind="AMOUNT_MISMATCH",
        severity="LOW",
        reference="R5",
        metadata={"delta": "0.005"},
    )
    rule = e.resolver.try_resolve(e.workbench, case.id)
    assert rule == "rounding-tolerance"
    assert e.workbench.get(case.id).status == CaseStatus.RESOLVED


def test_auto_resolver_leaves_unknown_open():
    e = _engine()
    case = e.workbench.open_case(
        kind="AMOUNT_MISMATCH",
        severity="HIGH",
        reference="R6",
        metadata={"delta": "999"},
    )
    rule = e.resolver.try_resolve(e.workbench, case.id)
    assert rule is None
    assert e.workbench.get(case.id).status == CaseStatus.OPEN


def test_recon_to_cases_and_bulk_resolve():
    e = _engine()
    layers = _balanced_layers()
    layers["BANK"].append(
        {"reference": "DUP-1", "amount": "1.00"}
    )  # orphan (duplicate)
    out = e.reconcile_and_open_cases("S6", layers, severity="LOW")
    assert len(out["cases_opened"]) >= 1
    # Mark the orphan as a duplicate so the resolver can auto-close it.
    for cid in out["cases_opened"]:
        c = e.workbench.get(cid)
        if c.kind == "ORPHAN":
            c.metadata["duplicate"] = True
    results = e.resolver.resolve_all(e.workbench)
    assert any(v == "duplicate-orphan" for v in results.values())


# ----------------------------------------------------------- #44 event fabric
def test_treasury_fabric_emits_and_routes():
    e = _engine()
    ev = e.fabric.emit(
        TreasuryDomain.SETTLEMENT,
        "settlement.completed",
        {"amount": "100"},
        correlation_id="corr-1",
        severity="MEDIUM",
    )
    assert ev["topic"] == "treasury-settlement-events"
    recent = e.fabric.recent("SETTLEMENT")
    assert len(recent) == 1


def test_treasury_fabric_requires_correlation():
    e = _engine()
    with pytest.raises(ro.OpsError):
        e.fabric.emit("FUNDING", "x", {}, correlation_id="", severity="LOW")


# ----------------------------------------------------------- #45 telemetry
def test_telemetry_span_and_metrics():
    e = _engine()
    span = e.telemetry.start_span("reconcile", correlation_id="corr-2")
    ended = e.telemetry.end_span(span.span_id, status="OK")
    assert ended.duration_seconds is not None and ended.duration_seconds > 0
    e.telemetry.counter("recon.runs")
    e.telemetry.counter("recon.runs")
    e.telemetry.gauge("queue.depth", 5)
    e.telemetry.observe("latency", "0.5")
    snap = e.telemetry.metrics_snapshot()
    assert snap["counters"]["recon.runs"] == "2"
    assert snap["histograms"]["latency"]["count"] == 1


def test_telemetry_health_snapshot():
    e = _engine()
    e.telemetry.report_health("recon", "UP")
    e.telemetry.report_health("bankfeed", "DEGRADED")
    snap = e.telemetry.health_snapshot()
    assert snap["overall"] == "DEGRADED"


def test_telemetry_audit_trail_anchored():
    e = _engine()
    rec = e.telemetry.audit_record("recon", "corr-3", {"scope": "S"})
    assert rec["id"].startswith("KID-")


# ----------------------------------------------------------- #46 recovery
def test_recovery_retry_then_recover():
    e = _engine()
    item = e.recovery.capture(
        "statement-gap", {"acct": "A"}, error="timeout", max_attempts=3
    )
    calls = {"n": 0}

    def handler(payload):
        calls["n"] += 1
        if calls["n"] < 2:
            raise RuntimeError("still failing")

    e.recovery.retry(item.id, handler)  # attempt 1 fails -> PENDING
    assert e.recovery.get(item.id).status == "PENDING"
    e.recovery.retry(item.id, handler)  # attempt 2 succeeds -> RECOVERED
    assert e.recovery.get(item.id).status == "RECOVERED"


def test_recovery_deadletters_after_max():
    e = _engine()
    item = e.recovery.capture("evt", {"x": 1}, max_attempts=2)

    def always_fail(_p):
        raise RuntimeError("nope")

    e.recovery.retry(item.id, always_fail)
    e.recovery.retry(item.id, always_fail)
    assert e.recovery.get(item.id).status == "DEAD"
    assert len(e.recovery.dead_letters()) == 1
    # terminal item cannot be retried, only replayed
    with pytest.raises(RecoveryError):
        e.recovery.retry(item.id, always_fail)


def test_recovery_backoff_schedule():
    e = _engine()
    assert e.recovery.backoff_seconds(1) == 2
    assert e.recovery.backoff_seconds(2) == 4
    assert e.recovery.backoff_seconds(3) == 8


def test_recovery_replay_dead_item():
    e = _engine()
    item = e.recovery.capture("evt", {"x": 1}, max_attempts=1)
    e.recovery.retry(item.id, lambda _p: (_ for _ in ()).throw(RuntimeError("x")))
    assert e.recovery.get(item.id).status == "DEAD"
    e.recovery.replay(item.id, lambda _p: None)
    assert e.recovery.get(item.id).status == "RECOVERED"


# ----------------------------------------------------------- #47 migration
def test_migration_progressive_activation_and_route():
    e = _engine()
    m = e.migration.create(
        name="settle-v2",
        old_target="settle-v1",
        new_target="settle-v2",
        stages=[10, 50, 100],
    )
    assert m.current_weight == 0
    e.migration.advance(m.id)  # 10%
    assert e.migration.get(m.id).current_weight == 10
    e.migration.advance(m.id)  # 50%
    e.migration.advance(m.id)  # 100% -> COMPLETED
    assert e.migration.get(m.id).status == "COMPLETED"
    r = e.migration.route(m.id, "any-key")
    assert r["target"] == "settle-v2"


def test_migration_rollback_returns_old():
    e = _engine()
    m = e.migration.create(
        name="mig", old_target="old", new_target="new", stages=[50, 100]
    )
    e.migration.advance(m.id)
    e.migration.rollback(m.id, "error spike")
    r = e.migration.route(m.id, "k")
    assert r["target"] == "old" and r["reason"] == "rolled-back"


def test_migration_fallback_override():
    e = _engine()
    m = e.migration.create(
        name="mig2",
        old_target="old",
        new_target="new",
        stages=[100],
        fallback_target="safe",
    )
    e.migration.advance(m.id)
    e.migration.set_fallback(m.id, True)
    assert e.migration.route(m.id, "k")["target"] == "safe"


def test_migration_rejects_bad_stages():
    e = _engine()
    with pytest.raises(MigrationError):
        e.migration.create(name="x", old_target="a", new_target="b", stages=[50, 40])
    with pytest.raises(MigrationError):
        e.migration.create(name="y", old_target="a", new_target="b", stages=[50])


def test_migration_route_deterministic():
    e = _engine()
    m = e.migration.create(name="d", old_target="o", new_target="n", stages=[50, 100])
    e.migration.advance(m.id)  # 50%
    r1 = e.migration.route(m.id, "stable-key")
    r2 = e.migration.route(m.id, "stable-key")
    assert r1 == r2


# ----------------------------------------------------------- #48 payment evidence
def test_payment_evidence_double_anchored_and_verifies():
    e = _engine()
    pack = e.evidence.generate(
        "pay-corr-1",
        settlement_proof={
            "settlement_id": "STL-1",
            "amount": "1000.00",
            "status": "SETTLED",
        },
        traceability=[{"stage": "cleared"}, {"stage": "settled"}],
        artifacts=[{"kind": "pop", "ref": "POP-1"}],
    )
    assert pack["verified"] is True
    assert pack["double_anchored"]["content_anchor"].startswith("KID-")
    assert len(pack["double_anchored"]["manifest_hash"]) == 64
    assert len(pack["records"]) == 4  # proof + 2 trace + 1 artifact


def test_payment_evidence_requires_proof():
    e = _engine()
    with pytest.raises(ro.OpsError):
        e.evidence.generate("c", settlement_proof={})


# ----------------------------------------------------------- #49 regulatory report
def test_regulatory_report_aggregates():
    e = _engine()
    rep = e.reporting.generate(
        ReportType.SETTLEMENT,
        "2026-07",
        [
            {"amount": "100.00", "currency": "USD", "category": "outbound"},
            {"amount": "50.00", "currency": "USD", "category": "inbound"},
            {"amount": "200.00", "currency": "ZAR", "category": "outbound"},
        ],
    )
    assert rep.summary["grand_total"] == "350.00"
    assert rep.summary["by_currency"]["USD"]["total"] == "150.00"
    assert rep.summary["by_category"]["OUTBOUND"]["count"] == 2
    assert rep.id.startswith("KID-REG-REPORT-")


def test_regulatory_report_requires_period():
    e = _engine()
    with pytest.raises(ro.ReportError):
        e.reporting.generate("TREASURY", "", [])


# ----------------------------------------------------------- #50 readiness
def test_readiness_ready_when_all_pass():
    e = _engine()
    a = e.readiness.assess(
        "koresettle",
        [
            {"control": "fail-closed", "status": "PASS"},
            {"control": "audit-anchored", "status": "PASS"},
            {"control": "optional", "status": "NA"},
        ],
    )
    assert a.ready is True and a.score == 100


def test_readiness_not_ready_on_fail():
    e = _engine()
    a = e.readiness.assess(
        "svc",
        [
            {"control": "c1", "status": "PASS"},
            {"control": "c2", "status": "FAIL", "detail": "missing limit"},
        ],
    )
    assert a.ready is False and a.score == 50


def test_readiness_runbook_and_controls():
    e = _engine()
    rb = e.readiness.register_runbook(
        name="settlement-retry",
        owner="ops",
        steps=["detect", "verify funding", "release"],
        controls=["governance-gate"],
    )
    assert rb.id.startswith("KID-RUNBK-OPS-")
    e.readiness.add_control(
        "C-001", description="clearing before settlement", owner="treasury"
    )
    assert e.readiness.controls_matrix()[0]["control_id"] == "C-001"


def test_readiness_rejects_bad_status():
    e = _engine()
    with pytest.raises(ReadinessError):
        e.readiness.assess("s", [{"control": "c", "status": "MAYBE"}])
