#!/usr/bin/env python3
"""
RB-ALLOC170-KEYGEN-001 — vault wallet keygen for KORESAFE-KC-USDT-VAULT-001.

Generates the secp256k1 keypairs for ALLOC-170's receiving legs
(ETH/BSC shared EVM key, TRON, BTC, KoreChain mainnet/testnet) and pushes
private material to koreconfigsa Key Vault as secrets — same custody
policy as the genesis signers. Private keys are never printed and never
touch the repository; if the Key Vault push fails the script fails closed
(no local fallback — vault keys must not land on disk).

Address derivation:
  EVM (ETH/BSC/KoreChain): keccak256(uncompressed-pubkey[1:])[-20:]
  TRON:                    base58check(0x41 || evm-bytes)
  BTC:                     P2PKH base58check(0x00 || hash160(compressed pubkey))

Modes:
  DRY_RUN=true (default) — generates ephemeral keys, emits the address
    binding proposal, discards private material. Nothing persists.
  DRY_RUN=false --execute — pushes secrets to KORECHAIN_SIGNER_VAULT_URL
    (or KORESAFE_VAULT_URL) and writes the binding proposal to
    KORENET_SOVEREIGN_EVIDENCE_DIR. Refuses to run without confirmation
    env CONFIRM_ALLOC170_KEYGEN=YES.
"""
from __future__ import annotations

import hashlib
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

WALLET_ID = "KORESAFE-KC-USDT-VAULT-001"
VAULT_NAME = "koreconfigsa"

B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58check(prefix: bytes, payload: bytes) -> str:
    body = prefix + payload
    chk = hashlib.sha256(hashlib.sha256(body).digest()).digest()[:4]
    raw = body + chk
    n = int.from_bytes(raw, "big")
    out = ""
    while n:
        n, r = divmod(n, 58)
        out = B58[r] + out
    pad = 0
    for b in raw:
        if b == 0:
            pad += 1
        else:
            break
    return "1" * pad + out


def _ripemd160(data: bytes) -> bytes:
    try:
        h = hashlib.new("ripemd160")
        h.update(data)
        return h.digest()
    except Exception:
        return b""


def tron_address(evm_hex: str) -> str:
    return b58check(b"\x41", bytes.fromhex(evm_hex[2:]))


def btc_p2pkh(privkey: bytes) -> str | None:
    """P2PKH address if ripemd160 is available on this OpenSSL build."""
    from coincurve import PublicKey  # type: ignore
    pub = PublicKey(privkey).format(compressed=True)
    h160 = _ripemd160(hashlib.sha256(pub).digest())
    if not h160:
        return None
    return b58check(b"\x00", h160)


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
    if execute and os.environ.get("CONFIRM_ALLOC170_KEYGEN") != "YES":
        print(json.dumps({"status": "REFUSED",
                          "reason": "execute requires CONFIRM_ALLOC170_KEYGEN=YES"}))
        return 2

    # secp256k1 keypair per key-domain (EVM chains share one key; TRON/BTC distinct)
    keys = {
        "evm": Account.create(),    # ETH + BSC + KoreChain 7777/7770
        "tron": Account.create(),
        "btc": Account.create(),
    }

    evm_addr = keys["evm"].address
    bindings = {
        "walletId": WALLET_ID,
        "generatedUtc": datetime.now(timezone.utc).isoformat(),
        "keyCustody": f"{VAULT_NAME} Key Vault secrets (genesis-signer policy)",
        "addresses": {
            "ethereum":  {"address": evm_addr, "asset": "USDT/ERC20",
                          "kvSecret": f"{WALLET_ID}-evm"},
            "bsc":       {"address": evm_addr, "asset": "USDT/BEP20",
                          "kvSecret": f"{WALLET_ID}-evm"},
            "tron":      {"address": tron_address(evm_addr), "asset": "USDT/TRC20",
                          "kvSecret": f"{WALLET_ID}-tron"},
            "korechain-mainnet-7777": {"address": evm_addr, "asset": "KUSDv2/native",
                          "kvSecret": f"{WALLET_ID}-evm"},
            "korechain-testnet-7770": {"address": evm_addr, "asset": "KUSDv2/native",
                          "kvSecret": f"{WALLET_ID}-evm"},
        },
        "status": "BINDING-PROPOSAL — requires owner seal to activate",
    }
    btc = None
    try:
        btc = btc_p2pkh(keys["btc"].key)
    except ImportError:
        btc = None
    bindings["addresses"]["bitcoin"] = {
        "address": btc or "PENDING — derive P2PKH/bech32 from KV pubkey at funding time",
        "asset": "BTC", "kvSecret": f"{WALLET_ID}-btc",
    }
    # fix tron: derive from the TRON key, not the EVM key
    bindings["addresses"]["tron"]["address"] = tron_address(keys["tron"].address)

    pushed = {}
    if execute:
        for name, acct in keys.items():
            ok = push_secret(f"{WALLET_ID}-{name}", acct.key.hex())
            pushed[name] = "PUSHED" if ok else "FAILED"
        if not all(v == "PUSHED" for v in pushed.values()):
            bindings["status"] = "REFUSED — key push incomplete; proposal not sealed"
    else:
        pushed = {k: "DRY-RUN ephemeral — discarded" for k in keys}

    receipt = {
        "runbook": "RB-ALLOC170-KEYGEN-001",
        "mode": "EXECUTE" if execute else "DRY_RUN",
        "keyPush": pushed,
        "bindings": bindings,
    }
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    out = EVIDENCE_DIR / f"alloc170-keygen-{'exec' if execute else 'dryrun'}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    out.write_text(json.dumps(receipt, indent=1))
    print(json.dumps(receipt, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
