"""Synthetic settlement evidence edge cases, with no external dependencies used."""

import json
import re
from copy import deepcopy
from io import BytesIO

import pytest
from pypdf import PdfReader

from app import settlement_documents


LONG_AMOUNT = "000123456789012345678901234567890.123456789012345678900000000000"


@pytest.mark.parametrize(
    "doc_type,updates,evidence_fragments,field_fragments",
    [
        pytest.param(
            "transfer-slip",
            {
                "reference": "<b>SYNTH-REF</b>",
                "evidence": '<b>SYNTH-BOLD</b><br/><font color="red">SYNTH-END</font>',
            },
            ('<b>SYNTH-BOLD</b><br/><font color="red">SYNTH-END</font>',),
            ("<b>SYNTH-REF</b>",),
            id="literal-markup-and-reference",
        ),
        pytest.param(
            "mt103-confirmation",
            {"evidence": "SYNTH &lt;b&gt; &amp; &#65; &#x41; <unclosed>"},
            ("SYNTH &lt;b&gt; &amp; &#65; &#x41; <unclosed>",),
            (),
            id="entities-not-decoded-or-parsed",
        ),
        pytest.param(
            "wire-confirmation",
            {"evidence": r"SYNTH ) Tj ET /OpenAction /JavaScript (alert) \\ END"},
            (r"SYNTH ) Tj ET /OpenAction /JavaScript (alert) \\ END",),
            (),
            id="pdf-operators-remain-inert-text",
        ),
        pytest.param(
            "bank-acknowledgement",
            {"evidence": "SYNTH-NUL\x00-ESC\x1b-VTAB\x0b-END"},
            (r"SYNTH-NUL\x00-ESC\x1b-VTAB\x0b-END",),
            (),
            id="control-bytes-visible-not-dropped",
        ),
        pytest.param(
            "comprehensive-recon",
            {
                "evidence": {
                    "source": "SYNTH-NESTED",
                    "entries": [{"debit": "000.1200", "credit": None}],
                    "flags": {"verified": False, "attempts": 0},
                }
            },
            ('"source": "SYNTH-NESTED"', '"debit": "000.1200"',
             '"credit": null', '"verified": false', '"attempts": 0'),
            (),
            id="nested-evidence-types-preserved",
        ),
        pytest.param(
            "mt950",
            {"evidence": ["SYNTH-LIST", 0, False, None, {}, [], {"ref": "00007"}]},
            ('"SYNTH-LIST"', "0,", "false,", "null,", "{},", "[],", '"ref": "00007"'),
            (),
            id="heterogeneous-list-not-flattened",
        ),
        pytest.param(
            "settlement-confirmation",
            {"evidence": "SYNTH-LEFT    SYNTH-RIGHT\nSYNTH-NEXT  SYNTH-END"},
            ("SYNTH-LEFT    SYNTH-RIGHT", "SYNTH-NEXT  SYNTH-END"),
            (),
            id="significant-interior-whitespace",
        ),
        pytest.param(
            "token-confirmation",
            {"amount": LONG_AMOUNT, "evidence": {"exact_amount": LONG_AMOUNT}},
            (LONG_AMOUNT,),
            (LONG_AMOUNT,),
            id="long-decimal-leading-and-trailing-zeros",
        ),
        pytest.param(
            "mt910",
            {"evidence": {"literal": r"\u0041", "decoded": "A", "path": r"SYNTH\new\tab"}},
            (r'"literal": "\\u0041"', '"decoded": "A"', r'"path": "SYNTH\\new\\tab"'),
            (),
            id="literal-json-escapes-remain-distinct",
        ),
        pytest.param(
            "pay-pack-v777",
            {
                "status": "SETTLED",
                "confirmation_code": "SYNTH-CLAIM-ONLY",
                "evidence": {
                    "verified": True,
                    "signature_valid": True,
                    "claim": "SYNTH-SELF-ATTESTATION",
                },
            },
            ('"verified": true', '"signature_valid": true', '"claim": "SYNTH-SELF-ATTESTATION"'),
            ("SETTLED", "SYNTH-CLAIM-ONLY"),
            id="self-attestation-does-not-verify-pack",
        ),
    ],
)
def test_settlement_report_edge_cases(
    doc_type, updates, evidence_fragments, field_fragments, monkeypatch
):
    pytest.importorskip("reportlab")
    record = {
        "koreId": "SYNTH-KORE-ID",
        "reference": "SYNTH-REFERENCE",
        "beneficiary": "Synthetic Recipient",
        "bank": "Synthetic Bank",
        "amount": "000.0000",
        "currency": "USD",
        "status": "PENDING",
        **deepcopy(updates),
    }
    original = deepcopy(record)
    supplied = settlement_documents._supplied_evidence(record)
    if isinstance(record["evidence"], str):
        assert supplied == settlement_documents._display_text(record["evidence"])
    else:
        assert json.loads(supplied) == record["evidence"]

    for rich in (False, True):
        renderer = "ReportLab" if rich else "fallback"
        with monkeypatch.context() as patch:
            patch.setattr(settlement_documents, "HAS_REPORTLAB", rich)
            pdf = settlement_documents.generate_document_pdf(doc_type, record)
        assert record == original, renderer
        assert pdf.startswith(b"%PDF-"), renderer
        reader = PdfReader(BytesIO(pdf), strict=True)
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
        assert text, renderer
        catalog = reader.trailer["/Root"]
        assert "/OpenAction" not in catalog, renderer
        assert "/AA" not in catalog, renderer
        names = catalog.get("/Names")
        if names is not None:
            assert "/JavaScript" not in names.get_object(), renderer
        assert all(not page.get("/Annots") for page in reader.pages), renderer

        readable = " ".join(text.split())
        assert "not independently verified" in readable, renderer
        assert "Not a bank-issued confirmation" in readable, renderer
        outcomes = re.findall(r"Verified outcome\b\s*:?\s*(\w+)", text)
        assert outcomes and set(outcomes) == {"UNKNOWN"}, renderer
        if doc_type == "pay-pack-v777" and rich:
            assert '"verification": "UNKNOWN"' in readable, renderer

        evidence_heading = "Supplied evidence (not independently verified)"
        assert evidence_heading in text, renderer
        summary_text, evidence_text = text.split(evidence_heading, 1)
        for fragment in evidence_fragments:
            assert fragment in evidence_text.replace("\n", ""), (renderer, fragment)
        for fragment in field_fragments:
            assert fragment in summary_text.replace("\n", ""), (renderer, fragment)
        assert not any(control in text for control in ("\x00", "\x1b", "\x0b")), renderer