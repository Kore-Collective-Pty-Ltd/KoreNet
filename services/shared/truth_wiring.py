"""Shared payment-truth wiring helpers (W5 fleet directive).

Thin, optional-import wrappers around ``services/shared/payment_truth.py`` so
each service can adopt the canonical controls without duplicating the
sys.path fallback, the durable JSONL append, or the dedupe-store selection.

Doctrine (identical to payment_truth.py):

* Evidence classes are strictly independent — a transport ACK never implies
  settlement, settlement never implies destination posting, and nothing
  internal ever implies ``beneficiary_credit`` / ``end_to_end``.
* Internal outcome decisions are internal opinions only; they are NEVER
  usable as beneficiary-credit or end-to-end evidence.
* Every helper degrades honestly: when ``payment_truth`` is not importable
  (shared modules not shipped in the image) the helpers return ``None`` /
  no-op rather than crashing — callers decide whether absence is fatal
  (fail-closed) or degraded (fail-open with a logged warning).

Usage in a service::

    import os, sys
    _shared = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "shared"))
    if _shared not in sys.path:
        sys.path.insert(0, _shared)
    try:
        import truth_wiring as tw
    except ImportError:
        tw = None
"""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
from typing import Any, Dict, Mapping, Optional

_log = logging.getLogger("truth_wiring")


def load_payment_truth() -> Optional[Any]:
    """Import ``payment_truth`` (canonical controls) or return ``None``.

    Tries a plain import first (service dir / vendored copy on sys.path),
    then this module's own directory (``services/shared``).
    """
    try:
        import payment_truth as pt  # noqa: PLC0415

        return pt
    except ImportError:
        pass
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        import payment_truth as pt  # noqa: PLC0415

        return pt
    except ImportError:
        return None


_pt = load_payment_truth()


def truth_available() -> bool:
    return _pt is not None


def payment_truth() -> Optional[Any]:
    """The canonical ``payment_truth`` module, or None when unavailable."""
    return _pt


def evidence_classes() -> "frozenset[str]":
    """The canonical EvidenceClass values, or empty when unavailable."""
    if _pt is None:
        return frozenset()
    return frozenset(c.value for c in _pt.EvidenceClass)


def canonical_label(value: Optional[str]) -> Optional[str]:
    """Return ``value`` iff it is a canonical EvidenceClass value, else None.

    Use when surfacing a label that may legitimately be absent — a None or
    unrecognised label is reported as None, never coerced into a class it is
    not (no silent upgrades).
    """
    if not value:
        return None
    return value if value in evidence_classes() else None


class DecisionRecorder:
    """Durable InternalOutcomeDecision writer.

    Wraps ``payment_truth.OutcomeDecisionLog`` (KoreID-chained, in-memory)
    plus an optional JSONL append so decisions survive restart. Decisions are
    internal opinions for a declared scope — they are never evidence of any
    counterparty outcome.

    ``strict=True`` raises when the controls or the durable append are
    unavailable (caller must not proceed); ``strict=False`` (default) logs a
    warning and returns ``None`` so monitoring/audit paths degrade loudly
    instead of crashing.
    """

    def __init__(
        self,
        service: str,
        *,
        log_path: Optional[str] = None,
        decider: Optional[str] = None,
        strict: bool = False,
    ) -> None:
        self.service = service
        self.log_path = (log_path or "").strip()
        self.decider = (decider or f"korenet:{service}").strip()
        self.strict = strict
        self._lock = threading.Lock()
        self._log = _pt.OutcomeDecisionLog() if _pt is not None else None
        self._unavailable_warned = False

    @property
    def available(self) -> bool:
        return self._log is not None

    def _unavailable(self, what: str) -> Optional[Dict[str, Any]]:
        if self.strict:
            raise RuntimeError(f"payment-truth controls unavailable ({what})")
        if not self._unavailable_warned:
            self._unavailable_warned = True
            _log.warning(
                "%s: payment_truth unavailable — outcome decisions are NOT "
                "being recorded durably", self.service,
            )
        return None

    def record(
        self,
        *,
        scope: str,
        decision: str,
        rule_id: str,
        evidence_ref: str = "",
        next_authorised_action: str,
        rule_version: str = "1",
    ) -> Optional[Dict[str, Any]]:
        """Record one InternalOutcomeDecision; returns its dict or None."""
        if self._log is None or _pt is None:
            return self._unavailable("payment_truth import")
        try:
            with self._lock:
                rec = self._log.record(
                    decision=decision,
                    scope=scope,
                    rule_id=rule_id,
                    rule_version=rule_version,
                    decider=self.decider,
                    next_authorised_action=next_authorised_action,
                    evidence_ref=evidence_ref,
                )
        except _pt.PaymentTruthError as exc:
            if self.strict:
                raise RuntimeError(f"outcome decision rejected: {exc}") from exc
            _log.warning("%s: outcome decision rejected: %s", self.service, exc)
            return None
        body = rec.as_dict()
        if self.log_path:
            try:
                parent = os.path.dirname(self.log_path)
                if parent:
                    os.makedirs(parent, exist_ok=True)
                with open(self.log_path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(body, sort_keys=True) + "\n")
            except OSError as exc:
                if self.strict:
                    raise RuntimeError(
                        f"outcome decision log is not durable: {exc}"
                    ) from exc
                _log.error(
                    "%s: outcome decision log append failed (%s) — decision "
                    "recorded in memory only", self.service, exc,
                )
        return body


def build_dedupe(
    payment_truth_module: Any,
    *,
    path: Optional[str] = None,
    service: str = "service",
) -> Optional[Any]:
    """Build a ``PaymentDedupe`` on a durable JSONL store when ``path`` is set,
    else an in-memory store. Returns None when payment_truth is unavailable —
    callers on mutation paths should treat None as fail-closed or degrade
    explicitly (never silently resubmit)."""
    if payment_truth_module is None:
        _log.warning(
            "%s: payment_truth unavailable — no canonical dedupe store", service
        )
        return None
    store = (
        payment_truth_module.JsonlDedupeStore(path)
        if path
        else payment_truth_module.InMemoryDedupeStore()
    )
    return payment_truth_module.PaymentDedupe(store)


def instruction_digest(instruction: Mapping[str, Any]) -> str:
    """Canonical instruction hash via payment_truth, or a stable local sha256
    fallback when the canonical module is unavailable."""
    if _pt is not None:
        return _pt.instruction_digest(instruction)
    import hashlib

    return hashlib.sha256(
        json.dumps(dict(instruction), sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
