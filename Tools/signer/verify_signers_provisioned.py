"""Verify each authorized signer's published Ed25519 public key matches the
public key derived from their private seed in Azure Key Vault.

Read-only integrity check. NEVER prints private key material.
"""
from __future__ import annotations

import base64
import json
import subprocess
import sys
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

KV = "koreconfigsa"
KV_SECRET_PREFIX = "sovereign-signing-key-"
REQUEST = Path("docs/runbooks/registration/QUORUM_REQUEST_RB-MASTER-SOVEREIGN-ARMED-V1.json")

AZ = "az.cmd" if sys.platform.startswith("win") else "az"


def fetch_seed_b64(signer_id: str) -> str:
    secret = f"{KV_SECRET_PREFIX}{signer_id}"
    out = subprocess.run(
        [AZ, "keyvault", "secret", "show", "--vault-name", KV, "--name", secret, "--query", "value", "-o", "tsv"],
        capture_output=True, text=True, check=True,
    )
    return out.stdout.strip()


def derive_public_b64(seed_b64: str) -> str:
    seed = base64.b64decode(seed_b64)
    priv = Ed25519PrivateKey.from_private_bytes(seed)
    pub = priv.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return base64.b64encode(pub).decode("ascii")


def main() -> int:
    req = json.loads(REQUEST.read_text(encoding="utf-8"))
    signers = req["authorizedSigners"]
    all_ok = True
    print(f"{'signer':<14} {'KV key':<8} {'pubkey match':<12} derived public key")
    print("-" * 80)
    for entry in signers:
        sid = entry["signerId"]
        published = entry["publicKey"]
        try:
            seed_b64 = fetch_seed_b64(sid)
            derived = derive_public_b64(seed_b64)
            match = derived == published
            all_ok = all_ok and match
            print(f"{sid:<14} {'present':<8} {str(match):<12} {derived}")
        except subprocess.CalledProcessError:
            all_ok = False
            print(f"{sid:<14} {'MISSING':<8} {'n/a':<12} <no KV key>")
    print("-" * 80)
    print(f"ALL SIGNERS BUILT-IN AND CONSISTENT: {all_ok}")
    return 0 if all_ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
