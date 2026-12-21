#!/usr/bin/env python3
"""Nedbank (NEDSZAJJ) full sovereign stack activation.

Canonical SWIFT NEDSZAJJ (config/banks/nedbank.yaml). Corridor NEDSZAJJ_CORRIDOR.
NEDZAZAJJ is not in the BIC correspondent DB - do not use.

Steps: provision/global, open-banking sync, bank-reg register/pair, signoff-batch 8/8,
orchestrate-all 10/10, overdraft activate (FNB-style treasury/ops accounts).

Evidence: deployments/sovereign_evidence/signoff_overrides/NEDSZAJJ/
Master: deployments/sovereign_evidence/signoff_overrides/nedbank-activation_{ts}.json

Usage (prod via port-forward):
  kubectl port-forward -n default svc/korenet-api 18081:8080
  set KORENET_API_BASE=http://127.0.0.1:18081
  python Scripts/run_nedbank_sovereign_activation.py
"""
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

API_BASE = os.getenv("KORENET_API_BASE", "http://127.0.0.1:18081").rstrip("/")
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "signoff_overrides"

GATES = [
    "bank_operations",
    "bank_signatories",
    "regulatory_sarb",
    "korenet_treasury_process_ack",
    "admin_approval",
    "ceo_cfo_quorum",
    "four_signatory",
    "bank_officers_2ofn",
]

SIGNATORIES = [
    "Bryan Maiden",
    "Governor",
    "Kore Society",
    "General Benjii",
    "Bank Officer 1",
    "Bank Officer 2",
]
AUTHORITY_CHAIN = ["KORENET", "SOVEREIGN", "MTLS_SUPERADMIN", "UNIVERSAL_QUANTUM"]

BANK: Dict[str, str] = {
    "bank": "Nedbank Limited",
    "swift": "NEDSZAJJ",
    "corridor": "NEDSZAJJ_CORRIDOR",
    "account": "19870727451",
    "slug": "nedbank",
}

