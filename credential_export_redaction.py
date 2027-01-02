"""Prevent raw wallet credential material from entering generated artifacts.

This transformation is for export copies only. It does not create, rotate,
recover, validate or store a wallet key.
"""

from __future__ import annotations

import re
from typing import Any


def redact_wallet_key_material(value: Any) -> Any:
    """Null private-key fields recursively without mutating the source data."""
    if isinstance(value, dict):
        return {
            key: (
                None
                if re.sub(r"[^a-z0-9]", "", str(key).lower()).endswith("privatekey")
                else redact_wallet_key_material(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact_wallet_key_material(item) for item in value]
    return value
