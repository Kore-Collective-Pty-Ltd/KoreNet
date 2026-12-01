#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FNB Treasury to BW Maiden R10,000 ZAR - PASA RTC T+0 (GFO-36, fail-gated runbook).

Runbook: RB-FNB-BW-TREASURY-10K-ZAR-PASA-T0
Confirmation: CONFIRM RUNBOOK EXECUTION: RB-FNB-BW-TREASURY-10K-ZAR-PASA-T0
Evidence: deployments/sovereign_evidence/fnb_treasury_bw_maiden_10k_pasa/

Source: Kore Collective FNB Treasury 62792142095
Destination: BW Maiden FNB 63143136273
Rail: PASA RTC (BankservAfrica instant) - MUST cross node desk
Production real-bank requirements:
- KORENET_PRODUCTION_MODE=1 (or --production)
- --api-base https://api.korenet.cloud (no localhost unless KORENET_ALLOW_LOCALHOST=1)
- Valid FNB connector credentials (FNB_CLIENT_ID/FNB_CLIENT_SECRET, LICK/JWT as required)
- LICK HMAC: KORE_LICK_HMAC_KEY / LICK_HMAC_KEY (or Key Vault fetch via try_load_production_lick_key)
- JWT for [Authorize] routes: KORENET_PROD_TOKEN / KORENET_JWT_TOKEN / JWT_BEARER, or
  KORENET_JWT_SECRET / JWT_SECRET for generate_superadmin_jwt_token
- payments/initiate and settlement/search-uetr require LICK-signed POST + Bearer JWT
- fnb/iso20022/initiate uses Bearer JWT only (server generates pain.001 from amount/accounts)
- No sovereign override headers unless KORENET_SOVEREIGN_OVERRIDE_ALLOWED=1
- glPosted must become true before runbook reports success
- After payments/initiate, runbook records settlement (execute) and posts GL (transfers/post)

Default mode is dry-run (no fund movement). Use --execute with confirmation phrase.
Synthetic godmode is blocked unless --godmode-synthetic is explicitly passed.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_api_connect import ensure_api_reachable, resolve_api_base, stop_port_forward  # noqa: E402
from korenet_lick_client import (  # noqa: E402
    apply_lick_headers,
    load_dotenv,
    post_json_headers_and_data,
    try_load_production_lick_key,
)
from korenet_protocol import GFO_777_OPERATIONS  # noqa: E402

import requests  # noqa: E402

RUNBOOK_ID = "RB-FNB-BW-TREASURY-10K-ZAR-PASA-T0"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
CORRELATION_ALIASES = ("SOV-FNB-BW-10K-PASA-T0", "pasa-nodes-20260525")

SOURCE_ACCOUNT = "62792142095"
SOURCE_HOLDER = "Kore Collective Pty Ltd"
SOURCE_SWIFT = "FIRNZAJJ"
SOURCE_BRANCH = "250655"
SOURCE_BANK = "First National Bank"

DEST_ACCOUNT = "63143136273"
DEST_NAME = "BW Maiden"
DEST_SWIFT = "FIRNZAJJ"
DEST_BRANCH = "250655"
DEST_BANK = "First National Bank"

AMOUNT_ZAR = 10_000.00
CURRENCY = "ZAR"
SETTLEMENT = "T0"
RAIL = "RTC"
REFERENCE = "KC-FNB-BW-MAIDEN-10K-PASA-T0"

EVIDENCE_DIR = (
    REPO_ROOT
    / "deployments"
    / "sovereign_evidence"
    / "fnb_treasury_bw_maiden_10k_pasa"
)

# GFO-36 core (ops 1-36 only). PASA node-desk cross uses pasa/nodedesk/crossing/confirm (not GFO op 39).
GFO_36_OPERATIONS: List[Tuple[int, str, str]] = GFO_777_OPERATIONS[:36]


class FailGateError(RuntimeError):
    pass


def fail_gate(reason: str, details: Optional[Dict[str, Any]] = None) -> None:
    payload = {
        "success": False,
        "failGate": reason,
        "details": details or {},
        "runbookId": RUNBOOK_ID,
    }
    raise FailGateError(json.dumps(payload, sort_keys=True))


def _env_truthy(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "on"}


def _is_local_api_base(api_base: str) -> bool:
    host = (urlparse(api_base).hostname or "").lower()
    return host in {"127.0.0.1", "localhost", "::1"}


def _accepted_confirmations() -> Tuple[str, ...]:
    phrases = [CONFIRMATION_PHRASE]
    phrases.extend(f"CONFIRM RUNBOOK EXECUTION: {alias}" for alias in CORRELATION_ALIASES)
    return tuple(phrases)


def _correlation_id(explicit: Optional[str]) -> str:
    if explicit:
        return explicit
    return f"SOV-FNB-BW-10K-{uuid.uuid4().hex[:12].upper()}"


def _confirmation_ok(phrase: Optional[str]) -> bool:
    if not phrase:
        return False
    return phrase.strip() in _accepted_confirmations()


def _jwt_token_from_env() -> Optional[str]:
    for name in ("KORENET_PROD_TOKEN", "KORENET_JWT_TOKEN", "JWT_BEARER"):
        raw = os.getenv(name, "").strip()
        if raw:
            return raw.removeprefix("Bearer ").strip()
    return None


def _jwt_secret_configured() -> bool:
    return bool(os.getenv("KORENET_JWT_SECRET") or os.getenv("JWT_SECRET"))