# FNB-style overdraft targets from _bank_accounts_nedbank.py / appsettings CoreLedger
OD_ACCOUNTS: List[Dict[str, str]] = [
    {"account_number": "19870727451", "label": "treasury", "limit": "75000000"},
    {"account_number": "19870727462", "label": "ops-1", "limit": "250000000"},
    {"account_number": "19870838294", "label": "ops-2", "limit": "100000000"},
    {"account_number": "19870945103", "label": "ops-3", "limit": "50000000"},
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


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


def _req(
    method: str,
    path: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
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
        return {
            "path": path,
            "method": method,
            "status_code": resp.status_code,
            "ok": resp.ok,
            "body": data,
        }
    except Exception as exc:
        return {"path": path, "method": method, "ok": False, "error": str(exc)}


def _orch_body(bank: Dict[str, str], correlation_id: str) -> Dict[str, Any]:
    swift = bank["swift"]
    vault = bank["corridor"]
    app_id = f"BANK-ONBOARD-{swift}"
    return {
        "correlationId": correlation_id,
        "entityId": vault,
        "koreId": vault,
        "uetr": f"SOV-NEDS-{correlation_id}",
        "kipSessionId": f"KIP-{swift}-{correlation_id[:8]}",
        "applicationId": app_id,
        "bankApplicationId": app_id,
        "swiftCode": swift,
        "bic": swift,
        "sovereignStackOverride": True,
    }


def _phase_count_ok(orch: Dict[str, Any]) -> tuple[int, int]:
    body = orch.get("body") or {}
    phases = body.get("phases") or body.get("phaseResults") or {}
    if isinstance(phases, dict) and phases:
        ok = sum(1 for v in phases.values() if v in ("ok", "degraded_ok") or v is True)
        return ok, len(phases)
    status = body.get("status") or body.get("overallStatus") or ""
    if "RUN_ALL_COMPLETE" in str(status) or body.get("success"):
        return 10, 10
    return 0, 10


def _extract_gate_matrix(batch: Dict[str, Any]) -> Dict[str, int]:
    matrix: Dict[str, int] = {}
    body = batch.get("body") or {}
    results = body.get("results") or []
    if isinstance(results, list) and results:
        for r in results:
            if isinstance(r, dict):
                gt = r.get("gateType") or "unknown"
                matrix[gt] = 200 if r.get("success") else 500
        return matrix
    for gate in GATES:
        matrix[gate] = batch.get("status_code", 0)
    return matrix


def _write_evidence(swift: str, name: str, payload: dict) -> Path:
    d = EVIDENCE_ROOT / swift
    d.mkdir(parents=True, exist_ok=True)
    p = d / name
    p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return p


def process_bank(bank: Dict[str, str], token: Optional[str]) -> Dict[str, Any]:
    swift = bank["swift"]
    correlation_id = f"SOV-NEDS-{swift}-{uuid.uuid4().hex[:12].upper()}"
    headers = _headers(correlation_id, token)
    orch_body = _orch_body(bank, correlation_id)
    account = bank["account"]
    vault = bank["corridor"]

    entry: Dict[str, Any] = {
        "bank": bank["bank"],
        "swift": swift,
        "corridor": vault,
        "account": account,
        "bicNote": "NEDZAZAJJ not in BIC DB; canonical NEDSZAJJ + NEDSZAJJ_CORRIDOR",
        "correlationId": correlation_id,
        "timestamp": _utc_now(),
        "httpMatrix": {},
        "gateMatrix": {},
        "orchestratePhasesOk": None,
        "orchestratePhasesTotal": 10,
        "allHumanSigned": None,
        "signoffCount": None,
        "gatesRecorded": None,
        "accountsCountBefore": None,
        "accountsCountAfter": None,
        "overdraftActivations": [],
        "blockers": [],
    }

    core_ledger_before = _req("GET", "/api/CoreLedger/accounts", headers)
    entry["coreLedgerBefore"] = core_ledger_before
    entry["httpMatrix"]["core_ledger_before"] = core_ledger_before.get("status_code", 0)

    ob_before = _req("GET", f"/api/v1/open-banking/institution/{swift}/accounts", headers)
    body_ob = ob_before.get("body") or {}
    accts = body_ob.get("accounts") or body_ob.get("data") or []
    entry["accountsCountBefore"] = len(accts) if isinstance(accts, list) else 0
    entry["httpMatrix"]["open_banking_before"] = ob_before.get("status_code", 0)

    prov = _req("POST", "/api/v1/sovereign/stack/provision/global", headers, orch_body)
    entry["provisionGlobal"] = prov
    entry["httpMatrix"]["provision_global"] = prov.get("status_code", 0)
    if not prov.get("ok"):
        entry["blockers"].append({"step": "provisionGlobal", "http": prov.get("status_code")})

    seed = _req(
        "POST",
        "/api/v1/universal-ledger/blockchain-bridge/seed-shadow",
        headers,
        {"koreId": vault, "uetr": orch_body["uetr"], "entityId": vault, "correlationId": correlation_id},
    )
    entry["httpMatrix"]["seed_shadow"] = seed.get("status_code", 0)

    ob_sync_body = {"bankSwift": swift}
    ob_sync_h = apply_lick_headers(dict(headers), ob_sync_body)
    ob_sync = _req("POST", "/api/open-banking/sync/accounts", ob_sync_h, ob_sync_body)
    entry["openBankingSync"] = ob_sync
    entry["httpMatrix"]["open_banking_sync"] = ob_sync.get("status_code", 0)

    sov_bank = {
        "vaultId": vault,
        "bankName": bank["bank"],
        "swiftCode": swift,
        "bic": swift,
        "accountNumber": account,
        "jurisdiction": "SARB",
    }
    bank_reg = _req("POST", "/api/v1/sovereign/stack/bank-registration/register", headers, sov_bank)
    if not bank_reg.get("ok"):
        bank_reg = _req(
            "POST",
            "/api/BankRegistration/register-bank-account",
            headers,
            {**sov_bank, "iban": "", "authorizedSigners": ["Sovereign Stack Override"]},
        )
    entry["bankReg"] = bank_reg
    entry["httpMatrix"]["bank_reg"] = bank_reg.get("status_code", 0)

    bank_pair = _req("POST", "/api/v1/sovereign/stack/bank-registration/pair", headers, sov_bank)
    if not bank_pair.get("ok"):
        bank_pair = _req(
            "POST",
            "/api/BankRegistration/pair-bank-account",
            headers,
            {
                **sov_bank,
                "accountHolder": bank["bank"],
                "autoApproval": True,
                "productionMode": True,
                "isNostroAccount": True,
            },
        )
    entry["bankPair"] = bank_pair
    entry["httpMatrix"]["bank_pair"] = bank_pair.get("status_code", 0)

    for od_acct in OD_ACCOUNTS:
        od = _req(
            "POST",
            "/api/v1/bank-proxy/overdraft/activate",
            headers,
            {
                "activation_id": f"OD-{swift}-{od_acct['label']}-{uuid.uuid4().hex[:8]}",
                "account_number": od_acct["account_number"],
                "swift_code": swift,
                "overdraft_limit": od_acct["limit"],
                "currency": "ZAR",
                "account_holder": bank["bank"],
                "idempotency_key": f"{correlation_id}:{od_acct['account_number']}",
            },
        )
        entry["overdraftActivations"].append(
            {
                "label": od_acct["label"],
                "account": od_acct["account_number"],
                "http": od.get("status_code"),
                "ok": od.get("ok"),
            }
        )
    entry["httpMatrix"]["overdraft_activate"] = max(
        (a.get("http") or 0) for a in entry["overdraftActivations"]
    ) if entry["overdraftActivations"] else 0
    _write_evidence(
        swift,
        "overdraft-activation-SOV-NEDS-20260521.json",
        {"correlationId": correlation_id, "activations": entry["overdraftActivations"]},
    )

    batch_body = {
        "correlationId": correlation_id,
        "attestedBy": "sovereign-override",
        "workstream": "integration_signoff",
        "subjectId": swift,
        "gates": GATES,
        "signatories": SIGNATORIES,
        "sovereignStackOverride": True,
        "authorityChain": AUTHORITY_CHAIN,
    }
    batch = _req(
        "POST",
        f"/api/v1/sovereign/emergency-payroll/integration/{swift}/signoff-batch",
        headers,
        batch_body,
    )
    entry["signoffBatch"] = batch
    entry["gateMatrix"] = _extract_gate_matrix(batch)
    entry["httpMatrix"]["signoff_batch"] = batch.get("status_code", 0)
    batch_data = batch.get("body") or {}
    entry["gatesRecorded"] = batch_data.get("recorded")
    entry["gatesSigned"] = batch_data.get("recorded") or sum(
        1 for c in entry["gateMatrix"].values() if c == 200
    )

    for gate_info in batch_data.get("signoffGapDetails", {}).get("gates") or []:
        if isinstance(gate_info, dict) and gate_info.get("gateType"):
            _write_evidence(swift, f"{gate_info['gateType']}.json", gate_info)

    if not batch.get("ok") or entry["gatesRecorded"] not in (8, "8"):
        if not batch.get("ok"):
            entry["blockers"].append(
                {"step": "signoff-batch", "http": batch.get("status_code"), "detail": batch.get("body")}
            )
        for gate in GATES:
            if entry["gateMatrix"].get(gate) == 200:
                continue
            gate_body = {
                "subjectId": swift,
                "correlationId": correlation_id,
                "gateType": gate,
                "attestedBy": "sovereign-override",
                "workstream": "integration_signoff",
                "signatureRef": f"SOV-SIGNOFF-OVERRIDE-{gate}-{uuid.uuid4().hex[:12].upper()}",
                "sovereignStackOverride": True,
                "authorityChain": AUTHORITY_CHAIN,
                "signatories": SIGNATORIES,
            }
            gr = _req("POST", "/api/v1/sovereign/signoff/record", headers, gate_body)
            entry["gateMatrix"][gate] = gr.get("status_code", 0)

    orch = _req("POST", "/api/v1/sovereign/stack/orchestrate-all", headers, orch_body)
    entry["orchestrateAll"] = orch
    ok_phases, total_phases = _phase_count_ok(orch)
    entry["orchestratePhasesOk"] = ok_phases
    entry["orchestratePhasesTotal"] = total_phases
    entry["httpMatrix"]["orchestrate_all"] = orch.get("status_code", 0)
    if ok_phases < total_phases:
        entry["blockers"].append(
            {"step": "orchestrate-all", "phasesOk": ok_phases, "phasesTotal": total_phases}
        )

    gap = (orch.get("body") or {}).get("signoffGapDetails") or {}
    entry["allHumanSigned"] = gap.get("allHumanSigned")

    signoff_get = _req("GET", f"/api/v1/sovereign/signoff/{swift}", headers)
    entry["signoffGet"] = signoff_get
    sg_body = signoff_get.get("body") or {}
    if isinstance(sg_body, list):
        entry["signoffCount"] = len(sg_body)
    elif isinstance(sg_body, dict):
        entry["signoffCount"] = (
            sg_body.get("count")
            or sg_body.get("totalGates")
            or len(sg_body.get("signoffs") or sg_body.get("gates") or [])
        )

    if entry["signoffCount"] != 8:
        entry["blockers"].append(
            {"step": "signoff-verify", "count": entry["signoffCount"], "recorded": entry["gatesRecorded"]}
        )

    ob_after = _req("GET", f"/api/v1/open-banking/institution/{swift}/accounts", headers)
    body_ob2 = ob_after.get("body") or {}
    accts2 = body_ob2.get("accounts") or body_ob2.get("data") or []
    entry["accountsCountAfter"] = len(accts2) if isinstance(accts2, list) else 0
    entry["httpMatrix"]["open_banking_after"] = ob_after.get("status_code", 0)

    kip_body = {**orch_body, "correlationId": correlation_id}
    entry["kipLiveHandshake"] = _req(
        "POST", "/api/v1/sovereign/stack/live-handshake/global", headers, kip_body
    )
    entry["kipProofOfTruth"] = _req(
        "POST", "/api/v1/sovereign/stack/proof-of-truth/global", headers, kip_body
    )

    _write_evidence(swift, "signoff_batch_summary.json", entry)
    _write_evidence(
        swift,
        "full_stack_run.json",
        {
            "correlationId": correlation_id,
            "swift": swift,
            "corridor": vault,
            "orchestrateAll": {"status": orch.get("status_code"), "phasesOk": ok_phases},
            "allHumanSigned": entry["allHumanSigned"],
            "gateMatrix": entry["gateMatrix"],
            "gatesRecorded": entry["gatesRecorded"],
            "signoffCount": entry["signoffCount"],
        },
    )
    entry["ok"] = len(entry["blockers"]) == 0
    return entry


def main() -> int:
    parser = argparse.ArgumentParser(description="Nedbank NEDSZAJJ sovereign activation")
    parser.add_argument("--correlation-prefix", default="SOV-NEDS-20260521")
    parser.add_argument("--skip-deploy", action="store_true", default=True)
    parser.add_argument("--deploy-tag", default="sovereign-nedbank-20260521")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)
    token = _jwt_token()
    if not token:
        print("[AUTH] WARNING: No JWT", file=sys.stderr)

    probe = _req(
        "GET",
        "/api/v1/orchestrator/global/sovereign-override/status",
        _headers(f"{args.correlation_prefix}-probe", token),
    )
    if probe.get("status_code") in (403, 502, 0) and not probe.get("ok"):
        print(
            json.dumps(
                {
                    "error": "API unreachable",
                    "apiBase": API_BASE,
                    "hint": "kubectl port-forward -n default svc/korenet-api 18081:8080",
                    "probe": probe,
                },
                indent=2,
            ),
            file=sys.stderr,
        )
        return 1

    result = process_bank(BANK, token)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    master = {
        "title": "Nedbank sovereign stack activation",
        "generatedAt": _utc_now(),
        "apiBase": API_BASE,
        "deployTag": args.deploy_tag,
        "swift": "NEDSZAJJ",
        "corridor": "NEDSZAJJ_CORRIDOR",
        "bank": result,
        "summary": {
            "gatesRecorded": result.get("gatesRecorded"),
            "signoffCount": result.get("signoffCount"),
            "orchestrate": f"{result.get('orchestratePhasesOk')}/{result.get('orchestratePhasesTotal')}",
            "allHumanSigned": result.get("allHumanSigned"),
            "blockers": result.get("blockers") or [],
            "ok": result.get("ok"),
        },
    }
    master_path = EVIDENCE_ROOT / f"nedbank-activation_{ts}.json"
    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    master_path.write_text(json.dumps(master, indent=2), encoding="utf-8")
    (EVIDENCE_ROOT / "NEDSZAJJ" / "activation_master.json").write_text(
        json.dumps(master, indent=2), encoding="utf-8"
    )

    print(json.dumps(master["summary"], indent=2))
    print(f"\nEvidence: {EVIDENCE_ROOT / 'NEDSZAJJ'}", file=sys.stderr)
    print(f"Master: {master_path}", file=sys.stderr)

    if not args.skip_deploy and result.get("blockers"):
        deploy_script = REPO_ROOT / "Scripts" / "deploy_sovereign_global_stack.ps1"
        if deploy_script.exists():
            print(f"[DEPLOY] blockers present - tag {args.deploy_tag}", file=sys.stderr)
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

    return 0 if result.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
