"""Sovereign quorum signing bridge for the signing portal.

Lets an authenticated portal user cast the AUTHORITATIVE quorum vote
(Ed25519-over-canonical-request, same scheme as
``Scripts/sovereign_sign_quorum.py``) without needing local Python/KV access.

Security model:
  * The pod's dedicated workload identity (``signing-portal-wi``) holds
    Key Vault Secrets User scoped to exactly the five
    ``sovereign-signing-key-*`` secrets — nothing else.
  * The private key is fetched per-sign, used in memory, and never logged,
    stored, or returned. Only the base64 signature leaves this module.
  * Before signing, the derived public key MUST equal the signer's
    ``authorizedSigners`` publicKey in the request — fail closed otherwise.
  * The signer identity comes from the portal session (Entra-authenticated
    email), never from client-supplied fields.

Token acquisition uses the AKS workload-identity federated token file —
no azure-identity SDK required (requests + cryptography only).
"""

from __future__ import annotations

import base64
import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

log = logging.getLogger("signing-portal.quorum")

TENANT_ID = os.getenv("AZURE_TENANT_ID", "")
CLIENT_ID = os.getenv("AZURE_CLIENT_ID", "")
FEDERATED_TOKEN_FILE = os.getenv("AZURE_FEDERATED_TOKEN_FILE", "")
KV_VAULT_URI = os.getenv("AZURE_KEYVAULT_URI", "https://koreconfigsa.vault.azure.net")
REGISTRY_DIR = Path(
    os.getenv("QUORUM_SIGNATURE_REGISTRY", "/data/quorum-signatures")
)

# email -> signerId. Authoritative signer list lives in each request file;
# this map only binds portal identity to signerId.
EMAIL_TO_SIGNER = {
    "bryan@korenet.cloud": "bryan-maiden",
    "guy@korenet.cloud": "guy",
    "zaheer@korenet.cloud": "zaheer",
    "buddyf@korenet.cloud": "buddy",
    "millicent@korenet.cloud": "millicent",
}

_TOKEN_CACHE: Dict[str, Any] = {"token": None, "expires": 0.0}


class QuorumSignError(Exception):
    """Fail-closed error — no signature produced."""


def _federated_assertion() -> str:
    try:
        return Path(FEDERATED_TOKEN_FILE).read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise QuorumSignError(f"workload identity token file unreadable: {exc}")


def _kv_token() -> str:
    now = time.time()
    if _TOKEN_CACHE["token"] and now < _TOKEN_CACHE["expires"] - 60:
        return _TOKEN_CACHE["token"]
    if not (TENANT_ID and CLIENT_ID and FEDERATED_TOKEN_FILE):
        raise QuorumSignError("workload identity env incomplete")
    assertion = _federated_assertion()
    resp = requests.post(
        f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/token",
        data={
            "client_id": CLIENT_ID,
            "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
            "client_assertion": assertion,
            "scope": "https://vault.azure.net/.default",
            "grant_type": "client_credentials",
        },
        timeout=15,
    )
    if resp.status_code != 200:
        raise QuorumSignError(f"KV token request failed: HTTP {resp.status_code}")
    body = resp.json()
    _TOKEN_CACHE["token"] = body["access_token"]
    _TOKEN_CACHE["expires"] = now + int(body.get("expires_in", 3600))
    return _TOKEN_CACHE["token"]


def fetch_signing_key(signer_id: str) -> bytes:
    """Fetch sovereign-signing-key-<signer> from KV. Returns raw private key bytes."""
    secret_name = f"sovereign-signing-key-{signer_id}"
    token = _kv_token()
    resp = requests.get(
        f"{KV_VAULT_URI}/secrets/{secret_name}?api-version=7.4",
        headers={"Authorization": f"Bearer {token}"},
        timeout=15,
    )
    if resp.status_code != 200:
        raise QuorumSignError(
            f"KV secret '{secret_name}' fetch failed: HTTP {resp.status_code}"
        )
    value = resp.json().get("value", "")
    try:
        return base64.b64decode(value)
    except Exception as exc:  # noqa: BLE001
        raise QuorumSignError(f"KV secret '{secret_name}' is not base64: {exc}")