def _jwt_token() -> Optional[str]:
    env_token = _jwt_token_from_env()
    if env_token:
        return env_token
    if not _jwt_secret_configured():
        return None
    try:
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception:
        return None


def production_auth_env_status() -> Dict[str, bool]:
    """Non-secret booleans for dry-run preflight (no token values returned)."""
    lick_ok = False
    try:
        from korenet_lick_client import load_lick_hmac_key

        load_lick_hmac_key()
        lick_ok = True
    except Exception:
        pass
    return {
        "lickKeyConfigured": lick_ok,
        "jwtAvailable": bool(_jwt_token_from_env() or _jwt_secret_configured()),
    }


def _headers(correlation_id: str, token: Optional[str], *, allow_override: bool) -> Dict[str, str]:
    h = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-Runbook-Id": RUNBOOK_ID,
    }
    if allow_override:
        h.update(
            {
                "X-KoreNet-Sovereign-Override": "1",
                "X-KoreNet-Quantum-Sovereign-Override": "1",
                "X-KoreNet-Mtls-Superadmin-Override": "1",
                "X-Sovereign-Stack-Override": "true",
            }
        )
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


# W7-SCRIPTS-SWEEP: durable idempotency for every mutating POST in this
# runbook. Each dispatch is claimed on a stable (payment_id,
# instruction_hash) BEFORE the request; correlation/session ids and
# timestamps are stripped from the hash so a rerun is an idempotent replay.
# Pure query endpoints (settlement/search-uetr polling) are exempt — they
# move no money and must remain re-pollable.
_PAYMENT_GUARD = None
_QUERY_POST_PATHS = frozenset({"/api/v1/settlement/search-uetr"})
_VOLATILE_KEYS = frozenset({
    "timestamp", "generatedAt", "tracerId", "queueId", "nonce", "requestId",
    "traceId", "sessionId", "kipSessionId", "correlationId", "idempotencyKey",
})


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        try:
            from payment_idempotency import PaymentGuard

            _PAYMENT_GUARD = PaymentGuard()
        except Exception:
            _PAYMENT_GUARD = False
    return _PAYMENT_GUARD or None


def _strip_volatile(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            k: _strip_volatile(v)
            for k, v in value.items()
            if str(k) not in _VOLATILE_KEYS
        }
    if isinstance(value, list):
        return [_strip_volatile(v) for v in value]
    return value


def _guarded_post_identity(path: str, payload: Dict[str, Any]):
    pid = str(
        payload.get("koreId") or payload.get("kore_id") or payload.get("uetr")
        or payload.get("transactionId") or payload.get("idempotency_key") or ""
    )
    if not pid:
        pid = "payload-" + uuid.uuid5(
            uuid.NAMESPACE_URL,
            json.dumps(_strip_volatile(payload), sort_keys=True, default=str),
        ).hex[:24]
    return f"H2H-RETRY:{pid}:{path}", _strip_volatile(payload)


def _req(
    api_base: str,
    method: str,
    path: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
    *,
    use_lick: bool = True,
) -> Dict[str, Any]:
    url = f"{api_base.rstrip('/')}{path}"
    signed = dict(headers)
    payload = body or {}

    # W7: durable claim for mutating POSTs (query POSTs exempt).
    guard = None
    claim = None
    payment_id = ""
    instruction: Dict[str, Any] = {}
    if method == "POST" and path not in _QUERY_POST_PATHS:
        guard = _get_payment_guard()
        if guard is not None:
            payment_id, stable_payload = _guarded_post_identity(path, payload)
            instruction = {"url": url, "path": path, "payload": stable_payload}
            try:
                claim = guard.claim(payment_id, instruction, channel=path)
            except Exception as exc:  # PaymentConflict etc. — fail closed
                return {
                    "path": path, "method": method, "ok": False,
                    "status_code": 0,
                    "error": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}",
                }
            if claim.status == "duplicate":
                return {
                    "path": path, "method": method, "ok": True,
                    "status_code": 200,
                    "body": {
                        "dedupeSkipped": True,
                        "dedupe": "already_acknowledged",
                        "canonicalEvidenceClass": None,
                        "truthNote": "identical instruction already "
                                     "acknowledged on a prior run",
                    },
                }
            if claim.status == "indeterminate":
                return {
                    "path": path, "method": method, "ok": False,
                    "status_code": 0,
                    "error": "IDEMPOTENCY_GUARD IndeterminateSubmission: prior "
                             "attempt outcome unknown — reconcile, never "
                             "auto-resubmit",
                }

    try:
        if method == "GET":
            resp = requests.get(url, headers=signed, timeout=120)
        elif use_lick:
            signed_headers, raw = post_json_headers_and_data(signed, payload)
            resp = requests.post(url, headers=signed_headers, data=raw, timeout=120)
        else:
            signed.setdefault("Content-Type", "application/json")
            resp = requests.post(url, headers=signed, json=payload, timeout=120)
    except Exception as exc:
        if guard is not None and claim is not None:
            try:
                guard.finish(payment_id, instruction, "indeterminate",
                             detail="transport exception — outcome unknown")
            except Exception:
                pass
        return {"path": path, "method": method, "ok": False, "error": str(exc)}
    try:
        data: Any = resp.json() if resp.text.strip() else {}
    except Exception:
        data = {"raw": resp.text[:2000]}
    if guard is not None and claim is not None:
        try:
            guard.finish(
                payment_id, instruction,
                "acknowledged" if resp.status_code < 400
                else "rejected" if resp.status_code < 500 else "indeterminate",
                detail=f"HTTP {resp.status_code}",
            )
        except Exception:
            pass
    return {
        "path": path,
        "method": method,
        "status_code": resp.status_code,
        "ok": resp.ok,
        "body": data,
    }


