import json
import os
import sys
from pathlib import Path

import pytest


def run_processor(args):
    from korenet_transaction_processor import main

    return main(args)


def test_processor_smoke_with_defaults(tmp_path, monkeypatch):
    # Ensure DB goes to temp
    db_path = tmp_path / ".korenet.db"
    rc = run_processor(["--no-sleep", "--db-url", f"sqlite:///{db_path}"])
    assert rc == 0
    assert db_path.exists()


def test_processor_with_real_doc_extraction(tmp_path):
    # Create a minimal real-doc like JSON
    doc = {
        "transfers": [
            {
                "transfer_summary": {
                    "transferId": "DOC123",
                    "currency": "USD",
                    "amount": 12345,
                }
            }
        ]
    }
    doc_path = tmp_path / "korenet_all_approved_vault_transfers_documentation.json"
    doc_path.write_text(json.dumps(doc), encoding="utf-8")

    report_path = tmp_path / "settlement.json"

    from korenet_transaction_processor import main

    rc = main(
        [
            "--use-real-docs",
            str(doc_path),
            "--no-sleep",
            "--db-url",
            f"sqlite:///{tmp_path/'.korenet.db'}",
            "--report-output",
            str(report_path),
        ]
    )
    assert rc == 0
    assert report_path.exists()
    data = json.loads(report_path.read_text(encoding="utf-8"))
    # Should include USD total at least
    assert "USD" in data
