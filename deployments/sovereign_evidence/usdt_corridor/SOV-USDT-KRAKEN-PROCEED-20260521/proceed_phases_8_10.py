#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RB-DEUTSCHE-USDT10K proceed - phases 8-10 only, NO transfer-usdt."""
import json
import os
import sys
from datetime import datetime, timezone

import requests

CORRELATION_ID = "SOV-USDT-KRAKEN-PROCEED-20260521"
PRIOR_CORRELATION_IDS = [
    "SOV-USDT-KRAKEN-RUN-20260521",
    "SOV-USDT-DB-ULL-KRAKEN-20260521",
    "SOV-USDT-DB-ULL-KRAKEN-20260521-RETRY",
    "SOV-USDT-KRAKEN-FINAL-20260521",
]
RUNBOOK_ID = "RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001"
BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
EVIDENCE_DIR = os.path.dirname(os.path.abspath(__file__))
PAYMENT_ID = f"{RUNBOOK_ID}-{CORRELATION_ID}"
KORE_ID = "KORE-TXN-SOVUSDTKRAKENRUN"
KRAKEN_DEPOSIT = "0x365a49ce18f1aea1e883c8b50695589211055787"
SOURCE_VAULT = "KORE-USDT-VAULT-20B-DEUTSCHE"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

sys.path.insert(0, os.path.join(EVIDENCE_DIR, "..", "SOV-USDT-KRAKEN-RUN-20260521"))
import execute_run as er

er.CORRELATION_ID = CORRELATION_ID
er.BASE = BASE
call = er.call
etherscan_usdt_balance = er.etherscan_usdt_balance
phase_ok = er.phase_ok


def main():
    bridge_body = {
        "correlationId": CORRELATION_ID,
        "vaultId": SOURCE_VAULT,
        "koreId": KORE_ID,
        "ledgerId": "ULL",
        "chainId": "ethereum-mainnet",
        "paymentId": PAYMENT_ID,
    }
    phases = {}

    ull_phases = {}
    for name, path in [
        ("anchor", "/api/v1/universal-ledger/blockchain-bridge/anchor"),
        ("sync", "/api/v1/universal-ledger/blockchain-bridge/sync"),
        ("bridge", "/api/v1/universal-ledger/blockchain-bridge/bridge"),
        ("reconcile", "/api/v1/universal-ledger/blockchain-bridge/reconcile"),
        ("broadcast", "/api/v1/universal-ledger/blockchain-bridge/broadcast"),
    ]:
        ull_phases[name] = call("POST", path, bridge_body)
    phases["phase8_ull_phased"] = ull_phases

    phases["phase8_ull_run_all"] = call(
        "POST", "/api/v1/universal-ledger/blockchain-bridge/run-all", bridge_body
    )

    lb_body = {
        "SourceBridge": "vale",
        "Currency": "USDT",
        "Network": "ERC20",
        "Amount": 10000,
        "ToAddress": KRAKEN_DEPOSIT,
        "ApprovedExecution": True,
        "Signers": ["bryan-maiden", "general-benjii"],
    }
    phases["phase9_liquidity_bridge"] = call(
        "POST", "/api/transfer/liquidity-bridge-crypto-transfer", lb_body
    )

    phases["phase10_kraken_after"] = call("GET", "/api/v1/exchange/kraken/balance")
    phases["phase10_kraken_cross_sync"] = call(
        "POST",
        "/api/v1/exchange/kraken/cross-integration/sync",
        {"correlationId": CORRELATION_ID},
    )

    on_chain = etherscan_usdt_balance(KRAKEN_DEPOSIT)
    phases["phase11_onchain_kraken_deposit"] = {
        "status": 200 if on_chain.get("ok") else 502,
        "body": on_chain,
    }

    def body_dict(key):
        b = phases.get(key, {}).get("body")
        return b if isinstance(b, dict) else {}

    ull_sync_ok = phase_ok(ull_phases.get("sync", {}))
    ull_reconcile_ok = phase_ok(ull_phases.get("reconcile", {}))
    ull_run_all_ok = phase_ok(phases["phase8_ull_run_all"])
    ull_ok = ull_sync_ok and (ull_reconcile_ok or ull_run_all_ok)

    lb_phase = phases["phase9_liquidity_bridge"]
    lb_body9 = body_dict("phase9_liquidity_bridge")
    lb_err = (lb_body9.get("error") or "") if isinstance(lb_body9, dict) else ""
    placeholder_resolved = "${ETHEREUM_PRIVATE_KEY}" not in str(lb_err)
    lb_ok = lb_phase.get("status") == 200 and lb_body9.get("success")

    kraken_after = body_dict("phase10_kraken_after").get("balances", {})
    on_chain_usdt = on_chain.get("balanceUsdt", 0) if on_chain.get("ok") else 0
    on_chain_confirmed = on_chain_usdt >= 10000

    execution_complete = ull_ok and lb_ok and (on_chain_confirmed or bool(kraken_after))

    summary = {
        "correlationId": CORRELATION_ID,
        "priorCorrelationIds": PRIOR_CORRELATION_IDS,
        "runbookId": RUNBOOK_ID,
        "confirmationPhrase": CONFIRMATION,
        "paymentId": PAYMENT_ID,
        "koreId": KORE_ID,
        "executedAt": datetime.now(timezone.utc).isoformat(),
        "krakenDepositAddress": KRAKEN_DEPOSIT,
        "vaultDrawSkipped": True,
        "transferUsdtSkipped": True,
        "phases": phases,
        "ullSyncOk": ull_sync_ok,
        "ullReconcileOk": ull_reconcile_ok,
        "ullRunAllOk": ull_run_all_ok,
        "web3PlaceholderResolved": placeholder_resolved,
        "liquidityBridgeTransferId": lb_body9.get("transferId"),
        "liquidityBridgeBlockchainTxId": lb_body9.get("blockchainTxId"),
        "liquidityBridgeError": lb_body9.get("error"),
        "krakenAfter": kraken_after,
        "onChainKrakenDepositUsdt": on_chain_usdt,
        "onChainKrakenDepositConfirmed": on_chain_confirmed,
        "execution_complete": execution_complete,
        "execution_status": "complete" if execution_complete else "failed",
        "apiBase": BASE,
    }

    with open(os.path.join(EVIDENCE_DIR, "execution-summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    if execution_complete:
        with open(os.path.join(EVIDENCE_DIR, "execution_complete.json"), "w", encoding="utf-8") as f:
            json.dump(
                {
                    "correlationId": CORRELATION_ID,
                    "runbookId": RUNBOOK_ID,
                    "completedAt": summary["executedAt"],
                    "transferId": summary["liquidityBridgeTransferId"],
                    "blockchainTxId": summary["liquidityBridgeBlockchainTxId"],
                },
                f,
                indent=2,
            )

    print(json.dumps(summary, indent=2)[:12000])
    return 0 if execution_complete else 1


if __name__ == "__main__":
    sys.exit(main())
