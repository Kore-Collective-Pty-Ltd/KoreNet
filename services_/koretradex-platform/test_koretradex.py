"""KoreTradeX domain aggregates — event-sourced tests (no stubs).

Run:
    cd services/koretradex-platform
    PYTHONPATH="$PWD" pytest test_koretradex.py -v
"""

from __future__ import annotations

import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from domain import (CounterpartyProfile, Invoice, InvoiceState, LcState,  # noqa: E402
                    LetterOfCredit, TradeError)
from money import Money  # noqa: E402
from ucp import Presentation, PresentedDocument  # noqa: E402


# --------------------------------------------------------------------------- Letter of Credit

def _draft_lc() -> LetterOfCredit:
    lc, _ = LetterOfCredit.draft(
        applicant="Importer Co", beneficiary="Exporter Ltd", issuing_bank="KoreBank",
        amount=Money.of("100000.00", "USD"), tolerance_pct=5,
        expiry_date=date(2026, 12, 31), latest_shipment_date=date(2026, 12, 10),
        required_documents=["Commercial Invoice", "Bill of Lading"],
        correlation_id="c")
    return lc


def _clean_presentation() -> Presentation:
    return Presentation(
        presentation_date=date(2026, 12, 15), shipment_date=date(2026, 12, 5),
        drawn_amount=Money.of("100000.00", "USD"),
        documents=(PresentedDocument("Commercial Invoice"), PresentedDocument("Bill of Lading")),
        partial_shipment=False)


def test_lc_compliant_flow_reaches_payment_proposed_only():
    lc = _draft_lc()
    assert lc.state == LcState.DRAFT
    lc.issue(correlation_id="c")
    lc.present_documents(presentation=_clean_presentation(), correlation_id="c")
    lc.examine(examination_date=date(2026, 12, 16), correlation_id="c")
    assert lc.state == LcState.EXAMINED_COMPLIANT
    lc.propose_payment(runbook_id="RB-TRADE-LC-PAYMENT-001", correlation_id="c")
    assert lc.state == LcState.PAYMENT_PROPOSED
    # propose-only: there is no execute path
    assert not hasattr(lc, "execute_payment") and not hasattr(lc, "pay")


def test_lc_discrepant_flow_can_be_rejected():
    lc = _draft_lc()
    lc.issue(correlation_id="c")
    bad = Presentation(
        presentation_date=date(2026, 12, 15), shipment_date=date(2026, 12, 5),
        drawn_amount=Money.of("100000.00", "USD"),
        documents=(PresentedDocument("Commercial Invoice"),),  # missing Bill of Lading
        partial_shipment=False)
    lc.present_documents(presentation=bad, correlation_id="c")
    lc.examine(examination_date=date(2026, 12, 16), correlation_id="c")
    assert lc.state == LcState.EXAMINED_DISCREPANT
    assert any(d["code"] == "MISSING_DOCUMENT" for d in lc.discrepancies)
    # cannot propose payment on a discrepant credit
    with pytest.raises(TradeError):
        lc.propose_payment(runbook_id="RB", correlation_id="c")
    lc.reject(correlation_id="c")
    assert lc.state == LcState.REJECTED


def test_lc_invalid_transitions_raise():
    lc = _draft_lc()
    with pytest.raises(TradeError):
        lc.present_documents(presentation=_clean_presentation(), correlation_id="c")  # not issued
    lc.issue(correlation_id="c")
    with pytest.raises(TradeError):
        lc.examine(examination_date=date(2026, 12, 16), correlation_id="c")  # nothing presented


def test_lc_rehydration_matches():
    lc = _draft_lc()
    events = [
        lc.issue(correlation_id="c"),
        lc.present_documents(presentation=_clean_presentation(), correlation_id="c"),
        lc.examine(examination_date=date(2026, 12, 16), correlation_id="c"),
        lc.propose_payment(runbook_id="RB-TRADE-LC-PAYMENT-001", correlation_id="c"),
    ]
    _, genesis = LetterOfCredit.draft(
        applicant="Importer Co", beneficiary="Exporter Ltd", issuing_bank="KoreBank",
        amount=Money.of("100000.00", "USD"), tolerance_pct=5,
        expiry_date=date(2026, 12, 31), latest_shipment_date=date(2026, 12, 10),
        required_documents=["Commercial Invoice", "Bill of Lading"],
        correlation_id="c", aggregate_id=lc.aggregate_id)
    rebuilt = LetterOfCredit.rehydrate(lc.aggregate_id, [genesis] + events)
    assert rebuilt.snapshot() == lc.snapshot()


