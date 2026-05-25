#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FNB Treasury to BW Maiden R10,000 ZAR - PASA RTC T+0 (GFO-36, gated runbook).

Runbook: RB-FNB-BW-TREASURY-10K-ZAR-PASA-T0
Confirmation: CONFIRM RUNBOOK EXECUTION: RB-FNB-BW-TREASURY-10K-ZAR-PASA-T0
Evidence: deployments/sovereign_evidence/fnb_treasury_bw_maiden_10k_pasa/

Source: Kore Collective FNB Treasury 62792142095
Destination: BW Maiden FNB 63143136273
Rail: PASA RTC (BankservAfrica instant) - MUST cross node desk
Stack: godmode execute_payment 8-step PASA chain + GFO-36 + pasa/nodedesk/crossing/confirm

Default mode is dry-run (no fund movement). Use --execute with confirmation phrase.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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


def _jwt_token() -> Optional[str]:
    try:
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception:
        return os.getenv("KORENET_JWT_TOKEN") or os.getenv("JWT_BEARER")


def _headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:
    h = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "true",
        "X-Runbook-Id": RUNBOOK_ID,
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
    use_lick: bool = True,
) -> Dict[str, Any]:
    url = f"{api_base.rstrip('/')}{path}"
    signed = dict(headers)
    payload = body or {}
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


def run_pasa_payment(*, dry_run: bool) -> Dict[str, Any]:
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
    parser = argparse.ArgumentParser(description=__doc__)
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
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    if args.rectify:
        from rectify_fnb_treasury_10k_bw_maiden_sovereign import main as rectify_main

        rid = args.correlation_id or "SOV-FNB-BW-10K-REPAIR-ALL"
        rectify_argv = ["--correlation-id", rid]
        if args.api_base:
            rectify_argv.extend(["--api-base", args.api_base])
        return rectify_main(rectify_argv)

    dry_run = not args.execute
    correlation_id = _correlation_id(args.correlation_id)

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

    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    token = _jwt_token()
    headers = _headers(correlation_id, token)
    api_base, probe = ensure_api_reachable(
        resolve_api_base(args.api_base), headers, auto_port_forward=not dry_run
    )

    kore_id = f"KORE-FNB-10K-{uuid.uuid4().hex[:10].upper()}"
    uetr = str(uuid.uuid4())

    health = _req(api_base, "GET", "/health", headers) if not dry_run else {"skipped": True, "dryRun": True}

    gfo36 = run_gfo36(api_base, headers, correlation_id, kore_id, uetr, dry_run=dry_run)
    pasa = run_pasa_payment(dry_run=dry_run)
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

    if not dry_run:
        pasa_status = (pasa or {}).get("status", "")
        report["success"] = pasa_status not in ("FAILED",) and bool(
            (pasa or {}).get("steps") or (pasa or {}).get("kore_id")
        )
        report["koreId"] = (pasa or {}).get("kore_id")
        report["uetr"] = (pasa or {}).get("uetr")
    else:
        report["success"] = True
        report["blocked"] = "DRY_RUN_NO_FUND_MOVEMENT"
        report["nextStep"] = {
            "confirmationPhrase": CONFIRMATION_PHRASE,
            "powershell": (
                f'$env:KORENET_RUNBOOK_CONFIRMATION="{CONFIRMATION_PHRASE}"; '
                f'python Scripts/execute_fnb_treasury_10k_zar_bw_maiden_pasa_gfo36_t0.py '
                f"--execute --correlation-id {correlation_id}"
            ),
        }

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    suffix = "preflight" if dry_run else "executed"
    evidence_path = EVIDENCE_DIR / f"{correlation_id}-{suffix}.json"
    evidence_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    report["evidenceFile"] = str(evidence_path)

    print(json.dumps(report, indent=2))
    stop_port_forward()
    return 0 if report.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
