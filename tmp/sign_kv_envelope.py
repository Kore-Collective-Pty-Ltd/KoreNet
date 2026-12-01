#!/usr/bin/env python3
"""Sign a runbook approval envelope via Azure Key Vault RS256 (no local PEM).

Builds the unsigned envelope with the same canonicalization as
governance/trusted-authorities/approval_signing.py, then signs SHA-256 of the
canonical payload via `az rest` against a versioned Key Vault RSA key.
"""
import base64
import hashlib
import json
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone

sys.path.insert(0, r"C:\Users\BryanMaiden\KoreNet-main\governance\trusted-authorities")
from approval_signing import (  # noqa: E402
    canonical_json,
    generate_nonce,
    hash_parameters,
)

VAULT = "koreconfigsa"
KEY_NAME = "rb-approval-bryan-maiden"

params = json.load(open(sys.argv[1]))
runbook_id = sys.argv[2]
corr = str(uuid.uuid4())
issued = datetime.now(timezone.utc)
expires = issued + timedelta(seconds=280)

unsigned = {
    "version": 1,
    "algorithm": "RS256",
    "authorityId": "bryan-maiden",
    "authorityRole": "sovereign-signer",
    "sourceChannel": "sovereign-quorum-approvals",
    "runbookId": runbook_id,
    "correlationId": corr,
    "parametersSha256": hash_parameters(params),
    "nonce": generate_nonce(),
    "issuedAt": issued.strftime("%Y-%m-%dT%H:%M:%SZ"),
    "expiresAt": expires.strftime("%Y-%m-%dT%H:%M:%SZ"),
}

payload = canonical_json(unsigned).encode("utf-8")
digest = hashlib.sha256(payload).digest()

import tempfile


def az(cmd: str) -> str:
    return subprocess.check_output(f"az {cmd}", shell=True, text=True).strip()


kid = az(
    f"keyvault key show --vault-name {VAULT} --name {KEY_NAME} --query key.kid -o tsv"
)

body = json.dumps(
    {
        "alg": "RS256",
        "value": base64.urlsafe_b64encode(digest).rstrip(b"=").decode(),
    }
)
with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as bf:
    bf.write(body)
    body_file = bf.name
out = az(
    f'rest --method post --resource https://vault.azure.net --url "{kid}/sign?api-version=7.4" --body "@{body_file}" -o json'
)
sig = json.loads(out)["value"]
# KV returns base64url; executor expects standard base64.
signature = base64.b64encode(
    base64.urlsafe_b64decode(sig + "=" * (-len(sig) % 4))
).decode()

envelope = dict(unsigned)
envelope["signature"] = signature
print(json.dumps({"correlationId": corr, "approvalEnvelope": envelope}, indent=2))
