#!/usr/bin/env python3
"""
RB-OMEGA777-KEYGEN-001 — keygen for OMEGA777-RAND-USDT-500M master vault.

Generates the secp256k1 keypair for the OMEGA777 Rand-USDT custody vault
(500M USDT declared across ETH/BSC/KoreChain) and pushes private material
to koreconfigsa Key Vault — same custody policy as genesis signers. The
private key is never printed and never touches the repository; if the
Key Vault push fails the script fails closed (no local fallback).

One EVM key serves ethereum-mainnet, bsc-mainnet and korechain 7777/7770
(same address derivation). Tron leg pending separate TRC20 keygen.

Modes:
  DRY_RUN=true (default) — ephemeral key, binding proposal, discards material.
  DRY_RUN=false --execute — pushes secret to Key Vault, writes evidence.
    Requires CONFIRM_KORESAFE_KEYGEN=YES.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from eth_account import Account

REPO = Path(__file__).resolve().parent.parent
EVIDENCE_DIR = Path(os.environ.get(
    "KORENET_SOVEREIGN_EVIDENCE_DIR",
    REPO / "deployments" / "sovereign_evidence"))

WALLET_ID = "OMEGA777-RAND-USDT-500M"
VAULT_NAME = "koreconfigsa"


def push_secret(name: str, value: str) -> bool:
    vault = os.environ.get("KORESAFE_VAULT_URL") or os.environ.get(
        "KORECHAIN_SIGNER_VAULT_URL") or f"https://{VAULT_NAME}.vault.azure.net"
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient
        client = SecretClient(vault_url=vault, credential=DefaultAzureCredential())
        client.set_secret(name, value)
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[fail] keyvault push {name}: {exc}", file=sys.stderr)
        return False


def main() -> int:
    execute = os.environ.get("DRY_RUN", "true").lower() == "false" and "--execute" in sys.argv
    if execute and os.environ.get("CONFIRM_KORESAFE_KEYGEN") != "YES":
        print(json.dumps({"status": "REFUSED",
                          "reason": "execute requires CONFIRM_KORESAFE_KEYGEN=YES"}))
        return 2

    acct = Account.create()  # secp256k1 — ETH + BSC + KoreChain share the key
    bindings = {
        "walletId": WALLET_ID,
        "generatedUtc": datetime.now(timezone.utc).isoformat(),
        "keyCustody": f"{VAULT_NAME} Key Vault secrets (genesis-signer policy)",
        "addresses": {
            "ethereum": {"address": acct.address, "asset": "USDT/ERC20",
                         "kvSecret": f"{WALLET_ID}-evm"},
            "bsc": {"address": acct.address, "asset": "USDT/BEP20",
                    "kvSecret": f"{WALLET_ID}-evm"},
            "korechain-mainnet-7777": {"address": acct.address,
                                       "asset": "USDT + KUSDv2/native",
                                       "kvSecret": f"{WALLET_ID}-evm"},
            "korechain-testnet-7770": {"address": acct.address,
                                       "asset": "KUSDv2/native",
                                       "kvSecret": f"{WALLET_ID}-evm"},
        },
        "status": "BINDING-PROPOSAL — requires owner seal to activate",
    }

    if execute:
        ok = push_secret(f"{WALLET_ID}-evm", acct.key.hex())
        pushed = {"evm": "PUSHED" if ok else "FAILED"}
        if not ok:
            bindings["status"] = "REFUSED — key push failed; proposal not sealed"
    else:
        pushed = {"evm": "DRY-RUN ephemeral — discarded"}

    receipt = {
        "runbook": "RB-OMEGA777-KEYGEN-001",
        "mode": "EXECUTE" if execute else "DRY_RUN",
        "keyPush": pushed,
        "bindings": bindings,
    }
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    out = EVIDENCE_DIR / f"omega777-rand-usdt-keygen-{'exec' if execute else 'dryrun'}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    out.write_text(json.dumps(receipt, indent=1))
    print(json.dumps(receipt, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
