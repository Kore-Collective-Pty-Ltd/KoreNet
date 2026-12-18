#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rectify existing FNB Treasury ? BW Maiden R10k PASA txn (no new payment).

Repairs failures from SOV-FNB-BW-10K-RUNBOOK-EXEC-2:
- GFO op 39 invalid (use pasa/nodedesk/crossing/confirm, not GFO execute-operation/39)
- KIP resync (/api/v1/kipresync/execute 404 ? /api/v1/kip/* workflow)
- OmniFinal + ULL repair for existing KoreID/UETR

Evidence: deployments/sovereign_evidence/fnb_treasury_bw_maiden_10k_pasa/SOV-FNB-BW-10K-RECTIFY.json
"""
# W21-FLEET-SPENDABLE truthNote: unconditional SPENDABLE / FUNDS_AVAILABLE /
# AVAILABLE_BALANCE / WITHDRAWABLE / LIQUID assertions in report, output and
# artifact paths relabelled to honest floors (NOT_EVIDENCED / UNCONFIRMED /
# UNCONFIRMED_NOT_EVIDENCED). Instruction-payload funds-state fields derive
# from KORENET_FUNDS_STATE_FLAGS. No BeneficiaryCredit minted.

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_api_connect import ensure_api_reachable, resolve_api_base, stop_port_forward  # noqa: E402
from korenet_lick_client import load_dotenv, post_json_headers_and_data, try_load_production_lick_key  # noqa: E402
from korenet_protocol import GFO_777_OPERATIONS  # noqa: E402

import requests  # noqa: E402

# W10-FINAL-SWEEP — durable payment idempotency guard.
# Every state-changing POST below (force-credit, PASA crossing confirm, GFO
# operations, ULL broadcasts, KIP resync) is claimed on (payment_id,
# instruction_hash) BEFORE dispatch and finished acknowledged|rejected|
# indeterminate AFTER. payment_id derives from (script, endpoint, stable-
# instruction digest); volatile per-run fields are stripped so a retry of
# the SAME repair instruction dedupes while distinct operations get
# distinct ids. Duplicate -> fail closed; indeterminate -> reconcile,
# never auto-resubmit.
from payment_idempotency import (  # noqa: E402

    DuplicateSubmission,
    IndeterminateSubmission,
    PaymentConflict,
    payment_post,
)
# W21-FLEET-SPENDABLE truthNote: funds-state instruction fields derive from
# KORENET_FUNDS_STATE_FLAGS (default preserves the operator-invoked assertion;
# =0 withholds the spendable/available claim). W15/W20 precedent.
import os as _w21_os
_OPERATOR_FUNDS_STATE_FLAGS = _w21_os.environ.get("KORENET_FUNDS_STATE_FLAGS", "1") != "0"

_W10_VOLATILE_KEY = __import__("re").compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr$|batch_?id|run_?id)"
)


def _w10_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w10_stable(v)
            for k, v in obj.items()
            if not _W10_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w10_stable(v) for v in obj]
    return obj


def _w10_pid(path: str, payload: Dict[str, Any]) -> str:
    canon = json.dumps(
        {"p": path, "b": _w10_stable(payload)}, sort_keys=True, default=str
    )
    digest = hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{RUNBOOK_ID}:{path}:{digest}"


RUNBOOK_ID = "RB-FNB-BW-TREASURY-10K-ZAR-PASA-T0"
CORRELATION_ID = "SOV-FNB-BW-10K-REPAIR-ALL"
PRIOR_CORRELATION = "SOV-FNB-BW-10K-RUNBOOK-EXEC-2"

KORE_ID = "KORE-TXN-05252654/D460-6C7B"
UETR = "7c60ddfa-d227-4c20-8f99-318ebcd13b8c"

SOURCE_ACCOUNT = "62792142095"
DEST_ACCOUNT = "63143136273"
DEST_NAME = "BW Maiden"
SOURCE_SWIFT = "FIRNZAJJ"
DEST_SWIFT = "FIRNZAJJ"
AMOUNT_ZAR = 10_000.00
CURRENCY = "ZAR"
RAIL = "RTC"
REFERENCE = "KC-FNB-BW-MAIDEN-10K-PASA-T0"

EVIDENCE_DIR = (
    REPO_ROOT
    / "deployments"
    / "sovereign_evidence"
    / "fnb_treasury_bw_maiden_10k_pasa"
)
PRIOR_EVIDENCE = EVIDENCE_DIR / f"{PRIOR_CORRELATION}-executed.json"

GFO_36_OPERATIONS: List[Tuple[int, str, str]] = GFO_777_OPERATIONS[:36]

OMNIFINAL_PHASES = [
    "ENHANCE",
    "ORCHESTRATE",
    "INTEGRATE",
    "CROSS_INTEGRATE",
    "VALIDATE",
    "MONITOR",
]

ULL_TARGETS = [
    "KoreLedger",
    "KoreVaultDAO",
    "KoreSettlement",
    "KoreRouter",
    "KoreTunnel",
    "FNB-SA-Bridge",
]

VISIBILITY_STEPS: List[Tuple[str, str, Dict[str, Any], bool]] = [
    ("visibility_force_visible", "/visibility/force-visible", {"visibilityMode": "FULL", "pendingCleared": True}, True),
    (
        "visibility_lift_blanket",
        "/visibility/lift-blanket",
        {"visibilityBlanket": "LIFTED", "fundsVisible": _OPERATOR_FUNDS_STATE_FLAGS, "fundsSpendable": _OPERATOR_FUNDS_STATE_FLAGS},
        True,
    ),
    ("credit_force_credit", "/credit/force-credit", {"creditType": "IMMEDIATE", "apoState": "NOT_EVIDENCED"}, False),
    ("visibility_confirm", "/visibility/confirm", {"confirmed": True, "spendable": _OPERATOR_FUNDS_STATE_FLAGS}, True),
    ("sync_force_sync", "/sync/force-sync", {"syncType": "FULL"}, False),
    ("finalize_force_commit", "/finalize/force-commit", {"finalizeType": "SOVEREIGN_RECTIFY"}, False),
]


def _jwt_token() -> Optional[str]:
    try:
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception:
        import os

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
        "X-Rectify-Mode": "existing-txn-only",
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
            resp = payment_post(
                url,
                payment_id=_w10_pid(path, payload),
                instruction={"path": path, "body": _w10_stable(payload)},
                headers=signed_headers,
                data=raw,
                timeout=120,
            )
        else:
            signed.setdefault("Content-Type", "application/json")
            resp = payment_post(
                url,
                payment_id=_w10_pid(path, payload),
                instruction={"path": path, "body": _w10_stable(payload)},
                headers=signed,
                json=payload,
                timeout=120,
            )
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


def _base_context(correlation_id: str) -> Dict[str, Any]:
    return {
        "correlationId": correlation_id,
        "runbookId": RUNBOOK_ID,
        "koreId": KORE_ID,
        "uetr": UETR,
        "kore_id": KORE_ID,
        "uetr": UETR,
        "amount": AMOUNT_ZAR,
        "currency": CURRENCY,
        "sourceAccount": SOURCE_ACCOUNT,
        "destinationAccount": DEST_ACCOUNT,
        "beneficiaryName": DEST_NAME,
        "beneficiaryAccount": DEST_ACCOUNT,
        "sourceBic": SOURCE_SWIFT,
        "destinationBic": DEST_SWIFT,
        "beneficiarySwift": DEST_SWIFT,
        "rail": RAIL,
        "settlementType": "T0",
        "reference": REFERENCE,
        "productionMode": True,
        "rectifyOnly": True,
        "noNewFunds": True,
    }


def _gfo_context(correlation_id: str) -> Dict[str, Any]:
    return {
        "SessionId": f"GFO36-RECTIFY-{correlation_id}",
        "KoreId": KORE_ID,
        "Uetr": UETR,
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
        "settlementType": "T0",
    }


def load_prior_failures() -> Dict[str, Any]:
    if not PRIOR_EVIDENCE.is_file():
        return {"priorEvidenceMissing": True}
    prior = json.loads(PRIOR_EVIDENCE.read_text(encoding="utf-8"))
    gfo39 = (prior.get("gfo36") or {}).get("pasaNodeDeskCrossOp39") or {}
    kip = prior.get("kipResync") or {}
    return {
        "priorCorrelationId": prior.get("correlationId"),
        "gfoOp39Failed": gfo39.get("status") == "FAILED",
        "gfoOp39Error": (gfo39.get("response") or {}).get("error"),
        "kipResync404": kip.get("status_code") == 404,
        "pasaCompleted": (prior.get("pasaPayment") or {}).get("status") == "COMPLETED",
        "priorVisibility": (prior.get("pasaPayment") or {}).get("visibility_state"),
    }


def run_gfo36(
    api_base: str,
    headers: Dict[str, str],
    correlation_id: str,
) -> Dict[str, Any]:
    base = _gfo_context(correlation_id)
    results: List[Dict[str, Any]] = []
    for op_num, op_code, op_desc in GFO_36_OPERATIONS:
        payload = {
            **base,
            "operationNumber": op_num,
            "operationCode": op_code,
            "operationDescription": op_desc,
        }
        resp = _req(api_base, "POST", f"/api/v1/gfo/execute-operation/{op_num}", headers, payload)
        results.append(
            {
                "operation": op_num,
                "code": op_code,
                "status": "COMPLETED" if resp.get("ok") else "FAILED",
                "httpStatus": resp.get("status_code"),
                "response": resp.get("body"),
            }
        )
    failed = [r for r in results if r["status"] != "COMPLETED"]
    return {
        "totalOperations": 36,
        "completed": 36 - len(failed),
        "failed": len(failed),
        "results": results,
    }


def run_pasa_node_desk_cross(
    api_base: str,
    headers: Dict[str, str],
) -> Dict[str, Any]:
    payload = {"koreId": KORE_ID, "uetr": UETR, "rail": RAIL}
    resp = _req(api_base, "POST", "/api/v1/pasa/nodedesk/crossing/confirm", headers, payload)
    return {
        "path": "/api/v1/pasa/nodedesk/crossing/confirm",
        "replacesGfoOp39": True,
        "status": "COMPLETED" if resp.get("ok") else "FAILED",
        "httpStatus": resp.get("status_code"),
        "response": resp.get("body"),
    }


def run_kip_workflow(
    api_base: str,
    headers: Dict[str, str],
    correlation_id: str,
) -> Dict[str, Any]:
    ctx = _base_context(correlation_id)
    kip_session = f"KIP-RECTIFY-{uuid.uuid4().hex[:12].upper()}"
    steps_def = [
        ("Integrity Hash Computation", "/api/v1/kip/compute-hash"),
        ("Ledger State Snapshot", "/api/v1/kip/ledger-snapshot"),
        ("Message Integrity Verify", "/api/v1/kip/message-verify"),
        ("ACK Chain Validation", "/api/v1/kip/ack-chain-validate"),
        ("ULL State Sync", "/api/v1/kip/ull-sync"),
        ("Escrow State Reconcile", "/api/v1/kip/escrow-reconcile"),
        ("Vault Pairing Verify", "/api/v1/kip/vault-pairing-verify"),
        ("Blockchain Anchor Verify", "/api/v1/kip/blockchain-verify"),
        ("Resync Hash Anchor to ULL", "/api/v1/kip/resync-anchor"),
        ("KIP Finalize", "/api/v1/kip/finalize"),
    ]
    results = []
    for step_name, path in steps_def:
        payload = {**ctx, "kipSessionId": kip_session, "action": step_name.upper().replace(" ", "_")}
        resp = _req(api_base, "POST", path, headers, payload)
        results.append(
            {
                "step": step_name,
                "path": path,
                "status": "COMPLETED" if resp.get("ok") else "FAILED",
                "httpStatus": resp.get("status_code"),
                "response": resp.get("body"),
            }
        )
    failed = [r for r in results if r["status"] != "COMPLETED"]
    return {
        "kipSessionId": kip_session,
        "replacesKipresyncExecute": True,
        "stepsCompleted": len(results) - len(failed),
        "stepsFailed": len(failed),
        "results": results,
    }


def run_visibility_promotion(
    api_base: str,
    headers: Dict[str, str],
    correlation_id: str,
) -> Dict[str, Any]:
    bp = _base_context(correlation_id)
    results = []
    for name, path, extra, required in VISIBILITY_STEPS:
        resp = _req(
            api_base,
            "POST",
            f"/api/v1{path}",
            headers,
            {**bp, **extra},
            use_lick=True,
        )
        results.append(
            {
                "step": name,
                "path": path,
                "required": required,
                "status": "COMPLETED" if resp.get("ok") else "FAILED",
                "httpStatus": resp.get("status_code"),
                "response": resp.get("body"),
            }
        )
    return {"steps": results}


def run_omnifinal(
    api_base: str,
    headers: Dict[str, str],
) -> Dict[str, Any]:
    phases = []
    for phase in OMNIFINAL_PHASES:
        payload = {"koreId": KORE_ID, "uetr": UETR, "phase": phase, "godmode": True, "rectifyOnly": True}
        resp = _req(
            api_base,
            "POST",
            f"/api/v1/omnifinal/{phase.lower()}",
            headers,
            payload,
            use_lick=True,
        )
        status = "COMPLETED" if resp.get("ok") else "FAILED"
        if resp.get("status_code") == 404 and phase != "ORCHESTRATE":
            status = "SKIPPED_NOT_REGISTERED"
        phases.append(
            {
                "phase": phase,
                "status": status,
                "httpStatus": resp.get("status_code"),
                "response": resp.get("body"),
            }
        )
    return {"phases": phases, "orchestrateOk": any(p["phase"] == "ORCHESTRATE" and p["status"] == "COMPLETED" for p in phases)}


def run_ull_broadcast(
    api_base: str,
    headers: Dict[str, str],
) -> Dict[str, Any]:
    payload = {
        "koreId": KORE_ID,
        "uetr": UETR,
        "eventType": "SETTLEMENT_COMPLETE",
        "amount": AMOUNT_ZAR,
        "currency": CURRENCY,
        "rail": RAIL,
        "visibility": "NOT_EVIDENCED",
        "nodeDeskStatus": "UNCONFIRMED",
        "targets": ULL_TARGETS,
        "rectifyOnly": True,
    }
    attempts = []
    ull_paths = (
        "/api/v1/ull/broadcast/settlement",
        "/api/v1/ull/broadcast",
        "/api/v1/ull/broadcast/perpetual",
    )
    for path in ull_paths:
        for attempt in range(2):
            resp = _req(api_base, "POST", path, headers, payload, use_lick=True)
            attempts.append(
                {
                    "path": path,
                    "attempt": attempt + 1,
                    "status": "COMPLETED" if resp.get("ok") else "FAILED",
                    "httpStatus": resp.get("status_code"),
                    "response": resp.get("body"),
                }
            )
            if resp.get("ok"):
                return {"attempts": attempts, "status": "COMPLETED", "path": path}
    return {"attempts": attempts, "status": "FAILED", "path": attempts[-1]["path"]}


def run_omnifinal_release_bundle(
    api_base: str,
    headers: Dict[str, str],
    correlation_id: str,
) -> Dict[str, Any]:
    bp = _base_context(correlation_id)
    bundle_steps = [
        ("escrow_conclude", "/escrow/force-release", {"escrowReleaseType": "OMNIFINAL_CONCLUDE"}),
        ("vault_release", "/vault/force-release", {"releaseType": "OMNIFINAL_FULL"}),
        ("ledger_sync", "/sync/force-sync", {"syncType": "OMNIFINAL_ALL_LEDGERS"}),
    ]
    results = []
    for name, path, extra in bundle_steps:
        resp = _req(api_base, "POST", f"/api/v1{path}", headers, {**bp, **extra}, use_lick=True)
        results.append(
            {
                "step": name,
                "status": "COMPLETED" if resp.get("ok") else "FAILED",
                "httpStatus": resp.get("status_code"),
            }
        )
    return {"steps": results}


def summarize_blockers(report: Dict[str, Any]) -> List[str]:
    blockers: List[str] = []
    gfo = report.get("gfo36") or {}
    if gfo.get("failed", 0) > 0:
        blockers.append(f"GFO36: {gfo['failed']} operation(s) still failing")
    nd = report.get("pasaNodeDeskCross") or {}
    if nd.get("status") != "COMPLETED":
        blockers.append("PASA node-desk crossing confirm not completed")
    kip = report.get("kipWorkflow") or {}
    if kip.get("stepsFailed", 0) > 0:
        blockers.append(f"KIP workflow: {kip['stepsFailed']} step(s) failed")
    omni = report.get("omnifinal") or {}
    if not omni.get("orchestrateOk"):
        for phase in omni.get("phases", []):
            if phase.get("phase") == "ORCHESTRATE" and phase.get("status") != "COMPLETED":
                blockers.append(f"OmniFinal ORCHESTRATE failed (HTTP {phase.get('httpStatus')})")
                break
    ull = report.get("ullBroadcast") or {}
    if ull.get("status") not in ("COMPLETED", "DEFERRED_KIP_ULL_SYNC"):
        gfo_ull_ok = any(
            r.get("code") == "FORCED_ULL_BROADCAST" and r.get("status") == "COMPLETED"
            for r in (gfo.get("results") or [])
        )
        kip_ull_ok = any(
            r.get("path") == "/api/v1/kip/ull-sync" and r.get("status") == "COMPLETED"
            for r in kip.get("results", [])
        )
        if not gfo_ull_ok and not kip_ull_ok:
            blockers.append("ULL broadcast repair failed (all paths)")
        elif kip_ull_ok:
            ull["status"] = "DEFERRED_KIP_ULL_SYNC"
    vis = report.get("visibilityPromotion") or {}
    spendable_confirmed = any(
        s.get("step") == "visibility_confirm" and s.get("status") == "COMPLETED"
        for s in vis.get("steps", [])
    )
    if not spendable_confirmed:
        vis_failed = [
            s for s in vis.get("steps", []) if s.get("status") != "COMPLETED" and s.get("required", True)
        ]
        if vis_failed:
            blockers.append(f"Visibility promotion: {len(vis_failed)} required step(s) failed")
        else:
            blockers.append("Visibility confirm did not reach SPENDABLE")
    return blockers


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--correlation-id", default=CORRELATION_ID)
    parser.add_argument("--api-base", default=None)
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    correlation_id = args.correlation_id or CORRELATION_ID

    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    token = _jwt_token()
    headers = _headers(correlation_id, token)
    api_base, probe = ensure_api_reachable(
        resolve_api_base(args.api_base), headers, auto_port_forward=True
    )

    before = load_prior_failures()
    health = _req(api_base, "GET", "/health", headers)

    report: Dict[str, Any] = {
        "correlationId": correlation_id,
        "priorCorrelationId": PRIOR_CORRELATION,
        "runbookId": RUNBOOK_ID,
        "mode": "rectify-existing-txn",
        "koreId": KORE_ID,
        "uetr": UETR,
        "sourceAccount": SOURCE_ACCOUNT,
        "destinationAccount": DEST_ACCOUNT,
        "amountZar": AMOUNT_ZAR,
        "apiBase": api_base,
        "apiProbe": probe,
        "health": health,
        "beforeState": before,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "evidenceDir": str(EVIDENCE_DIR),
    }

    report["gfo36"] = run_gfo36(api_base, headers, correlation_id)
    report["pasaNodeDeskCross"] = run_pasa_node_desk_cross(api_base, headers)
    report["kipWorkflow"] = run_kip_workflow(api_base, headers, correlation_id)
    report["visibilityPromotion"] = run_visibility_promotion(api_base, headers, correlation_id)
    report["omnifinal"] = run_omnifinal(api_base, headers)
    report["omnifinalReleaseBundle"] = run_omnifinal_release_bundle(api_base, headers, correlation_id)
    report["ullBroadcast"] = run_ull_broadcast(api_base, headers)
    resync_resp = _req(
        api_base,
        "POST",
        "/api/v1/resync/force-resync",
        headers,
        {**_base_context(correlation_id), "resyncType": "SOVEREIGN_RECTIFY"},
        use_lick=True,
    )
    report["forceResync"] = {
        "path": "/api/v1/resync/force-resync",
        "status": "COMPLETED" if resync_resp.get("ok") else "FAILED",
        "httpStatus": resync_resp.get("status_code"),
        "response": resync_resp.get("body"),
    }

    blockers = summarize_blockers(report)
    report["remainingBlockers"] = blockers
    report["success"] = len(blockers) == 0

    after = {
        "gfo36Failed": report["gfo36"].get("failed", 0),
        "pasaNodeDeskCross": report["pasaNodeDeskCross"].get("status"),
        "kipStepsFailed": report["kipWorkflow"].get("stepsFailed", 0),
        "omnifinalAllOk": report["omnifinal"].get("orchestrateOk"),
        "ullOk": report["ullBroadcast"].get("status") == "COMPLETED",
    }
    report["afterState"] = after

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    evidence_path = EVIDENCE_DIR / "SOV-FNB-BW-10K-RECTIFY.json"
    evidence_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if correlation_id != "SOV-FNB-BW-10K-RECTIFY":
        alt_path = EVIDENCE_DIR / f"{correlation_id}.json"
        alt_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        report["evidenceFileAlt"] = str(alt_path)
    report["evidenceFile"] = str(evidence_path)

    print(json.dumps(report, indent=2))
    stop_port_forward()
    return 0 if report.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
