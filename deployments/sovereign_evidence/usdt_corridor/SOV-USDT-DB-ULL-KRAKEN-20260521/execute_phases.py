#!/usr/bin/env python3
"""Execute remaining RB-DEUTSCHE-USDT10K phases with LICK auth. No secrets in stdout."""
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

CORRELATION_ID = "SOV-USDT-DB-ULL-KRAKEN-20260521"
RUNBOOK_ID = "RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001"
BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
EVIDENCE_DIR = os.path.dirname(os.path.abspath(__file__))
PAYMENT_ID = f"{RUNBOOK_ID}-{CORRELATION_ID}"
KORE_ID = "KORE-TXN-SOVUSDTDBULLKRAK"
KRAKEN_DEPOSIT = "0x365a49ce18f1aea1e883c8b50695589211055787"


def load_lick_key():
    key = os.getenv("KORE_LICK_HMAC_KEY")
    if key:
        return key
    raw = subprocess.check_output(
        ["kubectl", "get", "secret", "korenet-secrets", "-n", "korenet", "-o", "json"],
        text=True,
    )
    data = json.loads(raw)["data"]
    for name in ("KORE_LICK_HMAC_KEY", "UNIVERSAL_LICK_HMAC_KEY", "korevault-hmac-key"):
        if name in data:
            return base64.b64decode(data[name]).decode("utf-8")
    raise RuntimeError("LICK key not found")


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


def headers_for(body_obj=None, method="GET"):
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
    h, body_str = headers_for(body_obj, method)
    if method == "GET":
        r = requests.get(url, headers=h, timeout=120)
    else:
        r = requests.post(url, headers=h, data=body_str or None, timeout=120)
    redacted = {"path": path, "method": method, "status": r.status_code}
    try:
        redacted["body"] = r.json()
    except Exception:
        redacted["body"] = (r.text or "")[:500]
    return redacted


def main():
    phases = {}
    phases["kraken_before"] = call("GET", "/api/v1/exchange/kraken/balance")
    phases["vault_balance"] = call("GET", "/api/vault/KORE-USDT-VAULT-20B-DEUTSCHE/aggregated-balance")
    phases["seed_shadow"] = call(
        "POST",
        "/api/v1/universal-ledger/blockchain-bridge/seed-shadow",
        {
            "correlationId": CORRELATION_ID,
            "vaultId": "KORE-USDT-VAULT-20B-DEUTSCHE",
            "koreId": KORE_ID,
            "paymentId": PAYMENT_ID,
        },
    )
    phases["ull_run_all"] = call(
        "POST",
        "/api/v1/universal-ledger/blockchain-bridge/run-all",
        {
            "correlationId": CORRELATION_ID,
            "vaultId": "KORE-USDT-VAULT-20B-DEUTSCHE",
            "koreId": KORE_ID,
            "ledgerId": "ULL",
            "chainId": "ethereum-mainnet",
            "paymentId": PAYMENT_ID,
        },
    )
    phases["liquidity_bridge"] = call(
        "POST",
        "/api/transfer/liquidity-bridge-crypto-transfer",
        {
            "SourceBridge": "vale",
            "Currency": "USDT",
            "Network": "ERC20",
            "Amount": 10000,
            "ToAddress": KRAKEN_DEPOSIT,
            "ApprovedExecution": True,
            "Signers": ["bryan-maiden", "general-benjii"],
        },
    )
    time.sleep(3)
    phases["kraken_after"] = call("GET", "/api/v1/exchange/kraken/balance")

    summary = {
        "correlationId": CORRELATION_ID,
        "runbookId": RUNBOOK_ID,
        "paymentId": PAYMENT_ID,
        "koreId": KORE_ID,
        "executedAt": datetime.now(timezone.utc).isoformat(),
        "phases": phases,
        "priorVaultTransfers": ["TX-202605210445242278", "TX-202605210446005152"],
    }
    out = os.path.join(EVIDENCE_DIR, "execution-summary-final.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps({k: {"status": v["status"], "ok": 200 <= v["status"] < 300} for k, v in phases.items()}))


if __name__ == "__main__":
    main()