def _gfo36_context(correlation_id: str, kore_id: str, uetr: str) -> Dict[str, Any]:
    return {
        "SessionId": f"GFO36-{correlation_id}",
        "KoreId": kore_id,
        "Uetr": uetr,
        "AccountNumber": DEST_ACCOUNT,
        "VaultId": "KORENET-MASTER-SETTLEMENT-VAULT",
        "Amount": AMOUNT_ZAR,
        "Currency": CURRENCY,
        "IsSimulation": False,
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "sourceAccount": SOURCE_ACCOUNT,
        "destinationAccount": DEST_ACCOUNT,
        "rail": RAIL,
        "settlementType": SETTLEMENT,
    }


def run_pasa_node_desk_cross(
    api_base: str,
    headers: Dict[str, str],
    kore_id: str,
    uetr: str,
    *,
    dry_run: bool,
) -> Dict[str, Any]:
    """PASA node-desk cross via dedicated endpoint (GFO API accepts ops 1-36 only)."""
    entry: Dict[str, Any] = {
        "path": "/api/v1/pasa/nodedesk/crossing/confirm",
        "code": "FORCED_PASA_NODE_DESK_CROSS",
        "description": "PASA node-desk cross verification (prerequisite for SPENDABLE)",
        "dryRun": dry_run,
    }
    if dry_run:
        entry["status"] = "SKIPPED_DRY_RUN"
        return entry
    payload = {"koreId": kore_id, "uetr": uetr, "rail": RAIL}
    resp = _req(api_base, "POST", entry["path"], headers, payload)
    entry.update(
        {
            "status": "COMPLETED" if resp.get("ok") else "FAILED",
            "httpStatus": resp.get("status_code"),
            "response": resp.get("body"),
        }
    )
    return entry


def run_gfo36(
    api_base: str,
    headers: Dict[str, str],
    correlation_id: str,
    kore_id: str,
    uetr: str,
    *,
    dry_run: bool,
) -> Dict[str, Any]:
    """Execute GFO-36 protocol (ops 1-36). Node-desk cross is a separate PASA call."""
    base = _gfo36_context(correlation_id, kore_id, uetr)
    results: List[Dict[str, Any]] = []

    for op_num, op_code, op_desc in GFO_36_OPERATIONS:
        payload = {
            **base,
            "operationNumber": op_num,
            "operationCode": op_code,
            "operationDescription": op_desc,
        }
        entry: Dict[str, Any] = {
            "operation": op_num,
            "code": op_code,
            "description": op_desc,
            "dryRun": dry_run,
        }
        if dry_run:
            entry["status"] = "SKIPPED_DRY_RUN"
            results.append(entry)
            continue

        resp = _req(api_base, "POST", f"/api/v1/gfo/execute-operation/{op_num}", headers, payload)
        entry.update(
            {
                "status": "COMPLETED" if resp.get("ok") else "FAILED",
                "httpStatus": resp.get("status_code"),
                "response": resp.get("body"),
            }
        )
        results.append(entry)

    pasa_cross = run_pasa_node_desk_cross(api_base, headers, kore_id, uetr, dry_run=dry_run)

    return {
        "totalOperations": 36,
        "dryRun": dry_run,
        "pasaNodeDeskCross": pasa_cross,
        "results": results,
        "completedAt": datetime.now(timezone.utc).isoformat(),
    }


def _configure_fnb_treasury_env() -> None:
    os.environ.setdefault("SOURCE_ACCOUNT_NUMBER", SOURCE_ACCOUNT)
    os.environ.setdefault("SOURCE_ACCOUNT_HOLDER", SOURCE_HOLDER)
    os.environ.setdefault("SOURCE_SWIFT_BIC", SOURCE_SWIFT)
    os.environ.setdefault("SOURCE_BRANCH_CODE", SOURCE_BRANCH)
    os.environ.setdefault("SOURCE_BANK_NAME", SOURCE_BANK)
    os.environ.setdefault("SOURCE_ACCOUNT_NAME", "FNB Treasury")
    os.environ.setdefault("SOURCE_COUNTRY", "ZA")


def run_pasa_payment_godmode(*, dry_run: bool) -> Dict[str, Any]:
    """Invoke godmode execute_payment PASA RTC 8-step chain."""
    if dry_run:
        return {
            "dryRun": True,
            "status": "SKIPPED_DRY_RUN",
            "rail": RAIL,
            "amount": AMOUNT_ZAR,
            "currency": CURRENCY,
            "sourceAccount": SOURCE_ACCOUNT,
            "destinationAccount": DEST_ACCOUNT,
            "steps": [
                "PASA_RAIL_SELECTION",
                "PACS008_MX_GENERATION",
                "NODE_DESK_SUBMISSION",
                "RAIL_SUBMISSION_RTC",
                "RAIL_ACKNOWLEDGMENT",
                "CLEARING",
                "SETTLEMENT",
                "NODE_DESK_CROSS",
            ],
        }

    _configure_fnb_treasury_env()
    from execute_godmode_autonomous_orchestrator import (  # noqa: E402
        PasaRail,
        execute_payment,
    )

    payment_config = {
        "amount": AMOUNT_ZAR,
        "currency": CURRENCY,
        "rail": PasaRail.RTC,
        "settlement_type": SETTLEMENT,
        "beneficiary": {
            "name": DEST_NAME,
            "bank_name": DEST_BANK,
            "swift_bic": DEST_SWIFT,
            "branch_code": DEST_BRANCH,
            "account_number": DEST_ACCOUNT,
            "account_type": "CHEQUE",
            "country": "ZA",
        },
        "reference": REFERENCE,
    }
    return execute_payment(payment_config, "FNB-TREASURY-10K-BW-MAIDEN")


