#!/usr/bin/env python3
"""submit_attestation.py — verify + record a returned counterparty signature.

KoreNet side. Takes the institution's attestation-signature.json, verifies
signature recovery against the registered counterparty address in
config/blockchain/counterparty-signers.v1.json, and writes a provenance
receipt into deployments/sovereign_evidence/.

Broadcasting on-chain (chainId 7777) is a separate step — this records the
verified signature as evidence bound to the Block07 anchor.

Usage:
  python submit_attestation.py --package attestation-signature.json \\
      --institution "Investec Bank Limited"
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
REGISTRY = REPO / "config/blockchain/counterparty-signers.v1.json"
EVIDENCE = REPO / "deployments/sovereign_evidence"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", required=True)
    ap.add_argument("--institution", required=True)
    args = ap.parse_args()

    from eth_account import Account
    from eth_account.messages import encode_defunct
    from eth_utils import keccak

    pkg = json.loads(Path(args.package).read_text(encoding="utf-8"))

    # 1. payload digest must recompute
    payload = dict(pkg["payload"])
    declared_digest = payload.pop("digest", None)
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    computed = "0x" + keccak(blob).hex()
    signed_digest = pkg.get("digest", "")
    if (
        computed.lower() != declared_digest.lower()
        or signed_digest.lower() != computed.lower()
    ):
        sys.exit(f"FAIL: digest mismatch (computed {computed})")

    # 2. recover signer
    recovered = Account.recover_message(
        encode_defunct(hexstr=computed), signature=pkg["signature"]
    )
    if recovered.lower() != pkg["signer_address"].lower():
        sys.exit(
            f"FAIL: signature recovers {recovered}, declared {pkg['signer_address']}"
        )

    # 3. signer must be the registered counterparty address for this institution
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    entry = next(
        (s for s in reg["signers"] if s["institution"] == args.institution), None
    )
    if entry is None:
        sys.exit(f"FAIL: no registry entry for {args.institution}")
    if entry.get("address") is None:
        sys.exit(
            f"FAIL: {args.institution} has no registered address yet — "
            "they must send their address first (registry is AWAITING_INSTITUTION_KEY)"
        )
    if entry["address"].lower() != recovered.lower():
        sys.exit(
            f"FAIL: recovered {recovered} is not the registered address "
            f"{entry['address']} for {args.institution}"
        )

    # 4. write provenance receipt
    receipt = {
        "record_type": "COUNTERPARTY_ATTESTATION_VERIFIED",
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "institution": args.institution,
        "signer_address": recovered,
        "digest": computed,
        "signature": pkg["signature"],
        "attestation_type": payload.get("attestation_type"),
        "canonical_sha256_evidence": payload.get("canonical_sha256_evidence"),
        "supersedes": "KORENET_SELF_CLAIM label in block07-attestation-relabel-713bb5086797389c.json",
        "note": "Signature produced by the institution's own key, registered via counterparty-signers.v1.json.",
    }
    sha = hashlib.sha256(json.dumps(receipt, sort_keys=True).encode()).hexdigest()[:16]
    out = (
        EVIDENCE
        / f"counterparty-attestation-{args.institution.split()[0].lower()}-{sha}.json"
    )
    out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {"status": "VERIFIED", "receipt": str(out), "signer": recovered}, indent=2
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
