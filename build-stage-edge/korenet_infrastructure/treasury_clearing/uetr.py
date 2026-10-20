"""Enhancement #8 — UETR Normalization and Traceability Service.

KoreNet doctrine fixes the **internal, canonical** UETR as **exactly 36
alphanumeric characters with no hyphens**. This service is the single
choke-point for generating, normalizing and validating that internal UETR so
the invariant holds end to end.

``normalize`` is fail-closed: it strips hyphens/whitespace/casing noise but
refuses anything that does not resolve to exactly 36 alphanumerics (e.g. a bare
32-hex UUID), rather than silently padding it.

Wire anchoring (SWIFT gpi)
--------------------------
The internal 36-alphanumeric UETR is the KoreNet correlation key. It is **not**
the identifier that travels on the SWIFT wire: SWIFT gpi mandates a canonical
lowercase, hyphenated, version-4 UUID (Block 3, Tag 121). Rather than lossily
coerce between the two incompatible forms, this service lets a flow **anchor**
its internal UETR to the real SWIFT wire UETR (:meth:`UetrService.anchor_wire`)
and look it back up (:meth:`UetrService.wire_for`). The anchor is validated as a
canonical SWIFT UUIDv4 and, once set, is immutable — re-anchoring to a different
wire value fails closed. This is the durable fix for the class of incident where
a locally-generated identifier was never tied to the SWIFT Tag actually
transmitted to the counterparty bank.
"""

from __future__ import annotations

import re
import secrets
import string
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .errors import UetrAnchorConflict, UetrFormatError, UetrWireFormatError

_CANON_RE = re.compile(r"^[A-Za-z0-9]{36}$")
# Canonical SWIFT gpi wire UETR: lowercase, hyphenated, RFC 4122 version-4 UUID.
# Version nibble fixed to 4; variant nibble constrained to 8/9/a/b.
_SWIFT_WIRE_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)
_ALPHABET = string.ascii_uppercase + string.digits


@dataclass
class UetrTrace:
    uetr: str
    created_at: str
    hops: List[Dict[str, str]] = field(default_factory=list)
    # The SWIFT gpi wire UETR (lowercase hyphenated UUIDv4) this internal UETR
    # is anchored to, if any. Set once via ``UetrService.anchor_wire``.
    wire_uetr: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "uetr": self.uetr,
            "created_at": self.created_at,
            "hops": list(self.hops),
            "wire_uetr": self.wire_uetr,
        }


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

    # ── SWIFT wire form ─────────────────────────────────────────────────
    @staticmethod
    def is_valid_wire(value: str) -> bool:
        """True iff ``value`` is a canonical SWIFT gpi wire UETR.

        The SWIFT wire UETR is a lowercase, hyphenated, RFC 4122 version-4 UUID
        (36 characters including hyphens) as required on Block 3 / Tag 121.
        """
        return isinstance(value, str) and bool(_SWIFT_WIRE_RE.match(value))

    @classmethod
    def validate_wire(cls, value: str) -> str:
        """Assert canonical SWIFT wire form and return it, else fail closed."""
        if not cls.is_valid_wire(value):
            raise UetrWireFormatError(
                f"wire UETR '{value}' is not a canonical lowercase hyphenated "
                f"UUIDv4 (SWIFT gpi Tag 121 form); refusing to anchor"
            )
        return value

    @classmethod
    def generate_wire(cls) -> str:
        """Generate a fresh canonical SWIFT gpi wire UETR.

        Returns a lowercase, hyphenated, RFC 4122 version-4 UUID (the exact form
        SWIFT gpi mandates on Block 3 / Tag 121). This is the single authoritative
        source for *wire* UETRs; use :meth:`generate` for the internal correlation
        UETR and :meth:`anchor_wire` to tie the two together. The result is
        self-validated so a non-conforming platform ``uuid`` implementation fails
        closed rather than emitting an invalid wire value.
        """
        return cls.validate_wire(str(uuid.uuid4()))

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

    # ── wire anchoring (SWIFT gpi) ──────────────────────────────────────
    def anchor_wire(self, uetr: str, wire_uetr: str) -> UetrTrace:
        """Anchor an internal UETR to its real SWIFT wire UETR (fail closed).

        ``uetr`` must be the canonical 36-alphanumeric internal form and
        ``wire_uetr`` the canonical SWIFT gpi lowercase hyphenated UUIDv4.
        The anchor is immutable: anchoring the same wire value again is
        idempotent, but anchoring a *different* wire value raises
        :class:`~korenet_infrastructure.treasury_clearing.errors.UetrAnchorConflict`.
        """
        internal = self.validate(uetr)
        wire = self.validate_wire(wire_uetr)
        trace = self.open_trace(internal)
        with self._lock:
            if trace.wire_uetr is not None and trace.wire_uetr != wire:
                raise UetrAnchorConflict(
                    f"internal UETR '{internal}' is already anchored to wire "
                    f"'{trace.wire_uetr}'; refusing to re-anchor to '{wire}'"
                )
            trace.wire_uetr = wire
            return trace

    def wire_for(self, uetr: str) -> Optional[str]:
        """Return the anchored SWIFT wire UETR for an internal UETR, or None."""
        trace = self.get_trace(uetr)
        return trace.wire_uetr if trace is not None else None
