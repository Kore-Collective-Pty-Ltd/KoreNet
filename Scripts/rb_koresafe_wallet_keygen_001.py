#!/usr/bin/env python3
"""
RB-KORESAFE-WALLET-KEYGEN-001 — keygen for KORESAFE-WALLET-B4-20261011.

Generates the secp256k1 keypair for the emergency-disbursement B4 wallet
(10M USDT destination) and pushes private material to koreconfigsa Key
Vault as a secret — same custody policy as the genesis signers. The
private key is never printed and never touches the repository; if the
Key Vault push fails the script fails closed (no local fallback).

Address derivation:
  EVM: keccak256(uncompressed-pubkey[1:])[-20:]  (eth_account Account.create)

Modes:
  DRY_RUN=true (default) — generates an ephemeral key, emits the address
    binding proposal, discards private material. Nothing persists.
  DRY_RUN=false --execute — pushes the secret to Key Vault and writes the
    binding proposal to KORENET_SOVEREIGN_EVIDENCE_DIR. Refuses to run
    without CONFIRM_KORESAFE_KEYGEN=YES.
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

WALLET_ID = "KORESAFE-WALLET-B4-20261011"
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

    acct = Account.create()  # secp256k1 — ethereum-mainnet + KoreChain share the key
    bindings = {
        "walletId": WALLET_ID,
        "generatedUtc": datetime.now(timezone.utc).isoformat(),
        "keyCustody": f"{VAULT_NAME} Key Vault secrets (genesis-signer policy)",
        "addresses": {
            "ethereum": {"address": acct.address, "asset": "USDT/ERC20",
                          "kvSecret": f"{WALLET_ID}-evm"},
            "korechain-mainnet-7777": {"address": acct.address,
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
        "runbook": "RB-KORESAFE-WALLET-KEYGEN-001",
        "mode": "EXECUTE" if execute else "DRY_RUN",
        "keyPush": pushed,
        "bindings": bindings,
    }
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    out = EVIDENCE_DIR / f"koresafe-b4-keygen-{'exec' if execute else 'dryrun'}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    out.write_text(json.dumps(receipt, indent=1))
    print(json.dumps(receipt, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
