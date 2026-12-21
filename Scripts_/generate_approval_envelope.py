"""Generate a signed approval envelope for runbooks_execute.

The private key never leaves Key Vault: only the SHA-256 digest is sent for
signing. The envelope is verified against the live trusted-authority registry
before it is printed, so an envelope that would be refused is never emitted.

Usage:
    python Scripts/generate_approval_envelope.py --params-file params.json

Requires: azure-identity, azure-keyvault-keys, kubectl (to read the registry
the executor actually uses).
"""

from __future__ import annotations

import argparse
import base64
import json
import secrets
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone

VAULT = "koreconfigsa"
KEY_NAME = "rb-approval-bryan-maiden"
AUTHORITY_ID = "bryan-maiden"
AUTHORITY_ROLE = "sovereign-signer"
SOURCE_CHANNEL = "sovereign-quorum-approvals"
LIFETIME_SECONDS = 240  # executor rejects anything over 300


def canonicalize(value) -> str:
    """Byte-identical to canonicalize() in Tools/runbook-executor/src/approvalEnvelope.ts."""
    if value is None or isinstance(value, str):
        return json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return json.dumps(value, separators=(",", ":"))
    if isinstance(value, list):
        return "[" + ",".join(canonicalize(v) for v in value) + "]"
    if isinstance(value, dict):
        # None maps to JSON null, which the TS side keeps; only `undefined` is
        # dropped there, and Python has no equivalent to drop.
        parts = [
            f"{json.dumps(k, separators=(',', ':'), ensure_ascii=False)}:{canonicalize(value[k])}"
            for k in sorted(value)
        ]
        return "{" + ",".join(parts) + "}"
    raise TypeError(f"Unsupported canonical JSON value: {type(value).__name__}")


def live_registry() -> list[dict]:
    """Read the registry the running executor consumes, not the repo copy."""
    b64 = subprocess.run(
        ["kubectl", "--context", "akskoreneet", "-n", "korenet-copilot",
         "get", "secret", "korenet-trusted-authorities",
         "-o", "jsonpath={.data.registry-json}"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return json.loads(base64.b64decode(b64).decode("utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--params-file", required=True,
                    help="JSON file holding the exact runbooks_execute parameters object")
    ap.add_argument("--runbook-id", default="RB-MLG-IOLTA-WF-ONUS-ACH-USD777777-001")
    ap.add_argument("--correlation-id", default=None,
                    help="UUID; must be the SAME value passed to runbooks_execute")
    args = ap.parse_args()

    from hashlib import sha256

    from azure.identity import AzureCliCredential, DefaultAzureCredential
    from azure.keyvault.keys import KeyClient
    from azure.keyvault.keys.crypto import CryptographyClient, SignatureAlgorithm

    with open(args.params_file, encoding="utf-8") as fh:
        parameters = json.load(fh)

    correlation_id = args.correlation_id or str(uuid.uuid4())
    issued = datetime.now(timezone.utc).replace(microsecond=0)
    expires = issued + timedelta(seconds=LIFETIME_SECONDS)

    unsigned = {
        "version": 1,
        "algorithm": "RS256",
        "authorityId": AUTHORITY_ID,
        "authorityRole": AUTHORITY_ROLE,
        "sourceChannel": SOURCE_CHANNEL,
        "runbookId": args.runbook_id,
        "correlationId": correlation_id,
        "parametersSha256": sha256(canonicalize(parameters).encode("utf-8")).hexdigest(),
        "nonce": secrets.token_urlsafe(32)[:64],
        "issuedAt": issued.isoformat().replace("+00:00", "Z"),
        "expiresAt": expires.isoformat().replace("+00:00", "Z"),
    }

    payload = canonicalize(unsigned).encode("utf-8")
    digest = sha256(payload).digest()

    try:
        cred = AzureCliCredential()
        cred.get_token("https://vault.azure.net/.default")
    except Exception:
        cred = DefaultAzureCredential()
    key_client = KeyClient(vault_url=f"https://{VAULT}.vault.azure.net", credential=cred)

    registry = live_registry()
    authority = next((a for a in registry if a.get("authorityId") == AUTHORITY_ID), None)
    if authority is None:
        print(f"ERROR: {AUTHORITY_ID} is not in the live registry", file=sys.stderr)
        return 1

    from cryptography.hazmat.primitives import hashes as _h
    from cryptography.hazmat.primitives.asymmetric import padding as _pad
    from cryptography.hazmat.primitives.serialization import load_pem_public_key

    public_key = load_pem_public_key(authority["publicKeyPem"].encode("utf-8"))

    # Two key versions are enabled; only one matches the registry. Try each and
    # keep the signature that actually verifies rather than assuming a version.
    versions = [v for v in key_client.list_properties_of_key_versions(KEY_NAME) if v.enabled]
    for props in sorted(versions, key=lambda p: p.created_on, reverse=True):
        crypto = CryptographyClient(props.id, credential=cred)
        signature = crypto.sign(SignatureAlgorithm.rs256, digest).signature
        try:
            public_key.verify(signature, payload, _pad.PKCS1v15(), _h.SHA256())
        except Exception:
            print(f"  key version {props.version[:8]}... does not match the registry", file=sys.stderr)
            continue

        envelope = {**unsigned, "signature": base64.b64encode(signature).decode("ascii")}
        print(json.dumps({
            "runbookId": args.runbook_id,
            "parameters": parameters,
            "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {args.runbook_id}",
            "correlationId": correlation_id,
            "severity": "CRITICAL",
            "approvalEnvelope": envelope,
        }, indent=2))
        print(f"\nsigned with key version {props.version}", file=sys.stderr)
        print(f"VALID UNTIL {envelope['expiresAt']} - send it before then", file=sys.stderr)
        return 0

    print("ERROR: no enabled key version produced a signature the live registry accepts.",
          file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
