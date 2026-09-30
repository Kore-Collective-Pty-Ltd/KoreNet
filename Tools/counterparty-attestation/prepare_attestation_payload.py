#!/usr/bin/env python3
"""prepare_attestation_payload.py — KoreNet side.

Builds the canonical attestation payload an institution signs with
counterparty_attest.py. Output: a payload JSON + a short README for the
institution, under deliverables/counterparty-attestation/<institution>/.

Usage:
  python prepare_attestation_payload.py --institution "Investec Bank Limited" \
      --type INVESTEC_NOSTRO_BLOCK07_GENESIS --out-dir out/investec
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ANCHOR_PACK = (
    REPO / "deployments/sovereign_evidence/block07-sovereign-genesis-6114a122c1d3.json"
)
ANCHOR_SHA256 = "6114a122c1d3a216b1dcdda4ab78a7515b0f4b6581d9ddb81f10f161e49abe0c"


def canonical_digest(payload: dict) -> str:
    from eth_utils import keccak

    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "0x" + keccak(blob).hex()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--institution", required=True)
    ap.add_argument(
        "--type",
        required=True,
        help="attestation_type, e.g. INVESTEC_NOSTRO_BLOCK07_GENESIS",
    )
    ap.add_argument("--jurisdiction", default="ZA")
    ap.add_argument("--nostro-account", default="")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    payload = {
        "attestation_type": args.type,
        "institution": args.institution,
        "jurisdiction": args.jurisdiction,
        "block07_anchor": True,
        "canonical_sha256_evidence": ANCHOR_SHA256,
        "anchor_file": str(ANCHOR_PACK.relative_to(REPO)),
        "anchor_file_sha256": hashlib.sha256(ANCHOR_PACK.read_bytes()).hexdigest(),
        "korenet_role": (
            "SOVEREIGN_NOSTRO_ANCHOR" if "NOSTRO" in args.type else "SOVEREIGN_ATTESTOR"
        ),
        "issued_for_signature_at": datetime.now(timezone.utc).isoformat(),
        "signing_scheme": "EIP-191/personal_sign over keccak256(canonicalJSON(this payload, digest field excluded))",
    }
    if args.nostro_account:
        payload["nostro_account"] = args.nostro_account

    payload["digest"] = canonical_digest(payload)

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "attestation-payload.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )

    readme = f"""ATTESTATION SIGNING INSTRUCTIONS — {args.institution}
=====================================================

KoreNet requests a counterparty signature over the attached payload
(attestation-payload.json). This anchors your institution's attestation to
KoreChain Block 07 (canonical sha256 {ANCHOR_SHA256[:16]}...).

Steps (approx. 5 minutes for your infra team):

  1. pip install eth-account eth-utils
  2. python counterparty_attest.py keygen
       -> generates a secp256k1 keypair. KEEP the private key in your HSM.
          Reply to KoreNet with ONLY the "address" value.
  3. python counterparty_attest.py sign --payload attestation-payload.json \\
         --key <your-private-key> --address <your-address>
       -> produces attestation-signature.json
  4. Return attestation-signature.json to KoreNet.

KoreNet will verify the signature, register your address as a counterparty
signer, and anchor the attestation on KoreChain (chainId 7777) under your
institution's name. Your private key never leaves your custody.
"""
    (out / "INSTRUCTIONS.txt").write_text(readme, encoding="utf-8")
    print(
        json.dumps(
            {
                "outDir": str(out),
                "digest": payload["digest"],
                "institution": args.institution,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