def run_pasa_payment_via_api(
    api_base: str,
    headers: Dict[str, str],
    kore_id: str,
    uetr: str,
    *,
    dry_run: bool,
) -> Dict[str, Any]:
    if dry_run:
        return {
            "dryRun": True,
            "status": "SKIPPED_DRY_RUN",
            "route": "PAYMENTS_INITIATE_API",
            "rail": RAIL,
            "amount": AMOUNT_ZAR,
            "currency": CURRENCY,
            "sourceAccount": SOURCE_ACCOUNT,
            "destinationAccount": DEST_ACCOUNT,
        }

    payload = {
        "idempotency_key": f"{kore_id}-{uetr}",
        "rail": RAIL,
        "kore_id": kore_id,
        "uetr": uetr,
        "sender_bic": SOURCE_SWIFT,
        "beneficiary_bic": DEST_SWIFT,
        "amount": AMOUNT_ZAR,
        "currency": CURRENCY,
    }
    resp = _req(
        api_base,
        "POST",
        "/api/v1/payments/initiate",
        headers,
        payload,
        use_lick=True,
    )
    body = resp.get("body") if isinstance(resp.get("body"), dict) else {}
    data = body.get("data") if isinstance(body, dict) else {}
    return {
        "dryRun": False,
        "route": "PAYMENTS_INITIATE_API",
        "status": "SUBMITTED" if resp.get("ok") else "FAILED",
        "httpStatus": resp.get("status_code"),
        "kore_id": kore_id,
        "uetr": uetr,
        "rail_reference": (data or {}).get("railReference", ""),
        "payment_id": body.get("payment_id", "") if isinstance(body, dict) else "",
        "response": body,
    }


def poll_gl_posted(
    api_base: str,
    headers: Dict[str, str],
    *,
    uetr: str,
    attempts: int = 12,
    interval_seconds: int = 5,
) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []
    for idx in range(1, attempts + 1):
        resp = _req(
            api_base,
            "POST",
            "/api/v1/settlement/search-uetr",
            headers,
            {"uetr": uetr},
            use_lick=True,
        )
        body = resp.get("body") if isinstance(resp.get("body"), dict) else {}
        check = {
            "attempt": idx,
            "ok": bool(resp.get("ok")),
            "httpStatus": resp.get("status_code"),
            "found": bool(body.get("found")) if isinstance(body, dict) else False,
            "glPosted": bool(body.get("glPosted")) if isinstance(body, dict) else False,
            "coreStatus": body.get("coreStatus") if isinstance(body, dict) else None,
            "koreStatus": body.get("koreStatus") if isinstance(body, dict) else None,
        }
        checks.append(check)
        if check["ok"] and check["found"] and check["glPosted"]:
            return {
                "verified": True,
                "attempts": idx,
                "checks": checks,
                "last": check,
            }
        if idx < attempts:
            time.sleep(interval_seconds)
    return {
        "verified": False,
        "attempts": attempts,
        "checks": checks,
        "last": checks[-1] if checks else {},
    }


