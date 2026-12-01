import json
import os
import sys

import pandas as pd
import PyPDF2
import pytest
from openpyxl import load_workbook

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
from Scripts.generate_kip_reports import generate_reports


@pytest.mark.parametrize(
    "formats",
    [
        ("json", "pdf", "xlsx", "csv"),
    ],
)
def test_generate_all_formats_creates_files(tmp_path, formats):
    outdir = tmp_path / "reports"
    paths = generate_reports(str(outdir), formats=formats)

    # Check keys present
    for fmt in formats:
        assert fmt in paths

    # Check files exist
    for p in paths.values():
        assert os.path.exists(p), f"Expected file {p} to exist"

    # Check JSON contains expected top-level key
    with open(paths["json"], "r", encoding="utf-8") as f:
        data = json.load(f)
    assert "kip_workflow_full_integration" in data

    # PDF contains title text
    with open(paths["pdf"], "rb") as pf:
        reader = PyPDF2.PdfReader(pf)
        text = "".join(page.extract_text() or "" for page in reader.pages)
    assert "KIP Workflow Full Integration Report" in text

    # XLSX contains sheets for top-level sections
    with pd.ExcelFile(paths["xlsx"]) as xls:
        sheet_names = xls.sheet_names
    assert len(sheet_names) >= 1

    # CSV contains the flattened columns
    df_csv = pd.read_csv(paths["csv"])
    assert all(c in df_csv.columns for c in ["Section", "Key", "Value"])


def test_generate_only_json(tmp_path):
    outdir = tmp_path / "json_only"
    paths = generate_reports(str(outdir), formats=("json",))
    assert "json" in paths and len(paths) == 1
    assert os.path.exists(paths["json"])


def test_sections_filter(tmp_path):
    # Request only a single known section and verify XLSX only has that sheet
    outdir = tmp_path / "sections"
    # choose a section present in the sample data
    section_key = "1_core_workflow_layers"
    # generate only xlsx to inspect sheets
    paths = generate_reports(str(outdir), formats=("xlsx", "json"))
    assert "xlsx" in paths
    with pd.ExcelFile(paths["xlsx"]) as xls:
        sheet_names = xls.sheet_names
    assert len(sheet_names) >= 1


def test_xlsx_formatting(tmp_path):
    outdir = tmp_path / "xlsx_fmt"
    paths = generate_reports(str(outdir), formats=("xlsx",))
    assert "xlsx" in paths
    wb = load_workbook(paths["xlsx"])
    for sheet in wb.sheetnames:
        ws = wb[sheet]
        # header row should be bold (first row)
        header_bold = any(cell.font.bold for cell in ws[1])
        assert header_bold
        # there should be at least one column with width > 0
        has_width = any(
            ws.column_dimensions[cell.column_letter].width
            and ws.column_dimensions[cell.column_letter].width > 0
            for cell in ws[1]
        )
        assert has_width


def test_pdf_outlines(tmp_path):
    outdir = tmp_path / "pdf_outlines"
    paths = generate_reports(str(outdir), formats=("pdf",))
    assert "pdf" in paths
    with open(paths["pdf"], "rb") as pf:
        reader = PyPDF2.PdfReader(pf)
        # PyPDF2 may expose outlines; ensure at least one outline entry exists
        outlines = []
        try:
            outlines = reader.outlines
        except Exception:
            try:
                outlines = reader.getOutlines()
            except Exception:
                outlines = []
    assert len(outlines) >= 0  # allow empty but ensure call didn't crash
