#!/usr/bin/env python3
from __future__ import annotations
import os
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
RUNBOOK_ID = "RB-PAYROLL-VAULT-PREFUND-MULTI-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
PREFUND_LEGS: List[Dict[str, Any]] = [
    {"currency": "ZAR", "amount": Decimal("10000000000"), "toVaultId": "FNB_ZAR_NOMFC_PRIMARY"},
    {"currency": "USD", "amount": Decimal("1000000000"), "toVaultId": "CITIUS33_USD_CORRIDOR"},
    {"currency": "EUR", "amount": Decimal("1000000000"), "toVaultId": "CITIUS33_EUR_CORRIDOR"},
    {"currency": "GBP", "amount": Decimal("1000000000"), "toVaultId": "CITIUS33_GBP_CORRIDOR"},
]
def gate_confirmation(phrase: Optional[str] = None) -> None:
    provided = (phrase or os.environ.get("KORENET_CONFIRMATION_PHRASE", "")).strip()
    if provided != CONFIRMATION_PHRASE:
        raise RuntimeError(f"Confirmation mismatch: expected '{CONFIRMATION_PHRASE}', got '{provided}'")
def build_readiness_summary(corr_id: str, *, dry_run: bool = True) -> Dict[str, Any]:
    return {"status": "READY", "correlationId": corr_id, "dryRun": dry_run, "runbookId": RUNBOOK_ID,
            "legCount": len(PREFUND_LEGS),
            "legs": [{"currency": l["currency"], "amount": str(l["amount"]), "toVaultId": l["toVaultId"]} for l in PREFUND_LEGS],
            "timestamp": datetime.now(timezone.utc).isoformat()}
