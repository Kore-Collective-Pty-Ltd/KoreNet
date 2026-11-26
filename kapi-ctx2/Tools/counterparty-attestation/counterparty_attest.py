#!/usr/bin/env python3
"""counterparty_attest.py — institution-side CLI for KoreChain counterparty attestations.

Self-contained tool for an external institution (e.g. SARB, Investec) to:

  keygen   generate a secp256k1 keypair. The PRIVATE KEY STAYS WITH YOU —
           send KoreNet only the printed address.
  sign     EIP-191 sign a KoreNet-issued attestation payload, producing a
           signature package to return.
  verify   re-check a signature package (address recovery) before sending.

Requires: pip install eth-account eth-utils   (no KoreNet code needed)

The canonical payload digest is keccak256 of the payload file's canonical
JSON (sorted keys, compact separators, UTF-8) — the same canonicalization
KoreNet applies when anchoring on chain 7777.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


def _canonical_bytes(payload: dict) -> bytes:
    # digest fields are excluded — the digest is OF the payload, not IN it
    body = {k: v for k, v in payload.items() if k not in ("digest", "canonicalDigest")}
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _digest(payload: dict) -> str:
    # keccak256 over canonical JSON (digest field excluded)
    from eth_utils import keccak

    return "0x" + keccak(_canonical_bytes(payload)).hex()


def cmd_keygen(_args) -> int:
    from eth_account import Account

    acct = Account.create()
    out = {
        "address": acct.address,
        "private_key": acct.key.hex(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "warning": (
            "Store the private key in YOUR HSM/KMS. Send KoreNet ONLY the "
            "address. Anyone holding this key can sign as your institution."
        ),
    }
    print(json.dumps(out, indent=2))
    return 0


def _load_payload(path: str) -> dict:
    p = Path(path)
    if not p.is_file():
        sys.exit(f"payload not found: {path}")
    return json.loads(p.read_text(encoding="utf-8"))


def cmd_sign(args) -> int:
    from eth_account import Account
    from eth_account.messages import encode_defunct

    payload = _load_payload(args.payload)
    digest = _digest(payload)

    declared = payload.get("digest") or payload.get("canonicalDigest")
    if declared and declared.lower() != digest.lower():
        sys.exit(
            f"digest mismatch — computed {digest}, payload declares {declared}. "
            "Do not sign a tampered payload."
        )

    acct = Account.from_key(args.key)
    if args.address and acct.address.lower() != args.address.lower():
        sys.exit(f"key resolves to {acct.address}, expected {args.address}")

    message = encode_defunct(hexstr=digest)
    signed = acct.sign_message(message)

    package = {
        "type": "KORECHAIN_COUNTERPARTY_ATTESTATION_SIGNATURE",
        "scheme": "EIP-191/personal_sign over keccak256(canonicalJSON(payload))",
        "signer_address": acct.address,
        "digest": digest,
        "signature": signed.signature.hex(),
        "payload_sha256_of_file": "0x"
        + hashlib.sha256(Path(args.payload).read_bytes()).hexdigest(),
        "signed_at": datetime.now(timezone.utc).isoformat(),
        "payload": payload,
    }
    out_path = args.out or "attestation-signature.json"
    Path(out_path).write_text(json.dumps(package, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {"written": out_path, "signer": acct.address, "digest": digest}, indent=2
        )
    )
    return 0


def cmd_verify(args) -> int:
    from eth_account import Account
    from eth_account.messages import encode_defunct

    package = _load_payload(args.package)
    digest = package["digest"]
    recomputed = _digest(package["payload"])
    if recomputed.lower() != digest.lower():
        sys.exit(f"payload digest mismatch: {recomputed} != {digest}")

    recovered = Account.recover_message(
        encode_defunct(hexstr=digest), signature=package["signature"]
    )
    ok = recovered.lower() == package["signer_address"].lower()
    print(
        json.dumps(
            {
                "valid": ok,
                "recovered": recovered,
                "declaredSigner": package["signer_address"],
                "digest": digest,
            },
            indent=2,
        )
    )
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="KoreChain counterparty attestation tool")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("keygen", help="generate a secp256k1 keypair").set_defaults(
        fn=cmd_keygen
    )

    sp = sub.add_parser("sign", help="EIP-191 sign a payload")
    sp.add_argument("--payload", required=True)
    sp.add_argument("--key", required=True, help="hex private key (0x...)")
    sp.add_argument(
        "--address", default="", help="expected signer address (sanity check)"
    )
    sp.add_argument("--out", default="")
    sp.set_defaults(fn=cmd_sign)

    vp = sub.add_parser("verify", help="verify a signature package")
    vp.add_argument("--package", required=True)
    vp.set_defaults(fn=cmd_verify)

    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