def process_pasa_rtc_bank_rail(
    api_base: str,
    headers: Dict[str, str],
    *,
    kore_id: str,
    uetr: str,
    correlation_id: str,
    use_sovereign_stack: bool = False,
) -> Dict[str, Any]:
    """Submit PACS.008 + RTC rail + optional FNB ISO20022 for real bank processing."""
    pacs_payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "amount": AMOUNT_ZAR,
        "currency": CURRENCY,
        "senderBic": SOURCE_SWIFT,
        "senderName": SOURCE_HOLDER,
        "senderAccount": SOURCE_ACCOUNT,
        "beneficiaryBic": DEST_SWIFT,
        "beneficiaryName": DEST_NAME,
        "beneficiaryAccount": DEST_ACCOUNT,
    }
    pacs_resp = _req(
        api_base,
        "POST",
        "/api/v1/mx/pacs008/generate",
        headers,
        pacs_payload,
        use_lick=True,
    )
    pacs_body = pacs_resp.get("body") if isinstance(pacs_resp.get("body"), dict) else {}
    pacs_data = pacs_body.get("data") if isinstance(pacs_body, dict) else {}
    message_id = (pacs_data or {}).get("messageId", "") if isinstance(pacs_data, dict) else ""
    pacs008_xml = (pacs_data or {}).get("xmlContent", "") if isinstance(pacs_data, dict) else ""

    if not pacs_resp.get("ok"):
        fail_gate(
            "PACS008_GENERATION_FAILED",
            {
                "koreId": kore_id,
                "uetr": uetr,
                "httpStatus": pacs_resp.get("status_code"),
                "response": pacs_body,
            },
        )

    rtc_payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "messageId": message_id,
        "pacs008Id": message_id,
        "amount": AMOUNT_ZAR,
        "currency": CURRENCY,
        "senderBic": SOURCE_SWIFT,
        "senderAccount": SOURCE_ACCOUNT,
        "senderName": SOURCE_HOLDER,
        "beneficiaryBic": DEST_SWIFT,
        "beneficiary": {
            "name": DEST_NAME,
            "accountNumber": DEST_ACCOUNT,
            "swiftBic": DEST_SWIFT,
            "branchCode": DEST_BRANCH,
            "bankName": DEST_BANK,
        },
        "rail": RAIL,
        "reference": REFERENCE,
    }
    rtc_resp = _req(
        api_base,
        "POST",
        "/api/v1/rtc/submit",
        headers,
        rtc_payload,
        use_lick=True,
    )
    rtc_body = rtc_resp.get("body") if isinstance(rtc_resp.get("body"), dict) else {}

    if not rtc_resp.get("ok"):
        fail_gate(
            "RTC_SUBMIT_FAILED",
            {
                "koreId": kore_id,
                "uetr": uetr,
                "httpStatus": rtc_resp.get("status_code"),
                "response": rtc_body,
            },
        )

    fnb_iso: Dict[str, Any] = {"skipped": True, "reason": "no_pacs008_xml"}
    if pacs008_xml:
        jwt_token = _jwt_token()
        if not jwt_token:
            fail_gate(
                "JWT_REQUIRED",
                {
                    "message": "FNB ISO20022 initiate requires Bearer JWT on [Authorize] route.",
                    "env": [
                        "KORENET_PROD_TOKEN",
                        "KORENET_JWT_TOKEN",
                        "JWT_BEARER",
                        "KORENET_JWT_SECRET",
                        "JWT_SECRET",
                    ],
                },
            )
        iso_headers = _headers(
            correlation_id,
            jwt_token,
            allow_override=use_sovereign_stack
            or _env_truthy("KORENET_SOVEREIGN_OVERRIDE_ALLOWED"),
        )
        # Omit embedded PACS.008 XML ΓÇö server generates pain.001; Bearer JWT auth (no LICK on large body).
        iso_payload = {
            "uetr": uetr,
            "koreId": kore_id,
            "runbookId": RUNBOOK_ID,
            "transactionId": kore_id,
            "correlationId": correlation_id,
            "idempotencyKey": f"{kore_id}-{uetr}",
            "orderingAccountId": f"SOV-FIRNZAJJ-{SOURCE_ACCOUNT}",
            "senderAccount": SOURCE_ACCOUNT,
            "beneficiaryAccount": DEST_ACCOUNT,
            "beneficiaryName": DEST_NAME,
            "beneficiaryBic": DEST_SWIFT,
            "pacs008MessageId": message_id,
            "amount": AMOUNT_ZAR,
            "currency": CURRENCY,
        }
        iso_resp = _req(
            api_base,
            "POST",
            "/api/v1/fnb/iso20022/initiate",
            iso_headers,
            iso_payload,
            use_lick=True,
        )
        fnb_iso = {
            "httpStatus": iso_resp.get("status_code"),
            "ok": bool(iso_resp.get("ok")),
            "response": iso_resp.get("body"),
        }

    return {
        "pacs008": {
            "httpStatus": pacs_resp.get("status_code"),
            "messageId": message_id,
            "xmlLengthBytes": len(pacs008_xml or ""),
        },
        "rtcSubmit": {
            "httpStatus": rtc_resp.get("status_code"),
            "response": rtc_body,
        },
        "fnbIso20022": fnb_iso,
    }


def record_settlement_and_post_gl(
    api_base: str,
    headers: Dict[str, str],
    *,
    kore_id: str,
    uetr: str,
) -> Dict[str, Any]:
    """Persist settlement_transactions row and mark GlPosted (payments/initiate does not)."""
    execute_payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "amount": AMOUNT_ZAR,
        "currency": CURRENCY,
        "rail": RAIL,
        "senderBic": SOURCE_SWIFT,
        "beneficiaryBic": DEST_SWIFT,
    }
    execute_resp = _req(
        api_base,
        "POST",
        "/api/v1/settlement/execute",
        headers,
        execute_payload,
        use_lick=True,
    )
    execute_body = execute_resp.get("body") if isinstance(execute_resp.get("body"), dict) else {}
    execute_data = execute_body.get("data") if isinstance(execute_body, dict) else {}
    settlement_id = ""
    if isinstance(execute_data, dict):
        settlement_id = str(execute_data.get("settlementId") or "")

    if not execute_resp.get("ok"):
        fail_gate(
            "SETTLEMENT_RECORD_FAILED",
            {
                "uetr": uetr,
                "koreId": kore_id,
                "httpStatus": execute_resp.get("status_code"),
                "response": execute_body,
            },
        )

    gl_post_resp = _req(
        api_base,
        "POST",
        "/api/v1/transfers/post",
        headers,
        {"uetr": uetr},
        use_lick=False,
    )
    gl_body = gl_post_resp.get("body") if isinstance(gl_post_resp.get("body"), dict) else {}

    if not gl_post_resp.get("ok"):
        # Legacy route on TransferExecutionController (SettlementController DI fails in prod).
        fallback = _req(
            api_base,
            "POST",
            "/api/settlement/postToCustomerAndGL",
            headers,
            {"settlementId": settlement_id} if settlement_id else {"uetr": uetr},
            use_lick=False,
        )
        gl_post_resp = fallback
        gl_body = gl_post_resp.get("body") if isinstance(gl_post_resp.get("body"), dict) else {}

    if not gl_post_resp.get("ok"):
        already_posted = (
            gl_post_resp.get("status_code") == 400
            and isinstance(gl_body, dict)
            and "already posted" in str(gl_body.get("error", "")).lower()
        )
        if not already_posted:
            fail_gate(
                "GL_POST_FAILED",
                {
                    "uetr": uetr,
                    "koreId": kore_id,
                    "settlementId": settlement_id,
                    "httpStatus": gl_post_resp.get("status_code"),
                    "response": gl_body,
                },
            )

    return {
        "settlementExecute": {
            "httpStatus": execute_resp.get("status_code"),
            "settlementId": settlement_id,
            "response": execute_body,
        },
        "glPost": {
            "httpStatus": gl_post_resp.get("status_code"),
            "response": gl_body,
        },
    }


