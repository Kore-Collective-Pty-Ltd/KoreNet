#!/usr/bin/env python3
"""RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001 retry - idempotent, skips prior vault transfer-usdt."""
import base64
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone

import requests

CORRELATION_ID = "SOV-USDT-DB-ULL-KRAKEN-20260521-RETRY"
PRIOR_CORRELATION_ID = "SOV-USDT-DB-ULL-KRAKEN-20260521"
RUNBOOK_ID = "RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001"
BASE = os.getenv("KORENET_API_URL", "http://127.0.0.1:18080")
EVIDENCE_DIR = os.path.dirname(os.path.abspath(__file__))
PAYMENT_ID = f"{RUNBOOK_ID}-{CORRELATION_ID}"
KORE_ID = "KORE-TXN-SOVUSDTDBULLRETRY"
KRAKEN_DEPOSIT = "0x365a49ce18f1aea1e883c8b50695589211055787"
SOURCE_VAULT = "KORE-USDT-VAULT-20B-DEUTSCHE"
PRIOR_VAULT_TRANSFERS = ["TX-202605210445242278", "TX-202605210446005152"]
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"


def load_lick_key():
    key = os.getenv("KORE_LICK_HMAC_KEY")
    if key:
        return key
    for ns in ("default", "korenet"):
        try:
            raw = subprocess.check_output(
                ["kubectl", "get", "secret", "korenet-secrets", "-n", ns, "-o", "json"],
                text=True,
                stderr=subprocess.DEVNULL,
            )
        except subprocess.CalledProcessError:
            continue
        data = json.loads(raw).get("data", {})
        for name in ("KORE_LICK_HMAC_KEY", "UNIVERSAL_LICK_HMAC_KEY", "korevault-hmac-key"):
            if name in data:
                return base64.b64decode(data[name]).decode("utf-8")
    raise RuntimeError("LICK key not found in korenet-secrets")


def sign_body(body_str: str, ts: int) -> str:
    key_raw = load_lick_key()
    try:
        key = base64.b64decode(key_raw)
    except Exception:
        key = key_raw.encode("utf-8")
    canonical = body_str.strip() if body_str else ""
    try:
        if canonical:
            obj = json.loads(canonical)
            canonical = json.dumps(obj, separators=(",", ":"))
    except json.JSONDecodeError:
        pass
    msg = f"{canonical}\n{ts}".encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def headers_for(body_obj=None):
    ts = int(time.time())
    body_str = json.dumps(body_obj, separators=(",", ":")) if body_obj else ""
    sig = sign_body(body_str, ts)
    h = {
        "Content-Type": "application/json",
        "x-lick-ts": str(ts),
        "x-lick-sig": sig,
        "x-lick-variant": "omegaCelestial",
        "x-korenet-version": "7.7.7",
    }
    token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h, body_str


def call(method, path, body_obj=None):
    url = f"{BASE}{path}"
    h, body_str = headers_for(body_obj)
    if method == "GET":
        r = requests.get(url, headers=h, timeout=120)
    else:
        r = requests.post(url, headers=h, data=body_str or None, timeout=120)
    redacted = {"path": path, "method": method, "status": r.status_code}
    try:
        redacted["body"] = r.json()
    except Exception:
        redacted["body"] = (r.text or "")[:800]
    return redacted


def evidence_paths_ok():
    root = os.path.abspath(os.path.join(EVIDENCE_DIR, "..", ".."))
    paths = {
        "boardSignoff": os.path.join(
            root, "full_bank_onboarding", "board_signoffs", "deutsche-bank-SOV-RESUME-ALL-20260521.json"
        ),
        "globalActivation": os.path.join(
            root, "global_activations", "global-SOV-RESUME-ALL-20260521.json"
        ),
    }
    return {k: os.path.isfile(v) for k, v in paths.items()}


