"""Inbound webhook authentication and LICK anchoring for PCR.

Banks sign their confirmation-request body with an HMAC-SHA256 shared secret and
send it in the ``X-Kore-Signature`` header (optionally ``sha256=<hex>``). We verify
it with a constant-time comparison and FAIL CLOSED: if the secret is unset or the
signature is missing/invalid, the request is rejected — we never serve confirmation
data to an unauthenticated caller.

LICK anchoring produces an HMAC-SHA256 signature over the canonical response so a
bank can later prove the confirmation we returned is authentic and unaltered.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any, Dict, Optional


def _strip_prefix(sig: str) -> str:
    sig = sig.strip()
    if "=" in sig and sig.split("=", 1)[0].lower() in ("sha256", "hmac-sha256"):
        return sig.split("=", 1)[1].strip()
    return sig


def verify_webhook_signature(
    *, raw_body: bytes, provided_signature: Optional[str], secret: Optional[str]
) -> bool:
    """Constant-time HMAC-SHA256 verification of a webhook body. Fail-closed."""
    if not secret:
        return False
    if not provided_signature:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, _strip_prefix(provided_signature))


def lick_sign(payload: Dict[str, Any], *, key: Optional[str]) -> Optional[str]:
    """LICK-anchor a response payload (HMAC-SHA256 over canonical JSON).

    Returns None when no key is configured — the caller must decide whether that is
    acceptable (observe/dev) or a fail-closed condition. A signature is never faked.
    """
    if not key:
        return None
    canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode(
        "utf-8"
    )
    return hmac.new(key.encode("utf-8"), canonical, hashlib.sha256).hexdigest()
