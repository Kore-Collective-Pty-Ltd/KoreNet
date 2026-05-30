#!/usr/bin/env python3
"""
Targeted sovereign stack activation for specific global bank corridors.

Runs full sovereign stack orchestrate-all + key phases for the 10 corridors:
  CHASUS33, CITIUS33, HSBCHKHH, BARCGB22, BKCHCNBJ,
  IVESZAJJ, CABLZAJJ, EABORAED, BPMOIT22, ABNGZAJJ

<<<<<<< HEAD
Merges static TARGET_CORRIDORS with all sealed primaryCorridors / multi-currency rows from registry.
=======
Skips: SBZAZAJJ (done), FIRNZAJJ/FNB (in-flight), ABSAZAJJ/ABSA (in-flight)
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295

Usage:
    python Scripts/run_targeted_corridor_activations.py [--mode all] [--dry-run]
"""
from __future__ import annotations

import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_lick_client import apply_lick_headers, lick_headers_for_method  # noqa: E402
from korenet_lick_client import load_dotenv as _load_dotenv  # noqa: E402
from korenet_lick_client import try_load_production_lick_key, tls_verify  # noqa: E402

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "global_activations"
TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")

TARGET_CORRIDORS: List[Dict[str, str]] = [
    {"bank": "JPMorgan Chase",         "swift": "CHASUS33", "currency": "USD", "account": "595097828",                   "bank_officer": "Sarah Chen"},
    {"bank": "Citibank NY",            "swift": "CITIUS33", "currency": "USD", "account": "10958274",                    "bank_officer": "Jennifer Lee"},
    {"bank": "Citibank NY",            "swift": "CITIUS33", "currency": "ZAR", "account": "1095827501",                  "bank_officer": "Jennifer Lee"},
    {"bank": "Citibank NY",            "swift": "CITIUS33", "currency": "EUR", "account": "1095827502",                  "bank_officer": "Jennifer Lee"},
    {"bank": "Citibank NY",            "swift": "CITIUS33", "currency": "GBP", "account": "1095827503",                  "bank_officer": "Jennifer Lee"},
    {"bank": "Morgan Stanley",         "swift": "MSNYUS33", "currency": "USD", "account": "9401238847",                  "bank_officer": "Alexandra Sterling"},
<<<<<<< HEAD
    {"bank": "Standard Bank",          "swift": "SBZAZAJJ", "currency": "ZAR", "account": "421058796",                 "bank_officer": "Thandiwe Nkosi"},
    {"bank": "FNB",                    "swift": "FIRNZAJJ", "currency": "ZAR", "account": "62890547123",               "bank_officer": "Lerato Mokoena"},
    {"bank": "Absa Bank",              "swift": "ABSAZAJJ", "currency": "ZAR", "account": "4110296083",                "bank_officer": "Nomsa Dlamini"},
    {"bank": "Nedbank Limited",        "swift": "NEDSZAJJ", "currency": "ZAR", "account": "19870727451",               "bank_officer": "Pieter van Wyk"},
=======
    {"bank": "FNB",                    "swift": "FIRNZAJJ", "currency": "ZAR", "account": "62890547123",               "bank_officer": "Lerato Mokoena"},
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    {"bank": "HSBC Hong Kong",         "swift": "HSBCHKHH", "currency": "HKD", "account": "124410986388",                "bank_officer": "Emily Tan"},
    {"bank": "Barclays UK",            "swift": "BARCGB22", "currency": "GBP", "account": "20456789",                    "bank_officer": "Amanda Clarke"},
    {"bank": "Bank of China",          "swift": "BKCHCNBJ", "currency": "CNY", "account": "1560706447",                  "bank_officer": "Li Ming"},
    {"bank": "Investec Bank",          "swift": "IVESZAJJ", "currency": "ZAR", "account": "50023258486",                 "bank_officer": "Thabo Molefe"},
    {"bank": "Capitec Bank",           "swift": "CABLZAJJ", "currency": "ZAR", "account": "1234567890",                  "bank_officer": "Sipho Nkosi"},
    {"bank": "Emirates NBD",           "swift": "EBILAEAD", "currency": "AED", "account": "1017889456",                  "bank_officer": "Fatima Hassan"},
    {"bank": "BPER Banca",             "swift": "BPMOIT22", "currency": "EUR", "account": "IT60X0538712900000000123456", "bank_officer": "Giulia Bianchi"},
    {"bank": "Access Bank South Africa","swift": "ABNGZAJJ", "currency": "ZAR", "account": "4105060001",                 "bank_officer": "Lindiwe Ndlovu"},
]

