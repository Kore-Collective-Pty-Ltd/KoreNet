#!/usr/bin/env python3
"""
RB support script — genesis Clique signer key generation.

Generates fresh secp256k1 keypairs for the genesis signer set
(Zaheer, Bryan Maiden, Guy per owner directive) or an arbitrary
name list. Private keys are written to a local secure file that is
GITIGNORED, or pushed to Azure Key Vault when
KORECHAIN_SIGNER_VAULT_URL is set.

The genesis.json builder only needs the ADDRESSES; private keys must
never enter the repository, evidence packs, or conversation logs.

Usage:
  python Scripts/genesis_signer_keygen.py                 # default signer set
  python Scripts/genesis_signer_keygen.py Alice Bob       # named signers

Outputs:
  stdout  — JSON {name: address} map (public material only)
  file    — .secrets/genesis-signers-<ts>.json (gitignored) unless
            Key Vault push succeeds, in which case secrets never
            touch disk.
"""
import json
import os
import sys
import time
from pathlib import Path

from eth_account import Account

DEFAULT_SIGNERS = ["Zaheer", "BryanMaiden", "Guy"]
REPO_ROOT = Path(__file__).resolve().parent.parent
SECRET_DIR = REPO_ROOT / ".secrets"


def push_to_keyvault(name: str, secret: str) -> bool:
    vault = os.environ.get("KORECHAIN_SIGNER_VAULT_URL")
    if not vault:
        return False
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient
        client = SecretClient(vault_url=vault, credential=DefaultAzureCredential())
        client.set_secret(name, secret)
        return True
    except Exception as exc:  # noqa: BLE001 — fail closed to local file
        print(f"[warn] keyvault push failed for {name}: {exc}", file=sys.stderr)
        return False


def main() -> int:
    names = sys.argv[1:] or DEFAULT_SIGNERS
    addresses: dict[str, str] = {}
    secrets: dict[str, dict[str, str]] = {}
    kv_results: dict[str, str] = {}

    for name in names:
        acct = Account.create()
        addresses[name] = acct.address
        kv_name = f"korechain-genesis-signer-{name.lower()}"
        if push_to_keyvault(kv_name, acct.key.hex()):
            kv_results[name] = "KEYVAULT"
        else:
            secrets[name] = {"address": acct.address, "privateKey": acct.key.hex()}
            kv_results[name] = "LOCAL_FILE"

    if secrets:
        SECRET_DIR.mkdir(exist_ok=True)
        gitignore = SECRET_DIR / ".gitignore"
        gitignore.write_text("*\n!.gitignore\n")
        ts = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        path = SECRET_DIR / f"genesis-signers-{ts}.json"
        path.write_text(json.dumps(secrets, indent=2))
        print(f"[info] private keys written to {path} — gitignored; "
              f"import to Key Vault and delete after custody transfer", file=sys.stderr)

    print(json.dumps({
        "signers": addresses,
        "keyCustody": kv_results,
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
