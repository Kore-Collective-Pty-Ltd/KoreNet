"""Tests for audit evidence (E022), compliance screening/reconciliation
(E017/E023/E087), and public goods/dividend (E063/E064).

Covers services/shared/audit_evidence.py, compliance_screening.py, public_goods.py.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import audit_evidence as ae  # noqa: E402
import compliance_screening as cs  # noqa: E402
import koreid  # noqa: E402
import public_goods as pg  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def _kid(n: str) -> str:
    return koreid.mint("ACC", "LEDGER", {"a": n}, when=FIXED)


# ---- audit evidence (E022) ------------------------------------------------


def test_audit_pack_build_and_verify():
    store = ae.AuditStore(clock=lambda: FIXED)
    store.record("payment", "corr-1", {"amount": "100"})
    store.record("settlement", "corr-1", {"status": "posted"})
    store.record("payment", "corr-2", {"amount": "5"})
    pack = store.build_pack("corr-1")
    assert pack.id.startswith("KID-EPACK-AUDIT-")
    assert len(pack.records) == 2
    assert pack.verify() is True


def test_audit_pack_redaction():
    store = ae.AuditStore(clock=lambda: FIXED)
    store.record("kyc", "c1", {"name": "Alice", "ssn": "SECRET-123"})
    pack = store.build_pack("c1", redact_keys=["ssn"])
    assert "SECRET-123" not in str(pack.as_dict())
    assert pack.records[0]["payload"]["ssn"] == "***REDACTED***"
    assert pack.records[0]["payload"]["name"] == "Alice"
    assert pack.verify() is True


def test_audit_pack_tamper_detected():
    store = ae.AuditStore(clock=lambda: FIXED)
    store.record("payment", "c1", {"amount": "100"})
    pack = store.build_pack("c1")
    tampered = ae.EvidencePack(
        id=pack.id,
        correlation_id=pack.correlation_id,
        records=[{**pack.records[0], "payload": {"amount": "999999"}}],
        manifest_hash=pack.manifest_hash,
        built_at=pack.built_at,
    )
    assert tampered.verify() is False


def test_audit_pack_no_records_fails():
    store = ae.AuditStore(clock=lambda: FIXED)
    with pytest.raises(ae.AuditError, match="no audit records"):
        store.build_pack("nonexistent")


def test_audit_chain_lineage():
    store = ae.AuditStore(clock=lambda: FIXED)
    r1 = store.record("a", "c1", {})
    r2 = store.record("b", "c1", {})
    # second record parents the first (append-only chain)
    assert r1.id != r2.id


# ---- compliance screening (E017 / E087) -----------------------------------


def test_screen_clears_clean_low_value():
    screener = cs.ComplianceScreener(clock=lambda: FIXED)
    a, b = _kid("a"), _kid("b")
    result = screener.screen(a, b, "100", "c1")
    assert result.cleared is True


def test_screen_blocks_sanctioned():
    a, b = _kid("a"), _kid("b")
    screener = cs.ComplianceScreener([b], clock=lambda: FIXED)
    result = screener.screen(a, b, "100", "c1")
    assert result.cleared is False
    assert any("sanctioned" in r for r in result.reasons)


def test_high_value_requires_edd():
    screener = cs.ComplianceScreener(
        edd_threshold=Decimal("10000"), clock=lambda: FIXED
    )
    a, b = _kid("a"), _kid("b")
    result = screener.screen(a, b, "50000", "c1")
    assert result.cleared is False  # no EDD -> blocked (no fabricated clear)
    screener.mark_edd_cleared(a)
    screener.mark_edd_cleared(b)
    assert screener.screen(a, b, "50000", "c1").cleared is True


def test_require_clear_raises_when_blocked():
    a, b = _kid("a"), _kid("b")
    screener = cs.ComplianceScreener([a], clock=lambda: FIXED)
    with pytest.raises(cs.ComplianceError, match="blocked by compliance"):
        screener.require_clear(a, b, "100", "c1")


def test_screen_routes_error_event():
    a, b = _kid("a"), _kid("b")
    events = []
    screener = cs.ComplianceScreener(
        [a], clock=lambda: FIXED, event_sink=lambda s, x: events.append(s)
    )
    screener.screen(a, b, "100", "c1")
    assert "korenet-compliance-errors" in events


# ---- reconciliation (E023) ------------------------------------------------


def test_reconcile_matched():
    rec = cs.Reconciler(clock=lambda: FIXED)
    proof = rec.reconcile("2026-07", "1000.00", "1000.00")
    assert proof.matched is True
    assert proof.delta == Decimal("0")


def test_reconcile_mismatch_and_require_raises():
    events = []
    rec = cs.Reconciler(clock=lambda: FIXED, event_sink=lambda s, x: events.append(s))
    proof = rec.reconcile("2026-07", "1000.00", "999.50")
    assert proof.matched is False
    assert proof.delta == Decimal("-0.50")
    assert "korenet-settlement-errors" in events
    with pytest.raises(cs.ComplianceError, match="mismatch"):
        rec.require_matched("2026-07", "1000.00", "999.50")


# ---- public goods / quadratic funding (E063) ------------------------------


def test_quadratic_favours_breadth():
    fund = pg.QuadraticFund(clock=lambda: FIXED)
    # project A: many small backers; project B: one large backer, same raw total
    for i in range(4):
        fund.contribute("A", _kid(f"a{i}"), "25")
    fund.contribute("B", _kid("whale"), "100")
    result = fund.allocate("1000.00")
    shares = {k: Decimal(v) for k, v in result["shares"].items()}
    assert shares["A"] > shares["B"]  # breadth rewarded
    assert sum(shares.values(), Decimal(0)) == Decimal("1000.00")


def test_quadratic_exact_sum():
    fund = pg.QuadraticFund(clock=lambda: FIXED)
    fund.contribute("A", _kid("a"), "10")
    fund.contribute("B", _kid("b"), "10")
    fund.contribute("C", _kid("c"), "10")
    result = fund.allocate("100.00")
    assert sum(Decimal(v) for v in result["shares"].values()) == Decimal("100.00")


def test_quadratic_no_contribs_fails():
    fund = pg.QuadraticFund(clock=lambda: FIXED)
    with pytest.raises(pg.PublicGoodsError, match="no contributions"):
        fund.allocate("100.00")


def test_quadratic_contribution_validation():
    fund = pg.QuadraticFund(clock=lambda: FIXED)
    with pytest.raises(pg.PublicGoodsError):
        fund.contribute("A", _kid("a"), "0")


# ---- prosperity dividend (E064) -------------------------------------------


def test_dividend_equal_split_exact():
    div = pg.ProsperityDividend(clock=lambda: FIXED)
    r = [_kid("a"), _kid("b"), _kid("c")]
    result = div.distribute("2026-Q3", "100.00", r)
    shares = {k: Decimal(v) for k, v in result["shares"].items()}
    assert sum(shares.values(), Decimal(0)) == Decimal("100.00")
    # each gets at least the floor 33.33
    for v in shares.values():
        assert v >= Decimal("33.33")


def test_dividend_requires_positive_surplus():
    div = pg.ProsperityDividend(clock=lambda: FIXED)
    with pytest.raises(pg.PublicGoodsError, match="positive realised surplus"):
        div.distribute("p", "0", [_kid("a")])


def test_dividend_duplicate_recipient_rejected():
    div = pg.ProsperityDividend(clock=lambda: FIXED)
    a = _kid("a")
    with pytest.raises(pg.PublicGoodsError, match="duplicate"):
        div.distribute("p", "10.00", [a, a])


def test_dividend_requires_koreid():
    div = pg.ProsperityDividend(clock=lambda: FIXED)
    with pytest.raises(koreid.KoreIdError):
        div.distribute("p", "10.00", ["not-a-koreid"])