def main():
    phases = {}
    phases["phase1_evidence"] = {"paths": evidence_paths_ok(), "ok": all(evidence_paths_ok().values())}

    phases["phase2_ull_health"] = call("GET", "/api/v1/universal-ledger/blockchain-bridge/health")
    phases["phase2_ull_readiness"] = call("GET", "/api/v1/universal-ledger/blockchain-bridge/readiness")

    phases["phase3_vault_balance"] = call("GET", f"/api/vault/{SOURCE_VAULT}/aggregated-balance")
    phases["phase3_paired_balances"] = call("GET", f"/api/vault/{SOURCE_VAULT}/paired-wallet-balances")

    phases["phase4_kraken_before"] = call("GET", "/api/v1/exchange/kraken/balance")

    bridge_body = {
        "correlationId": CORRELATION_ID,
        "vaultId": SOURCE_VAULT,
        "koreId": KORE_ID,
        "ledgerId": "ULL",
        "chainId": "ethereum-mainnet",
        "paymentId": PAYMENT_ID,
    }
    phases["phase5_seed_shadow"] = call(
        "POST", "/api/v1/universal-ledger/blockchain-bridge/seed-shadow", bridge_body
    )

    phases["phase7_vault_draw"] = {
        "path": f"/api/vault/{SOURCE_VAULT}/transfer-usdt",
        "method": "POST",
        "status": 0,
        "body": {
            "skipped": True,
            "reason": "idempotent retry - prior vault transfers already completed",
            "priorTransferIds": PRIOR_VAULT_TRANSFERS,
            "priorCorrelationId": PRIOR_CORRELATION_ID,
        },
    }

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

    if phases["phase9_liquidity_bridge"]["status"] >= 500:
        phases["phase9_crypto_transfer_legacy"] = call(
            "POST",
            "/api/transfer/crypto-transfer-legacy",
            {
                "Amount": 10000,
                "Currency": "USDT",
                "Network": "ERC20",
                "ToAddress": KRAKEN_DEPOSIT,
                "ApprovedExecution": True,
                "Signers": ["bryan-maiden", "general-benjii"],
            },
        )

    time.sleep(3)
    phases["phase10_kraken_after"] = call("GET", "/api/v1/exchange/kraken/balance")

    ull_body = phases["phase8_ull_run_all"].get("body", {})
    ull_ok = phases["phase8_ull_run_all"]["status"] == 200 and (
        ull_body.get("success") or ull_body.get("status") == "RUN_ALL_COMPLETE"
    )
    lb_ok = phases["phase9_liquidity_bridge"]["status"] == 200
    kraken_before = phases["phase4_kraken_before"].get("body", {}).get("balances", {})
    kraken_after = phases["phase10_kraken_after"].get("body", {}).get("balances", {})
    execution_complete = ull_ok and lb_ok

    def safe_body(phase):
        body = phase.get("body")
        return body if isinstance(body, dict) else {}

    summary = {
        "correlationId": CORRELATION_ID,
        "priorCorrelationId": PRIOR_CORRELATION_ID,
        "runbookId": RUNBOOK_ID,
        "confirmationPhrase": CONFIRMATION,
        "paymentId": PAYMENT_ID,
        "koreId": KORE_ID,
        "executedAt": datetime.now(timezone.utc).isoformat(),
        "priorVaultTransfers": PRIOR_VAULT_TRANSFERS,
        "vaultDrawSkipped": True,
        "phases": phases,
        "ullAnchorHash": ull_body.get("anchorHash"),
        "ullAnchorTxId": ull_body.get("anchorTxId"),
        "liquidityBridgeTransferId": safe_body(phases.get("phase9_liquidity_bridge", {})).get("transferId"),
        "liquidityBridgeBlockchainTxId": safe_body(phases.get("phase9_liquidity_bridge", {})).get("blockchainTxId"),
        "liquidityBridgeError": safe_body(phases.get("phase9_liquidity_bridge", {})).get("error"),
        "krakenBefore": kraken_before,
        "krakenAfter": kraken_after,
        "krakenCreditVerified": bool(kraken_after) and kraken_after != kraken_before,
        "execution_complete": execution_complete,
        "execution_status": "complete" if execution_complete else "failed",
    }

    out = os.path.join(EVIDENCE_DIR, "execution-summary.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(json.dumps({
        "execution_status": summary["execution_status"],
        "phases": {
            k: {"status": v.get("status", "n/a"), "ok": v.get("status", 0) == 200 or v.get("ok")}
            for k, v in phases.items()
        },
    }, indent=2))
    return 0 if execution_complete else 1


if __name__ == "__main__":
    sys.exit(main())
