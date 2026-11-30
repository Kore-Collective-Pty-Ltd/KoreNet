"""Canonical JSON, SHA-256 digests and DECIMAL_STRING money parsing."""

from __future__ import annotations

import hashlib
import json
import re
from decimal import Decimal
from typing import Any, Mapping

DIGEST_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")
_DECIMAL_STRING = re.compile(r"^-?(0|[1-9]\d*)(\.\d+)?$")


class MoneyFormatError(ValueError):
    """A monetary value is not an exact DECIMAL_STRING."""


def canonical_json(value: Any) -> str:
    """Sorted-key, compact JSON - the canonical form every digest is taken over."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def sha256_of(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def compute_manifest_digest(manifest: Mapping[str, Any]) -> str:
    """Digest over every manifest field except ``manifestDigest`` itself."""
    return sha256_of({k: v for k, v in manifest.items() if k != "manifestDigest"})


def parse_decimal_string(value: Any) -> Decimal:
    """Parse an exact decimal string. Floats, ints, exponents and blanks are rejected."""
    if not isinstance(value, str) or not _DECIMAL_STRING.fullmatch(value):
        raise MoneyFormatError(
            f"monetary value must be a DECIMAL_STRING, got {value!r}"
        )
    return Decimal(value)