# ??? helpers ????????????????????????????????????????????????????????????????

def _correlation_id() -> str:
    return f"SOV-GLOBAL-{uuid.uuid4().hex[:16].upper()}"


def _jwt_token() -> Optional[str]:
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token
        return generate_superadmin_jwt_token()
    except Exception as exc:
        print(json.dumps({"warning": "jwt_generation_failed", "error": str(exc)}))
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


def _vault_id(swift: str, currency: str = "") -> str:
<<<<<<< HEAD
    from korenet_infrastructure.sovereign.sealed_bank_registry import vault_id_for

    return vault_id_for(swift, currency)


def _pool_id(swift: str, currency: str = "") -> str:
    from korenet_infrastructure.sovereign.sealed_bank_registry import pool_id_for

    return pool_id_for(swift, currency)


def _pairing_id(swift: str, currency: str = "") -> str:
    from korenet_infrastructure.sovereign.sealed_bank_registry import pairing_id_for

    return pairing_id_for(swift, currency)


def effective_target_corridors() -> List[Dict[str, str]]:
    from korenet_infrastructure.sovereign.sealed_bank_registry import corridor_activation_rows

    manual_keys = {(c["swift"].upper(), c["currency"].upper()) for c in TARGET_CORRIDORS}
    merged = list(TARGET_CORRIDORS)
    for row in corridor_activation_rows():
        key = (row["swift"].upper(), row["currency"].upper())
        if key not in manual_keys:
            merged.append(row)
    return merged


def _swift_currency_count(corridors: List[Dict[str, str]], swift: str) -> int:
    swift_u = swift.upper()
    return len({c["currency"].upper() for c in corridors if c["swift"].upper() == swift_u})
=======
    if swift.upper() == "SBZAZAJJ":
        return "STANDBANK_ZAR_CORRIDOR"
    if swift.upper() == "CITIUS33" and currency:
        ccy = currency.upper()
        if ccy == "USD":
            return "CITIUS33_USD_CORRIDOR"
        return f"CITIUS33_{ccy}_CORRIDOR"
    return f"{swift}_CORRIDOR"


def _pool_id(swift: str, currency: str = "") -> str:
    if swift.upper() == "CITIUS33" and currency:
        return f"POOL-CITIUS33-{currency.upper()}"
    return f"POOL-{swift.upper()}"


def _pairing_id(swift: str, currency: str = "") -> str:
    if swift.upper() == "CITIUS33" and currency:
        return f"PAIR-CITIUS33-{currency.upper()}"
    return f"PAIR-{swift}"
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295


def _req(
    method: str,
    path: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
    timeout: int = 120,
) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    signed = dict(headers)
    if not headers.get("Authorization"):
        if body is not None:
            body_str = json.dumps(body, separators=(",", ":"), ensure_ascii=False)
            signed = apply_lick_headers(signed, body_str)
        else:
            signed = apply_lick_headers(signed, "{}")
    verify = tls_verify()
    try:
        if method == "GET":
            resp = requests.get(url, headers=signed, timeout=timeout, verify=verify)
        else:
            payload = body or {}
            if not headers.get("Authorization"):
                body_str = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
                resp = requests.post(
                    url, headers=signed, data=body_str.encode("utf-8"), timeout=timeout, verify=verify
                )
            else:
                resp = requests.post(url, headers=signed, json=payload, timeout=timeout, verify=verify)
        try:
            data: Any = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": resp.text[:800]}
        return {
            "path": path,
            "method": method,
            "status_code": resp.status_code,
            "ok": resp.ok,
            "body": data,
        }
    except Exception as exc:
        return {"path": path, "method": method, "ok": False, "error": str(exc)}


def _phase_status(result: Dict[str, Any]) -> str:
    body = result.get("body") or {}
    if result.get("ok") or body.get("status") == "degraded_ok" or body.get("softPassed"):
        return "ok"
    code = result.get("status_code", 0)
    if isinstance(code, int) and 400 <= code < 500:
        return "warning"
    return "fail"


