"""Offline document claims, source preservation and rendering regressions."""

from copy import deepcopy
from io import BytesIO

import pytest
from pypdf import PdfReader

from app import forensic_report, settlement_documents


@pytest.mark.parametrize("module", [forensic_report, settlement_documents])
@pytest.mark.parametrize("rich", [False, True])
def test_pending_record_remains_unverified_and_unchanged(module, rich, monkeypatch):
    if rich and not module.HAS_REPORTLAB:
        pytest.skip("ReportLab is not installed")
    monkeypatch.setattr(module, "HAS_REPORTLAB", rich)
    record = {
        "amount": "001.2300", "status": "PENDING", "currency": "USD",
        "beneficiary": "<b>literal</b>", "reference": "TEST-RECORD",
    }
    original = deepcopy(record)
    if module is forensic_report:
        text = str(module._sections(record))
        pdf = module.generate_forensic_pdf(record)
        assert "Certification: unavailable" in text
        assert "Signature verification: not performed" in text
    else:
        text = module._plain_body("Internal report", record)
        pdf = module.generate_document_pdf("bank-acknowledgement", record)
        assert "Verified outcome: UNKNOWN" in text
        assert "Reported settlement time: NOT SUPPLIED" in text
    assert "001.2300" in text
    assert "PENDING" in text
    assert "SETTLED" not in text
    assert pdf.startswith(b"%PDF-")
    extracted = "\n".join(page.extract_text() for page in PdfReader(BytesIO(pdf)).pages)
    assert "001.2300" in extracted
    assert "PENDING" in extracted
    assert "not" in extracted.lower() or "UNKNOWN" in extracted
    assert "SETTLED" not in extracted
    assert record == original


def test_settlement_fields_distinguish_absent_null_empty_and_zero():
    fields = settlement_documents._deal_fields({"amount": 0, "status": None, "reference": ""})
    assert fields["amount"] == "0"
    assert fields["status"] == "NULL"
    assert fields["reference"] == '""'
    assert fields["settled"] == "NOT SUPPLIED"


@pytest.mark.parametrize("module", [forensic_report, settlement_documents])
def test_fallback_preserves_tail_and_escapes_unicode(module, monkeypatch):
    monkeypatch.setattr(module, "HAS_REPORTLAB", False)
    tail = "FINAL-RECORD-987"
    long_text = "record\n" * 150 + "\u03a9 " + tail
    if module is forensic_report:
        pdf = module.generate_forensic_pdf({"reconciliation": long_text})
    else:
        pdf = module.generate_document_pdf("pay-pack-v777", {"evidence": long_text})
    assert tail.encode() in pdf
    assert b"/Count 1 " not in pdf
    reader = PdfReader(BytesIO(pdf))
    assert len(reader.pages) > 1
    assert tail in "\n".join(page.extract_text() for page in reader.pages)


@pytest.mark.parametrize("module", [forensic_report, settlement_documents])
def test_fallback_preserves_unicode_as_explicit_escape(module, monkeypatch):
    monkeypatch.setattr(module, "HAS_REPORTLAB", False)
    if module is forensic_report:
        pdf = module.generate_forensic_pdf({"reference": "\u03a9"})
    else:
        pdf = module.generate_document_pdf("transfer-slip", {"reference": "\u03a9"})
    assert b"\\u03a9" in pdf


@pytest.mark.parametrize("rich", [False, True])
@pytest.mark.parametrize("doc_type", [
    "payslip", "credit-line-confirmation", "token-confirmation", "comprehensive-recon",
    "proof-of-payment", "transfer-slip", "ott-remittance", "bank-acknowledgement",
    "settlement-confirmation", "mt910", "mt950", "statement-extract-sender",
    "statement-extract-beneficiary", "deposit-slip", "wire-confirmation",
    "mt103-confirmation", "release-notes", "pay-pack-v777", "unknown-type",
])
def test_missing_status_is_not_synthesized(doc_type, rich, monkeypatch):
    if rich and not settlement_documents.HAS_REPORTLAB:
        pytest.skip("ReportLab is not installed")
    monkeypatch.setattr(settlement_documents, "HAS_REPORTLAB", rich)
    pdf = settlement_documents.generate_document_pdf(doc_type, {})
    text = "\n".join(page.extract_text() for page in PdfReader(BytesIO(pdf)).pages)
    assert "NOT SUPPLIED" in text
    assert "UNKNOWN" in text
    assert "SETTLED" not in text