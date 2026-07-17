#!/usr/bin/env python3
"""
Parallel per-bank sovereign orchestration for all CoreLedger-configured institutions.

Loads unique SwiftCode/Bank from KoreNet.API/appsettings.json CoreLedger:Accounts,
probes open-banking institution accounts, runs sovereign pipeline + enhanced
orchestration per bank concurrently. Fail-closed: records real HTTP status codes only.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from run_sovereign_stack_global_activations import (  # noqa: E402
    API_BASE,
    EVIDENCE_ROOT,
    _advance_orchestration,
    _headers,
    _jwt_token,
    _req,
    _vault_id,
)
from korenet_lick_client import load_dotenv as _load_dotenv  # noqa: E402
from korenet_lick_client import try_load_production_lick_key  # noqa: E402

APPSETTINGS = REPO_ROOT / "KoreNet.API" / "appsettings.json"
CONFIG_BANKS = REPO_ROOT / "config" / "banks"


def _normalize_swift(swift: str) -> str:
    s = (swift or "").upper().strip()
    if len(s) > 8:
        return s[:8]
    return s


def _load_coreledger_banks() -> List[Dict[str, Any]]:
    data = json.loads(APPSETTINGS.read_text(encoding="utf-8"))
    accounts = data.get("CoreLedger", {}).get("Accounts") or []
    by_swift: Dict[str, Dict[str, Any]] = {}
    for acct in accounts:
        raw = (acct.get("SwiftCode") or "").upper().strip()
        if not raw:
            continue
        swift = _normalize_swift(raw)
        entry = by_swift.setdefault(
            swift,
            {
                "swift": swift,
                "swiftVariants": [],
                "bank": acct.get("Bank") or "",
                "accounts": [],
                "currencies": set(),
                "source": "CoreLedger",
            },
        )
        if raw not in entry["swiftVariants"]:
            entry["swiftVariants"].append(raw)
        if not entry["bank"] and acct.get("Bank"):
            entry["bank"] = acct["Bank"]
        entry["accounts"].append(
            {
                "accountNumber": acct.get("AccountNumber"),
                "accountId": acct.get("AccountId"),
                "currency": acct.get("Currency"),
            }
        )
        if acct.get("Currency"):
            entry["currencies"].add(acct["Currency"])
    for e in by_swift.values():
        e["currencies"] = sorted(e["currencies"])
    return sorted(by_swift.values(), key=lambda x: x["swift"])


def _load_config_bank_names() -> Dict[str, str]:
    names: Dict[str, str] = {}
    for cfg in CONFIG_BANKS.glob("*.yaml"):
        if cfg.name.startswith("_"):
            continue
        with cfg.open(encoding="utf-8") as f:
            doc = yaml.safe_load(f) or {}
        swift = _normalize_swift(str(doc.get("swiftCode") or ""))
        if swift:
            names[swift] = str(doc.get("name") or doc.get("bankName") or cfg.stem)
    return names


def _orchestrate_bank(
    bank: Dict[str, Any],
    headers: Dict[str, str],
    correlation_id: str,
) -> Dict[str, Any]:
    swift = bank["swift"]
    app_id = f"BANK-ONBOARD-{swift}"
    primary_account = (bank["accounts"][0].get("accountNumber") if bank["accounts"] else "") or ""
    currency = (bank["currencies"][0] if bank["currencies"] else "USD")
    vault_id = _vault_id(swift)
    entity_id = vault_id or f"BANK-{swift}"
    uetr = f"GLOBAL-BANKS-{correlation_id}-{swift}"

    result: Dict[str, Any] = {
        "swift": swift,
        "swiftVariants": bank.get("swiftVariants", []),
        "bank": bank.get("bank"),
        "accountCount": len(bank.get("accounts", [])),
        "primaryAccount": primary_account,
        "correlationId": f"{correlation_id}:{swift}",
        "applicationId": app_id,
        "steps": {},
        "httpStatuses": {},
        "ok": False,
    }

    ob = _req("GET", f"/api/v1/open-banking/institution/{swift}/accounts", headers)
    result["steps"]["openBankingAccounts"] = ob
    result["httpStatuses"]["openBankingAccounts"] = ob.get("status_code")

    pipeline = _req(
        "POST",
        "/api/v1/sovereign/pipeline/account-orchestrator",
        headers,
        {
            "correlationId": correlation_id,
            "swiftCode": swift,
            "accountNumber": primary_account,
            "sovereignOverride": True,
        },
    )
    result["steps"]["sovereignPipelineAccountOrchestrator"] = pipeline
    result["httpStatuses"]["sovereignPipelineAccountOrchestrator"] = pipeline.get("status_code")

    stack_body = {
        "correlationId": correlation_id,
        "entityId": entity_id,
        "koreId": vault_id,
        "uetr": uetr,
        "kipSessionId": f"KIP-{swift}-{correlation_id[:12]}",
        "applicationId": app_id,
        "bankApplicationId": app_id,
        "swiftCode": swift,
    }
    stack = _req("POST", "/api/v1/sovereign/stack/orchestrate-all", headers, stack_body)
    result["steps"]["sovereignStackOrchestrateAll"] = stack
    result["httpStatuses"]["sovereignStackOrchestrateAll"] = stack.get("status_code")

    core_orch = _req(
        "POST",
        "/api/coreledger/orchestrator/execute",
        headers,
        {"swiftCode": swift, "correlationId": correlation_id, "service": "CoreLedgerAccounts"},
    )
    if not core_orch.get("ok") and core_orch.get("status_code") in (404, 405):
        core_orch = _req(
            "POST",
            "/orchestrator/execute",
            headers,
            {"swiftCode": swift, "correlationId": correlation_id},
        )
    result["steps"]["coreLedgerOrchestratorExecute"] = core_orch
    result["httpStatuses"]["coreLedgerOrchestratorExecute"] = core_orch.get("status_code")

    bridge = _req(
        "POST",
        "/api/v1/BankBridge/sovereign-stack/full-retrieve",
        headers,
        {
            "koreId": vault_id,
            "uetr": uetr,
            "amount": 0,
            "currency": currency,
        },
    )
    result["steps"]["bankBridgeFullRetrieve"] = bridge
    result["httpStatuses"]["bankBridgeFullRetrieve"] = bridge.get("status_code")

    try:
        result["steps"]["enhancedOrchestration"] = _advance_orchestration(app_id, headers)
        final = (result["steps"]["enhancedOrchestration"].get("finalStatus") or {})
        result["httpStatuses"]["enhancedOrchestrationFinal"] = final.get("status_code")
    except Exception as exc:
        result["steps"]["enhancedOrchestration"] = {"ok": False, "error": str(exc)}
        result["httpStatuses"]["enhancedOrchestrationFinal"] = None

    critical = [
        "openBankingAccounts",
        "sovereignPipelineAccountOrchestrator",
        "sovereignStackOrchestrateAll",
    ]
    result["ok"] = all(
        result["httpStatuses"].get(k) is not None
        and 200 <= int(result["httpStatuses"][k]) < 300
        for k in critical
        if result["httpStatuses"].get(k) is not None
    ) and any(
        result["httpStatuses"].get(k) is not None and 200 <= int(result["httpStatuses"][k]) < 300
        for k in critical
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Parallel global bank sovereign orchestration")
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--workers", type=int, default=int(os.getenv("GLOBAL_BANKS_PARALLEL_WORKERS", "12")))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    _load_dotenv()
    try_load_production_lick_key()

    correlation_id = args.correlation_id or f"GLOBAL-BANKS-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    banks = _load_coreledger_banks()
    config_names = _load_config_bank_names()
    for b in banks:
        if not b.get("bank") and b["swift"] in config_names:
            b["bank"] = config_names[b["swift"]]

    if args.dry_run:
        print(json.dumps({"correlationId": correlation_id, "bankCount": len(banks), "banks": banks}, indent=2))
        return 0

    token = _jwt_token()
    headers = _headers(correlation_id, token)

    results: List[Dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {pool.submit(_orchestrate_bank, b, headers, correlation_id): b for b in banks}
        for fut in as_completed(futures):
            results.append(fut.result())

    results.sort(key=lambda r: r["swift"])
    ok_count = sum(1 for r in results if r.get("ok"))
    report = {
        "correlationId": correlation_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE,
        "sovereignOverrideEnv": {
            "KORENET_SOVEREIGN_STACK_OVERRIDE": os.getenv("KORENET_SOVEREIGN_STACK_OVERRIDE"),
            "KORENET_QUANTUM_SOVEREIGN_OVERRIDE": os.getenv("KORENET_QUANTUM_SOVEREIGN_OVERRIDE"),
            "LIVE_SOVEREIGN_STACK_API": os.getenv("LIVE_SOVEREIGN_STACK_API"),
        },
        "bankCount": len(banks),
        "banksProcessed": len(results),
        "banksOk": ok_count,
        "banksFailed": len(results) - ok_count,
        "perBank": results,
    }

    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    out_path = EVIDENCE_ROOT / f"global-banks-parallel-{correlation_id}.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    summary = {
        "correlationId": correlation_id,
        "evidence": str(out_path),
        "banksProcessed": len(results),
        "banksOk": ok_count,
        "banksFailed": len(results) - ok_count,
        "perBankStatus": {r["swift"]: r["httpStatuses"] for r in results},
    }
    print(json.dumps(summary, indent=2))
    return 0 if ok_count == len(results) and results else 2


if __name__ == "__main__":
    raise SystemExit(main())
