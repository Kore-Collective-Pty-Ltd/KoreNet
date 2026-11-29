"""Settlement-truth controls for KoreNet payment flows (PY-SHARED, fleet directive).

The failure mode this module exists to prevent: KoreNet reporting "settled" when
the only thing that actually happened was a transport ACK, an internal ledger
flip, or a delivery to a vault the instruction never named. Five independent
controls keep the *actual* outcome provable and fail closed everywhere else:

- ``BeneficiaryDestinationGuard`` — classifies the actual terminal outcome of a
  payment against the *instructed* final destination (beneficiary account vs a
  vault named by the instruction or an AUTHORISED amendment). Vault delivery is
  ``vault_delivered_instructed`` ONLY when the effective instruction names that
  vault; any other vault delivery is ``vault_delivered_violation``.
- ``FactLedger`` / ``EvidenceClass`` — records per-class evidence facts
  (TRANSPORT_ACK, RAIL_SETTLEMENT, DESTINATION_POSTING, BENEFICIARY_CREDIT,
  END_TO_END). Classes are strictly independent: a transport ACK never implies
  settlement, settlement never implies destination posting, and nothing
  internal ever implies beneficiary credit. ``BENEFICIARY_CREDIT`` requires
  authenticated evidence whose payment_id + amount + currency match the
  registered instruction. ``END_TO_END`` requires a recorded beneficiary-credit
  fact (or an instructed-vault terminal delivery with destination-posting
  evidence).
- ``InternalOutcomeDecision`` / ``OutcomeDecisionLog`` — durable decision
  records {decision, scope, rule_id, rule_version, evidence_ref, decider,
  next_authorised_action, ts}. ``require_decision()`` returns a fail-closed
  default record whenever authority is absent or ambiguous. An internal
  decision is an internal opinion only: it can NEVER be used as
  beneficiary-credit (or end-to-end) evidence — ``record_fact`` rejects
  decision-id evidence refs for those classes.
- ``AtomicLegLedger`` — persists every external leg with state. Partial and
  indeterminate outcomes are first-class: ``payment_outcome()`` reports
  ``partial`` / ``indeterminate`` truthfully, and SETTLED/REVERSED claims are
  refused without an evidence_ref (no finality or reversal claim without
  evidence).
- ``PaymentDedupe`` — idempotency on (payment_id, instruction_hash) across
  retries, callbacks, and failover. Same payment_id with a DIFFERENT
  instruction hash is a mutation attempt and raises ``DedupeConflict``
  (fail closed — never resubmit silently).

Posture (owner directive): the default posture for money-moving flows is LIVE
and GATED — never simulation/dry-run. ``require_live_posture()`` rejects
simulated modes. This module does NOT weaken any existing gate: PNR preflight,
approval-matrix, and execution-guard checks remain fail-closed until satisfied.
It complements ``bank_acknowledgement_guard`` (counterparty statements),
``decision_log`` (generic KoreID-anchored governance decisions — heavier, actor
must be a KoreID), and ``saga_orchestrator`` (compensation); it duplicates
none of them.

Pure standard library, deterministic, offline-testable.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "PaymentTruthError",
    "EvidenceRejected",
    "DestinationViolation",
    "DedupeConflict",
    "ExecutionPostureError",
    "EvidenceClass",
    "EvidenceFact",
    "FactLedger",
    "DestinationAmendment",
    "PaymentInstruction",
    "DestinationOutcome",
    "BeneficiaryDestinationGuard",
    "OUTCOME_INTERMEDIATE",
    "OUTCOME_BENEFICIARY_CREDITED",
    "OUTCOME_VAULT_INSTRUCTED",
    "OUTCOME_VAULT_VIOLATION",
    "DECISION_FAIL_CLOSED",
    "DECISION_ACCEPT_FOR_PURPOSE",
    "InternalOutcomeDecision",
    "OutcomeDecisionLog",
    "LegState",
    "LegRecord",
    "AtomicLegLedger",
    "DedupeResult",
    "DedupeStore",
    "InMemoryDedupeStore",
    "JsonlDedupeStore",
    "PaymentDedupe",
    "instruction_digest",
    "require_live_posture",
]

_DOMAIN = "PAY"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _to_decimal(value: Any) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise PaymentTruthError(f"invalid amount: {value!r}") from exc


def _norm(value: Any) -> str:
    return str(value or "").strip()


# --------------------------------------------------------------------------- #
# Errors                                                                      #
# --------------------------------------------------------------------------- #
class PaymentTruthError(Exception):
    """Raised on any settlement-truth rule violation. Fail-closed."""


class EvidenceRejected(PaymentTruthError):
    """Raised when an evidence fact fails its class requirements. Fail-closed."""


class DestinationViolation(PaymentTruthError):
    """Raised when the observed terminal destination cannot be truthfully
    classified (e.g. value landed on an account the instruction never named)."""


class DedupeConflict(PaymentTruthError):
    """Raised when a payment_id resubmits under a different instruction hash —
    a mutation/replay ambiguity that must fail closed, never resubmit."""


class ExecutionPostureError(PaymentTruthError):
    """Raised when a money-moving flow is asked to run under a simulated or
    unrecognised posture (owner directive: default posture is LIVE+gated)."""


# --------------------------------------------------------------------------- #
# Execution posture (owner directive: live is the default; simulation is not) #
# --------------------------------------------------------------------------- #
_LIVE_POSTURES = {"live", "production", "gated-live", "live-gated"}
_SIMULATED_POSTURES = {
    "simulation",
    "simulated",
    "sim",
    "dry-run",
    "dryrun",
    "shadow",
    "mock",
    "replay",
    "test",
}


def require_live_posture(mode: str, *, flow: str = "payment") -> str:
    """Assert the execution posture of a money-moving flow.

    Owner directive: simulation/dry-run is NEVER the default posture for flows
    that move value. Returns the normalised live posture on success; raises
    ``ExecutionPostureError`` for simulated, empty, or unrecognised modes —
    fail closed in both directions (a simulated flow cannot silently run as
    live, and an ambiguous mode is refused outright).
    """
    norm = _norm(mode).lower().replace("_", "-")
    if norm in _LIVE_POSTURES:
        return "live"
    if norm in _SIMULATED_POSTURES:
        raise ExecutionPostureError(
            f"{flow}: posture {mode!r} is simulated — simulation/dry-run is not "
            "a permitted default for money-moving flows (owner directive). "
            "Money-moving flows run LIVE under the approval/PNR gates."
        )
    raise ExecutionPostureError(
        f"{flow}: unrecognised posture {mode!r} — refusing to proceed "
        "(fail-closed). Posture must be explicitly live and gated."
    )


# --------------------------------------------------------------------------- #
# Evidence facts                                                              #
# --------------------------------------------------------------------------- #
class EvidenceClass(str, Enum):
    """Independent evidence classes. One class NEVER implies another."""

    TRANSPORT_ACK = "transport_ack"
    RAIL_SETTLEMENT = "rail_settlement"
    DESTINATION_POSTING = "destination_posting"
    BENEFICIARY_CREDIT = "beneficiary_credit"
    END_TO_END = "end_to_end"


# Type token of InternalOutcomeDecision records. A decision id can never stand
# in as beneficiary-credit or end-to-end evidence — a decision is an internal
# opinion, not an outcome produced by a counterparty or ledger.
_DECISION_ID_PREFIX = "KID-IOD-"


@dataclass(frozen=True)
class EvidenceFact:
    """One recorded fact: a single evidence class for a single payment."""

    fact_id: str
    payment_id: str
    evidence_class: EvidenceClass
    evidence_ref: str
    source: str
    authenticated: bool
    amount: Optional[Decimal]
    currency: Optional[str]
    channel: str
    ts: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "fact_id": self.fact_id,
            "payment_id": self.payment_id,
            "evidence_class": self.evidence_class.value,
            "evidence_ref": self.evidence_ref,
            "source": self.source,
            "authenticated": self.authenticated,
            "amount": str(self.amount) if self.amount is not None else None,
            "currency": self.currency,
            "channel": self.channel,
            "ts": self.ts.isoformat(),
        }


class FactLedger:
    """Independent, evidence-class-keyed fact ledger for payment outcomes.

    Facts of different classes never merge: ``has_fact(payment_id,
    EvidenceClass.TRANSPORT_ACK)`` stays False after a RAIL_SETTLEMENT fact is
    recorded, and only a verified BENEFICIARY_CREDIT fact makes
    ``beneficiary_credited()`` true.
    """

    def __init__(
        self,
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._payments: Dict[str, Dict[str, Any]] = {}
        self._facts: Dict[str, List[EvidenceFact]] = {}

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    # -- payment registration ------------------------------------------------
    def register_payment(
        self, payment_id: str, *, amount: Any, currency: str
    ) -> None:
        """Register the instructed amount/currency a payment is expected to move.

        Required before any BENEFICIARY_CREDIT fact can be recorded — without
        the instructed expectation there is nothing to match evidence against,
        so the ledger fails closed.
        """
        pid = _norm(payment_id)
        if not pid:
            raise PaymentTruthError("payment_id is required")
        amount_d = _to_decimal(amount)
        if amount_d <= 0:
            raise PaymentTruthError("instructed amount must be > 0")
        ccy = _norm(currency).upper()
        if not ccy:
            raise PaymentTruthError("instructed currency is required")
        existing = self._payments.get(pid)
        if existing is not None:
            if existing["amount"] != amount_d or existing["currency"] != ccy:
                raise PaymentTruthError(
                    f"payment {pid!r} already registered with different "
                    "amount/currency (fail-closed — refusing re-registration)"
                )
            return
        self._payments[pid] = {"amount": amount_d, "currency": ccy}

    # -- fact recording ------------------------------------------------------
    def record_fact(
        self,
        payment_id: str,
        evidence_class: EvidenceClass,
        *,
        evidence_ref: str,
        source: str,
        authenticated: bool = False,
        amount: Optional[Any] = None,
        currency: Optional[str] = None,
        channel: str = "",
        instructed_vault_delivery: bool = False,
        ts: Optional[datetime] = None,
    ) -> EvidenceFact:
        """Record one evidence fact, or raise ``EvidenceRejected``.

        Universal rules (fail closed):
          * ``evidence_ref`` and ``source`` are mandatory for every class — a
            fact with no reference is an assertion, not evidence.
          * If the payment is registered and the fact carries an
            amount/currency, they must match the instruction exactly.
          * BENEFICIARY_CREDIT additionally requires the payment to be
            registered, ``authenticated=True``, and an amount+currency match
            with the instruction. An internal-decision id is never accepted.
          * END_TO_END requires a recorded BENEFICIARY_CREDIT fact, or an
            instructed-vault terminal delivery
            (``instructed_vault_delivery=True``) with a recorded
            DESTINATION_POSTING fact for the same payment.
        """
        pid = _norm(payment_id)
        if not pid:
            raise EvidenceRejected("payment_id is required")
        try:
            klass = EvidenceClass(evidence_class)
        except ValueError as exc:
            raise EvidenceRejected(f"unknown evidence class: {evidence_class!r}") from exc

        ref = _norm(evidence_ref)
        src = _norm(source)
        if not ref or not src:
            raise EvidenceRejected(
                f"{klass.value}: evidence_ref and source are required — a fact "
                "with no counterparty/ledger reference is an assertion, not "
                "evidence"
            )
        registered = self._payments.get(pid)

        amount_d: Optional[Decimal] = None
        if amount is not None:
            amount_d = _to_decimal(amount)
        ccy = _norm(currency).upper() or None
        if registered is not None:
            if amount_d is not None and amount_d != registered["amount"]:
                raise EvidenceRejected(
                    f"{klass.value}: fact amount {amount_d} does not match "
                    f"instructed amount {registered['amount']} for {pid!r}"
                )
            if ccy is not None and ccy != registered["currency"]:
                raise EvidenceRejected(
                    f"{klass.value}: fact currency {ccy!r} does not match "
                    f"instructed currency {registered['currency']!r} for {pid!r}"
                )

        if klass is EvidenceClass.BENEFICIARY_CREDIT:
            if ref.startswith(_DECISION_ID_PREFIX):
                raise EvidenceRejected(
                    "beneficiary_credit: an internal-decision id can never be "
                    "beneficiary-credit evidence — a decision is an internal "
                    "opinion, not an outcome produced by a counterparty"
                )
            if registered is None:
                raise EvidenceRejected(
                    f"beneficiary_credit: payment {pid!r} is not registered — "
                    "there is no instructed amount/currency to match evidence "
                    "against (fail-closed)"
                )
            if not authenticated:
                raise EvidenceRejected(
                    "beneficiary_credit: authenticated evidence is required — "
                    "an internal credit assertion without counterparty-"
                    "authenticated proof fails closed"
                )
            if amount_d is None or ccy is None:
                raise EvidenceRejected(
                    "beneficiary_credit: evidence must carry the credited "
                    "amount and currency so they can be matched to the "
                    "instruction"
                )
            # amount/currency match already enforced above (registered path).

        if klass is EvidenceClass.END_TO_END:
            if ref.startswith(_DECISION_ID_PREFIX):
                raise EvidenceRejected(
                    "end_to_end: an internal-decision id can never be "
                    "end-to-end evidence"
                )
            credited = self.has_fact(pid, EvidenceClass.BENEFICIARY_CREDIT)
            instructed_vault = (
                instructed_vault_delivery
                and self.has_fact(pid, EvidenceClass.DESTINATION_POSTING)
            )
            if not (credited or instructed_vault):
                raise EvidenceRejected(
                    "end_to_end: requires a recorded beneficiary_credit fact, "
                    "or an instructed-vault terminal delivery with a recorded "
                    "destination_posting fact — an end-to-end claim cannot be "
                    "recorded from transport/settlement evidence alone"
                )

        when = (ts or self._clock()).astimezone(timezone.utc)
        fact_id = koreid.mint(
            "FACT",
            _DOMAIN,
            {
                "payment_id": pid,
                "evidence_class": klass.value,
                "evidence_ref": ref,
                "source": src,
                "authenticated": bool(authenticated),
                "amount": str(amount_d) if amount_d is not None else None,
                "currency": ccy,
                "channel": _norm(channel),
            },
            when=when,
        )
        fact = EvidenceFact(
            fact_id=fact_id,
            payment_id=pid,
            evidence_class=klass,
            evidence_ref=ref,
            source=src,
            authenticated=bool(authenticated),
            amount=amount_d,
            currency=ccy,
            channel=_norm(channel),
            ts=when,
        )
        self._facts.setdefault(pid, []).append(fact)
        self._emit("payment_truth.fact.recorded", fact.as_dict())
        return fact

    # -- reads ---------------------------------------------------------------
    def facts(
        self, payment_id: str, evidence_class: Optional[EvidenceClass] = None
    ) -> List[EvidenceFact]:
        out = list(self._facts.get(_norm(payment_id), []))
        if evidence_class is not None:
            klass = EvidenceClass(evidence_class)
            out = [f for f in out if f.evidence_class is klass]
        return out

    def has_fact(self, payment_id: str, evidence_class: EvidenceClass) -> bool:
        """True ONLY if a fact of this exact class is recorded — classes are
        strictly independent and never imply one another."""
        return bool(self.facts(payment_id, evidence_class))

    def beneficiary_credited(self, payment_id: str) -> bool:
        """True only when a verified BENEFICIARY_CREDIT fact exists."""
        return self.has_fact(payment_id, EvidenceClass.BENEFICIARY_CREDIT)


# --------------------------------------------------------------------------- #
# Beneficiary destination guard                                               #
# --------------------------------------------------------------------------- #
OUTCOME_INTERMEDIATE = "intermediate"
OUTCOME_BENEFICIARY_CREDITED = "beneficiary_credited"
OUTCOME_VAULT_INSTRUCTED = "vault_delivered_instructed"
OUTCOME_VAULT_VIOLATION = "vault_delivered_violation"

_VAULT_PREFIX = "vault:"
_INTERMEDIATE_TOKENS = {"", "intermediate", "in_transit", "pending", "indeterminate", "unknown"}


@dataclass(frozen=True)
class DestinationAmendment:
    """One amendment to the instruction's final destination.

    Only amendments with ``authorised=True`` AND a non-empty ``authorised_by``
    change the effective destination. Unauthorised amendments are ignored —
    never honoured, never silently applied (fail closed).
    """

    destination: str
    authorised: bool = False
    authorised_by: str = ""
    ref: str = ""

    @property
    def effective(self) -> bool:
        return bool(self.authorised) and bool(_norm(self.authorised_by))


@dataclass(frozen=True)
class PaymentInstruction:
    """The instruction the payment must satisfy.

    ``final_destination`` names where value must END. Empty means the
    beneficiary account itself. A vault destination is written ``vault:<id>``.
    ``amendments`` is the ordered amendment chain; the last AUTHORISED
    amendment wins.
    """

    payment_id: str
    beneficiary_account: str
    amount: Decimal
    currency: str
    final_destination: str = ""
    amendments: Sequence[DestinationAmendment] = ()

    def effective_destination(self) -> str:
        """Resolve the effective final destination (instruction + authorised
        amendment chain). Defaults to the beneficiary account."""
        dest = _norm(self.final_destination) or _norm(self.beneficiary_account)
        for a in self.amendments:
            if a.effective:
                dest = _norm(a.destination)
        return dest


@dataclass(frozen=True)
class DestinationOutcome:
    """Truthful classification of the observed terminal outcome."""

    payment_id: str
    outcome: str  # one of OUTCOME_* above
    instructed_destination: str
    delivered_to: str
    ts: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "payment_id": self.payment_id,
            "outcome": self.outcome,
            "instructed_destination": self.instructed_destination,
            "delivered_to": self.delivered_to,
            "ts": self.ts.isoformat(),
        }


class BeneficiaryDestinationGuard:
    """Classifies the actual terminal outcome against the instructed one.

    ``delivered_to`` is what the destination leg OBSERVED: the beneficiary
    account id, ``vault:<id>``, an intermediate/indeterminate token, or an
    account string. The guard never upgrades an outcome — if what was observed
    cannot be truthfully classified as instructed delivery or beneficiary
    credit, it is a violation or an exception, never a success.
    """

    def __init__(self, *, clock: Optional[Callable[[], datetime]] = None) -> None:
        self._clock = clock or _utcnow

    def classify(
        self,
        instruction: PaymentInstruction,
        *,
        delivered_to: str,
    ) -> DestinationOutcome:
        if not isinstance(instruction, PaymentInstruction):
            raise DestinationViolation("a PaymentInstruction is required")
        if not _norm(instruction.payment_id):
            raise DestinationViolation("instruction.payment_id is required")
        if not _norm(instruction.beneficiary_account):
            raise DestinationViolation("instruction.beneficiary_account is required")

        observed = _norm(delivered_to)
        instructed = instruction.effective_destination()
        beneficiary = _norm(instruction.beneficiary_account)
        when = self._clock().astimezone(timezone.utc)

        def _outcome(token: str) -> DestinationOutcome:
            return DestinationOutcome(
                payment_id=_norm(instruction.payment_id),
                outcome=token,
                instructed_destination=instructed,
                delivered_to=observed,
                ts=when,
            )

        # 1. Not terminally delivered — still in flight or unknown.
        if observed.lower() in _INTERMEDIATE_TOKENS:
            return _outcome(OUTCOME_INTERMEDIATE)

        # 2. Observed a vault delivery.
        if observed.lower().startswith(_VAULT_PREFIX):
            if instructed.lower() == observed.lower():
                return _outcome(OUTCOME_VAULT_INSTRUCTED)
            # Delivered to a vault the effective instruction did NOT name —
            # either the instruction wanted the beneficiary account or a
            # different vault. This is the violation case, always.
            return _outcome(OUTCOME_VAULT_VIOLATION)

        # 3. Observed a credit to the beneficiary account.
        if observed == beneficiary:
            if instructed.lower().startswith(_VAULT_PREFIX):
                # Instruction said vault; value hit the account instead. The
                # beneficiary did receive the funds (truth), but the authorised
                # route was bypassed — surface it as a violation, not a clean
                # credit.
                return _outcome(OUTCOME_VAULT_VIOLATION)
            return _outcome(OUTCOME_BENEFICIARY_CREDITED)

        # 4. Observed credit to some other account the instruction never
        # named — unclassifiable as any truthful success. Fail closed.
        raise DestinationViolation(
            f"payment {_norm(instruction.payment_id)!r}: value was delivered to "
            f"{observed!r}, which is neither the instructed destination "
            f"{instructed!r} nor the beneficiary account {beneficiary!r}. "
            "Refusing to classify a misdelivery as any successful outcome."
        )


# --------------------------------------------------------------------------- #
# Internal outcome decisions                                                  #
# --------------------------------------------------------------------------- #
DECISION_FAIL_CLOSED = "fail_closed"
DECISION_ACCEPT_FOR_PURPOSE = "accept_for_purpose"

_VALID_DECISIONS = {DECISION_FAIL_CLOSED, DECISION_ACCEPT_FOR_PURPOSE}
_DEFAULT_RULE_ID = "KORENET.FAIL_CLOSED_DEFAULT"
_DEFAULT_RULE_VERSION = "1"
_DEFAULT_NEXT_ACTION = "escalate_to_owner"
_DEFAULT_DECIDER = "korenet:fail-closed"


@dataclass(frozen=True)
class InternalOutcomeDecision:
    """Durable record of an internal accept/refuse decision.

    IMPORTANT: this is an internal opinion for a declared ``scope`` only. It is
    NOT evidence of any counterparty outcome and can never satisfy
    BENEFICIARY_CREDIT / END_TO_END evidence requirements (``record_fact``
    rejects ``KID-IOD-*`` evidence refs for those classes).
    """

    decision_id: str
    decision: str  # fail_closed | accept_for_purpose
    scope: str
    rule_id: str
    rule_version: str
    evidence_ref: str
    decider: str
    next_authorised_action: str
    ts: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "decision_id": self.decision_id,
            "decision": self.decision,
            "scope": self.scope,
            "rule_id": self.rule_id,
            "rule_version": self.rule_version,
            "evidence_ref": self.evidence_ref,
            "decider": self.decider,
            "next_authorised_action": self.next_authorised_action,
            "ts": self.ts.isoformat(),
        }


class OutcomeDecisionLog:
    """Append-only log of InternalOutcomeDecision records, scoped and
    authority-checked. ``require_decision`` never invents acceptance: absent or
    ambiguous authority always yields the fail-closed default."""

    def __init__(
        self,
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._records: List[InternalOutcomeDecision] = []

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def record(
        self,
        *,
        decision: str,
        scope: str,
        rule_id: str,
        rule_version: str,
        decider: str,
        next_authorised_action: str,
        evidence_ref: str = "",
        ts: Optional[datetime] = None,
    ) -> InternalOutcomeDecision:
        """Record an internal decision, or raise ``PaymentTruthError``."""
        dec = _norm(decision).lower()
        if dec not in _VALID_DECISIONS:
            raise PaymentTruthError(
                f"decision must be one of {sorted(_VALID_DECISIONS)}, got {decision!r}"
            )
        for name, val in (
            ("scope", scope),
            ("rule_id", rule_id),
            ("rule_version", rule_version),
            ("decider", decider),
            ("next_authorised_action", next_authorised_action),
        ):
            if not _norm(val):
                raise PaymentTruthError(f"{name} is required")
        ref = _norm(evidence_ref)
        if dec == DECISION_ACCEPT_FOR_PURPOSE and not ref:
            raise PaymentTruthError(
                "accept_for_purpose requires evidence_ref — an internal "
                "acceptance must cite what it is accepting on"
            )

        when = (ts or self._clock()).astimezone(timezone.utc)
        parent = self._records[-1].decision_id if self._records else koreid.GENESIS_ROOT
        decision_id = koreid.mint(
            "IOD",
            "DECISION",
            {
                "decision": dec,
                "scope": _norm(scope),
                "rule_id": _norm(rule_id),
                "rule_version": _norm(rule_version),
                "evidence_ref": ref,
                "decider": _norm(decider),
                "next_authorised_action": _norm(next_authorised_action),
            },
            parent=parent,
            when=when,
        )
        rec = InternalOutcomeDecision(
            decision_id=decision_id,
            decision=dec,
            scope=_norm(scope),
            rule_id=_norm(rule_id),
            rule_version=_norm(rule_version),
            evidence_ref=ref,
            decider=_norm(decider),
            next_authorised_action=_norm(next_authorised_action),
            ts=when,
        )
        self._records.append(rec)
        self._emit("payment_truth.decision.recorded", rec.as_dict())
        return rec

    def _fail_closed_default(self, scope: str) -> InternalOutcomeDecision:
        return InternalOutcomeDecision(
            decision_id="",
            decision=DECISION_FAIL_CLOSED,
            scope=_norm(scope),
            rule_id=_DEFAULT_RULE_ID,
            rule_version=_DEFAULT_RULE_VERSION,
            evidence_ref="",
            decider=_DEFAULT_DECIDER,
            next_authorised_action=_DEFAULT_NEXT_ACTION,
            ts=self._clock().astimezone(timezone.utc),
        )

    def require_decision(
        self,
        scope: str,
        *,
        authorised_deciders: Optional[Sequence[str]] = None,
    ) -> InternalOutcomeDecision:
        """Return the decision that authorises ``scope``, or the fail-closed
        default.

        Fail-closed rules:
          * No matching decision for the scope => fail_closed default.
          * ``authorised_deciders`` given: only decisions by those deciders
            count; none => fail_closed default.
          * Conflicting recorded decisions for the scope (e.g. one accepts,
            one refuses) => ambiguous authority => fail_closed default.
          * Otherwise the latest consistent decision is returned.

        The result is scoped: a decision recorded for scope A never satisfies
        a require_decision for scope B.
        """
        sc = _norm(scope)
        if not sc:
            raise PaymentTruthError("scope is required")
        allowed = (
            {_norm(d) for d in authorised_deciders}
            if authorised_deciders is not None
            else None
        )
        candidates = [
            r
            for r in self._records
            if r.scope == sc and (allowed is None or r.decider in allowed)
        ]
        if not candidates:
            return self._fail_closed_default(sc)
        if len({r.decision for r in candidates}) > 1:
            # Conflicting authority — never pick a winner internally.
            return self._fail_closed_default(sc)
        return candidates[-1]

    def decisions(self, scope: Optional[str] = None) -> List[InternalOutcomeDecision]:
        if scope is None:
            return list(self._records)
        sc = _norm(scope)
        return [r for r in self._records if r.scope == sc]


# --------------------------------------------------------------------------- #
# Atomic leg ledger                                                           #
# --------------------------------------------------------------------------- #
class LegState(str, Enum):
    """State of one external leg of a payment."""

    SUBMITTED = "submitted"
    ACKNOWLEDGED = "acknowledged"
    SETTLED = "settled"
    FAILED = "failed"
    INDETERMINATE = "indeterminate"
    REVERSED = "reversed"


# States that assert finality or reversal: evidence is mandatory (no reversal /
# finality claim without an evidence ref).
_EVIDENCE_REQUIRED_STATES = {LegState.SETTLED, LegState.REVERSED}

# Allowed transitions. INDETERMINATE is reachable from any non-terminal state
# (timeout / partition / unknown) and can be re-resolved; REVERSED is terminal.
_TRANSITIONS: Dict[LegState, frozenset] = {
    LegState.SUBMITTED: frozenset(
        {LegState.ACKNOWLEDGED, LegState.SETTLED, LegState.FAILED, LegState.INDETERMINATE}
    ),
    LegState.ACKNOWLEDGED: frozenset(
        {LegState.SETTLED, LegState.FAILED, LegState.INDETERMINATE}
    ),
    LegState.INDETERMINATE: frozenset(
        {LegState.ACKNOWLEDGED, LegState.SETTLED, LegState.FAILED}
    ),
    LegState.SETTLED: frozenset({LegState.REVERSED}),
    LegState.FAILED: frozenset({LegState.SUBMITTED}),
    LegState.REVERSED: frozenset(),
}


@dataclass(frozen=True)
class LegRecord:
    """Persisted state of a single external leg."""

    leg_id: str
    payment_id: str
    leg_name: str
    state: LegState
    evidence_ref: str
    ts: datetime
    details: Mapping[str, Any] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "leg_id": self.leg_id,
            "payment_id": self.payment_id,
            "leg_name": self.leg_name,
            "state": self.state.value,
            "evidence_ref": self.evidence_ref,
            "ts": self.ts.isoformat(),
            "details": dict(self.details),
        }

    @staticmethod
    def from_dict(d: Mapping[str, Any]) -> "LegRecord":
        return LegRecord(
            leg_id=str(d["leg_id"]),
            payment_id=str(d["payment_id"]),
            leg_name=str(d["leg_name"]),
            state=LegState(d["state"]),
            evidence_ref=str(d.get("evidence_ref", "")),
            ts=datetime.fromisoformat(str(d["ts"])),
            details=dict(d.get("details", {})),
        )


class AtomicLegLedger:
    """Durable per-leg state ledger for a payment's external legs.

    Persistence is storage-agnostic: ``store`` is any ``MutableMapping`` of
    ``leg_id -> serialized record`` (default: plain dict; pass a file/DB-backed
    mapping to persist durably). Truth rules:

      * SETTLED and REVERSED transitions REQUIRE ``evidence_ref`` — no
        finality or reversal claim without evidence.
      * Indeterminate and partial outcomes are first-class:
        ``payment_outcome`` reports them honestly and never upgrades.
    """

    def __init__(
        self,
        *,
        store: Optional[Any] = None,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._store = store if store is not None else {}
        self._clock = clock or _utcnow
        self._sink = event_sink

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def _persist(self, rec: LegRecord) -> None:
        self._store[rec.leg_id] = rec.as_dict()

    def _load(self, leg_id: str) -> LegRecord:
        raw = self._store.get(leg_id)
        if raw is None:
            raise PaymentTruthError(f"unknown leg: {leg_id!r}")
        if isinstance(raw, LegRecord):
            return raw
        return LegRecord.from_dict(raw)

    def open_leg(
        self,
        payment_id: str,
        leg_name: str,
        *,
        details: Optional[Mapping[str, Any]] = None,
        ts: Optional[datetime] = None,
    ) -> LegRecord:
        """Register a new external leg in SUBMITTED state and persist it."""
        pid = _norm(payment_id)
        name = _norm(leg_name)
        if not pid or not name:
            raise PaymentTruthError("payment_id and leg_name are required")
        when = (ts or self._clock()).astimezone(timezone.utc)
        leg_id = koreid.mint(
            "LEG",
            _DOMAIN,
            {"payment_id": pid, "leg_name": name, "seq": len(self._store)},
            when=when,
        )
        rec = LegRecord(
            leg_id=leg_id,
            payment_id=pid,
            leg_name=name,
            state=LegState.SUBMITTED,
            evidence_ref="",
            ts=when,
            details=dict(details or {}),
        )
        self._persist(rec)
        self._emit("payment_truth.leg.opened", rec.as_dict())
        return rec

    def transition(
        self,
        leg_id: str,
        new_state: LegState,
        *,
        evidence_ref: str = "",
        details: Optional[Mapping[str, Any]] = None,
        ts: Optional[datetime] = None,
    ) -> LegRecord:
        """Move a leg to ``new_state`` under the transition table.

        Raises ``PaymentTruthError`` (fail-closed) on an illegal transition or
        on a SETTLED/REVERSED claim without ``evidence_ref``.
        """
        cur = self._load(leg_id)
        try:
            target = LegState(new_state)
        except ValueError as exc:
            raise PaymentTruthError(f"unknown leg state: {new_state!r}") from exc
        if target not in _TRANSITIONS[cur.state]:
            raise PaymentTruthError(
                f"illegal leg transition {cur.state.value} -> {target.value} "
                f"for {leg_id!r} (fail-closed)"
            )
        ref = _norm(evidence_ref)
        if target in _EVIDENCE_REQUIRED_STATES and not ref:
            raise PaymentTruthError(
                f"{target.value} requires an evidence_ref — no finality or "
                "reversal claim without evidence"
            )
        when = (ts or self._clock()).astimezone(timezone.utc)
        rec = LegRecord(
            leg_id=cur.leg_id,
            payment_id=cur.payment_id,
            leg_name=cur.leg_name,
            state=target,
            evidence_ref=ref or cur.evidence_ref,
            ts=when,
            details={**dict(cur.details), **dict(details or {})},
        )
        self._persist(rec)
        self._emit("payment_truth.leg.transition", rec.as_dict())
        return rec

    def leg(self, leg_id: str) -> LegRecord:
        return self._load(leg_id)

    def legs(self, payment_id: str) -> List[LegRecord]:
        pid = _norm(payment_id)
        out: List[LegRecord] = []
        for raw in self._store.values():
            rec = raw if isinstance(raw, LegRecord) else LegRecord.from_dict(raw)
            if rec.payment_id == pid:
                out.append(rec)
        return out

    def payment_outcome(self, payment_id: str) -> str:
        """Aggregate truthful outcome across all legs of a payment.

        Returns one of: ``no_legs``, ``reversed``, ``indeterminate``,
        ``failed``, ``complete``, ``partial``, ``in_flight``. Partial and
        indeterminate outcomes are exposed verbatim — never upgraded to a
        stronger claim.
        """
        legs = self.legs(payment_id)
        if not legs:
            return "no_legs"
        states = {l.state for l in legs}
        if LegState.REVERSED in states:
            return "reversed"
        if LegState.INDETERMINATE in states:
            return "indeterminate"
        if LegState.FAILED in states:
            return "failed"
        if states == {LegState.SETTLED}:
            return "complete"
        if LegState.SETTLED in states or LegState.ACKNOWLEDGED in states:
            return "partial"
        return "in_flight"


# --------------------------------------------------------------------------- #
# Payment dedupe (idempotency)                                                #
# --------------------------------------------------------------------------- #
def instruction_digest(instruction: Mapping[str, Any]) -> str:
    """Deterministic sha256 of the canonical instruction payload."""
    return hashlib.sha256(koreid.canonical_payload(dict(instruction))).hexdigest()


@dataclass(frozen=True)
class DedupeResult:
    """Result of a dedupe check."""

    key: str
    payment_id: str
    instruction_hash: str
    duplicate: bool
    attempts: int
    channels: Sequence[str]
    first_seen: datetime
    ts: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "payment_id": self.payment_id,
            "instruction_hash": self.instruction_hash,
            "duplicate": self.duplicate,
            "attempts": self.attempts,
            "channels": list(self.channels),
            "first_seen": self.first_seen.isoformat(),
            "ts": self.ts.isoformat(),
        }


class DedupeStore:
    """Storage-hook protocol for PaymentDedupe.

    Implementations may back this with memory, a file, or a DB — the dedupe
    logic is identical. ``get``/``put`` are keyed by the composite dedupe key;
    ``find_by_payment`` locates any record for a payment_id (used to detect
    same-id/different-hash mutation attempts).
    """

    def get(self, key: str) -> Optional[Mapping[str, Any]]:  # pragma: no cover
        raise NotImplementedError

    def put(self, key: str, record: Mapping[str, Any]) -> None:  # pragma: no cover
        raise NotImplementedError

    def find_by_payment(self, payment_id: str) -> List[Mapping[str, Any]]:  # pragma: no cover
        raise NotImplementedError


class InMemoryDedupeStore(DedupeStore):
    """Volatile in-process store (tests, single-process dev)."""

    def __init__(self) -> None:
        self._records: Dict[str, Dict[str, Any]] = {}

    def get(self, key: str) -> Optional[Mapping[str, Any]]:
        rec = self._records.get(key)
        return dict(rec) if rec is not None else None

    def put(self, key: str, record: Mapping[str, Any]) -> None:
        self._records[key] = dict(record)

    def find_by_payment(self, payment_id: str) -> List[Mapping[str, Any]]:
        return [
            dict(r) for r in self._records.values() if r.get("payment_id") == payment_id
        ]


def _acquire_fd_lock(fd: int, path: str, timeout_s: float) -> None:
    """Acquire an exclusive OS-level lock on ``fd`` with a bounded wait.

    Uses ``fcntl.flock`` on POSIX and ``msvcrt.locking`` on Windows. Raises
    ``PaymentTruthError`` on timeout — a dedupe store that cannot be locked
    must fail closed rather than risk a lost record.
    """
    deadline = time.monotonic() + max(0.0, timeout_s)
    if os.name == "nt":  # pragma: no cover - Windows path
        import msvcrt

        while True:
            os.lseek(fd, 0, os.SEEK_SET)
            try:
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                return
            except OSError:
                if time.monotonic() >= deadline:
                    raise PaymentTruthError(
                        f"dedupe lock timeout acquiring {path!r} after "
                        f"{timeout_s}s — refusing unlocked dedupe access "
                        "(fail-closed)"
                    )
                time.sleep(0.05)
    else:  # pragma: no cover - POSIX path
        import fcntl

        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return
            except OSError:
                if time.monotonic() >= deadline:
                    raise PaymentTruthError(
                        f"dedupe lock timeout acquiring {path!r} after "
                        f"{timeout_s}s — refusing unlocked dedupe access "
                        "(fail-closed)"
                    )
                time.sleep(0.05)


def _release_fd_lock(fd: int) -> None:
    """Release a lock taken by ``_acquire_fd_lock`` (best-effort)."""
    try:
        if os.name == "nt":  # pragma: no cover - Windows path
            import msvcrt

            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:  # pragma: no cover - POSIX path
            import fcntl

            fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass


class JsonlDedupeStore(DedupeStore):
    """Append-friendly JSONL file store — survives process restart/failover.

    Each ``put`` appends one line; ``get`` returns the latest record for the
    key. The file is fsynced on every write so a failover peer sees the same
    dedupe state.

    Concurrency: ``PaymentDedupe.check`` is a check-then-act sequence, so the
    store exposes ``exclusive()`` — a cross-process advisory lock on
    ``<path>.lock`` (``fcntl.flock`` / ``msvcrt.locking``) that serialises the
    whole check→put critical section. Concurrent writers can no longer both
    observe "absent" and each append a first-seen record. The JSONL record
    format is unchanged. Reentrant per thread; bounded wait, fail-closed on
    timeout.
    """

    def __init__(self, path: str, *, lock_timeout_s: float = 30.0) -> None:
        if not path:
            raise PaymentTruthError("JsonlDedupeStore requires a path")
        self._path = path
        self._lock_timeout_s = float(lock_timeout_s)
        self._lock_tls = threading.local()

    def _read_all(self) -> Dict[str, Dict[str, Any]]:
        records: Dict[str, Dict[str, Any]] = {}
        if not os.path.isfile(self._path):
            return records
        try:
            with open(self._path, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(rec, dict) and rec.get("key"):
                        records[rec["key"]] = rec
        except OSError:
            # Unreadable store => treat as empty but the next put still appends;
            # dedupe must never crash the caller into a resubmit.
            return {}
        return records

    @contextmanager
    def exclusive(self):
        """Hold the cross-process dedupe lock for a check→put critical section.

        Reentrant within the calling thread (nested ``exclusive()`` calls and
        ``put()`` inside a ``PaymentDedupe.check`` do not deadlock). The lock
        is an advisory OS lock on ``<path>.lock``; it serialises writers that
        share the filesystem. On lock timeout ``PaymentTruthError`` is raised
        — fail closed, never proceed unlocked.
        """
        depth = getattr(self._lock_tls, "depth", 0)
        if depth:
            self._lock_tls.depth = depth + 1
            try:
                yield
            finally:
                self._lock_tls.depth = depth
            return

        lock_path = self._path + ".lock"
        directory = os.path.dirname(os.path.abspath(lock_path))
        os.makedirs(directory, exist_ok=True)
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o644)
        acquired = False
        try:
            _acquire_fd_lock(fd, lock_path, self._lock_timeout_s)
            acquired = True
            self._lock_tls.depth = 1
            yield
        finally:
            self._lock_tls.depth = 0
            if acquired:
                _release_fd_lock(fd)
            os.close(fd)

    def get(self, key: str) -> Optional[Mapping[str, Any]]:
        return self._read_all().get(key)

    def put(self, key: str, record: Mapping[str, Any]) -> None:
        # Serialise the append under the same cross-process lock so a bare
        # put() cannot interleave with another writer's check→put section.
        with self.exclusive():
            self._put_locked(key, record)

    def _put_locked(self, key: str, record: Mapping[str, Any]) -> None:
        rec = dict(record)
        rec["key"] = key
        os.makedirs(os.path.dirname(os.path.abspath(self._path)), exist_ok=True)
        fd, tmp = tempfile.mkstemp(
            dir=os.path.dirname(os.path.abspath(self._path)), suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, sort_keys=True))
                fh.write("\n")
                fh.flush()
                os.fsync(fh.fileno())
            with open(self._path, "a", encoding="utf-8") as out:
                with open(tmp, encoding="utf-8") as src:
                    out.write(src.read())
                out.flush()
                os.fsync(out.fileno())
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass

    def find_by_payment(self, payment_id: str) -> List[Mapping[str, Any]]:
        return [
            r
            for r in self._read_all().values()
            if r.get("payment_id") == payment_id
        ]


class PaymentDedupe:
    """Idempotency guard on (payment_id, instruction_hash).

    Covers the three resubmit paths — client retry, async callback replay, and
    failover peer resubmission — with one storage hook so all paths see the
    same dedupe state. Semantics (fail closed):

      * First sight of a (payment_id, instruction_hash): records and returns
        ``duplicate=False`` — the submit may proceed.
      * Repeat of the same pair (any channel): ``duplicate=True`` — do NOT
        resubmit; the attempt is still logged for audit.
      * Same payment_id under a DIFFERENT instruction_hash: raises
        ``DedupeConflict`` — an instruction mutated mid-flight is ambiguous
        and must never be silently resubmitted.
    """

    def __init__(
        self,
        store: Optional[DedupeStore] = None,
        *,
        clock: Optional[Callable[[], datetime]] = None,
    ) -> None:
        self._store = store or InMemoryDedupeStore()
        self._clock = clock or _utcnow

    @staticmethod
    def key(payment_id: str, instruction_hash: str) -> str:
        return f"{_norm(payment_id)}:{_norm(instruction_hash)}"

    def check(
        self,
        payment_id: str,
        instruction_hash: str,
        *,
        channel: str = "submit",
    ) -> DedupeResult:
        """Check-and-record a submission attempt. See class docstring."""
        pid = _norm(payment_id)
        ihash = _norm(instruction_hash).lower()
        if not pid or not ihash:
            raise PaymentTruthError("payment_id and instruction_hash are required")
        chan = _norm(channel) or "submit"
        now = self._clock().astimezone(timezone.utc)
        key = self.key(pid, ihash)

        # Atomic check→record: stores that expose ``exclusive()`` (e.g.
        # JsonlDedupeStore's cross-process lockfile) serialise the whole
        # find_by_payment → get → put sequence so two concurrent writers
        # cannot both observe "absent" and each record a first-seen attempt.
        exclusive = getattr(self._store, "exclusive", None)
        if callable(exclusive):
            with exclusive():
                return self._check_locked(pid, ihash, chan, now, key)
        return self._check_locked(pid, ihash, chan, now, key)

    def _check_locked(
        self,
        pid: str,
        ihash: str,
        chan: str,
        now: datetime,
        key: str,
    ) -> DedupeResult:
        # Mutation detection: this payment_id previously submitted under a
        # different instruction hash => fail closed, never resubmit.
        for prior in self._store.find_by_payment(pid):
            if prior.get("instruction_hash") != ihash:
                raise DedupeConflict(
                    f"payment {pid!r} was previously submitted with instruction "
                    f"hash {prior.get('instruction_hash')!r}; resubmission with "
                    f"{ihash!r} is a mutation/conflict — refusing (fail-closed)"
                )

        existing = self._store.get(key)
        if existing is None:
            record = {
                "payment_id": pid,
                "instruction_hash": ihash,
                "first_seen": now.isoformat(),
                "attempts": 1,
                "channels": [chan],
            }
            self._store.put(key, record)
            return DedupeResult(
                key=key,
                payment_id=pid,
                instruction_hash=ihash,
                duplicate=False,
                attempts=1,
                channels=(chan,),
                first_seen=now,
                ts=now,
            )

        attempts = int(existing.get("attempts", 0)) + 1
        channels = list(existing.get("channels", []))
        if chan not in channels:
            channels.append(chan)
        record = dict(existing)
        record.update({"attempts": attempts, "channels": channels})
        self._store.put(key, record)
        first_seen_raw = existing.get("first_seen")
        try:
            first_seen = datetime.fromisoformat(str(first_seen_raw))
        except (TypeError, ValueError):
            first_seen = now
        return DedupeResult(
            key=key,
            payment_id=pid,
            instruction_hash=ihash,
            duplicate=True,
            attempts=attempts,
            channels=tuple(channels),
            first_seen=first_seen,
            ts=now,
        )

    def seen(self, payment_id: str, instruction_hash: str) -> bool:
        """Read-only probe: True when this (payment_id, instruction_hash) pair
        was already recorded. Never records — safe to call before deciding
        whether an outbound delivery still needs to happen."""
        pid = _norm(payment_id)
        ihash = _norm(instruction_hash).lower()
        if not pid or not ihash:
            return False
        return self._store.get(self.key(pid, ihash)) is not None

    def mark_delivered(
        self,
        payment_id: str,
        instruction_hash: str,
        *,
        channel: str = "callback",
    ) -> DedupeResult:
        """Record a confirmed delivery of an already-submitted identity.

        Same mutation-conflict semantics as ``check`` — a same-id/different-
        hash resubmission still raises ``DedupeConflict`` — but intended for
        the two-phase pattern: ``seen()`` before the outbound call,
        ``mark_delivered()`` only after the counterparty accepted it, so a
        transport failure never suppresses a legitimate retry.
        """
        return self.check(payment_id, instruction_hash, channel=channel)
