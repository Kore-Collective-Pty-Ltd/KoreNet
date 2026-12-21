"""Synthetic, offline edge cases for both forensic report renderers."""

import json
from copy import deepcopy
from io import BytesIO

import pytest
from pypdf import PdfReader

from app import forensic_report


@pytest.fixture(params=[False, True], ids=["fallback", "reportlab"])
def renderer(request, monkeypatch):
    if request.param:
        assert forensic_report.HAS_REPORTLAB, "Install the portal [test] dependencies"
    monkeypatch.setattr(forensic_report, "HAS_REPORTLAB", request.param)


def _render(record):
    original = deepcopy(record)
    sections = dict(forensic_report._sections(record))
    pdf = forensic_report.generate_forensic_pdf(record)
    assert record == original
    assert pdf.startswith(b"%PDF-")
    reader = PdfReader(BytesIO(pdf), strict=True)
    page_texts = [page.extract_text() for page in reader.pages]
    assert all(page_texts)
    return sections, page_texts


def _without_line_breaks(page_texts):
    return "".join(page_texts).replace("\n", "").replace("\r", "")


def test_supplied_fields_preserve_precision_spacing_and_timestamp(renderer):
    record = {
        "koreId": "SYNTH-KORE-000042",
        "reference": "SYNTH  RECORD   0042",
        "uetr": "SYNTH-NOT-A-VALID-UETR",
        "amount": "00000042.123456789012345678901",
        "currency": "xTs",
        "status": "awaiting_manual_review",
        "settlement_time": "2040-02-03T04:05:06.123456+05:45",
        "confirmation_code": "SYNTH-CONF-000042",
        "correlationId": "SYNTH-CORRELATION-0042",
        "causationId": "SYNTH-CAUSATION-0042",
        "reconciliation": {"reported_delta": "-000.000100", "matched": False},
    }
    sections, page_texts = _render(record)
    supplied = sections["Supplied Record (Self-Reported, Not Verified)"]
    expected_lines = [
        f"{field}: {json.dumps(value)}"
        for field, value in record.items()
        if field != "reconciliation"
    ]
    assert supplied.splitlines() == expected_lines
    assert sections["Ledger Reconciliation"].endswith(json.dumps(record["reconciliation"]))
    extracted = _without_line_breaks(page_texts)
    for value in record.values():
        assert json.dumps(value) in extracted
    assert "2040-02-02T22:20:06" not in extracted


def test_unicode_controls_and_markup_remain_literal_json(renderer):
    record = {
        "reference": "SYNTH-\u00e9-e\u0301-\u4e2d-\U0001f642-\u202e-\ud800",
        "confirmation_code": "SYNTH-\x00\x01\t\r\n\b\f\\END",
        "uetr": '<b>SYNTH</b>&<script>x()</script>"(\\)',
    }
    expected = {
        "reference": r'"SYNTH-\u00e9-e\u0301-\u4e2d-\ud83d\ude42-\u202e-\ud800"',
        "confirmation_code": r'"SYNTH-\u0000\u0001\t\r\n\b\f\\END"',
        "uetr": r'"<b>SYNTH</b>&<script>x()</script>\"(\\)"',
    }
    sections, page_texts = _render(record)
    supplied = sections["Supplied Record (Self-Reported, Not Verified)"]
    extracted = _without_line_breaks(page_texts)
    for field, encoded in expected.items():
        assert f"{field}: {encoded}" in supplied
        assert encoded in extracted
    assert "&lt;b&gt;" not in extracted
    assert "\ufffd" not in extracted
    assert "\x00" not in extracted
    assert "\u202e" not in extracted


def test_zero_null_empty_false_and_absent_are_distinct(renderer):
    record = {
        "amount": 0,
        "status": None,
        "reference": "",
        "confirmation_code": False,
        "reconciliation": {"zero": 0, "null": None, "empty": "", "false": False},
    }
    expected_lines = [
        "koreId: Not supplied",
        'reference: ""',
        "uetr: Not supplied",
        "amount: 0",
        "currency: Not supplied",
        "status: null",
        "settlement_time: Not supplied",
        "confirmation_code: false",
        "correlationId: Not supplied",
        "causationId: Not supplied",
    ]
    sections, page_texts = _render(record)
    assert sections["Supplied Record (Self-Reported, Not Verified)"].splitlines() == expected_lines
    extracted = _without_line_breaks(page_texts)
    for line in expected_lines:
        assert line in extracted
    assert json.dumps(record["reconciliation"]) in extracted
    assert "amount: Not supplied" not in extracted
    assert "status: Not supplied" not in extracted


def test_long_nested_reconciliation_preserves_every_entry_and_tail(renderer):
    entries = [
        {"reference": f"SYNTH-ROW-{index:04d}", "amount": f"{index:04d}.000100"}
        for index in range(180)
    ]
    record = {
        "reference": "SYNTH-LONG-NESTED-RECORD",
        "reconciliation": {
            "entries": entries,
            "tail": "SYNTH-" + "0123456789ABCDEF" * 100 + "-LAST-RECORD-0180",
        },
    }
    sections, page_texts = _render(record)
    expected = json.dumps(record["reconciliation"])
    assert sections["Ledger Reconciliation"].endswith(expected)
    assert len(page_texts) > 1
    compact_text = "".join("".join(page_texts).split())
    assert "".join(expected.split()) in compact_text
    assert compact_text.count("SYNTH-ROW-") == len(entries)
    assert compact_text.index("-LAST-RECORD-0180") < compact_text.index("Certification:unavailable")
    assert "Signature verification: not performed" in " ".join(page_texts[-1].split())


def test_claimed_settlement_proofs_never_become_certification(renderer):
    record = {
        "reference": "SYNTH-UNVERIFIED-CLAIM",
        "status": "SETTLED",
        "uetr": "SYNTH-CLAIMED-UETR",
        "confirmation_code": "SYNTH-CLAIMED-BANK-ACCEPTANCE",
        "settlement_time": "2040-02-03T04:05:06Z",
        "reconciliation": {
            "verified": True,
            "signature": "SYNTH-NOT-A-SIGNATURE",
            "anchor": "SYNTH-NOT-A-CHAIN-ANCHOR",
        },
    }
    sections, page_texts = _render(record)
    extracted = " ".join(" ".join(page_texts).split())
    assert 'status: "SETTLED"' in extracted
    assert json.dumps(record["reconciliation"]) in _without_line_breaks(page_texts)
    for phrase in (
        "Supplied Record (Self-Reported, Not Verified)",
        "This report does not certify settlement or authenticate proofs.",
        "this is not a review or settlement timestamp.",
        "Independent reconciliation evidence unavailable",
        "Supplied reconciliation (self-reported, not verified)",
        "no SWIFT/ISO20022 message validation or bank acknowledgement authentication is performed.",
        "does not establish bank acceptance or settlement.",
        "Certification: unavailable.",
        "Signature verification: not performed.",
        "No LICK signature, evidence seal or independent attestation is issued.",
        "Financial actions performed by this report: none.",
        "Human review of authoritative source records is required",
    ):
        assert phrase in extracted
    assert sections["Certification & Signatures"].startswith("Certification: unavailable.")