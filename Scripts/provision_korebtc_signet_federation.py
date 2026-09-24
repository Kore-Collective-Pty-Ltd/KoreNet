#!/usr/bin/env python3
"""Provision a KoreBTC signet federation whose signing keys we actually hold.

The deployed federation (challenge 00204175232a...) has only public keys on
record -- no private key exists in any readable vault, which is why
``generatetoaddress`` has never produced a valid block. This regenerates the
full 2-of-3 quorum and stores every private key in Key Vault.

Private keys are NEVER printed and NEVER written to disk. They go straight to
Key Vault; only public keys and the derived challenge are emitted.

    python Scripts/provision_korebtc_signet_federation.py            # dry run
    python Scripts/provision_korebtc_signet_federation.py --apply    # writes to Key Vault
"""

from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import shutil
import subprocess
import sys

from ecdsa import SECP256k1, SigningKey

# On Windows `az` is a .cmd shim, so subprocess cannot exec the bare name.
AZ = shutil.which("az") or shutil.which("az.cmd")
if AZ is None:
    raise SystemExit("FAIL-GATE: az CLI not found on PATH")

VAULT = "koreconfigsa"
THRESHOLD = 2
QUORUM = 3
SIGNET_WIF_PREFIX = 0xEF  # signet shares testnet's key prefix
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58check(payload: bytes) -> str:
    checksum = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    n = int.from_bytes(payload + checksum, "big")
    out = ""
    while n > 0:
        n, r = divmod(n, 58)
        out = B58[r] + out
    return "1" * (len(payload + checksum) - len((payload + checksum).lstrip(b"\0"))) + out


def generate_key() -> tuple[str, str]:
    """Return (compressed_pubkey_hex, wif). Entropy from secrets.token_bytes."""
    while True:
        raw = secrets.token_bytes(32)
        if 0 < int.from_bytes(raw, "big") < SECP256k1.order:
            break
    sk = SigningKey.from_string(raw, curve=SECP256k1)
    point = sk.get_verifying_key().pubkey.point
    prefix = b"\x03" if point.y() & 1 else b"\x02"
    pubkey = (prefix + point.x().to_bytes(32, "big")).hex()
    wif = b58check(bytes([SIGNET_WIF_PREFIX]) + raw + b"\x01")  # 0x01 = compressed
    return pubkey, wif


def multisig_script(m: int, pubkeys: list[str]) -> bytes:
    out = bytes([0x50 + m])
    for k in pubkeys:
        kb = bytes.fromhex(k)
        out += bytes([len(kb)]) + kb
    out += bytes([0x50 + len(pubkeys), 0xAE])
    return out


def p2wsh_challenge(script: bytes) -> str:
    return "0020" + hashlib.sha256(script).hexdigest()


def kv_set(name: str, value: str, tags: dict[str, str]) -> None:
    cmd = [
        AZ, "keyvault", "secret", "set",
        "--vault-name", VAULT, "--name", name, "--value", value,
        "--tags", *[f"{k}={v}" for k, v in tags.items()],
        "--output", "none",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(f"FAIL-GATE: could not write {name}: {proc.stderr.strip()}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true",
                    help="write private keys to Key Vault (default: dry run)")
    args = ap.parse_args()

    keys = [generate_key() for _ in range(QUORUM)]
    pubkeys = [pk for pk, _ in keys]
    challenge = p2wsh_challenge(multisig_script(THRESHOLD, pubkeys))

    print(f"quorum       : {THRESHOLD}-of-{QUORUM}")
    for i, pk in enumerate(pubkeys, 1):
        print(f"  signer {i}   : {pk}")
    print(f"challenge    : {challenge}")
    print(f"descriptor   : wsh(multi({THRESHOLD},<3 keys>))")

    if not args.apply:
        print("\nDRY RUN - nothing written. Re-run with --apply to store in Key Vault.")
        return 0

    tags = {"purpose": "korebtc-signet-federation", "quorum": f"{THRESHOLD}-of-{QUORUM}"}
    for i, (_, wif) in enumerate(keys, 1):
        kv_set(f"KOREBTC-FEDERATION-PRIVKEY-{i}", wif, tags)
        print(f"  stored KOREBTC-FEDERATION-PRIVKEY-{i}")
    kv_set("KOREBTC-FEDERATION-PUBKEYS-V2", ",".join(pubkeys), tags)
    kv_set("KOREBTC-SIGNET-CHALLENGE-V2", challenge, tags)
    print("  stored KOREBTC-FEDERATION-PUBKEYS-V2, KOREBTC-SIGNET-CHALLENGE-V2")

    # Round-trip every key so a silent write failure cannot pass as success.
    for i, (_, wif) in enumerate(keys, 1):
        got = subprocess.run(
            [AZ, "keyvault", "secret", "show", "--vault-name", VAULT,
             "--name", f"KOREBTC-FEDERATION-PRIVKEY-{i}", "--query", "value", "-o", "tsv"],
            capture_output=True, text=True,
        )
        if got.returncode != 0 or got.stdout.strip() != wif:
            raise SystemExit(f"FAIL-GATE: readback mismatch for PRIVKEY-{i}")
    print("  readback verified for all 3 private keys")

    print(json.dumps({"challenge": challenge, "pubkeys": pubkeys,
                      "threshold": THRESHOLD}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
