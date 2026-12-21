"""KoreTradeX finance math + UCP 600 examination — unit tests (no stubs).

Run:
    cd services/koretradex-platform
    PYTHONPATH="$PWD" pytest test_finance.py -v
"""

from __future__ import annotations

import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from finance import (FinanceError, compute_advance, credit_ceiling,  # noqa: E402
                     within_credit_tolerance)
from money import Money  # noqa: E402
from ucp import (CreditTerms, Presentation, PresentedDocument,  # noqa: E402
                 examine_presentation)


# --------------------------------------------------------------------------- finance

def test_advance_and_fee_are_exact_and_conservative():
    face = Money.of("100000.00", "USD")
    q = compute_advance(face=face, advance_rate_bps=9000, discount_rate_bps=1200,
                        days=60, day_count=360)
    # 90% advance
    assert q.advance.to_string() == "90000.00"
    # fee = 90000 * 0.12 * 60/360 = 1800.00 exactly
    assert q.fee.to_string() == "1800.00"
    assert q.net_disbursement.to_string() == "88200.00"


def test_fee_rounds_up_advance_rounds_down():
    face = Money.of("1000.01", "USD")
    q = compute_advance(face=face, advance_rate_bps=8000, discount_rate_bps=1000,
                        days=31, day_count=365)
    # advance raw = 1000.01 * 0.8 = 800.008 -> ROUND_DOWN -> 800.00
    assert q.advance.to_string() == "800.00"
    # fee raw = 800.00 * 0.10 * 31/365 = 6.7945... -> ROUND_UP -> 6.80
    assert q.fee.to_string() == "6.80"
    assert q.net_disbursement.to_string() == "793.20"


def test_finance_rejects_bad_inputs():
    face = Money.of("100.00", "USD")
    with pytest.raises(FinanceError):
        compute_advance(face=face, advance_rate_bps=0, discount_rate_bps=100, days=10)
    with pytest.raises(FinanceError):
        compute_advance(face=face, advance_rate_bps=11000, discount_rate_bps=100, days=10)
    with pytest.raises(FinanceError):
        compute_advance(face=face, advance_rate_bps=8000, discount_rate_bps=100, days=-1)
    with pytest.raises(FinanceError):
        compute_advance(face=face, advance_rate_bps=8000, discount_rate_bps=100, days=10,
                        day_count=366)


def test_credit_ceiling_and_tolerance():
    credit = Money.of("100000.00", "USD")
    assert credit_ceiling(credit, 5).to_string() == "105000.00"
    assert within_credit_tolerance(credit, Money.of("105000.00", "USD"), 5) is True
    assert within_credit_tolerance(credit, Money.of("105000.01", "USD"), 5) is False


# --------------------------------------------------------------------------- UCP 600

def _terms(**kw) -> CreditTerms:
    base = dict(
        amount=Money.of("100000.00", "USD"), tolerance_pct=5,
        expiry_date=date(2026, 12, 31), latest_shipment_date=date(2026, 12, 10),
        required_documents=("Commercial Invoice", "Bill of Lading", "Packing List"),
        allow_partial_shipment=False, presentation_period_days=21)
    base.update(kw)
    return CreditTerms(**base)


def _clean_presentation(**kw) -> Presentation:
    base = dict(
        presentation_date=date(2026, 12, 15), shipment_date=date(2026, 12, 5),
        drawn_amount=Money.of("100000.00", "USD"),
        documents=(PresentedDocument("Commercial Invoice"),
                   PresentedDocument("Bill of Lading"),
                   PresentedDocument("Packing List")),
        partial_shipment=False)
    base.update(kw)
    return Presentation(**base)


def test_compliant_presentation_has_no_discrepancies():
    result = examine_presentation(_terms(), _clean_presentation())
    assert result.compliant is True
    assert result.discrepancies == ()


def test_missing_document_flagged():
    p = _clean_presentation(documents=(PresentedDocument("Commercial Invoice"),
                                        PresentedDocument("Bill of Lading")))
    result = examine_presentation(_terms(), p)
    assert result.compliant is False
    codes = {d.code for d in result.discrepancies}
    assert "MISSING_DOCUMENT" in codes


def test_late_shipment_stale_docs_and_expiry():
    # shipped after latest shipment, presented after expiry, stale window
    p = _clean_presentation(shipment_date=date(2026, 12, 20),
                            presentation_date=date(2027, 1, 20))
    result = examine_presentation(_terms(), p)
    codes = {d.code for d in result.discrepancies}
    assert "LATE_SHIPMENT" in codes
    assert "LC_EXPIRED" in codes
    assert "STALE_DOCUMENTS" in codes


def test_overdrawn_beyond_tolerance():
    p = _clean_presentation(drawn_amount=Money.of("106000.00", "USD"))
    result = examine_presentation(_terms(), p)
    assert "OVERDRAWN" in {d.code for d in result.discrepancies}
    # within tolerance passes
    p2 = _clean_presentation(drawn_amount=Money.of("105000.00", "USD"))
    assert examine_presentation(_terms(), p2).compliant is True


def test_partial_shipment_not_allowed():
    p = _clean_presentation(partial_shipment=True)
    result = examine_presentation(_terms(), p)
    assert "PARTIAL_SHIPMENT_NOT_ALLOWED" in {d.code for d in result.discrepancies}
    # allowed when the credit permits it
    assert examine_presentation(_terms(allow_partial_shipment=True), p).compliant is True


def test_currency_mismatch_flagged():
    p = _clean_presentation(drawn_amount=Money.of("100000.00", "EUR"))
    result = examine_presentation(_terms(), p)
    assert "CURRENCY_MISMATCH" in {d.code for d in result.discrepancies}
