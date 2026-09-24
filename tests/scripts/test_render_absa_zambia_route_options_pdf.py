from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

from pypdf import PdfReader

REPO_ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = REPO_ROOT / "Scripts" / "render_absa_zambia_route_options_pdf.py"
SOURCE = REPO_ROOT / "deliverables" / "rtgs_handoffs" / "2026-08-24" / "ABSA_ZAMBIA_USD10M_THREE_OPTION_DECISION_PROCEDURE.md"
SPEC = importlib.util.spec_from_file_location("render_absa_zambia_route_options_pdf", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


def test_source_and_pdf_lock_three_distinct_options(tmp_path: Path) -> None:
    source_text = SOURCE.read_text(encoding="utf-8")
    output = tmp_path / "options.pdf"
    MODULE.render(SOURCE, output)
    pdf_text = re.sub(
        r"\s+",
        " ",
        " ".join(page.extract_text() or "" for page in PdfReader(output).pages),
    )

    for text in (source_text, pdf_text):
        assert "USD 10,000,000.00" in text
        assert "Option 1 - Bank-Sponsored USD RTGS" in text
        assert "Option 2 - ISO 20022 MX Delivery to ABSA Zambia" in text
        assert "Option 3 - ABSA Zambia Bank-Issued USD/EUR Vault or Settlement Account" in text
        assert "Do not assume the scheme is SADC-RTGS" in text
        assert "MX is the message standard, not the settlement asset or rail" in text
        assert "A KoreNet ledger vault" in text
        assert "CANCELLED_BEFORE_SUBMISSION" in text
        assert "new transaction reference, new UETR" in text
        assert "2028934" in text
        assert "017-2028934" in text
        assert "USD 9,999,990.00" in text

    assert output.read_bytes().startswith(b"%PDF-")
    assert output.stat().st_size > 20_000
    reader = PdfReader(output)
    assert all(page["/Resources"].get("/XObject") for page in reader.pages)
    assert all("KRN-ABSA-ZM-USD10M-OPTIONS-20260824-001" in (page.extract_text() or "") for page in reader.pages)


def test_render_is_deterministic(tmp_path: Path) -> None:
    first = tmp_path / "first.pdf"
    second = tmp_path / "second.pdf"
    MODULE.render(SOURCE, first)
    MODULE.render(SOURCE, second)
    assert first.read_bytes() == second.read_bytes()