# --------------------------------------------------------------------------- Invoice

def _invoice() -> Invoice:
    inv, _ = Invoice.register(
        seller="Exporter Ltd", debtor="Importer Co", face_amount=Money.of("50000.00", "USD"),
        issue_date=date(2026, 6, 1), due_date=date(2026, 9, 1), program="receivables",
        correlation_id="c")
    return inv


def test_invoice_finance_is_propose_only():
    inv = _invoice()
    with pytest.raises(TradeError):
        inv.propose_finance(as_of=date(2026, 7, 1), advance_rate_bps=8000,
                            discount_rate_bps=1000, runbook_id="RB", correlation_id="c")  # not verified
    inv.verify(correlation_id="c")
    evt = inv.propose_finance(as_of=date(2026, 7, 1), advance_rate_bps=8000,
                              discount_rate_bps=1000, runbook_id="RB-TRADE-INVOICE-FINANCE-001",
                              correlation_id="c")
    assert inv.state == InvoiceState.FINANCE_PROPOSED
    assert evt.quote["advance"]["amount"] == "40000.00"     # 80% of 50000
    inv.propose_settlement(runbook_id="RB-TRADE-INVOICE-SETTLE-001", correlation_id="c")
    assert inv.state == InvoiceState.SETTLEMENT_PROPOSED
    assert not hasattr(inv, "disburse") and not hasattr(inv, "settle")


def test_invoice_past_due_cannot_be_financed():
    inv = _invoice()
    inv.verify(correlation_id="c")
    with pytest.raises(TradeError):
        inv.propose_finance(as_of=date(2026, 9, 2), advance_rate_bps=8000,
                            discount_rate_bps=1000, runbook_id="RB", correlation_id="c")


def test_invoice_seller_debtor_must_differ():
    with pytest.raises(TradeError):
        Invoice.register(seller="X", debtor="X", face_amount=Money.of("1.00", "USD"),
                         issue_date=date(2026, 1, 1), due_date=date(2026, 2, 1),
                         correlation_id="c")


# --------------------------------------------------------------------------- Counterparty risk

def test_counterparty_scoring_is_deterministic_and_explainable():
    cp, _ = CounterpartyProfile.register(name="Exporter Ltd", country="ZA",
                                         kore_id="KID-1", correlation_id="c")
    features = {"country_risk": 20, "years_trading": 12, "on_time_payment_rate": 0.97,
                "leverage_ratio": 1.2, "current_ratio": 1.8, "disputes_last_12m": 0}
    evt1 = cp.assess(features=features, correlation_id="c")
    # deterministic: a second identical assessment yields the same score
    cp2, _ = CounterpartyProfile.register(name="Exporter Ltd", country="ZA",
                                          kore_id="KID-1", correlation_id="c")
    evt2 = cp2.assess(features=features, correlation_id="c")
    assert evt1.score == evt2.score
    assert 0 <= cp.score <= 100
    assert cp.band in ("AAA", "AA", "A", "BBB", "BB", "B", "CCC")
    # contributions sum (approximately) to the score
    total = sum(c["contribution"] for c in cp.assessment["components"].values())
    assert abs(total - cp.score) <= 1


def test_counterparty_over_limit_guard():
    cp, _ = CounterpartyProfile.register(name="X Co", country="US", correlation_id="c")
    cp.set_limit(limit=Money.of("100000.00", "USD"), correlation_id="c")
    cp.set_exposure(exposure=Money.of("120000.00", "USD"), correlation_id="c")
    assert cp.over_limit is True
    assert cp.limit_utilisation() == "120.00%"


def test_counterparty_bad_features_raise():
    cp, _ = CounterpartyProfile.register(name="X Co", country="US", correlation_id="c")
    with pytest.raises(TradeError):
        cp.assess(features={"country_risk": 20}, correlation_id="c")   # missing features
    with pytest.raises(TradeError):
        cp.assess(features={"country_risk": 200, "years_trading": 1, "on_time_payment_rate": 0.9,
                            "leverage_ratio": 1, "current_ratio": 1, "disputes_last_12m": 0},
                  correlation_id="c")  # out of domain