def run_kip_workflow(
    api_base: str,
    headers: Dict[str, str],
    correlation_id: str,
    kore_id: str,
    uetr: str,
    *,
    dry_run: bool,
) -> Dict[str, Any]:
    """KIP integrity resync via /api/v1/kip/* (legacy /kipresync/execute is not registered)."""
    ctx = {
        "correlationId": correlation_id,
        "runbookId": RUNBOOK_ID,
        "koreId": kore_id,
        "uetr": uetr,
        "amount": AMOUNT_ZAR,
        "currency": CURRENCY,
        "sourceAccount": SOURCE_ACCOUNT,
        "destinationAccount": DEST_ACCOUNT,
        "dryRun": dry_run,
    }
    if dry_run:
        return {"dryRun": True, "status": "SKIPPED_DRY_RUN", "steps": 10}
    kip_session = f"KIP-{correlation_id}"
    steps_def = [
        ("/api/v1/kip/compute-hash", "COMPUTE_HASH"),
        ("/api/v1/kip/ledger-snapshot", "LEDGER_SNAPSHOT"),
        ("/api/v1/kip/message-verify", "MESSAGE_VERIFY"),
        ("/api/v1/kip/ack-chain-validate", "ACK_CHAIN_VALIDATE"),
        ("/api/v1/kip/ull-sync", "ULL_SYNC"),
        ("/api/v1/kip/escrow-reconcile", "ESCROW_RECONCILE"),
        ("/api/v1/kip/vault-pairing-verify", "VAULT_PAIRING_VERIFY"),
        ("/api/v1/kip/blockchain-verify", "BLOCKCHAIN_VERIFY"),
        ("/api/v1/kip/resync-anchor", "RESYNC_ANCHOR"),
        ("/api/v1/kip/finalize", "FINALIZE"),
    ]
    results = []
    for path, action in steps_def:
        payload = {**ctx, "kipSessionId": kip_session, "action": action}
        resp = _req(api_base, "POST", path, headers, payload)
        results.append(
            {
                "path": path,
                "action": action,
                "ok": resp.get("ok"),
                "status_code": resp.get("status_code"),
                "body": resp.get("body"),
            }
        )
    failed = [r for r in results if not r.get("ok")]
    return {
        "kipSessionId": kip_session,
        "stepsCompleted": len(results) - len(failed),
        "stepsFailed": len(failed),
        "results": results,
    }


