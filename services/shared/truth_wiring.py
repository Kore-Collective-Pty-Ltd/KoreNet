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
from contextlib import contextmanager
from typing import Any, Dict, Mapping, Optional

_log = logging.getLogger("truth_wiring")


class DecisionResolutionError(Exception):
    """Fail-closed rejection of a caller-supplied decision reference.

    Carries the HTTP status the service surface should return: 409 for an
    absent, unresolved, tampered, out-of-scope or ``fail_closed`` decision;
    503 when the controls needed to verify the decision are unavailable.
    """

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


class IdempotencyConflict(Exception):
    """Same idempotency key replayed with a different payload, or a key left
    mid-flight without a stored result — always fail closed (409)."""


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
        # Durable decision index: decision_id -> record body. Hydrated once
        # from the JSONL log so decisions recorded before a restart still
        # resolve; new records are added on ``record``.
        self._index: Dict[str, Dict[str, Any]] = {}
        self._index_loaded = False

    @property
    def available(self) -> bool:
        return self._log is not None

    def _hydrate_index(self) -> None:
        """Load recorded decisions from the JSONL log into ``_index`` (once).

        An unreadable log fails closed: the index is cleared so no decision
        resolves that cannot be proven durable.
        """
        if self._index_loaded:
            return
        self._index_loaded = True
        if not self.log_path or not os.path.isfile(self.log_path):
            return
        try:
            with open(self.log_path, "r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except ValueError:
                        continue
                    did = str(rec.get("decision_id") or "").strip()
                    if did:
                        self._index[did] = rec
        except OSError as exc:
            _log.error(
                "%s: decision log unreadable (%s) — no decision will resolve "
                "(fail-closed)", self.service, exc,
            )
            self._index.clear()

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
        strict: Optional[bool] = None,
    ) -> Optional[Dict[str, Any]]:
        """Record one InternalOutcomeDecision; returns its dict or None.

        ``strict`` overrides the instance flag for this call: when true,
        unavailability / rejection / durability failures raise
        ``RuntimeError`` instead of degrading — use on endpoints whose whole
        purpose is to mint a resolvable decision.
        """
        strict_mode = self.strict if strict is None else strict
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
            if strict_mode:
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
                if strict_mode:
                    raise RuntimeError(
                        f"outcome decision log is not durable: {exc}"
                    ) from exc
                _log.error(
                    "%s: outcome decision log append failed (%s) — decision "
                    "recorded in memory only", self.service, exc,
                )
        with self._lock:
            self._hydrate_index()
            self._index[body["decision_id"]] = body
        return body

    def resolve(
        self,
        decision: Any,
        *,
        context: str = "outcome",
        scope: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Resolve ``decision`` to a server-recorded InternalOutcomeDecision.

        Caller-minted decision objects are never trusted: only the durable
        record indexed by ``decision_id`` is returned. Any decision fields
        the caller echoed alongside the id must match the record exactly —
        a mismatch is a tamper attempt (fail closed). A recorded
        ``fail_closed`` decision refuses the guarded action. When ``scope``
        is given, the record must be scoped to it exactly.

        Raises ``DecisionResolutionError`` (never returns a falsy stand-in).
        """
        if self._log is None or _pt is None:
            raise DecisionResolutionError(
                503,
                f"{context}: payment-truth controls unavailable — cannot "
                "verify the decision (fail-closed)",
            )
        if not isinstance(decision, Mapping):
            raise DecisionResolutionError(
                409,
                f"{context}: decision must be an object carrying the "
                "decision_id of a server-recorded outcome decision",
            )
        did = str(
            decision.get("decision_id") or decision.get("decisionId") or ""
        ).strip()
        if not did:
            raise DecisionResolutionError(
                409,
                f"{context}: decision_id of a recorded outcome decision is "
                "required — inline/caller-minted decisions are rejected "
                "(fail-closed)",
            )
        with self._lock:
            self._hydrate_index()
            rec = self._index.get(did)
        if rec is None:
            raise DecisionResolutionError(
                409,
                f"{context}: decision_id {did!r} does not resolve to a "
                "recorded outcome decision",
            )
        aliases = {
            "decision": ("decision", "verdict"),
            "scope": ("scope",),
            "rule_id": ("rule_id", "rule"),
            "rule_version": ("rule_version", "ruleVersion"),
            "evidence_ref": ("evidence_ref", "evidence"),
            "decider": ("decider",),
            "next_authorised_action": ("next_authorised_action", "nextAction"),
        }
        for canonical, names in aliases.items():
            supplied = ""
            for name in names:
                value = str(decision.get(name) or "").strip()
                if value:
                    supplied = value
                    break
            recorded = str(rec.get(canonical) or "").strip()
            if supplied and recorded and supplied != recorded:
                raise DecisionResolutionError(
                    409,
                    f"{context}: decision field {canonical!r} does not match "
                    "the recorded decision — refusing caller-amended "
                    "authority (fail-closed)",
                )
        if str(rec.get("decision")) == "fail_closed":
            raise DecisionResolutionError(
                409,
                f"{context}: recorded decision {did} is fail_closed — "
                "refusing to mark this outcome; reconciliation continues",
            )
        if scope is not None and str(rec.get("scope") or "") != str(scope):
            raise DecisionResolutionError(
                409,
                f"{context}: recorded decision {did} is scoped to "
                f"{rec.get('scope')!r}, not {scope!r} — refusing "
                "out-of-scope authority (fail-closed)",
            )
        return rec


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


class IdempotencyGuard:
    """Durable idempotency-key guard for value-adjacent mutations.

    Backed by ``payment_truth.JsonlDedupeStore`` (fsynced JSONL append plus a
    cross-process lockfile) when ``log_path`` is set, else an in-memory store.
    Semantics (fail closed):

      * new key                    -> ``lookup`` returns ``None``; the caller
                                      executes the mutation then ``complete``.
      * same key + same payload    -> ``lookup`` returns the stored response;
                                      the caller MUST replay it and MUST NOT
                                      re-execute the mutation.
      * same key + different payload, or a key left without a stored result
        (process died mid-flight)  -> ``IdempotencyConflict`` — never guess.

    ``exclusive()`` holds the store's cross-process lock so the
    lookup -> mutate -> complete sequence is serialised across replicas.
    """

    def __init__(self, service: str, *, log_path: Optional[str] = None) -> None:
        self.service = service
        self.log_path = (log_path or "").strip()
        self._lock = threading.Lock()
        self._store: Any = None
        if _pt is not None:
            try:
                self._store = (
                    _pt.JsonlDedupeStore(self.log_path)
                    if self.log_path
                    else _pt.InMemoryDedupeStore()
                )
            except Exception as exc:  # noqa: BLE001 - degrade to unavailable
                _log.error(
                    "%s: idempotency store unavailable (%s) — guarded "
                    "mutations will fail closed", service, exc,
                )
                self._store = None

    @property
    def available(self) -> bool:
        return self._store is not None

    @staticmethod
    def fingerprint(payload: Mapping[str, Any]) -> str:
        """Canonical digest of the mutation payload for conflict detection."""
        return instruction_digest(dict(payload))

    @contextmanager
    def exclusive(self):
        """Serialise lookup -> mutate -> complete across threads/processes."""
        store_lock = getattr(self._store, "exclusive", None)
        if callable(store_lock):
            with store_lock():
                yield
        else:
            with self._lock:
                yield

    def _store_key(self, scope: str, key: str) -> str:
        return f"{scope}:{key}"

    def lookup(
        self, scope: str, key: str, fingerprint: str
    ) -> Optional[Dict[str, Any]]:
        """Return the stored response for a replayed key, else ``None``.

        Raises ``IdempotencyConflict`` on payload mismatch or an unfinished
        prior attempt — both fail closed.
        """
        if self._store is None:
            raise IdempotencyConflict(
                f"{self.service}: idempotency controls unavailable — "
                "refusing unguarded mutation (fail-closed)"
            )
        rec = self._store.get(self._store_key(scope, key))
        if rec is None:
            return None
        if str(rec.get("fingerprint") or "") != fingerprint:
            raise IdempotencyConflict(
                f"{self.service}: idempotency key {key!r} was already used "
                "with a different payload — refusing (fail-closed)"
            )
        response = rec.get("response")
        if response is None:
            raise IdempotencyConflict(
                f"{self.service}: idempotency key {key!r} has a prior "
                "attempt with no recorded result — refusing to guess "
                "(fail-closed, reconcile manually)"
            )
        return dict(response)

    def complete(
        self,
        scope: str,
        key: str,
        fingerprint: str,
        response: Mapping[str, Any],
    ) -> None:
        """Persist the response for ``key`` after a successful mutation."""
        if self._store is None:
            raise IdempotencyConflict(
                f"{self.service}: idempotency controls unavailable — "
                "refusing unguarded mutation (fail-closed)"
            )
        with self.exclusive():
            self._store.put(
                self._store_key(scope, key),
                {
                    "fingerprint": fingerprint,
                    "response": dict(response),
                    "service": self.service,
                },
            )
