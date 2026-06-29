"""Sovereign quorum signing helper for RB-MASTER-SOVEREIGN-ARMED-V1.

Each sovereign signer runs this on THEIR OWN machine with THEIR OWN key.

The signing key is read from the environment variable SOVEREIGN_SIGNING_KEY
(sourced from Key Vault). It is NEVER passed as a CLI argument, never printed,
never committed, and never shared with the agent or any other signer.

Usage (each signer, independently):

    # 1. Load your own sovereign key into the env from Key Vault (example):
    #    $env:SOVEREIGN_SIGNING_KEY = az keyvault secret show --vault-name <kv> \
    #        --name sovereign-signing-key-<you> --query value -o tsv
    #
    # 2. Sign:
    python Scripts/sovereign_sign_quorum.py sign --signer <your-signer-id>
    #
    # 3. Check status:
    python Scripts/sovereign_sign_quorum.py status

Quorum is satisfied only when 3 distinct authorized signers have valid
signatures. The agent cannot sign (agentMayNotSign) and holds no keys.
"""

from __future__ import annotations

import argparse
import hmac
import json
import os
import sys
from datetime import datetime, timezone
from hashlib import sha256
from typing import Any, Dict, List

REQUEST_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "docs", "runbooks", "registration",
    "QUORUM_REQUEST_RB-MASTER-SOVEREIGN-ARMED-V1.json",
)
KEY_ENV = "SOVEREIGN_SIGNING_KEY"


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _load() -> Dict[str, Any]:
    with open(REQUEST_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(doc: Dict[str, Any]) -> None:
    with open(REQUEST_PATH, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2, sort_keys=False)
        f.write("\n")


def _canonical_message(doc: Dict[str, Any]) -> bytes:
    fields = doc.get("canonicalPayloadFields", [])
    payload = {k: doc.get(k) for k in fields}
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _authorized_ids(doc: Dict[str, Any]) -> List[str]:
    return [s.get("signerId") for s in doc.get("authorizedSigners", [])]


def cmd_sign(args: argparse.Namespace) -> int:
    key = os.environ.get(KEY_ENV, "")
    if not key:
        print(f"ERROR: {KEY_ENV} is not set. Load your sovereign key from Key Vault first.", file=sys.stderr)
        print("Do NOT pass the key on the command line or paste it into chat.", file=sys.stderr)
        return 2

    doc = _load()
    signer = args.signer.strip()
    if signer not in _authorized_ids(doc):
        print(f"ERROR: '{signer}' is not an authorized signer. Authorized: {_authorized_ids(doc)}", file=sys.stderr)
        return 2

    signature = hmac.new(key.encode("utf-8"), _canonical_message(doc), sha256).hexdigest()

    sigs = [s for s in doc.get("signatures", []) if s.get("signerId") != signer]
    sigs.append({"signerId": signer, "signatureHex": signature, "signedUtc": _utc()})
    doc["signatures"] = sigs

    distinct = sorted({s["signerId"] for s in sigs})
    required = int(doc.get("quorumPolicy", {}).get("quorumSize", 3))
    doc["currentState"] = {
        "signaturesPresent": len(distinct),
        "signaturesRequired": required,
        "quorumObtained": len(distinct) >= required,
    }
    if doc["currentState"]["quorumObtained"]:
        doc["status"] = "QUORUM_REACHED"

    _save(doc)
    print(f"Signed as '{signer}'. Signatures present: {len(distinct)}/{required}.")
    if doc["currentState"]["quorumObtained"]:
        print("QUORUM REACHED. Armed gate quorum check will now pass (PNR Armed + phrase still required).")
    else:
        remaining = [s for s in _authorized_ids(doc) if s not in distinct]
        print(f"Still required from: {remaining}")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    doc = _load()
    distinct = sorted({s.get("signerId") for s in doc.get("signatures", [])})
    required = int(doc.get("quorumPolicy", {}).get("quorumSize", 3))
    print(f"requestId : {doc.get('requestId')}")
    print(f"runbookId : {doc.get('runbookId')}")
    print(f"status    : {doc.get('status')}")
    print(f"signed    : {distinct} ({len(distinct)}/{required})")
    print(f"pending   : {[s for s in _authorized_ids(doc) if s not in distinct]}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Sovereign quorum signing helper")
    sub = parser.add_subparsers(dest="command", required=True)

    p_sign = sub.add_parser("sign", help="Append your sovereign signature")
    p_sign.add_argument("--signer", required=True, help="Your authorized signer id")
    p_sign.set_defaults(func=cmd_sign)

    p_status = sub.add_parser("status", help="Show quorum status")
    p_status.set_defaults(func=cmd_status)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
