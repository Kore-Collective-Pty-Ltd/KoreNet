#!/usr/bin/env python3
"""Local operator wrapper for RB-CSRB-PAIRED-WALLET-FUNDING-001.

Runs the governed runbook script exactly as the executor would, but resolves
the Azure SQL connection through a pre-fetched AAD token (DefaultAzureCredential
-> az CLI times out inside the credential chain on this workstation).

Usage:
  python run_funding_wrapper.py <sourceCorrelationId> [--vault-credit-only] [--dry]
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _token_sql  # noqa: E402
import korenet_mssql  # noqa: E402

source_corr = sys.argv[1]
vault_only = "--vault-credit-only" in sys.argv
dry = "--dry" in sys.argv

params = {
    "execute": not dry,
    "sourceCorrelationId": source_corr,
    "vaultCreditOnly": vault_only,
    "executionIntentObject": {
        "runbookId": "RB-CSRB-PAIRED-WALLET-FUNDING-001",
        "requestedAction": "FUND_CSRB_PAIRED_WALLETS",
        "movesMoney": True,
        "initiatedBy": "owner-directive: disburse-all-pending 2026-10-16",
        "channel": "operator-cli",
    },
}
os.environ["KORENET_RUNBOOK_PARAMETERS"] = json.dumps(params)
os.environ["KORENET_CORRELATION_ID"] = f"RUN-PAIRED-FUNDING-{source_corr}-20261016"
os.environ["KORENET_EVIDENCE_DIR"] = str(
    Path(__file__).resolve().parent.parent / ".tmp" / "evidence"
)

# The runbook calls korenet_mssql.connect() — point it at the token file.
def _connect():
    return _token_sql.connect()


korenet_mssql.connect = _connect  # type: ignore[attr-defined]

import rb_csrb_paired_wallet_funding_001 as rb  # noqa: E402

rb._connect = _connect  # type: ignore[attr-defined]

if __name__ == "__main__":
    raise SystemExit(rb.main())