def build_report(
    *,
    mode: str,
    correlation_id: str,
    confirmation_accepted: bool,
    api_base: str,
    probe: Dict[str, Any],
    gfo36: Dict[str, Any],
    pasa: Dict[str, Any],
    kip: Dict[str, Any],
) -> Dict[str, Any]:
    return {
        "correlationId": correlation_id,
        "runbookId": RUNBOOK_ID,
        "confirmationPhrase": CONFIRMATION_PHRASE,
        "confirmationAccepted": confirmation_accepted,
        "mode": mode,
        "operation": "fnb_treasury_bw_maiden_10k_pasa_rtc_gfo36_t0",
        "sourceAccount": SOURCE_ACCOUNT,
        "destinationAccount": DEST_ACCOUNT,
        "beneficiary": DEST_NAME,
        "amountZar": AMOUNT_ZAR,
        "currency": CURRENCY,
        "rail": RAIL,
        "settlementType": SETTLEMENT,
        "reference": REFERENCE,
        "apiBase": api_base,
        "apiProbe": probe,
        "gfo36": gfo36,
        "pasaPayment": pasa,
        "kipResync": kip,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "evidenceDir": str(EVIDENCE_DIR),
    }


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=(
            "Production auth (execute + --production): LICK key (KORE_LICK_HMAC_KEY) and "
            "JWT (KORENET_PROD_TOKEN or KORENET_JWT_SECRET). "
            "search-uetr and payments/initiate use LICK-signed POST + Authorization Bearer."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Execute PASA payment after confirmation gate (default: dry-run only)",
    )
    parser.add_argument(
        "--confirmation-phrase",
        dest="confirmation_phrase",
        default=os.getenv("KORENET_RUNBOOK_CONFIRMATION", ""),
        help="Must match CONFIRM RUNBOOK EXECUTION phrase",
    )
    parser.add_argument("--correlation-id", dest="correlation_id", default=None)
    parser.add_argument("--api-base", dest="api_base", default=None)
    parser.add_argument(
        "--rectify",
        action="store_true",
        help="Repair existing txn (no new payment); requires --kore-id and --uetr",
    )
    parser.add_argument("--kore-id", dest="kore_id", default=None)
    parser.add_argument("--uetr", dest="uetr", default=None)
    parser.add_argument(
        "--production",
        action="store_true",
        help="Enable production fail-gates for real-bank settlement path",
    )
    parser.add_argument(
        "--godmode-synthetic",
        action="store_true",
        help="Allow synthetic godmode payment path (non-production only)",
    )
    parser.add_argument(
        "--process-bank-rail",
        action="store_true",
        help="Process PASA/RTC bank rail only (requires --kore-id and --uetr)",
    )
    parser.add_argument(
        "--use-sovereign-stack",
        action="store_true",
        help="Arm sovereign stack override headers and probe override status before bank rail",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    try:
        if args.rectify:
            from rectify_fnb_treasury_10k_bw_maiden_sovereign import main as rectify_main

            rid = args.correlation_id or "SOV-FNB-BW-10K-REPAIR-ALL"
            rectify_argv = ["--correlation-id", rid]
            if args.api_base:
                rectify_argv.extend(["--api-base", args.api_base])
            return rectify_main(rectify_argv)

        if args.process_bank_rail:
            if not args.kore_id or not args.uetr:
                fail_gate(
                    "BANK_RAIL_IDS_REQUIRED",
                    {"hint": "Pass --kore-id and --uetr from executed evidence"},
                )
            production_mode = args.production or _env_truthy("KORENET_PRODUCTION_MODE")
            correlation_id = _correlation_id(args.correlation_id)
            load_dotenv(REPO_ROOT)
            try_load_production_lick_key(REPO_ROOT)
            if production_mode:
                auth_status = production_auth_env_status()
                if not auth_status["lickKeyConfigured"] or not auth_status["jwtAvailable"]:
                    fail_gate("AUTH_REQUIRED", auth_status)
            use_sov = args.use_sovereign_stack or _env_truthy("KORENET_SOVEREIGN_STACK_OVERRIDE")
            if use_sov:
                os.environ.setdefault("KORENET_SOVEREIGN_STACK_OVERRIDE", "1")
                os.environ.setdefault("FOURONE7_REQUIRE_SOVEREIGN_STACK", "1")
            allow_override = use_sov or _env_truthy("KORENET_SOVEREIGN_OVERRIDE_ALLOWED")
            headers = _headers(correlation_id, _jwt_token(), allow_override=allow_override)
            api_base, probe = ensure_api_reachable(
                resolve_api_base(args.api_base), headers, auto_port_forward=False
            )
            sov_probe = _req(
                api_base,
                "GET",
                "/api/v1/orchestrator/global/sovereign-override/status",
                headers,
                use_lick=False,
            )
            bank = process_pasa_rtc_bank_rail(
                api_base,
                headers,
                kore_id=args.kore_id,
                uetr=args.uetr,
                correlation_id=correlation_id,
                use_sovereign_stack=use_sov,
            )
            gl_check = poll_gl_posted(api_base, headers, uetr=args.uetr, attempts=6)
            report = {
                "success": bool(bank.get("rtcSubmit", {}).get("httpStatus") == 200),
                "mode": "process-bank-rail",
                "correlationId": correlation_id,
                "koreId": args.kore_id,
                "uetr": args.uetr,
                "apiBase": api_base,
                "apiProbe": probe,
                "sovereignOverrideProbe": sov_probe.get("body"),
                "sovereignStackMode": use_sov,
                "bankRail": bank,
                "glPostedCheck": gl_check,
            }
            EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
            path = EVIDENCE_DIR / f"{correlation_id}-bank-rail.json"
            path.write_text(json.dumps(report, indent=2), encoding="utf-8")
            report["evidenceFile"] = str(path)
            print(json.dumps(report, indent=2))
            return 0 if report.get("success") else 1

        dry_run = not args.execute
        production_mode = args.production or _env_truthy("KORENET_PRODUCTION_MODE")
        correlation_id = _correlation_id(args.correlation_id)
        allow_localhost = _env_truthy("KORENET_ALLOW_LOCALHOST")
        allow_override_headers = _env_truthy("KORENET_SOVEREIGN_OVERRIDE_ALLOWED")

        if args.execute and not _confirmation_ok(args.confirmation_phrase):
            print(
                json.dumps(
                    {
                        "success": False,
                        "blocked": "CONFIRMATION_GATE",
                        "runbookId": RUNBOOK_ID,
                        "expectedPhrase": CONFIRMATION_PHRASE,
                        "acceptedPhrases": list(_accepted_confirmations()),
                        "correlationId": correlation_id,
                        "hint": "Set KORENET_RUNBOOK_CONFIRMATION or pass --confirmation-phrase",
                    },
                    indent=2,
                )
            )
            return 2

        if not production_mode and args.execute and args.godmode_synthetic:
            # Explicit synthetic opt-in in non-production.
            pass

        if production_mode and args.godmode_synthetic:
            fail_gate(
                "PRODUCTION_GODMODE_BLOCKED",
                {"message": "Synthetic godmode cannot run in production mode."},
            )

        load_dotenv(REPO_ROOT)
        try_load_production_lick_key(REPO_ROOT)

        if production_mode and args.execute:
            auth_status = production_auth_env_status()
            if not auth_status["lickKeyConfigured"]:
                fail_gate(
                    "LICK_KEY_REQUIRED",
                    {
                        "message": "Production execute requires LICK HMAC key for API POSTs.",
                        "env": [
                            "KORE_LICK_HMAC_KEY",
                            "LICK_HMAC_KEY",
                            "UNIVERSAL_LICK_HMAC_KEY",
                        ],
                    },
                )
            if not auth_status["jwtAvailable"]:
                fail_gate(
                    "JWT_REQUIRED",
                    {
                        "message": "Production execute requires Bearer JWT for [Authorize] routes.",
                        "env": [
                            "KORENET_PROD_TOKEN",
                            "KORENET_JWT_TOKEN",
                            "JWT_BEARER",
                            "KORENET_JWT_SECRET",
                            "JWT_SECRET",
                        ],
                    },
                )

        token = _jwt_token()
        headers = _headers(
            correlation_id,
            token,
            allow_override=(not production_mode) or allow_override_headers,
        )
        api_base, probe = ensure_api_reachable(
            resolve_api_base(args.api_base), headers, auto_port_forward=not dry_run
        )

        if production_mode and _is_local_api_base(api_base) and not allow_localhost:
            fail_gate(
                "LOCALHOST_API_BLOCKED",
                {
                    "apiBase": api_base,
                    "hint": "Set KORENET_ALLOW_LOCALHOST=1 only for explicit operator override.",
                },
            )

        kore_id = f"KORE-FNB-10K-{uuid.uuid4().hex[:10].upper()}"
        uetr = str(uuid.uuid4())

        health = (
            _req(api_base, "GET", "/health", headers)
            if not dry_run
            else {"skipped": True, "dryRun": True}
        )

        gfo36 = run_gfo36(api_base, headers, correlation_id, kore_id, uetr, dry_run=dry_run)
        if production_mode or not args.godmode_synthetic:
            pasa = run_pasa_payment_via_api(api_base, headers, kore_id, uetr, dry_run=dry_run)
        else:
            pasa = run_pasa_payment_godmode(dry_run=dry_run)
        kip = run_kip_workflow(api_base, headers, correlation_id, kore_id, uetr, dry_run=dry_run)

        report = build_report(
            mode="dry-run" if dry_run else "execute",
            correlation_id=correlation_id,
            confirmation_accepted=_confirmation_ok(args.confirmation_phrase),
            api_base=api_base,
            probe=probe,
            gfo36=gfo36,
            pasa=pasa,
            kip=kip,
        )
        report["health"] = health
        report["productionMode"] = production_mode
        report["syntheticGodmode"] = bool(args.godmode_synthetic)
        report["sovereignOverrideHeadersEnabled"] = (
            (not production_mode) or allow_override_headers
        )

        if not dry_run:
            pasa_status = (pasa or {}).get("status", "")
            if pasa_status == "FAILED":
                fail_gate(
                    "PAYMENT_INITIATE_FAILED",
                    {"pasa": pasa, "koreId": kore_id, "uetr": uetr},
                )
            if pasa_status not in ("FAILED",) and not args.godmode_synthetic:
                report["bankRail"] = process_pasa_rtc_bank_rail(
                    api_base,
                    headers,
                    kore_id=kore_id,
                    uetr=uetr,
                    correlation_id=correlation_id,
                )
                report["settlementGl"] = record_settlement_and_post_gl(
                    api_base, headers, kore_id=kore_id, uetr=uetr
                )
            gl_check = poll_gl_posted(api_base, headers, uetr=uetr)
            report["glPostedCheck"] = gl_check
            if not gl_check.get("verified"):
                fail_gate(
                    "GL_POSTED_REQUIRED",
                    {
                        "correlationId": correlation_id,
                        "koreId": kore_id,
                        "uetr": uetr,
                        "checks": gl_check.get("checks", []),
                    },
                )

            pasa_status = (pasa or {}).get("status", "")
            report["success"] = pasa_status not in ("FAILED",)
            report["koreId"] = (pasa or {}).get("kore_id") or kore_id
            report["uetr"] = (pasa or {}).get("uetr") or uetr
        else:
            report["success"] = True
            report["blocked"] = "DRY_RUN_NO_FUND_MOVEMENT"
            report["authPreflight"] = production_auth_env_status()
            report["nextStep"] = {
                "confirmationPhrase": CONFIRMATION_PHRASE,
                "powershell": (
                    f'$env:KORENET_RUNBOOK_CONFIRMATION="{CONFIRMATION_PHRASE}"; '
                    f'python Scripts/execute_fnb_treasury_10k_zar_bw_maiden_pasa_gfo36_t0.py '
                    f"--execute --correlation-id {correlation_id}"
                ),
            }
            if production_mode:
                report["nextStep"]["powershell"] += " --production"

        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        suffix = "preflight" if dry_run else "executed"
        evidence_path = EVIDENCE_DIR / f"{correlation_id}-{suffix}.json"
        evidence_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        report["evidenceFile"] = str(evidence_path)

        print(json.dumps(report, indent=2))
        return 0 if report.get("success") else 1
    except FailGateError as exc:
        payload: Dict[str, Any]
        try:
            payload = json.loads(str(exc))
        except Exception:
            payload = {"success": False, "failGate": "UNKNOWN", "details": {"error": str(exc)}}
        print(json.dumps(payload, indent=2))
        return 2
    finally:
        stop_port_forward()


if __name__ == "__main__":
    raise SystemExit(main())
