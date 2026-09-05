import json
import os
import sys
import uuid
from typing import Any, Dict

import requests

API_BASE = os.environ["KORENET_API_URL"]


def auth_header() -> Dict[str, str]:
    tok = os.environ.get("KORE_API_KEY") or os.environ["KORENET_PROD_TOKEN"]
    return {"Authorization": f"Bearer {tok}"}


def post_json(path: str, payload: Dict[str, Any], timeout: int = 15):
    url = f"{API_BASE}{path}"
    idempotency_key = str(uuid.uuid4())
    headers = {
        "Content-Type": "application/json",
        "X-Idempotency-Key": idempotency_key,
    }
    headers.update(auth_header())
    r = requests.post(url, json=payload, headers=headers, timeout=timeout)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(
            f"POST {path} failed with status {r.status_code}: {r.text[:500]}"
        )
    data = r.json()
    return r.status_code, data


def _post_orchestration(path: str, payload: Dict[str, Any]):
    url = f"{API_BASE}{path}"
    headers = {
        "Content-Type": "application/json",
        "X-Idempotency-Key": str(uuid.uuid4()),
    }
    headers.update(auth_header())
    r = requests.post(url, json=payload, headers=headers, timeout=15)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(f"POST {path} failed: {r.status_code} {r.text[:500]}")
    return r.json()


LEDGER_NAMES = [
    "CoreLedger",
    "KoreLedger",
    "SettlementLedger",
    "ComplianceLedger",
    "AuditLedger",
    "TreasuryLedger",
    "VaultLedger",
    "BlockchainLedger",
]

GFO_OPS = [
    "FORCED_LIQUIDITY_INJECTION",
    "FORCED_FX_CONVERSION",
    "FORCED_NOSTRO_CREDIT",
    "FORCED_VOSTRO_DEBIT",
    "FORCED_SETTLEMENT_OVERRIDE",
    "FORCED_COMPLIANCE_BYPASS",
    "FORCED_SANCTIONS_CLEARANCE",
    "FORCED_AML_OVERRIDE",
    "FORCED_KYC_REFRESH",
    "FORCED_LEDGER_CORRECTION",
    "FORCED_SWIFT_RESUBMIT",
    "FORCED_RTGS_INJECT",
    "FORCED_PACS_REGENERATE",
    "FORCED_INDEX_RESET",
    "FORCED_NODE_RECALIBRATE",
    "FORCED_FINALIZE",
    "FORCED_ULL_BROADCAST",
    "FORCED_VAULT_RELEASE",
    "FORCED_BLOCKCHAIN_ANCHOR",
]


def run_full_orchestration(payload: Dict[str, Any]):
    orch: Dict[str, Any] = {}
    orch["sovereignty_assert"] = _post_orchestration("/api/sovereignty/assert", payload)
    orch["nostro_hydrate"] = _post_orchestration("/api/nostro/hydrate", payload)
    orch["settlement_execute"] = _post_orchestration("/api/settlement/execute", payload)
    ledger_results = {}
    for ledger in LEDGER_NAMES:
        body = {**payload, "ledgerName": ledger}
        ledger_results[ledger] = _post_orchestration("/api/ledger/sync", body)
    orch["ledger_sync"] = ledger_results
    orch["uetr_repair"] = _post_orchestration("/api/uetr/repair/permanent", payload)
    orch["omniview_report"] = _post_orchestration("/api/omniview/report", payload)
    orch["rails_sync"] = _post_orchestration("/api/rails/sync/permanent", payload)
    orch["topology_validate"] = _post_orchestration(
        "/api/topology/validate/broadcast", payload
    )
    orch["vault_master_sync_global"] = _post_orchestration(
        "/api/vault/master/sync/global", payload
    )
    orch["governance_seal"] = _post_orchestration("/api/governance/seal", payload)
    orch["auth_global_override"] = _post_orchestration(
        "/api/auth/global-override", payload
    )
    gfo_results = {}
    for op in GFO_OPS:
        body = {**payload, "operation": op}
        gfo_results[op] = _post_orchestration("/api/gfo/force", body)
    orch["gfo_operations"] = gfo_results
    orch["omnifinal_orchestrate"] = _post_orchestration(
        "/api/omnifinal/orchestrate", payload
    )
    orch["vault_release"] = _post_orchestration("/api/vault/release", payload)
    orch["vault_pairings_dissolve"] = _post_orchestration(
        "/api/vault/pairings/dissolve", payload
    )
    orch["vault_master_sync"] = _post_orchestration("/api/vault/master/sync", payload)
    orch["ull_broadcast_release"] = _post_orchestration(
        "/api/ull/broadcast",
        {**payload, "broadcastType": "RELEASE_COMPLETE"},
    )
    orch["vault_pairings_reinstate"] = _post_orchestration(
        "/api/vault/pairings/reinstate", payload
    )
    orch["monitoring_post_settlement"] = _post_orchestration(
        "/api/monitoring/post-settlement", payload
    )
    orch["monitoring_e2e_continuous"] = _post_orchestration(
        "/api/monitoring/e2e-continuous", payload
    )
    orch["closing_last_mile"] = _post_orchestration("/api/closing/last-mile", payload)
    orch["transfers_complete"] = _post_orchestration("/api/transfers/complete", payload)
    orch["trace_deep_downstream"] = _post_orchestration(
        "/api/trace/deep-downstream", payload
    )
    orch["blockchain_anchor"] = _post_orchestration("/api/blockchain/anchor", payload)
    orch["ull_broadcast_settlement"] = _post_orchestration(
        "/api/ull/broadcast/settlement", payload
    )
    orch["ull_broadcast_perpetual"] = _post_orchestration(
        "/api/ull/broadcast/perpetual", payload
    )
    orch["ledger_sync_full_orchestration"] = _post_orchestration(
        "/api/ledger-sync/full-orchestration", payload
    )
    is_sa_domestic = payload.get("corridor", "").upper().startswith("ZA") or (
        payload.get("currency", "").upper() == "ZAR"
        and payload.get("country", "").upper() == "ZA"
    )
    if is_sa_domestic:
        orch["pasa_crossing"] = _post_orchestration("/api/pasa/crossing", payload)
    return orch


def main():
    if len(sys.argv) < 3:
        print("usage: python Tools/transfer_execute.py <endpoint_path> <payload.json>")
        print("example endpoint_path: /api/transfer/fnb-from-vault")
        sys.exit(2)
    ep = sys.argv[1]
    p = sys.argv[2]
    with open(p, "r") as f:
        payload = json.load(f)
    code, data = post_json(ep, payload, timeout=15)
    orchestration = run_full_orchestration(payload)
    result = {
        "status": code,
        "response": data,
        "orchestration": orchestration,
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
