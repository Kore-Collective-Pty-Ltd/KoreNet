"""
LICK signing module for sovereignty proof documents.

Computes HMAC-SHA256 signatures for document payloads using the
KORE_LICK_HMAC_KEY from the environment. Fail-closed: raises if
the key is missing.

Version: 7.7.7
"""

import base64
import hashlib
import hmac
import json
import os
from datetime import datetime, timezone
from typing import Any, Dict


def _get_hmac_key() -> bytes:
    key = (
        os.environ.get("KORE_LICK_HMAC_KEY")
        or os.environ.get("LICK_HMAC_SECRET")
        or os.environ.get("UNIVERSAL_LICK_SECRET")
    )
    if not key:
        raise RuntimeError(
            "KORE_LICK_HMAC_KEY / LICK_HMAC_SECRET / UNIVERSAL_LICK_SECRET not set. "
            "Sovereignty documents require LICK signing — fail-closed."
        )
    return key.encode("utf-8")


def lick_sign(payload: Dict[str, Any]) -> Dict[str, str]:
    """Sign a dict payload with LICK HMAC-SHA256.

    Returns a dict with:
      - signature: base64-encoded HMAC-SHA256
      - signed_at: ISO-8601 UTC timestamp
      - digest: SHA-256 hex digest of the canonical payload
      - sign_method: 'hmac-sha256-lick-v7'
    """
    key = _get_hmac_key()
    canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")

    sig = hmac.new(
        key, (canonical + "\n" + ts).encode("utf-8"), hashlib.sha256
    ).digest()
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    return {
        "signature": base64.b64encode(sig).decode("ascii"),
        "signed_at": ts,
        "digest": digest,
        "sign_method": "hmac-sha256-lick-v7",
    }


def lick_document_hash(pdf_bytes: bytes) -> str:
    """Compute a LICK-anchored SHA-256 hash of raw PDF bytes."""
    key = _get_hmac_key()
    return hmac.new(key, pdf_bytes, hashlib.sha256).hexdigest()
