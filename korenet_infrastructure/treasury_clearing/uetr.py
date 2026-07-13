"""Enhancement #8 — UETR Normalization and Traceability Service.

KoreNet doctrine fixes the canonical UETR as **exactly 36 alphanumeric
characters with no hyphens**. This service is the single choke-point for
generating, normalizing and validating UETRs so the invariant holds end to end.

``normalize`` is fail-closed: it strips hyphens/whitespace/casing noise but
refuses anything that does not resolve to exactly 36 alphanumerics (e.g. a bare
32-hex UUID), rather than silently padding it.
"""

from __future__ import annotations

import re
import secrets
import string
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .errors import UetrFormatError

_CANON_RE = re.compile(r"^[A-Za-z0-9]{36}$")
_ALPHABET = string.ascii_uppercase + string.digits


@dataclass
class UetrTrace:
    uetr: str
    created_at: str
    hops: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"uetr": self.uetr, "created_at": self.created_at, "hops": list(self.hops)}


class UetrService:
    """Centralized UETR generation / validation / tracking."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._traces: Dict[str, UetrTrace] = {}

    # ── format primitives ───────────────────────────────────────────────
    @staticmethod
    def is_valid(value: str) -> bool:
        return isinstance(value, str) and bool(_CANON_RE.match(value))

    @staticmethod
    def normalize(value: str) -> str:
        """Return the canonical 36-alphanumeric form or raise ``UetrFormatError``."""
        if not isinstance(value, str):
            raise UetrFormatError("UETR must be a string")
        stripped = re.sub(r"[\s\-]", "", value)
        if not _CANON_RE.match(stripped):
            raise UetrFormatError(
                f"UETR '{value}' is not 36 alphanumeric characters after "
                f"hyphen/space removal (got {len(stripped)} chars); refusing to pad"
            )
        return stripped

    @classmethod
    def validate(cls, value: str) -> str:
        """Assert canonical form and return it (identity for valid input)."""
        if not cls.is_valid(value):
            raise UetrFormatError(
                f"UETR '{value}' is not exactly 36 alphanumeric characters"
            )
        return value

    def generate(self, *, prefix: str = "") -> str:
        """Generate a fresh canonical UETR (36 alphanumerics, cryptographically random).

        An optional short alphanumeric ``prefix`` (e.g. corridor tag) may be
        embedded while preserving the 36-char total.
        """
        prefix = re.sub(r"[^A-Za-z0-9]", "", prefix).upper()
        if len(prefix) > 8:
            raise UetrFormatError("UETR prefix must be <= 8 alphanumeric chars")
        body_len = 36 - len(prefix)
        body = "".join(secrets.choice(_ALPHABET) for _ in range(body_len))
        uetr = f"{prefix}{body}"
        return self.validate(uetr)

    # ── traceability ────────────────────────────────────────────────────
    def open_trace(self, uetr: str) -> UetrTrace:
        uetr = self.validate(uetr)
        with self._lock:
            trace = self._traces.get(uetr)
            if trace is None:
                trace = UetrTrace(
                    uetr=uetr, created_at=datetime.now(timezone.utc).isoformat()
                )
                self._traces[uetr] = trace
            return trace

    def record_hop(self, uetr: str, stage: str, detail: str = "") -> UetrTrace:
        trace = self.open_trace(uetr)
        with self._lock:
            trace.hops.append(
                {
                    "stage": stage,
                    "detail": detail,
                    "at": datetime.now(timezone.utc).isoformat(),
                }
            )
            return trace

    def get_trace(self, uetr: str) -> Optional[UetrTrace]:
        with self._lock:
            return self._traces.get(self.normalize(uetr))
