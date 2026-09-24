"""Resolve LICK HMAC key for api/fastapi endpoints (fail-closed in production)."""

from __future__ import annotations

import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)

_ENV_ALIASES = (
    "KORE_LICK_HMAC_KEY",
    "LICK_HMAC_KEY",
    "UNIVERSAL_LICK_HMAC_KEY",
    "LICK_HMAC_SECRET",
    "LICK__HmacKey",
)


def _production_gate() -> bool:
    return os.environ.get("KORENET_PRODUCTION", "").strip().lower() in (
        "1",
        "true",
        "yes",
    ) or os.environ.get("NO_STUBS", "").strip().lower() in ("1", "true", "yes")


def lick_key_string() -> Optional[str]:
    """Return LICK key string from env aliases or Key Vault shim."""
    for name in _ENV_ALIASES:
        value = os.environ.get(name)
        if value:
            return value

    if os.environ.get("KORENET_DEV_VOLATILE") and not _production_gate():
        return None

    try:
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure

        raw = fetch_lick_hmac_key_from_azure()
        return raw.decode("utf-8", errors="replace")
    except Exception as exc:
        if _production_gate():
            raise RuntimeError(
                "LICK HMAC key is required in production but could not be resolved"
            ) from exc
        logger.warning("LICK key unavailable (non-production): %s", exc)
        return None


def require_lick_key_string() -> str:
    key = lick_key_string()
    if not key:
        raise RuntimeError("LICK HMAC key is required but not configured")
    return key
