"""
Standard Bank H2H liquidity batch orchestrator.

Dispatches multi-leg intra-company treasury liquidity via KoreNet API
/api/v1/standardbank/iso20022/h2h/liquidity-batch with LICK auth and evidence sealing.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.Sovereign.StandardBankH2HOrchestrator")


def orchestrate_liquidity_batch(
    *,
    runbook_id: str,
    correlation_id: str,
    source_account: str,
    transfers: List[Dict[str, Any]],
    evidence_dir: Path,
    fee_bearer: str = "OUR",
    wait_for_acks: bool = True,
    ack_timeout_seconds: int = 300,
    poll_interval_seconds: int = 5,
) -> Dict[str, Any]:
    from execute_fnb_dossantos_300k_zar_system_ledger_deposit_production import (  # noqa: WPS433
        API_V1,
        api_post,
        warmup_sovereign_api_auth,
    )
    from korenet_infrastructure.sovereign._evidence import seal_phase  # noqa: WPS433

    if not source_account.strip():
        raise RuntimeError("source_account is required for Standard Bank H2H dispatch")
    if not transfers:
        raise RuntimeError("transfers must be non-empty for H2H dispatch")

    live = os.getenv("STANDARD_BANK_ISO20022_LIVE", "").strip().lower() in ("1", "true", "yes", "on")
    if not live:
        raise RuntimeError(
            "STANDARD_BANK_ISO20022_LIVE=1 required for live H2H batch dispatch (fail-closed)."
        )

    hmac_key = warmup_sovereign_api_auth()
    legs: List[Dict[str, Any]] = []
    for index, transfer in enumerate(transfers, start=1):
        account_number = str(transfer.get("accountNumber", "")).strip()
        if not account_number:
            raise RuntimeError(f"Transfer #{index} missing accountNumber for H2H dispatch")
        legs.append(
            {
                "sequence": transfer.get("sequence", index),
                "beneficiaryName": transfer["beneficiaryName"],
                "accountNumber": account_number,
                "amount": str(transfer.get("amount", "")),
                "currency": transfer.get("currency", "ZAR"),
                "valueDate": transfer.get("valueDate", ""),
                "accountType": transfer.get("accountType", "Cheque"),
                "purpose": transfer.get("purpose", "Intra-company liquidity"),
                "branchCode": transfer.get("branchCode"),
            }
        )

    payload = {
        "runbookId": runbook_id,
        "correlationId": correlation_id,
        "sourceAccount": source_account.strip(),
        "sourceAccountName": "Kore Collective Pty Ltd",
        "feeBearer": fee_bearer,
        "transfers": legs,
        "waitForAcks": wait_for_acks,
        "ackTimeoutSeconds": ack_timeout_seconds,
        "pollIntervalSeconds": poll_interval_seconds,
    }

    status, body = api_post(
        f"{API_V1}/standardbank/iso20022/h2h/liquidity-batch",
        payload,
        phase="standardbank-h2h-liquidity-batch",
        lick_key=hmac_key,
        use_lick=True,
        require_ok=False,
        extra_headers={
            "X-Correlation-Id": correlation_id,
            "X-Runbook-Id": runbook_id,
            "X-Dispatch-Channel": "STANDARD_BANK_H2H",
        },
    )

    success = status < 400 and isinstance(body, dict) and bool(body.get("success"))
    result: Dict[str, Any] = {
        "success": success,
        "http_status": status,
        "runbook_id": runbook_id,
        "correlation_id": correlation_id,
        "channel": "STANDARD_BANK_H2H",
        "api_response": body,
    }

    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / "h2h_batch_dispatch.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    seal_phase(
        hmac_key,
        evidence_dir,
        "standardbank-h2h-batch-dispatch",
        {
            "runbook_id": runbook_id,
            "correlation_id": correlation_id,
            "success": success,
            "http_status": status,
            "total_legs": body.get("totalLegs") if isinstance(body, dict) else len(legs),
            "completed_legs": body.get("completedLegs") if isinstance(body, dict) else 0,
            "failed_legs": body.get("failedLegs") if isinstance(body, dict) else 0,
        },
    )

    if not success:
        error = body.get("error") if isinstance(body, dict) else str(body)
        raise RuntimeError(f"Standard Bank H2H batch dispatch failed: {error}")

    return result


def run_omega_ultra_ecosystem(
    *,
    correlation_id: str,
    runbook_id: str,
    sender_account: str,
    amount: Optional[str] = None,
    beneficiary_account: Optional[str] = None,
) -> Dict[str, Any]:
    from execute_fnb_dossantos_300k_zar_system_ledger_deposit_production import (  # noqa: WPS433
        API_V1,
        api_post,
        warmup_sovereign_api_auth,
    )

    hmac_key = warmup_sovereign_api_auth()
    payload: Dict[str, Any] = {
        "correlationId": correlation_id,
        "runbookId": runbook_id,
        "senderAccount": sender_account,
        "swiftCode": "SBZAZAJJ",
        "currency": "ZAR",
        "includeBankRail": False,
        "includeOmegaUltraEcosystem": True,
    }
    if amount:
        payload["amount"] = float(amount)
    if beneficiary_account:
        payload["beneficiaryAccount"] = beneficiary_account

    status, body = api_post(
        f"{API_V1}/standardbank/h2h/omega-ultra/ecosystem",
        payload,
        phase="standardbank-h2h-omega-ultra",
        lick_key=hmac_key,
        use_lick=True,
        require_ok=True,
        extra_headers={"X-Correlation-Id": correlation_id, "X-Runbook-Id": runbook_id},
    )
    return {"http_status": status, "body": body}
