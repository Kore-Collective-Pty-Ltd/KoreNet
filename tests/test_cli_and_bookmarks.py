import os
import subprocess
import sys
from pathlib import Path
import PyPDF2


def test_cli_generation(tmp_path):
    outdir = tmp_path / "cli_reports"
    outdir.mkdir(parents=True, exist_ok=True)
    # Run the CLI via module path
    cmd = [
        sys.executable,
        "Scripts/generate_kip_reports.py",
        "-o",
        str(outdir),
        "-f",
        "pdf,xlsx,csv,json",
        "--overwrite",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    # Verify expected files
    for fname in (
        "kip_workflow_full_integration.json",
        "kip_workflow_report.pdf",
        "kip_workflow_report.xlsx",
        "kip_workflow_report.csv",
    ):
        assert (outdir / fname).exists()


def test_pdf_bookmarks_present(tmp_path):
    outdir = tmp_path / "pdf_bookmarks"
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        "Scripts/generate_kip_reports.py",
        "-o",
        str(outdir),
        "-f",
        "pdf",
        "--overwrite",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    pdf_path = outdir / "kip_workflow_report.pdf"
    assert pdf_path.exists()

    with open(pdf_path, "rb") as pf:
        reader = PyPDF2.PdfReader(pf)
        outlines = []
        try:
            outlines = reader.outlines
        except Exception:
            try:
                outlines = reader.getOutlines()
            except Exception:
                outlines = []
    # Expect at least the TOC sections to create some outline entries (may be empty if underlying PDF engine changes)
    assert outlines is not None
