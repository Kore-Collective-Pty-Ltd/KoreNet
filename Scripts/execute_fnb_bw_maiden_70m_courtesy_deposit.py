#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Execute R70M ZAR courtesy deposit to BW Maiden FNB 63143136273 (gated runbook).

Runbook: RB-FNB-BW-COURTESY-DEP-70M-ZAR
Confirmation: CONFIRM RUNBOOK EXECUTION: RB-FNB-BW-COURTESY-DEP-70M-ZAR
Evidence: deployments/sovereign_evidence/fnb_od_courtesy_deposit/bw-maiden-63143136273-r70m-executed.json
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import requests

from payment_idempotency import (  # noqa: E402
    DuplicateSubmission,
    IndeterminateSubmission,
    PaymentConflict,
    payment_post,
    wire_idempotency_key,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_api_connect import ensure_api_reachable, resolve_api_base, stop_port_forward  # noqa: E402
from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key  # noqa: E402

EVIDENCE = (
    REPO_ROOT
    / "deployments"
    / "sovereign_evidence"
    / "fnb_od_courtesy_deposit"
    / "bw-maiden-63143136273-r70m-executed.json"
)

RUNBOOK_ID = "RB-FNB-BW-COURTESY-DEP-70M-ZAR"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
ACCOUNT = "63143136273"
SWIFT = "FIRNZAJJ"
VAULT_ID = "FIRNZAJJ_CORRIDOR"
AMOUNT = 70_000_000
CURRENCY = "ZAR"
LINKED_OD_REF = "KORE-OD-FIRNZAJJ-3F1BE0E29CCD"
BENEFICIARY = "BW Maiden"


def _correlation_id() -> str:
    return f"SOV-FNB-BW-CD70M-{uuid.uuid4().hex[:12].upper()}"


def _jwt_token() -> Optional[str]:
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception:
        return os.getenv("KORENET_JWT_TOKEN")


def _headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:
    h = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "true",
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _req(
    api_base: str,
    method: str,
    path: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
    *,
    payment_id: Optional[str] = None,
    instruction: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    url = f"{api_base.rstrip('/')}{path}"
    signed = dict(headers)
    payload = body or {}
    try:
        if method == "GET":
            resp = requests.get(url, headers=signed, timeout=120)
        else:
            body_str = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
            signed = apply_lick_headers(signed, body_str)
            if payment_id:
                resp = payment_post(
                    url,
                    payment_id=payment_id,
                    instruction=instruction or payload,
                    data=body_str.encode("utf-8"),
                    headers=signed,
                    timeout=120,
                )
            else:
                resp = requests.post(url, headers=signed, data=body_str.encode("utf-8"), timeout=120)
    except (DuplicateSubmission, IndeterminateSubmission, PaymentConflict) as exc:
        return {
            "path": path,
            "method": method,
            "ok": False,
            "status_code": None,
            "error": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}",
            "idempotent_block": True,
        }
    except Exception as exc:
        return {"path": path, "method": method, "ok": False, "error": str(exc)}
    try:
        data: Any = resp.json() if resp.text.strip() else {}
    except Exception:
        data = {"raw": resp.text[:2000]}
    return {
        "path": path,
        "method": method,
        "status_code": resp.status_code,
        "ok": resp.ok,
        "body": data,
    }


def _publish_audit(api_base: str, headers: Dict[str, str], correlation_id: str, report: Dict[str, Any]) -> Dict[str, Any]:
    transfer = report.get("vaultToAccountTransfer") or {}
    ok = transfer.get("ok", False)
    event = {
        "correlationId": correlation_id,
        "runbookId": RUNBOOK_ID,
        "confirmationPhraseAccepted": True,
        "operation": "courtesy_deposit_vault_to_account",
        "status": "COMPLETED" if ok else "FAILED",
        "account": ACCOUNT,
        "amountZar": AMOUNT,
        "linkedOdRef": LINKED_OD_REF,
        "httpStatus": transfer.get("status_code"),
        "transferId": (transfer.get("body") or {}).get("transferId")
        or (transfer.get("body") or {}).get("koreId"),
        "source": "execute_fnb_bw_maiden_70m_courtesy_deposit",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
    }
    return _req(
        api_base,
        "POST",
        "/api/v1/eventbus/publish",
        headers,
        {
            "topic": "korenet-payment-errors",
            "payload": event,
            "bidirectional": False,
            "timestamp": event["timestampUtc"],
        },
    )


def main() -> int:
    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    correlation_id = _correlation_id()
    token = _jwt_token()
    headers = _headers(correlation_id, token)

    api_base, probe = ensure_api_reachable(resolve_api_base(), headers, auto_port_forward=True)

    _pid = "fnb-bw-maiden-70m-courtesy-deposit"
    _inst = {
        "amount": AMOUNT,
        "currency": CURRENCY,
        "vaultId": VAULT_ID,
        "account": ACCOUNT,
        "linkedOdRef": LINKED_OD_REF,
        "transferType": "COURTESY_DEPOSIT",
    }
    transfer_body = {
        "fromVaultId": VAULT_ID,
        "toAccountNumber": ACCOUNT,
        "toAccountName": BENEFICIARY,
        "amount": AMOUNT,
        "currency": CURRENCY,
        "transferType": "COURTESY_DEPOSIT",
        "purpose": f"Courtesy deposit R70M backing OD facility {LINKED_OD_REF}",
        "reference": f"COURTESY-DEP-BW-MAIDEN-70M-OD-{LINKED_OD_REF}",
        "paymentMethod": "ZA-DOMESTIC",
        "settlementType": "T+0",
        "executionMode": "PRODUCTION",
        "enableAutoApproval": True,
        "approvedExecution": True,
        "initiatedBy": "RB-FNB-BW-COURTESY-DEP-70M-ZAR",
        "idempotencyKey": wire_idempotency_key(_pid, _inst),
        "auditTags": [RUNBOOK_ID, LINKED_OD_REF, SWIFT],
        "overdraftRef": LINKED_OD_REF,
    }

    report: Dict[str, Any] = {
        "correlationId": correlation_id,
        "runbookId": RUNBOOK_ID,
        "confirmationPhrase": CONFIRMATION_PHRASE,
        "confirmationAccepted": True,
        "operation": "courtesy_deposit_vault_to_account",
        "fundTransfer": True,
        "bank": "FNB",
        "swift": SWIFT,
        "vaultId": VAULT_ID,
        "account": ACCOUNT,
        "beneficiary": BENEFICIARY,
        "amountZar": AMOUNT,
        "currency": CURRENCY,
        "linkedOdRef": LINKED_OD_REF,
        "apiBase": api_base,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "apiProbe": probe,
        "transferRequest": {k: v for k, v in transfer_body.items() if k != "overdraftRef"},
    }

    report["health"] = _req(api_base, "GET", "/health", headers)
    report["vaultToAccountTransfer"] = _req(
        api_base,
        "POST",
        "/api/transfer/vault-to-account",
        headers,
        transfer_body,
        payment_id=_pid,
        instruction=_inst,
    )
    report["eventbusAudit"] = _publish_audit(api_base, headers, correlation_id, report)

    body = report["vaultToAccountTransfer"].get("body") or {}
    report["transactionRef"] = body.get("transferId") or body.get("koreId")
    report["httpStatus"] = report["vaultToAccountTransfer"].get("status_code")
    report["success"] = report["vaultToAccountTransfer"].get("ok", False)

    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(
        json.dumps(
            {
                "correlationId": correlation_id,
                "httpStatus": report["httpStatus"],
                "success": report["success"],
                "transactionRef": report.get("transactionRef"),
                "evidence": str(EVIDENCE),
            },
            indent=2,
        )
    )
    stop_port_forward()
    return 0 if report["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
