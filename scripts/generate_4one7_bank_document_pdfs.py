#!/usr/bin/env python3
"""Generate bank-branded stamped & sealed PDFs from 4ONE7 evidence packs."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.sovereign.fourone7_bank_document_pdfs import (  # noqa: E402
    REPORTLAB_AVAILABLE,
    generate_full_runbook_pdf_pack,
    generate_pdfs_from_bilateral_index,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="4ONE7 bank document PDF generator")
    parser.add_argument(
        "--runbook-dir",
        default=str(
            REPO
            / "deployments"
            / "sovereign_evidence"
            / "4one7_multi_currency"
            / "4ONE7-RB-20260520094828-1F13483C"
        ),
        help="4ONE7 runbook evidence directory",
    )
    parser.add_argument(
        "--bank-docs-dir",
        default="",
        help="Optional bank_documents dir only (infinity foundation account pack)",
    )
    parser.add_argument("--include-iso", action="store_true", default=True)
    args = parser.parse_args()

    if not REPORTLAB_AVAILABLE:
        print("ERROR: reportlab and qrcode required (pip install reportlab qrcode[pil])", file=sys.stderr)
        return 2

    if args.bank_docs_dir:
        summary = generate_pdfs_from_bilateral_index(Path(args.bank_docs_dir))
    else:
        runbook = Path(args.runbook_dir)
        if not runbook.is_dir():
            print(f"ERROR: runbook dir not found: {runbook}", file=sys.stderr)
            return 2
        summary = generate_full_runbook_pdf_pack(runbook)

    print(json.dumps(summary, indent=2))
    return 0 if summary.get("total_pdfs", summary.get("count", 0)) else 2


if __name__ == "__main__":
    raise SystemExit(main())