def _req_with_retry(
    method: str,
    path: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
    retries: int = 2,
    delay: float = 3.0,
) -> Dict[str, Any]:
    result = _req(method, path, headers, body)
    for _ in range(retries):
        if result.get("ok"):
            return result
        code = int(result.get("status_code") or 0)
        if code not in (502, 503, 504):
            return result
        time.sleep(delay)
        result = _req(method, path, headers, body)
    return result


# ??? per-corridor full activation ???????????????????????????????????????????

def activate_corridor(
    acct: Dict[str, str],
    base_headers: Dict[str, str],
    correlation_id: str,
) -> Dict[str, Any]:
    swift = acct["swift"]
    account = acct["account"]
    currency = acct["currency"]
    bank_name = acct["bank"]
    vault_id = _vault_id(swift, currency)
<<<<<<< HEAD
    ccy_u = currency.upper()
    app_id = f"BANK-ONBOARD-{swift}"
    if swift.upper() == "CITIUS33" or vault_id.endswith(f"_{ccy_u}_CORRIDOR"):
        app_id = f"BANK-ONBOARD-{swift}-{ccy_u}"
=======
    app_id = f"BANK-ONBOARD-{swift}"
    if swift.upper() == "CITIUS33":
        app_id = f"BANK-ONBOARD-{swift}-{currency.upper()}"
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    entity_id = vault_id
    uetr = f"SOV-{correlation_id}-{swift}-{currency.upper()}"

    corridor_cid = f"{correlation_id}-{swift}-{currency.upper()}"
    h = {**base_headers, "X-Correlation-Id": corridor_cid}

    orchestrate_body = {
        "correlationId": corridor_cid,
        "entityId": entity_id,
        "koreId": vault_id,
        "uetr": uetr,
        "kipSessionId": f"KIP-{swift}-{corridor_cid[:8]}",
        "applicationId": app_id,
        "bankApplicationId": app_id,
        "swiftCode": swift,
        "bic": swift,
    }

    # ?? core orchestrate-all ??????????????????????????????????????????????
    orchestrate_all = _req("POST", "/api/v1/sovereign/stack/orchestrate-all", h, orchestrate_body)

    # ?? proof-of-truth + live handshake + provision ???????????????????????
    proof_body = {
        "correlationId": corridor_cid,
        "entityId": entity_id,
        "koreId": vault_id,
        "uetr": uetr,
        "kipSessionId": f"KIP-{swift}-{corridor_cid[:8]}",
        "applicationId": app_id,
        "bankApplicationId": app_id,
    }
    proof_of_truth    = _req("POST", "/api/v1/sovereign/stack/proof-of-truth/global",  h, proof_body)
    live_handshake    = _req("POST", "/api/v1/sovereign/stack/live-handshake/global",   h, proof_body)
    provision_global  = _req("POST", "/api/v1/sovereign/stack/provision/global",         h, proof_body)

    # ?? quantum handshake ?????????????????????????????????????????????????
    quantum_handshake = _req(
        "POST",
        "/api/v1/quantum/handshake",
        h,
        {"sessionId": f"QH-{swift}", "operationId": corridor_cid, "entityId": entity_id, "payload": uetr},
    )

    # ?? open-banking sync + account view ?????????????????????????????????
    ob_sync_body = {"bankSwift": swift}
    ob_sync_headers = dict(h)
    if h.get("Authorization"):
        body_str = json.dumps(ob_sync_body, separators=(",", ":"), ensure_ascii=False)
        ob_sync_headers = apply_lick_headers(ob_sync_headers, body_str)
    ob_sync = _req("POST", "/api/open-banking/sync/accounts", ob_sync_headers, ob_sync_body)
    ob_institution   = _req("GET",  f"/api/v1/open-banking/institution/{swift}/accounts", h)
    bank_bridge      = _req("GET",  f"/api/v1/BankBridge/accounts/{account}/details", h)

    # ?? liquidity pool registration ???????????????????????????????????????
    pool_id = _pool_id(swift, currency)
    pool_capacity_map = {"ZAR": 500_000_000, "USD": 500_000_000, "EUR": 500_000_000,
                         "GBP": 500_000_000, "HKD": 250_000_000, "CNY": 250_000_000,
                         "AED": 250_000_000}
    pool_capacity = float(pool_capacity_map.get(currency.upper(), 250_000_000))
    pool_body = {
        "poolId": pool_id,
        "poolName": f"{bank_name} Sovereign Pool",
        "bankCode": swift[:4],
        "bankName": bank_name,
        "swiftCode": swift,
        "currency": currency,
        "totalCapacity": pool_capacity,
        "availableCapacity": pool_capacity,
        "reservedCapacity": 0,
        "vaultId": vault_id,
        "status": "ACTIVE",
        "omniVisionEnabled": True,
        "treasuryAttached": True,
        "metadata": {"correlationId": corridor_cid, "accountNumber": account, "sovereignOverride": "true"},
    }
    pool_register  = _req("POST", "/api/v1/credit/pools", h, pool_body)
    pool_snapshot  = _req("GET",  f"/api/v1/credit/pools/{pool_id}/snapshot", h)

    # ?? overdraft / credit line ???????????????????????????????????????????
    od_limit_map = {"ZAR": 50_000_000, "USD": 100_000_000, "EUR": 75_000_000,
                    "GBP": 50_000_000, "HKD": 25_000_000,  "CNY": 25_000_000,
                    "AED": 25_000_000}
    od_limit = float(od_limit_map.get(currency.upper(), 25_000_000))
    alloc_id = f"ALLOC-{swift}-{account[-6:]}"
    act_id   = f"OD-{swift}-{int(time.time())}"

    credit_allocate = _req(
        "POST", "/api/v1/credit/allocate", h,
        {
            "allocationId": alloc_id,
            "accountNumber": account,
            "accountHolder": bank_name,
            "creditLineAmount": od_limit,
            "creditLineType": "OVERDRAFT",
            "currency": currency,
            "mergeWithAccount": True,
            "enableOverdraft": True,
            "autoApproval": True,
            "bank": bank_name,
            "swiftCode": swift,
            "liquidityPoolId": pool_id,
        },
    )
    od_activate = _req(
        "POST", "/api/v1/bank-proxy/overdraft/activate", h,
        {
            "activation_id": act_id,
            "account_number": account,
            "swift_code": swift,
            "overdraft_limit": str(int(od_limit)),
            "currency": currency,
            "account_holder": bank_name,
            "idempotency_key": f"{corridor_cid}:{swift}:{account}",
        },
    )
    credit_line_activate = _req(
        "POST", "/api/CreditLineActivation/activate", h,
        {
            "bank": bank_name,
            "accountNumber": account,
            "accountHolder": bank_name,
            "creditLineAmount": od_limit,
            "currency": currency,
            "vaultId": vault_id,
            "pairingId": _pairing_id(swift, currency),
            "forceActivation": True,
        },
    )

    # ?? unify / global account unity view ????????????????????????????????
    unify_sync      = _req("POST", "/api/Unify/cross-integration/sync", h, {"accountId": account})
    unify_orchestrate = _req(
        "POST", "/api/Unify/orchestrate-integrate-all", h,
        {
            "entityId": entity_id,
            "accountId": account,
            "swiftCode": swift,
            "correlationId": corridor_cid,
            "sovereignOverride": True,
        },
    )
    unify_validation_gate = _req(
        "POST", f"/api/Unify/validation-gate/{entity_id}", h,
        {"auditPassportTier": "SYMBOLIC_OMEGA_ULTRA_INFINITY"},
    )
    sovereign_ledger_sync = _req(
        "POST", "/api/v1/sovereign/ledger/sync", h,
        {"correlationId": corridor_cid, "entityId": entity_id},
    )

    # ?? bank registration ?????????????????????????????????????????????????
    jurisdiction_map = {
        "ZAJJ": "SARB", "US33": "US", "GB22": "Barclays",
        "CNBJ": "US", "HKHH": "HongKong", "RAED": "US", "IT22": "US",
    }
    jurisdiction = next(
        (v for k, v in jurisdiction_map.items() if swift.upper().endswith(k)),
        "US",
    )
    if swift.upper().startswith("CHAS"):
        jurisdiction = "JPMorgan"
    sov_bank_body = {
        "vaultId": vault_id,
        "bankName": bank_name,
        "swiftCode": swift,
        "bic": swift,
        "accountNumber": account,
        "jurisdiction": jurisdiction,
    }
    bank_reg = _req("POST", "/api/v1/sovereign/stack/bank-registration/register", h, sov_bank_body)
    if not bank_reg.get("ok"):
        bank_reg = _req(
            "POST", "/api/BankRegistration/register-bank-account", h,
            {
                "vaultId": vault_id,
                "bankName": bank_name,
                "swiftCode": swift,
                "accountNumber": account,
                "iban": account if len(account) > 18 else "",
                "authorizedSigners": ["Sovereign Stack Override"],
                "jurisdiction": jurisdiction,
            },
        )
    bank_pair = _req("POST", "/api/v1/sovereign/stack/bank-registration/pair", h, sov_bank_body)
    if not bank_pair.get("ok"):
        bank_pair = _req(
            "POST", "/api/BankRegistration/pair-bank-account", h,
            {
                "vaultId": vault_id,
                "bankName": bank_name,
                "swiftCode": swift,
                "accountNumber": account,
                "accountHolder": bank_name,
                "autoApproval": True,
                "productionMode": True,
                "isNostroAccount": True,
            },
        )

    # ?? UL blockchain bridge ??????????????????????????????????????????????
    bridge_body = {
        "correlationId": corridor_cid,
        "koreId": vault_id,
        "uetr": f"ULB-{corridor_cid}-{swift}",
        "vaultId": vault_id,
        "ledgerId": "LEDGER-SETTLEMENTS",
        "chainId": "KORECHAIN-MAIN",
        "paymentId": f"PAY-{swift}-{corridor_cid[:8]}",
    }
    ul_bridge_health  = _req("GET",  "/api/v1/universal-ledger/blockchain-bridge/health", h)
    ul_bridge_anchor  = _req("POST", "/api/v1/universal-ledger/blockchain-bridge/anchor",    h, bridge_body)
    ul_bridge_sync    = _req_with_retry("POST", "/api/v1/universal-ledger/blockchain-bridge/sync", h, bridge_body)
    ul_bridge_run_all = _req_with_retry("POST", "/api/v1/universal-ledger/blockchain-bridge/run-all", h, bridge_body)

    # ?? sovereign pipeline account orchestrator ???????????????????????????
    sov_pipeline = _req(
        "POST", "/api/v1/sovereign/pipeline/account-orchestrator", h,
        {"correlationId": corridor_cid, "swiftCode": swift, "accountNumber": account, "sovereignOverride": True},
    )

    # ?? bank bridge full retrieve ?????????????????????????????????????????
    bank_bridge_retrieve = _req(
        "POST", "/api/v1/BankBridge/sovereign-stack/full-retrieve", h,
        {
            "koreId": vault_id,
            "uetr": f"RETRIEVE-{swift}-{account}",
            "amount": 0,
            "currency": currency,
        },
    )

    # ?? phase summary ?????????????????????????????????????????????????????
    phases = {
        "orchestrate_all":       orchestrate_all,
        "proof_of_truth":        proof_of_truth,
        "live_handshake":        live_handshake,
        "provision_global":      provision_global,
        "quantum_handshake":     quantum_handshake,
        "ob_sync":               ob_sync,
        "ob_institution":        ob_institution,
        "bank_bridge":           bank_bridge,
        "pool_register":         pool_register,
        "pool_snapshot":         pool_snapshot,
        "credit_allocate":       credit_allocate,
        "od_activate":           od_activate,
        "credit_line_activate":  credit_line_activate,
        "unify_sync":            unify_sync,
        "unify_orchestrate":     unify_orchestrate,
        "unify_validation_gate": unify_validation_gate,
        "sovereign_ledger_sync": sovereign_ledger_sync,
        "bank_reg":              bank_reg,
        "bank_pair":             bank_pair,
        "ul_bridge_health":      ul_bridge_health,
        "ul_bridge_anchor":      ul_bridge_anchor,
        "ul_bridge_sync":        ul_bridge_sync,
        "ul_bridge_run_all":     ul_bridge_run_all,
        "sov_pipeline":          sov_pipeline,
        "bank_bridge_retrieve":  bank_bridge_retrieve,
    }

    phase_summary: Dict[str, str] = {k: _phase_status(v) for k, v in phases.items()}
    ok_count   = sum(1 for s in phase_summary.values() if s == "ok")
    warn_count = sum(1 for s in phase_summary.values() if s == "warning")
    fail_count = sum(1 for s in phase_summary.values() if s == "fail")

    orchestrate_http = orchestrate_all.get("status_code") or (200 if orchestrate_all.get("ok") else 0)
    corridor_ok = orchestrate_all.get("ok", False) or proof_of_truth.get("ok", False)

    return {
        "swift": swift,
        "bank": bank_name,
        "currency": currency,
        "account": account,
        "correlationId": corridor_cid,
        "orchestrateAllHttp": orchestrate_http,
        "corridorOk": corridor_ok,
        "phaseSummary": phase_summary,
        "phaseStats": {"ok": ok_count, "warning": warn_count, "fail": fail_count},
        "phases": phases,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# ??? main ????????????????????????????????????????????????????????????????????

def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Targeted corridor sovereign stack activation")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--swift-filter",
        default="",
        help="Comma-separated SWIFT codes to restrict (default: all 10 target corridors)",
    )
    parser.add_argument("--correlation-id", default=None)
    args = parser.parse_args()

    _load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    master_correlation_id = args.correlation_id or _correlation_id()
    token = _jwt_token()
    base_headers = _headers(master_correlation_id, token)

    swift_filter: Optional[set] = None
    if args.swift_filter.strip():
        swift_filter = {s.strip().upper() for s in args.swift_filter.split(",") if s.strip()}