def canonical_message(request_doc: Dict[str, Any]) -> bytes:
    """Byte-identical to Scripts/sovereign_sign_quorum.py::_canonical_message."""
    fields = request_doc.get("canonicalPayloadFields", [])
    payload = {k: request_doc.get(k) for k in fields}
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def signer_public_key(request_doc: Dict[str, Any], signer_id: str) -> bytes:
    for s in request_doc.get("authorizedSigners", []):
        if s.get("signerId") == signer_id:
            return base64.b64decode(s["publicKey"])
    raise QuorumSignError(f"'{signer_id}' is not an authorized signer")


def quorum_status(request_doc: Dict[str, Any]) -> Dict[str, Any]:
    distinct = sorted({s.get("signerId") for s in request_doc.get("signatures", [])})
    required = int(request_doc.get("quorumPolicy", {}).get("quorumSize", 3))
    return {
        "signed": distinct,
        "pending": [
            s["signerId"]
            for s in request_doc.get("authorizedSigners", [])
            if s["signerId"] not in distinct
        ],
        "required": required,
        "obtained": len(distinct) >= required,
    }


def sign_quorum_request(request_doc: Dict[str, Any], signer_id: str) -> Dict[str, Any]:
    """Produce the Ed25519 signature for signer_id over the canonical payload.

    Does NOT mutate request_doc — returns the signature block to be merged
    into signatures[] by whoever commits the registration file.
    """
    key_bytes = fetch_signing_key(signer_id)
    try:
        priv = Ed25519PrivateKey.from_private_bytes(key_bytes)
    except Exception as exc:  # noqa: BLE001
        raise QuorumSignError(f"invalid Ed25519 private key for '{signer_id}': {exc}")

    derived_pub = base64.b64encode(priv.public_key().public_bytes_raw()).decode("ascii")
    expected_pub = base64.b64encode(signer_public_key(request_doc, signer_id)).decode("ascii")
    if derived_pub != expected_pub:
        raise QuorumSignError(
            f"private key for '{signer_id}' does not match published public key"
        )

    signature_b64 = base64.b64encode(priv.sign(canonical_message(request_doc))).decode("ascii")
    del priv, key_bytes

    return {
        "signerId": signer_id,
        "signatureB64": signature_b64,
        "signedUtc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + "Z",
        "signedVia": "signing-portal/env-quorum-bridge",
    }


def verify_signature(request_doc: Dict[str, Any], sig: Dict[str, Any]) -> bool:
    """Verify a signatureB64 against the canonical payload + published key."""
    try:
        pub = Ed25519PublicKey.from_public_bytes(signer_public_key(request_doc, sig["signerId"]))
        pub.verify(base64.b64decode(sig["signatureB64"]), canonical_message(request_doc))
        return True
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------------------- registry
def _registry_path(request_id: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in request_id)
    return REGISTRY_DIR / f"{safe}.json"


def registry_read(request_id: str) -> Dict[str, Any]:
    path = _registry_path(request_id)
    if not path.exists():
        return {"requestId": request_id, "signatures": []}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {"requestId": request_id, "signatures": []}


def registry_add(request_id: str, signature: Dict[str, Any]) -> None:
    """Idempotently record a verified portal-minted signature."""
    REGISTRY_DIR.mkdir(parents=True, exist_ok=True)
    reg = registry_read(request_id)
    sigs = [s for s in reg.get("signatures", []) if s.get("signerId") != signature["signerId"]]
    sigs.append(signature)
    reg["signatures"] = sigs
    path = _registry_path(request_id)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(reg, indent=2), encoding="utf-8")
    tmp.replace(path)


def registry_all() -> List[Dict[str, Any]]:
    if not REGISTRY_DIR.exists():
        return []
    out = []
    for p in sorted(REGISTRY_DIR.glob("*.json")):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception:  # noqa: BLE001
            continue
    return out
