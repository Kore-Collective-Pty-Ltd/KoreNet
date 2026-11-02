#!/usr/bin/env python3
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict

RUNBOOK_ID = "RB-PAYROLL-VAULT-PREFUND-MULTI-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
DEFAULT_PARAMETERS = {
    "transfers": [
        {
            "currency": "ZAR",
            "amount": 10000000000,
            "toVaultId": "FNB_ZAR_NOMFC_PRIMARY",
        },
        {"currency": "USD", "amount": 1000000000, "toVaultId": "CITIUS33_USD_CORRIDOR"},
        {"currency": "EUR", "amount": 1000000000, "toVaultId": "CITIUS33_EUR_CORRIDOR"},
        {"currency": "GBP", "amount": 1000000000, "toVaultId": "CITIUS33_GBP_CORRIDOR"},
    ]
}


def execute(parameters: Dict[str, Any]) -> Dict[str, Any]:
    dry_run = bool(parameters.get("dryRun", True))
    return {
        "runbookId": RUNBOOK_ID,
        "confirmationPhrase": CONFIRMATION_PHRASE,
        "dryRun": dry_run,
        "parameters": {**DEFAULT_PARAMETERS, **parameters},
        "status": (
            "DRY_RUN_COMPLETE" if dry_run else "EXECUTION_DELEGATED_TO_GOVERNED_BACKEND"
        ),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def main() -> None:
    import os

    params = json.loads(
        os.getenv("KORENET_RUNBOOK_PARAMETERS")
        or os.getenv("RUNBOOK_PARAMETERS_JSON", "{}")
    )
    print(json.dumps(execute(params), indent=2))


if __name__ == "__main__":
    main()
