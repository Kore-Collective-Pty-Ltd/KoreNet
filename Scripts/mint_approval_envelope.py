#!/usr/bin/env python3
"""Mint an RS256 approval envelope for runbooks_execute via Azure Key Vault.

Replicates the verifier's canonicalization exactly
(Tools/runbook-executor/src/approvalEnvelope.ts):
  - parametersSha256 = sha256hex(canonicalJSON(parameters))
  - signing payload  = canonicalJSON(envelope without signature)
  - signature        = RS256 (RSASSA-PKCS1-v1_5 over sha256(payload)),
                       minted by `az keyvault key sign --digest <b64 sha256>`

Envelope lifetime is capped at 300s by the verifier — mint immediately
before calling runbooks_execute.

Usage:
  python Scripts/mint_approval_envelope.py --runbook-id RB-SVC-ROLLOUT-RESTART-001 \
      --parameters '{"serviceId":"fabric-data",...}' \
      [--correlation-id <uuid>] [--authority-id bryan-maiden] [--lifetime 240]

Prints JSON: {"correlationId": ..., "parameters": ..., "approvalEnvelope": {...}}
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import secrets
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone

VAULT = "koreconfigsa"
KEY = "rb-approval-bryan-maiden"
AUTHORITY_ID = "bryan-maiden"
AUTHORITY_ROLE = "sovereign-signer"
SOURCE_CHANNEL = "sovereign-quorum-approvals"


def canonicalize(v) -> str:
    # Matches canonicalize() in approvalEnvelope.ts (sorted keys, JSON.stringify
    # semantics, undefined dropped). ASCII-only payloads assumed.
    if v is None or isinstance(v, bool) or isinstance(v, str):
        return json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    if isinstance(v, (int, float)):
        return json.dumps(v, separators=(",", ":"))
    if isinstance(v, list):
        return "[" + ",".join(canonicalize(x) for x in v) + "]"
    if isinstance(v, dict):
        parts = [
            json.dumps(k, ensure_ascii=False) + ":" + canonicalize(v[k])
            for k in sorted(v)
            if v[k] is not None
        ]
        return "{" + ",".join(parts) + "}"
    raise TypeError(f"unsupported canonical JSON value: {type(v)}")


def sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def kv_sign_digest(digest: bytes) -> str:
    b64 = base64.b64encode(digest).decode()
    cmd = (
        "az keyvault key sign "
        f"--vault-name {VAULT} --name {KEY} --algorithm RS256 "
        f'--digest "{b64}" --query signature -o tsv'
    )
    out = subprocess.run(
        cmd, shell=True, check=True, capture_output=True, text=True,
    )
    return out.stdout.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runbook-id", required=True)
    ap.add_argument("--parameters", required=True, help="exact parameters JSON for runbooks_execute")
    ap.add_argument("--correlation-id", default=None)
    ap.add_argument("--authority-id", default=AUTHORITY_ID)
    ap.add_argument("--lifetime", type=int, default=240, help="seconds; verifier max 300")
    args = ap.parse_args()

    parameters = json.loads(args.parameters)
    correlation_id = args.correlation_id or str(uuid.uuid4())
    if "correlationId" in parameters:
        parameters["correlationId"] = correlation_id
    now = datetime.now(timezone.utc)
    issued_at = now
    expires_at = now + timedelta(seconds=min(args.lifetime, 290))
    nonce = secrets.token_urlsafe(24)

    unsigned = {
        "version": 1,
        "algorithm": "RS256",
        "authorityId": args.authority_id,
        "authorityRole": AUTHORITY_ROLE,
        "sourceChannel": SOURCE_CHANNEL,
        "runbookId": args.runbook_id,
        "correlationId": correlation_id,
        "parametersSha256": sha256_hex(canonicalize(parameters)),
        "nonce": nonce,
        "issuedAt": issued_at.strftime("%Y-%m-%dT%H:%M:%S.") + f"{issued_at.microsecond // 1000:03d}Z",
        "expiresAt": expires_at.strftime("%Y-%m-%dT%H:%M:%S.") + f"{expires_at.microsecond // 1000:03d}Z",
    }

    payload = canonicalize(unsigned)
    digest = hashlib.sha256(payload.encode("utf-8")).digest()
    unsigned["signature"] = kv_sign_digest(digest)

    print(json.dumps({
        "correlationId": correlation_id,
        "parameters": parameters,
        "approvalEnvelope": unsigned,
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
