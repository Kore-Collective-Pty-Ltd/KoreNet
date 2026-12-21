"""Transaction flight recorder + settlement-recovery read model (OMP-W007).

An append-only, KoreID-chained record of every state transition a transaction
takes across KoreNet rails, plus a read-only settlement-recovery status view
computed from that record. This is the "black box" for payments: for any
transaction you can replay exactly what happened, in order, with which
evidence, and see what (if anything) needs recovery attention.

Doctrine (mirrors ``audit_evidence`` / ``bank_acknowledgement_guard``):

* IMMUTABLE — events are append-only; there is no update or delete path. Each
  event id is a KoreID hash-chained to the previous event of the same
  transaction, so tampering with history breaks the chain (``verify_chain``).
* FAIL-CLOSED — a counterparty outcome (``BANK_ACKNOWLEDGED``, ``SETTLED``)
  cannot be recorded without evidence refs carrying a counterparty-issued
  ``reference``, a ``source``, and a non-internal ``channel``. Internal
  KoreNet components cannot author bank evidence.
* PROPOSE-ONLY — the recovery read model *proposes* actions (reconcile,
  manual review, escalate). It never executes anything and never moves money.
* AUDITED — every recorded event is also emitted to the optional
  ``event_sink`` so deployments can forward to Service Bus / Teams.

Pure standard library, deterministic (injectable clock), offline-testable.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "FlightRecorderError",
    "FlightEvent",
    "SettlementRecoveryStatus",
    "TransactionFlightRecorder",
]

_TYPE = "TFLIGHT"
_DOMAIN = "SETTLE"


class FlightRecorderError(Exception):
    """Raised on any flight-recorder rule violation. Fail-closed."""


# Canonical transaction states. Anything outside this set is rejected.
STATES = frozenset(
    {
        "INITIATED",
        "SUBMITTED",
        "BANK_ACKNOWLEDGED",
        "SETTLED",
        "FAILED",
        "RETURNED",
        "RECOVERY_REQUESTED",
    }
)

# States that assert a counterparty outcome and therefore REQUIRE evidence.
# Same doctrine as bank_acknowledgement_guard: KoreNet state is not an ack.
_EVIDENCE_REQUIRED_STATES = frozenset({"BANK_ACKNOWLEDGED", "SETTLED"})

# Allowed state machine. Recovery is propose-only: RECOVERY_REQUESTED may only
# be *recorded* (by an operator/audited path) and the only forward path is a
# fresh SUBMITTED attempt — never an automatic retry.
_TRANSITIONS: Dict[Optional[str], frozenset] = {
    None: frozenset({"INITIATED"}),
    "INITIATED": frozenset({"SUBMITTED", "FAILED"}),
    "SUBMITTED": frozenset({"BANK_ACKNOWLEDGED", "FAILED", "RETURNED"}),
    "BANK_ACKNOWLEDGED": frozenset({"SETTLED", "FAILED", "RETURNED"}),
    "SETTLED": frozenset({"RETURNED"}),
    "FAILED": frozenset({"RECOVERY_REQUESTED"}),
    "RETURNED": frozenset({"RECOVERY_REQUESTED", "SUBMITTED"}),
    "RECOVERY_REQUESTED": frozenset({"SUBMITTED"}),
}

# Channels that describe KoreNet talking to itself (same doctrine as
# bank_acknowledgement_guard._INTERNAL_CHANNELS).
_INTERNAL_CHANNELS = {
    "KORENET_SENTINEL",
    "KORENET",
    "SENTINEL",
    "INTERNAL",
    "SIMULATED",
    "FORCED",
    "SELF",
    "LOCAL",
}

# Terminal-ish states the recovery read model watches.
_FAILURE_STATES = frozenset({"FAILED", "RETURNED"})
_SETTLED_STATES = frozenset({"SETTLED"})


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _canon(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
    ).encode("utf-8")


def _require_text(value: Any, field_name: str) -> str:
    text = str(value or "").strip()
    if not text:
        raise FlightRecorderError(f"{field_name} is required")
    return text


def _validate_evidence(evidence: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """Validate evidence refs; return normalised copies.

    Each entry must carry a non-empty ``reference`` (the counterparty's own
    reference), ``source`` (who issued it) and ``channel`` (how it arrived).
    A channel naming an internal KoreNet component is rejected — our own
    assertion is not bank evidence.
    """
    if not evidence:
        raise FlightRecorderError("evidence is required for this state")
    out: List[Dict[str, Any]] = []
    for i, entry in enumerate(evidence):
        if not isinstance(entry, Mapping):
            raise FlightRecorderError(f"evidence[{i}] must be a mapping")
        reference = str(entry.get("reference", "")).strip()
        source = str(entry.get("source", "")).strip()
        channel = str(entry.get("channel", "")).strip()
        if not (reference and source and channel):
            raise FlightRecorderError(
                f"evidence[{i}] requires non-empty 'reference', 'source' and "
                "'channel' — an evidence ref without a counterparty reference "
                "is not evidence"
            )
        if channel.upper().replace("-", "_") in _INTERNAL_CHANNELS:
            raise FlightRecorderError(
                f"evidence[{i}] channel {channel!r} is an internal KoreNet "
                "component; internal state cannot author counterparty evidence"
            )
        normalised = dict(entry)
        normalised["reference"] = reference
        normalised["source"] = source
        normalised["channel"] = channel
        out.append(normalised)
    return out


@dataclass(frozen=True)
class FlightEvent:
    """A single immutable transaction-flight event."""

    id: str
    transaction_id: str
    correlation_id: str
    rail: str
    state: str
    from_state: Optional[str]
    evidence: Sequence[Dict[str, Any]]
    actor: str
    note: str
    at: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "transaction_id": self.transaction_id,
            "correlation_id": self.correlation_id,
            "rail": self.rail,
            "state": self.state,
            "from_state": self.from_state,
            "evidence": [dict(e) for e in self.evidence],
            "actor": self.actor,
            "note": self.note,
            "at": self.at.isoformat(),
        }


@dataclass(frozen=True)
class SettlementRecoveryStatus:
    """Read-only recovery view for one transaction.

    ``proposed_actions`` are PROPOSALS ONLY — a human or a separately-gated
    runbook must action them. Nothing here moves money.
    """

    transaction_id: str
    correlation_id: str
    current_state: str
    event_count: int
    last_event_id: str
    evidence_refs: Sequence[Dict[str, Any]]
    gaps: Sequence[str]
    proposed_actions: Sequence[Dict[str, str]]
    chain_verified: bool
    as_of: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "transaction_id": self.transaction_id,
            "correlation_id": self.correlation_id,
            "current_state": self.current_state,
            "event_count": self.event_count,
            "last_event_id": self.last_event_id,
            "evidence_refs": [dict(e) for e in self.evidence_refs],
            "gaps": list(self.gaps),
            "proposed_actions": [dict(a) for a in self.proposed_actions],
            "chain_verified": self.chain_verified,
            "as_of": self.as_of.isoformat(),
        }


class TransactionFlightRecorder:
    """Append-only per-transaction flight recorder with KoreID hash-chain."""

    def __init__(
        self,
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._events: List[FlightEvent] = []

    # ------------------------------------------------------------- internals
    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def _tx_events(self, transaction_id: str) -> List[FlightEvent]:
        return [e for e in self._events if e.transaction_id == transaction_id]

    @staticmethod
    def _mint_event_id(
        transaction_id: str,
        correlation_id: str,
        rail: str,
        state: str,
        from_state: Optional[str],
        evidence: Sequence[Mapping[str, Any]],
        actor: str,
        note: str,
        at: datetime,
        parent: str,
    ) -> str:
        return koreid.mint(
            _TYPE,
            _DOMAIN,
            {
                "transaction_id": transaction_id,
                "correlation_id": correlation_id,
                "rail": rail,
                "state": state,
                "from_state": from_state,
                "evidence": [dict(e) for e in evidence],
                "actor": actor,
                "note": note,
                "at": at.isoformat(),
            },
            parent=parent,
            when=at,
        )

    # ---------------------------------------------------------------- record
    def record(
        self,
        transaction_id: str,
        correlation_id: str,
        rail: str,
        state: str,
        *,
        evidence: Optional[Sequence[Mapping[str, Any]]] = None,
        actor: str = "system",
        note: str = "",
    ) -> FlightEvent:
        """Append one immutable flight event. Fail-closed on bad input."""
        tx = _require_text(transaction_id, "transaction_id")
        corr = _require_text(correlation_id, "correlation_id")
        rail_norm = _require_text(rail, "rail").upper()
        state_norm = str(state or "").strip().upper()
        actor_norm = _require_text(actor, "actor")

        if state_norm not in STATES:
            raise FlightRecorderError(
                f"unknown transaction state {state!r}; allowed: "
                f"{sorted(STATES)}"
            )

        prior = self._tx_events(tx)
        if prior:
            # Identity is immutable: a transaction cannot change correlation.
            if prior[0].correlation_id != corr:
                raise FlightRecorderError(
                    f"correlation_id mismatch for transaction {tx!r}: "
                    f"recorded {prior[0].correlation_id!r}, got {corr!r}"
                )
            current = prior[-1].state
            allowed = _TRANSITIONS.get(current, frozenset())
            if state_norm not in allowed:
                raise FlightRecorderError(
                    f"illegal state transition {current} -> {state_norm} "
                    f"for transaction {tx!r}"
                )
            from_state: Optional[str] = current
            parent = prior[-1].id
        else:
            if state_norm != "INITIATED":
                raise FlightRecorderError(
                    f"first flight event for {tx!r} must be INITIATED, "
                    f"got {state_norm!r}"
                )
            from_state = None
            parent = koreid.GENESIS_ROOT

        ev_list = list(evidence or [])
        if state_norm in _EVIDENCE_REQUIRED_STATES:
            ev_list = _validate_evidence(ev_list)
        else:
            # Optional evidence is still validated when supplied.
            ev_list = _validate_evidence(ev_list) if ev_list else []

        when = self._clock().astimezone(timezone.utc)
        kid = self._mint_event_id(
            tx, corr, rail_norm, state_norm, from_state, ev_list, actor_norm,
            str(note or ""), when, parent,
        )
        event = FlightEvent(
            id=kid,
            transaction_id=tx,
            correlation_id=corr,
            rail=rail_norm,
            state=state_norm,
            from_state=from_state,
            evidence=tuple(ev_list),
            actor=actor_norm,
            note=str(note or ""),
            at=when,
        )
        self._events.append(event)
        self._emit(
            "flight.event.recorded",
            {
                "id": kid,
                "transaction_id": tx,
                "correlation_id": corr,
                "rail": rail_norm,
                "state": state_norm,
            },
        )
        return event

    # --------------------------------------------------------------- queries
    def replay(self, transaction_id: str) -> List[Dict[str, Any]]:
        """Ordered flight history for a transaction (read-only)."""
        tx = _require_text(transaction_id, "transaction_id")
        return [e.as_dict() for e in self._tx_events(tx)]

    def timeline(self, correlation_id: str) -> List[Dict[str, Any]]:
        """All flight events across transactions for a correlation id."""
        corr = _require_text(correlation_id, "correlation_id")
        return [
            e.as_dict()
            for e in self._events
            if e.correlation_id == corr
        ]

    def verify_chain(self, transaction_id: str) -> bool:
        """Recompute every KoreID in the transaction chain; True iff intact."""
        tx = _require_text(transaction_id, "transaction_id")
        events = self._tx_events(tx)
        for i, e in enumerate(events):
            expected_parent = (
                events[i - 1].id if i > 0 else koreid.GENESIS_ROOT
            )
            # Rebuild the id from the recorded fields.
            recomputed = self._mint_event_id(
                e.transaction_id,
                e.correlation_id,
                e.rail,
                e.state,
                e.from_state,
                e.evidence,
                e.actor,
                e.note,
                e.at,
                expected_parent,
            )
            if recomputed != e.id:
                return False
        return True

    # ------------------------------------------------- recovery read model
    def recovery_status(self, transaction_id: str) -> SettlementRecoveryStatus:
        """Compute the settlement-recovery view for one transaction.

        Read-only and propose-only. ``proposed_actions`` never execute.
        """
        tx = _require_text(transaction_id, "transaction_id")
        events = self._tx_events(tx)
        if not events:
            raise FlightRecorderError(f"no flight events for transaction {tx!r}")

        current = events[-1].state
        correlation_id = events[0].correlation_id

        evidence_refs: List[Dict[str, Any]] = []
        seen_refs = set()
        for e in events:
            for ev in e.evidence:
                key = (ev.get("reference"), ev.get("source"))
                if key not in seen_refs:
                    seen_refs.add(key)
                    evidence_refs.append(dict(ev))

        gaps: List[str] = []
        settled_without_ack = any(e.state == "SETTLED" for e in events) and not any(
            e.state == "BANK_ACKNOWLEDGED" for e in events
        )
        if settled_without_ack:
            gaps.append(
                "SETTLED recorded without a preceding BANK_ACKNOWLEDGED event"
            )
        if any(e.state in _FAILURE_STATES for e in events) and not any(
            e.state == "RECOVERY_REQUESTED" for e in events
        ):
            gaps.append("failure/return recorded with no RECOVERY_REQUESTED event")
        if current in _SETTLED_STATES and not evidence_refs:
            gaps.append("SETTLED with no evidence refs on record")
        chain_ok = self.verify_chain(tx)
        if not chain_ok:
            gaps.append("flight-record hash chain failed verification")

        proposed: List[Dict[str, str]] = []
        if current in _FAILURE_STATES or current == "RECOVERY_REQUESTED":
            proposed.append(
                {
                    "action": "open_recovery_case",
                    "reason": f"transaction in {current}; settlement did not complete",
                }
            )
            proposed.append(
                {
                    "action": "request_bank_statement_evidence",
                    "reason": "counterparty evidence required before any retry proposal",
                }
            )
        if gaps:
            proposed.append(
                {
                    "action": "manual_review",
                    "reason": f"{len(gaps)} integrity/evidence gap(s) on flight record",
                }
            )
        if current in _SETTLED_STATES and not gaps:
            proposed.append(
                {
                    "action": "none",
                    "reason": "settled with verified chain and evidence; no action proposed",
                }
            )

        return SettlementRecoveryStatus(
            transaction_id=tx,
            correlation_id=correlation_id,
            current_state=current,
            event_count=len(events),
            last_event_id=events[-1].id,
            evidence_refs=tuple(evidence_refs),
            gaps=tuple(gaps),
            proposed_actions=tuple(proposed),
            chain_verified=chain_ok,
            as_of=self._clock().astimezone(timezone.utc),
        )