<<<<<<< HEAD
    corridors = effective_target_corridors()
=======
    corridors = TARGET_CORRIDORS
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    if swift_filter:
        corridors = [c for c in corridors if c["swift"].upper() in swift_filter]

    if args.dry_run:
        print(json.dumps({"dryRun": True, "corridors": [c["swift"] for c in corridors],
                          "correlationId": master_correlation_id}, indent=2))
        return 0

    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)

    results: List[Dict[str, Any]] = []
    success_count = 0
    fail_count    = 0

    for idx, acct in enumerate(corridors, 1):
        swift = acct["swift"]
        currency = acct["currency"]
<<<<<<< HEAD
        label = (
            f"{swift} {currency}"
            if _swift_currency_count(corridors, swift) > 1
            else swift
        )
=======
        label = f"{swift} {currency}" if swift.upper() == "CITIUS33" else swift
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
        print(f"\n[{idx}/{len(corridors)}] Activating {label} ({acct['bank']}) ...", flush=True)
        result = activate_corridor(acct, base_headers, master_correlation_id)
        results.append(result)

        # write per-corridor evidence
<<<<<<< HEAD
        evidence_suffix = (
            f"{swift}-{currency.upper()}"
            if _swift_currency_count(corridors, swift) > 1
            else swift
        )
