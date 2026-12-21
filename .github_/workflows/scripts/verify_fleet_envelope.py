#!/usr/bin/env python3
"""Verify the signed RB-FLEET-IMAGE-CONVERGENCE-777-001 approval envelope in CI.

Replicates the executor's checks that apply off-cluster:
  - RS256 signature over the canonicalized envelope (Key Vault public key)
  - parametersSha256 binds to the workflow inputs
  - runbookId / authorityId / role / channel match the trusted authority
  - envelope lifetime (1..300s) and expiry at verify time
  - confirmation phrase and runbook id

Writes PARAMS_JSON and CORRELATION_ID to $GITHUB_ENV for the run step.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

from cryptography.hazmat.primitives.asymmetric import padding, utils
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicNumbers

RUNBOOK_ID = "RB-FLEET-IMAGE-CONVERGENCE-777-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
AUTHORITY_ID = "bryan-maiden"
AUTHORITY_ROLE = "sovereign-signer"
SOURCE_CHANNEL = "sovereign-quorum-approvals"
KEY_ID = os.environ["KEY_ID"]


def canonicalize(value) -> str:
    """Mirror of canonicalize() in Tools/runbook-executor/src/approvalEnvelope.ts."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not value.is_integer():
            raise SystemExit("non-integer floats unsupported in canonical JSON")
        return str(int(value))
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "[" + ",".join(canonicalize(v) for v in value) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(
            json.dumps(k) + ":" + canonicalize(value[k]) for k in sorted(value)
        ) + "}"
    raise SystemExit(f"unsupported type {type(value)}")


def fail(reason: str) -> None:
    print(f"::error::ENVELOPE_GATE: {reason}")
    sys.exit(1)


def main() -> None:
    env = json.loads(os.environ["ENVELOPE_JSON"])
    phrase = os.environ["PHRASE"].strip()

    if phrase != EXPECTED_PHRASE:
        fail("confirmation phrase mismatch")
    if env.get("runbookId") != RUNBOOK_ID:
        fail(f"envelope runbookId {env.get('runbookId')} != {RUNBOOK_ID}")
    if env.get("authorityId") != AUTHORITY_ID or env.get("authorityRole") != AUTHORITY_ROLE \
            or env.get("sourceChannel") != SOURCE_CHANNEL:
        fail("authority claims do not match trusted registry")
    if env.get("algorithm") != "RS256" or env.get("version") != 1:
        fail("unsupported envelope version/algorithm")

    issued = datetime.fromisoformat(env["issuedAt"].replace("Z", "+00:00"))
    expires = datetime.fromisoformat(env["expiresAt"].replace("Z", "+00:00"))
    now = datetime.now(timezone.utc)
    lifetime = (expires - issued).total_seconds()
    if not (0 < lifetime <= 300):
        fail("lifetime outside 1..300s")
    if expires <= now:
        fail("envelope expired")

    # Build params from workflow inputs and check the signed hash binds to them.
    params = {
        "digestsManifestSha256": os.environ.get("IN_DIGEST_SHA"),
        "verificationOnly": os.environ.get("IN_VERIFY") == "true",
        "scaleZeroToOne": os.environ.get("IN_SCALE_ZERO") == "true",
        "batchOffset": int(os.environ.get("IN_OFFSET", "0")),
        "batchSize": int(os.environ.get("IN_SIZE", "50")),
        "maxFailures": int(os.environ.get("IN_MAXFAIL", "3")),
        "excludeDeployments": [x.strip() for x in os.environ.get("IN_EXCLUDE", "").split(",") if x.strip()],
    }
    got_hash = hashlib.sha256(canonicalize(params).encode()).hexdigest()
    if env.get("parametersSha256") != got_hash:
        fail(f"parameters hash mismatch: signed {env.get('parametersSha256')} computed {got_hash}")

    # Fetch the public JWK from Key Vault and verify the signature.
    jwk = json.loads(subprocess.run(
        ["az", "keyvault", "key", "show", "--id", KEY_ID, "--query", "key", "-o", "json"],
        check=True, capture_output=True, text=True).stdout)
    b64u = lambda s: int.from_bytes(base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)), "big")
    pub = RSAPublicNumbers(b64u(jwk["e"]), b64u(jwk["n"])).public_key()

    unsigned = {k: v for k, v in env.items() if k != "signature"}
    digest = hashlib.sha256(canonicalize(unsigned).encode()).digest()
    try:
        pub.verify(base64.b64decode(env["signature"]), digest, padding.PKCS1v15(), utils.Prehashed(hashes.SHA256()))
    except Exception as exc:
        fail(f"RS256 signature invalid: {exc}")

    print(f"envelope verified: correlationId={env['correlationId']} paramsSha256={got_hash[:16]}…")
    with open(os.environ["GITHUB_ENV"], "a") as fh:
        fh.write(f"CORRELATION_ID={env['correlationId']}\n")
        fh.write(f"PARAMS_JSON={json.dumps(params)}\n")


if __name__ == "__main__":
    main()
