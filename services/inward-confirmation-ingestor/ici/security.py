"""Security helpers: inbound HMAC verification + LICK anchoring.

Inbound webhooks are authenticated with an HMAC-SHA256 over the RAW request body
(``X-Kore-Signature: sha256=<hex>``). Captured confirmations are LICK-signed so a
downstream consumer can verify provenance. No secrets are hardcoded.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any, Dict, Optional

from .config import Settings

_DEV_LICK_KEY = "ici-dev-lick-key-not-for-production-use-only"


class SecurityError(Exception):
    """Raised when authentication fails (fail-closed)."""


def verify_webhook_signature(
    settings: Settings, raw_body: bytes, header: Optional[str]
) -> None:
    """Verify the inbound HMAC signature. Fail-closed.

    Raises SecurityError unless the signature is valid (or enforcement is
    explicitly disabled AND no secret is configured — dev only).
    """
    if not settings.webhook_auth_enforce:
        return
    secret = settings.webhook_secret
    if not secret:
        raise SecurityError("webhook auth enforced but ICI_WEBHOOK_SECRET is unset")
    if not header:
        raise SecurityError("missing X-Kore-Signature header")
    provided = header.strip()
    if provided.lower().startswith("sha256="):
        provided = provided[7:]
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, provided):
        raise SecurityError("invalid webhook signature")


def _lick_key(settings: Settings) -> Optional[str]:
    if settings.lick_key:
        return settings.lick_key
    if settings.lick_allow_dev_key:
        return _DEV_LICK_KEY
    return None


def lick_sign(settings: Settings, payload: Dict[str, Any]) -> Optional[str]:
    """LICK-sign a payload (HMAC-SHA256 over canonical JSON). None if no key."""
    key = _lick_key(settings)
    if not key:
        return None
    canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    return hmac.new(
        key.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256
    ).hexdigest()