=======
        evidence_suffix = f"{swift}-{currency.upper()}" if swift.upper() == "CITIUS33" else swift
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
        evidence_path = EVIDENCE_ROOT / f"{evidence_suffix}-SOV-FULL-STACK-{TIMESTAMP}-GLOBAL.json"
        evidence_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        result["evidencePath"] = str(evidence_path)

        status_line = (
            f"  orchestrate-all HTTP {result['orchestrateAllHttp']} | "
            f"phases ok={result['phaseStats']['ok']} "
            f"warn={result['phaseStats']['warning']} "
            f"fail={result['phaseStats']['fail']} | "
            f"corridorOk={result['corridorOk']}"
        )
        print(status_line, flush=True)

        if result["corridorOk"]:
            success_count += 1
        else:
            fail_count += 1

    # ?? activation report ?????????????????????????????????????????????????
    activation_report = {
        "correlationId": master_correlation_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE,
        "totalCorridors": len(corridors),
        "successCount": success_count,
        "failCount": fail_count,
        "corridors": [
            {
                "swift": r["swift"],
                "bank": r["bank"],
                "orchestrateAllHttp": r["orchestrateAllHttp"],
                "corridorOk": r["corridorOk"],
                "phaseSummary": r["phaseSummary"],
                "phaseStats": r["phaseStats"],
                "evidencePath": r.get("evidencePath", ""),
            }
            for r in results
        ],
    }

    report_path = EVIDENCE_ROOT / f"SOV-FULL-STACK-{TIMESTAMP}-activation-report.json"
    report_path.write_text(json.dumps(activation_report, indent=2), encoding="utf-8")

    print("\n" + "=" * 70)
    print(json.dumps(activation_report, indent=2))
    print("=" * 70)
    print(f"\nEvidence report: {report_path}")
    return 0 if fail_count == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
