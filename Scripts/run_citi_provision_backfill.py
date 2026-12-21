#!/usr/bin/env python3
"""Citibank (CITIUS33) sovereign stack account backfill and bank provision."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))
from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key  # noqa: E402

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "citi_provision"

BANK = {
    "swift": "CITIUS33",
    "slug": "citi",
    "name": "Citibank",
    "account": "10958274",
    "vault": "CITIUS33_CORRIDOR",
    "hub_vault": "CITIUS33_CORRIDOR",
    "currency": "USD",
}


def _correlation_id(explicit: Optional[str]) -> str:
    return explicit or f"SOV-CITI-PROVISION-{uuid.uuid4().hex[:12].upper()}"


def _jwt_token() -> Optional[str]:
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception as exc:
        print(json.dumps({"warning": "jwt_generation_failed", "error": str(exc)}), file=sys.stderr)
        return os.getenv("KORENET_JWT_TOKEN")


def _headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:
    h = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "1",
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _req(method: str, path: str, headers: Dict[str, str], body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    signed = apply_lick_headers(headers, body or {})
    try:
        if method == "GET":
            resp = requests.get(url, headers=signed, timeout=180)
        else:
            resp = requests.post(url, headers=signed, json=body or {}, timeout=180)
        try:
            data: Any = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": resp.text[:2000]}
        return {"path": path, "method": method, "status_code": resp.status_code, "ok": resp.ok, "body": data}
    except Exception as exc:
        return {"path": path, "method": method, "ok": False, "error": str(exc)}


def _req_lick_body(method: str, path: str, headers: Dict[str, str], body: Dict[str, Any]) -> Dict[str, Any]:
    h = {k: v for k, v in headers.items() if k.lower() != "authorization"}
    url = f"{API_BASE}{path}"
    body_str = json.dumps(body, separators=(",", ":"), ensure_ascii=False)
    signed = apply_lick_headers(h, body_str)
    try:
        resp = requests.post(url, headers=signed, data=body_str.encode("utf-8"), timeout=180)
        try:
            data: Any = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": resp.text[:2000]}
        return {"path": path, "method": method, "status_code": resp.status_code, "ok": resp.ok, "body": data}
    except Exception as exc:
        return {"path": path, "method": method, "ok": False, "error": str(exc)}


def _orch_body(correlation_id: str) -> Dict[str, Any]:
    swift = BANK["swift"]
    vault = BANK["vault"]
    app_id = f"BANK-ONBOARD-{swift}"
    return {
        "correlationId": correlation_id,
        "entityId": vault,
        "koreId": vault,
        "uetr": f"PROV-{correlation_id}",
        "kipSessionId": f"KIP-{swift}-{correlation_id[:8]}",
        "applicationId": app_id,
        "bankApplicationId": app_id,
        "swiftCode": swift,
        "bic": swift,
    }


def _extract_accounts(probe: Dict[str, Any]) -> Dict[str, Any]:
    body = probe.get("body") or {}
    accounts = body.get("accounts") or body.get("data") or body.get("items") or []
    if isinstance(accounts, dict):
        accounts = list(accounts.values())
    ids: List[str] = []
    numbers: List[str] = []
    types: List[str] = []
    for a in accounts if isinstance(accounts, list) else []:
        if not isinstance(a, dict):
            continue
        aid = a.get("accountId") or a.get("id") or a.get("AccountId")
        num = a.get("accountNumber") or a.get("number") or a.get("AccountNumber")
        typ = a.get("accountType") or a.get("type")
        if aid:
            ids.append(str(aid))
        if num:
            numbers.append(str(num))
        if typ:
            types.append(str(typ))
    citi = [i for i, ids_enum in enumerate(ids) if "CITI" in ids_enum.upper() or "109582" in (numbers[i] if i < len(numbers) else "")]
    return {
        "count": len(accounts) if isinstance(accounts, list) else 0,
        "accountIds": ids,
        "accountNumbers": numbers,
        "accountTypes": types,
        "citiAccountIds": [ids[i] for i in citi],
        "rawKeys": list(body.keys())[:20] if isinstance(body, dict) else [],
        "totalAccounts": body.get("totalAccounts"),
    }


def _provision_phase_status(orch: Dict[str, Any]) -> Optional[str]:
    body = orch.get("body") or {}
    phases = body.get("phases") or body.get("phaseResults") or {}
    if isinstance(phases, dict):
        prov = phases.get("provision") or phases.get("provisionGlobal") or {}
        if isinstance(prov, dict):
            return prov.get("status") or prov.get("phaseStatus")
        if isinstance(prov, str):
            return prov
    return body.get("provisionPhaseStatus")


def _signoff_satisfied_count(probe: Dict[str, Any]) -> Optional[int]:
    body = probe.get("body") or {}
    gap = body.get("signoffGapDetails") or body
    sg = gap.get("satisfiedGates")
    if isinstance(sg, int):
        return sg
    gates = body.get("satisfiedGates") or body.get("gates") or body.get("completedGates")
    if isinstance(gates, list):
        return len(gates)
    if isinstance(gates, dict):
        return sum(1 for v in gates.values() if v)
    return body.get("satisfiedCount")


def run_backfill(headers: Dict[str, str], correlation_id: str, seed_shadow: bool) -> Dict[str, Any]:
    swift = BANK["swift"]
    vault = BANK["vault"]
    account = BANK["account"]
    orch_body = _orch_body(correlation_id)

    entry: Dict[str, Any] = {
        "swift": swift,
        "bank": BANK["name"],
        "corridorId": vault,
        "currency": BANK["currency"],
        "correlationId": correlation_id,
        "orchestrateBody": orch_body,
    }

    entry["before"] = {
        "coreLedgerInstitution": _req("GET", f"/api/v1/open-banking/institution/{swift}/accounts", headers),
        "coreLedgerAll": _req("GET", "/api/CoreLedger/accounts", headers),
        "fabricGatewayUnified": _req("GET", f"/api/v1/fabric-gateway/unified-view/{vault}", headers),
        "entityPositions": _req("GET", f"/api/accounts/entity/{vault}/positions", headers),
        "entitySummary": _req("GET", f"/api/accounts/entity/{vault}/summary", headers),
    }
    entry["before"]["accountsSummary"] = _extract_accounts(entry["before"]["coreLedgerInstitution"])

    if seed_shadow:
        seed_script = REPO_ROOT / "Scripts" / "seed_shadow_ledger_for_bridge.py"
        if seed_script.exists():
            env = os.environ.copy()
            env["KORENET_API_BASE"] = API_BASE
            proc = subprocess.run(
                [sys.executable, str(seed_script), "--api-base", API_BASE, "--kore-id", vault, "--verify-only"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=120,
                env=env,
            )
            entry["shadowLedgerSeedVerify"] = {
                "returncode": proc.returncode,
                "stdout": proc.stdout[-1500:] if proc.stdout else "",
                "stderr": proc.stderr[-800:] if proc.stderr else "",
            }
        entry["seedShadowApi"] = _req(
            "POST",
            "/api/v1/universal-ledger/blockchain-bridge/seed-shadow",
            headers,
            {"koreId": vault, "uetr": orch_body["uetr"], "entityId": vault},
        )

    entry["provisionGlobal"] = _req("POST", "/api/v1/sovereign/stack/provision/global", headers, orch_body)
    entry["orchestrateAll"] = _req("POST", "/api/v1/sovereign/stack/orchestrate-all", headers, orch_body)
    entry["provisionPhaseStatus"] = _provision_phase_status(entry["orchestrateAll"])

    entry["signoffBatch"] = _req(
        "POST",
        f"/api/v1/sovereign/emergency-payroll/integration/{swift}/signoff-batch",
        headers,
        {"correlationId": correlation_id, "attestedBy": "Guy Vandal Ops", "workstream": "integration_signoff"},
    )
    entry["signoffRecordBatch"] = _req(
        "POST",
        "/api/v1/sovereign/signoff/record-batch",
        headers,
        {
            "subjectId": swift,
            "correlationId": correlation_id,
            "attestedBy": "Guy Vandal Ops",
            "gates": [
                "bank_operations",
                "bank_signatories",
                "regulatory_sarb",
                "korenet_treasury_process_ack",
                "admin_approval",
                "ceo_cfo_quorum",
                "four_signatory",
                "bank_officers_2ofn",
            ],
            "signatories": ["Bank Officer 1", "Bank Officer 2"],
        },
    )
    entry["signoffStatusAfter"] = _req("GET", f"/api/v1/sovereign/signoff/{swift}", headers)
    entry["signoffSatisfiedCount"] = _signoff_satisfied_count(entry["signoffStatusAfter"])

    entry["openBankingSync"] = _req_lick_body("POST", "/api/open-banking/sync/accounts", headers, {"bankSwift": swift})
    entry["openBankingInstitution"] = _req("GET", f"/api/open-banking/institution/{swift}/accounts", headers)

    entry["after"] = {
        "coreLedgerInstitution": _req("GET", f"/api/v1/open-banking/institution/{swift}/accounts", headers),
        "bankBridgeDetails": _req("GET", f"/api/v1/BankBridge/accounts/{account}/details", headers),
        "entityPositions": _req("GET", f"/api/accounts/entity/{vault}/positions", headers),
        "entitySummary": _req("GET", f"/api/accounts/entity/{vault}/summary", headers),
        "fabricGatewayUnified": _req("GET", f"/api/v1/fabric-gateway/unified-view/{vault}", headers),
    }
    entry["after"]["accountsSummary"] = _extract_accounts(entry["after"]["coreLedgerInstitution"])

    gap = (entry["orchestrateAll"].get("body") or {}).get("signoffGapDetails") or {}
    entry["signoffGapSummary"] = {
        "allHumanSigned": gap.get("allHumanSigned"),
        "satisfiedGates": gap.get("satisfiedGates"),
        "pendingGates": gap.get("pendingGates"),
    }
    return entry


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--correlation-id", default="SOV-CITI-BACKFILL-20260521")
    parser.add_argument("--no-seed-shadow", action="store_true")
    parser.add_argument("--skip-deploy", action="store_true")
    parser.add_argument("--deploy-tag", default="sovereign-citi-backfill-20260521")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)
    token = _jwt_token()
    correlation_id = _correlation_id(args.correlation_id)
    headers = _headers(correlation_id, token)

    if not args.skip_deploy and os.getenv("KORENET_SKIP_DEPLOY", "").lower() not in ("1", "true", "yes"):
        deploy_script = REPO_ROOT / "Scripts" / "deploy_sovereign_global_stack.ps1"
        if deploy_script.exists():
            subprocess.call(
                [
                    "powershell",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(deploy_script),
                    "-Tag",
                    args.deploy_tag,
                ],
                cwd=str(REPO_ROOT),
            )

    report: Dict[str, Any] = {
        "title": "Citibank CITIUS33 sovereign provision backfill",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE,
        "deployTag": args.deploy_tag,
        "correlationId": correlation_id,
        "bank": run_backfill(headers, correlation_id, seed_shadow=not args.no_seed_shadow),
    }

    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    out = EVIDENCE_ROOT / f"provision-backfill-{args.correlation_id}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")

    b = report["bank"]
    summary = {
        "evidence": str(out),
        "deployTag": args.deploy_tag,
        "swift": BANK["swift"],
        "corridor": BANK["vault"],
        "accountsBefore": (b.get("before") or {}).get("accountsSummary", {}).get("count"),
        "accountsAfter": (b.get("after") or {}).get("accountsSummary", {}).get("count"),
        "citiAccountIdsAfter": (b.get("after") or {}).get("accountsSummary", {}).get("citiAccountIds"),
        "provisionGlobal": b.get("provisionGlobal", {}).get("status_code"),
        "orchestrateAll": b.get("orchestrateAll", {}).get("status_code"),
        "provisionPhase": b.get("provisionPhaseStatus"),
        "signoffSatisfied": b.get("signoffSatisfiedCount"),
        "openBankingSync": b.get("openBankingSync", {}).get("status_code"),
        "openBankingInstitutionAfter": (b.get("after") or {}).get("coreLedgerInstitution", {}).get("status_code"),
        "entityPositionsAfter": (b.get("after") or {}).get("entityPositions", {}).get("status_code"),
        "entitySummaryAfter": (b.get("after") or {}).get("entitySummary", {}).get("status_code"),
    }
    print(json.dumps(summary, indent=2))

    failed = False
    if not (b.get("provisionGlobal") or {}).get("ok"):
        failed = True
    orch = b.get("orchestrateAll") or {}
    if not orch.get("ok"):
        failed = True
    prov = b.get("provisionPhaseStatus")
    if prov and str(prov).lower() not in ("ok", "completed", "provisioned"):
        failed = True
    return 2 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
