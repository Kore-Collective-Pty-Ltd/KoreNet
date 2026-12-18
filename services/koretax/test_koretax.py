"""Tests for the KoreTax domain — aggregates, transitions, propose-only."""

from __future__ import annotations

import pytest
from domain import (
    TaxAssessment,
    TaxDomainError,
    TaxRegime,
    WithholdingCertificate,
)
from money import Money

CID = "test-correlation"


def usd(x: str) -> Money:
    return Money.of(x, "USD")


# --------------------------------------------------------------------- TaxRegime


def test_regime_rates_and_compute_net():
    r, _ = TaxRegime.create(
        jurisdiction="ZA", name="SARS VAT", currency="USD", correlation_id=CID
    )
    r.add_rate(code="STD", kind="vat", rate="0.15", correlation_id=CID)
    r.activate(correlation_id=CID)
    assert r.state.value == "active"
    res = r.compute("STD", usd("100.00"), "net")
    assert res["tax"] == {"amount": "15.00", "currency": "USD"}
    assert res["gross"] == {"amount": "115.00", "currency": "USD"}


def test_regime_compute_gross():
    r, _ = TaxRegime.create(
        jurisdiction="GB", name="VAT", currency="USD", correlation_id=CID
    )
    r.add_rate(code="STD", kind="vat", rate="0.20", correlation_id=CID)
    r.activate(correlation_id=CID)
    res = r.compute("STD", usd("120.00"), "gross")
    assert res["net"] == {"amount": "100.00", "currency": "USD"}
    assert res["tax"] == {"amount": "20.00", "currency": "USD"}


def test_regime_activate_empty_raises():
    r, _ = TaxRegime.create(
        jurisdiction="ZA", name="x", currency="USD", correlation_id=CID
    )
    with pytest.raises(TaxDomainError):
        r.activate(correlation_id=CID)


def test_regime_no_rate_after_activate():
    r, _ = TaxRegime.create(
        jurisdiction="ZA", name="x", currency="USD", correlation_id=CID
    )
    r.add_rate(code="STD", kind="vat", rate="0.15", correlation_id=CID)
    r.activate(correlation_id=CID)
    with pytest.raises(TaxDomainError):
        r.add_rate(code="RED", kind="vat", rate="0.05", correlation_id=CID)


def test_regime_unknown_kind_raises():
    r, _ = TaxRegime.create(
        jurisdiction="ZA", name="x", currency="USD", correlation_id=CID
    )
    with pytest.raises(TaxDomainError):
        r.add_rate(code="STD", kind="tariff", rate="0.15", correlation_id=CID)


def test_regime_compute_unknown_code_raises():
    r, _ = TaxRegime.create(
        jurisdiction="ZA", name="x", currency="USD", correlation_id=CID
    )
    r.add_rate(code="STD", kind="vat", rate="0.15", correlation_id=CID)
    r.activate(correlation_id=CID)
    with pytest.raises(TaxDomainError):
        r.compute("NOPE", usd("100.00"))


# --------------------------------------------------------------------- TaxAssessment


def test_assessment_lifecycle_gated():
    a, _ = TaxAssessment.create(reference="inv-1", currency="USD", correlation_id=CID)
    a.add_line(code="STD", base=usd("100.00"), tax=usd("15.00"), correlation_id=CID)
    a.add_line(code="RED", base=usd("50.00"), tax=usd("2.50"), correlation_id=CID)
    a.assess(correlation_id=CID)
    assert a.state.value == "assessed"
    assert a.total_base == usd("150.00")
    assert a.total_tax == usd("17.50")
    evt = a.propose_filing(runbook_id="RB-TAX-FILE-001", correlation_id=CID)
    assert a.state.value == "filing_proposed"
    assert evt.total_tax == {"amount": "17.50", "currency": "USD"}
    a.mark_filed(filing_reference="VAT-2026-07", correlation_id=CID)
    assert a.state.value == "filed"


def test_assessment_assess_empty_raises():
    a, _ = TaxAssessment.create(reference="inv-1", currency="USD", correlation_id=CID)
    with pytest.raises(TaxDomainError):
        a.assess(correlation_id=CID)


def test_assessment_filing_requires_assess():
    a, _ = TaxAssessment.create(reference="inv-1", currency="USD", correlation_id=CID)
    a.add_line(code="STD", base=usd("100.00"), tax=usd("15.00"), correlation_id=CID)
    with pytest.raises(TaxDomainError):
        a.propose_filing(runbook_id="RB-TAX-FILE-001", correlation_id=CID)


def test_assessment_line_currency_mismatch_raises():
    a, _ = TaxAssessment.create(reference="inv-1", currency="USD", correlation_id=CID)
    with pytest.raises(TaxDomainError):
        a.add_line(
            code="STD",
            base=Money.of("1.00", "EUR"),
            tax=usd("0.15"),
            correlation_id=CID,
        )


# --------------------------------------------------------------------- WithholdingCertificate


def test_certificate_lifecycle_gated():
    c, _ = WithholdingCertificate.create(
        payee="Vendor A", gross=usd("1000.00"), rate="0.15", correlation_id=CID
    )
    assert c.state.value == "draft"
    assert c.withheld == usd("150.00")
    assert c.payable == usd("850.00")
    c.issue(certificate_number="WHT-001", correlation_id=CID)
    assert c.state.value == "issued"
    evt = c.propose_remittance(runbook_id="RB-TAX-REMIT-001", correlation_id=CID)
    assert c.state.value == "remittance_proposed"
    assert evt.withheld == {"amount": "150.00", "currency": "USD"}
    c.mark_remitted(remittance_reference="REM-1", correlation_id=CID)
    assert c.state.value == "remitted"


def test_certificate_remittance_requires_issue():
    c, _ = WithholdingCertificate.create(
        payee="Vendor A", gross=usd("1000.00"), rate="0.15", correlation_id=CID
    )
    with pytest.raises(TaxDomainError):
        c.propose_remittance(runbook_id="RB-TAX-REMIT-001", correlation_id=CID)


def test_certificate_negative_gross_raises():
    with pytest.raises(TaxDomainError):
        WithholdingCertificate.create(
            payee="V", gross=usd("-1.00"), rate="0.15", correlation_id=CID
        )


# --------------------------------------------------------------------- event envelope


def test_envelope_shape_uses_snake_case_payload():
    a, evt = TaxAssessment.create(reference="inv-9", currency="USD", correlation_id=CID)
    env = evt.envelope()
    assert env["eventType"] == "korenet.tax.assessment_created.v1"
    assert env["source"] == "koretax"
    assert env["correlationId"] == CID
    assert env["payload"]["reference"] == "inv-9"
    assert env["payload"]["currency"] == "USD"
