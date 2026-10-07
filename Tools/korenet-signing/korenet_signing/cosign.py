"""korenet-cosign - co-signatory CLI for KoreNet governed operations.

Reads an AWAITING_SIGNATURE payload (written by a ceremony/approval
runbook to the evidence volume), M365-authenticates the operator, signs
the canonical payload hash via a non-exportable Key Vault key, and writes
a signed envelope back to the evidence volume.

Usage:
    python -m korenet_signing.cosign --payload <awaiting.json> --key-name <kv-key>
        [--evidence-dir DIR] [--algorithm RS256|ES256]

The tool never executes the underlying operation - it only produces a
signature the governed runbook verifies before continuing.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .auth import authenticate
from .envelope import canonical_sha256, fail, sign_payload


def main() -> None:
    parser = argparse.ArgumentParser(prog="korenet-cosign")
    parser.add_argument("--payload", required=True, help="Path to AWAITING_SIGNATURE JSON")
    parser.add_argument("--key-name", required=True, help="Key Vault key name for this co-signatory")
    parser.add_argument("--algorithm", default="auto", choices=["auto", "RS256", "ES256"])
    parser.add_argument("--evidence-dir", default="deployments/sovereign_evidence")
    args = parser.parse_args()

    payload_path = Path(args.payload)
    if not payload_path.is_file():
        fail(f"payload not found: {payload_path}")
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    if payload.get("status") != "AWAITING_SIGNATURE":
        fail(f"payload status is {payload.get('status')!r}, expected AWAITING_SIGNATURE")

    identity = authenticate()
    envelope = sign_payload(payload, identity, args.key_name, args.algorithm)

    out_dir = Path(args.evidence_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"signature-{envelope['payloadSha256'][:16]}-{identity['upn'].split('@')[0]}-{args.key_name}.json"
    out.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    print(json.dumps({"status": "SIGNED", "envelopeFile": str(out), "payloadSha256": envelope["payloadSha256"], "signedBy": identity["upn"]}))


if __name__ == "__main__":
    main()
