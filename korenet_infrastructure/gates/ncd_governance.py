"""NCD-CUSIP governance — fail-closed enforcement for NCD instrument lifecycle.

Enforces ``config/governance/ncd-cusip-governance-patch.json``: identifier
verification, the lifecycle state machine, and the issuance gate. Every check
refuses by default, so a missing input is a refusal rather than a pass.

WHAT A CHECK DIGIT DOES NOT PROVE
---------------------------------
``validate_cusip`` and ``validate_isin`` verify *arithmetic* — that the final
character is the correct modulus-10 digit for the preceding characters. That is
all. A syntactically perfect CUSIP is trivially constructible and is **not**
evidence that CUSIP Global Services, or any national numbering agency, ever
assigned it to anything.

Registration is therefore a separate input, ``registry_verified``, which this
module NEVER derives, infers, or defaults to true. It must be supplied by
whoever actually queried the registry. The distinction is the whole point of the
module: without it, a well-formed identifier would launder a fabricated
instrument into the ``Issued`` state.

The module computes verdicts and describes events. It does not issue, settle,
redeem, or move value, and it holds no registry client.

Validation order is fixed by the patch::

    IdentifierVerification -> ApprovalValidation -> AuditCreation -> LifecycleTransition

The order matters: an instrument whose identifiers are unverifiable must fail as
``IdentifierVerificationFailed``, not as a downstream approval error, so the
audit trail names the real cause.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

PATCH_NAME = "NCD-CUSIP-Governance-Patch"
AUDIT_SOURCE = "korenet.gates.ncd_governance"

DEFAULT_PATCH_PATH = (
    Path(__file__).resolve().parents[2]
    / "config"
    / "governance"
    / "ncd-cusip-governance-patch.json"
)

CUSIP_LENGTH = 9
ISIN_LENGTH = 12
LEI_LENGTH = 20


class NcdState(str, Enum):
    """The instrument lifecycle. ``REDEEMED`` is terminal."""

    DRAFT = "Draft"
    PENDING_VALIDATION = "PendingValidation"
    PENDING_VERIFICATION = "PendingVerification"
    PENDING_APPROVAL = "PendingApproval"
    APPROVED = "Approved"
    ISSUED = "Issued"
    ACTIVE = "Active"
    MATURED = "Matured"
    REDEEMED = "Redeemed"


class NcdEvent(str, Enum):
    """The complete event catalogue. Nothing outside this set is emitted."""

    CREATED = "NCDCreated"
    IDENTIFIER_VALIDATED = "IdentifierValidated"
    IDENTIFIER_VERIFICATION_FAILED = "IdentifierVerificationFailed"
    APPROVAL_GRANTED = "ApprovalGranted"
    ISSUED = "NCDIssued"
    LIFECYCLE_VALIDATION_FAILED = "LifecycleValidationFailed"
    MATURITY_REACHED = "MaturityReached"
    PRINCIPAL_REDEEMED = "PrincipalRedeemed"


class ValidationStage(str, Enum):
    IDENTIFIER_VERIFICATION = "IdentifierVerification"
    APPROVAL_VALIDATION = "ApprovalValidation"
    AUDIT_CREATION = "AuditCreation"
    LIFECYCLE_TRANSITION = "LifecycleTransition"


VALIDATION_ORDER: tuple[ValidationStage, ...] = (
    ValidationStage.IDENTIFIER_VERIFICATION,
    ValidationStage.APPROVAL_VALIDATION,
    ValidationStage.AUDIT_CREATION,
    ValidationStage.LIFECYCLE_TRANSITION,
)

ALLOWED_TRANSITIONS: Mapping[NcdState, frozenset[NcdState]] = {
    NcdState.DRAFT: frozenset({NcdState.PENDING_VALIDATION}),
    NcdState.PENDING_VALIDATION: frozenset(
        {NcdState.PENDING_VERIFICATION, NcdState.DRAFT}
    ),
    NcdState.PENDING_VERIFICATION: frozenset(
        {NcdState.PENDING_APPROVAL, NcdState.DRAFT}
    ),
    NcdState.PENDING_APPROVAL: frozenset({NcdState.APPROVED, NcdState.DRAFT}),
    NcdState.APPROVED: frozenset({NcdState.ISSUED}),
    NcdState.ISSUED: frozenset({NcdState.ACTIVE}),
    NcdState.ACTIVE: frozenset({NcdState.MATURED}),
    NcdState.MATURED: frozenset({NcdState.REDEEMED}),
    NcdState.REDEEMED: frozenset(),
}


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# --------------------------------------------------------------------------
# Identifier arithmetic
# --------------------------------------------------------------------------

# CUSIP permits three non-alphanumeric characters with fixed values.
_CUSIP_SYMBOLS = {"*": 36, "@": 37, "#": 38}


def _cusip_char_value(char: str) -> int | None:
    if char.isdigit():
        return int(char)
    if "A" <= char <= "Z":
        return ord(char) - ord("A") + 10
    return _CUSIP_SYMBOLS.get(char)


@dataclass(frozen=True)
class IdentifierResult:
    """Outcome of one identifier check. ``valid`` is never true on any error."""

    identifier: str
    value: str | None
    valid: bool
    reason: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "identifier": self.identifier,
            "value": self.value,
            "valid": self.valid,
            "reason": self.reason,
        }


def cusip_check_digit(body: str) -> int | None:
    """Modulus-10 double-add-double over the first 8 CUSIP characters."""
    if len(body) != CUSIP_LENGTH - 1:
        return None
    total = 0
    for index, char in enumerate(body):
        value = _cusip_char_value(char)
        if value is None:
            return None
        if index % 2 == 1:
            value *= 2
        total += value // 10 + value % 10
    return (10 - (total % 10)) % 10


def validate_cusip(value: Any) -> IdentifierResult:
    """A CUSIP is 9 characters whose last is the correct check digit."""
    if value is None or not str(value).strip():
        return IdentifierResult("cusip", None, False, "cusip is required")
    raw = str(value).strip().upper()
    if len(raw) != CUSIP_LENGTH:
        return IdentifierResult(
            "cusip",
            raw,
            False,
            f"cusip must be {CUSIP_LENGTH} characters, got {len(raw)}",
        )
    expected = cusip_check_digit(raw[:-1])
    if expected is None:
        return IdentifierResult(
            "cusip", raw, False, "cusip contains unusable characters"
        )
    if not raw[-1].isdigit() or int(raw[-1]) != expected:
        return IdentifierResult(
            "cusip", raw, False, f"cusip check digit invalid (expected {expected})"
        )
    return IdentifierResult("cusip", raw, True)


def isin_check_digit(body: str) -> int | None:
    """Luhn over the first 11 ISIN characters, letters expanded to two digits."""
    if len(body) != ISIN_LENGTH - 1:
        return None
    digits: list[int] = []
    for char in body:
        if char.isdigit():
            digits.append(int(char))
        elif "A" <= char <= "Z":
            digits.extend(divmod(ord(char) - ord("A") + 10, 10))
        else:
            return None
    total = 0
    # Doubling runs right-to-left over the EXPANDED string, not the original.
    for position, digit in enumerate(reversed(digits)):
        if position % 2 == 0:
            digit *= 2
        total += digit // 10 + digit % 10
    return (10 - (total % 10)) % 10


def validate_isin(value: Any) -> IdentifierResult:
    """An ISIN is 2 country letters, 9 NSIN characters, then the check digit."""
    if value is None or not str(value).strip():
        return IdentifierResult("isin", None, False, "isin is required")
    raw = str(value).strip().upper()
    if len(raw) != ISIN_LENGTH:
        return IdentifierResult(
            "isin", raw, False, f"isin must be {ISIN_LENGTH} characters, got {len(raw)}"
        )
    if not raw[:2].isalpha():
        return IdentifierResult(
            "isin", raw, False, "isin must start with a country code"
        )
    expected = isin_check_digit(raw[:-1])
    if expected is None:
        return IdentifierResult("isin", raw, False, "isin contains unusable characters")
    if not raw[-1].isdigit() or int(raw[-1]) != expected:
        return IdentifierResult(
            "isin", raw, False, f"isin check digit invalid (expected {expected})"
        )
    return IdentifierResult("isin", raw, True)


# --------------------------------------------------------------------------
# Instrument + decision
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class NcdInstrument:
    """An instrument as presented for a lifecycle decision.

    ``registry_verified`` and ``audit_record_created`` default to False so that
    an omitted field refuses rather than passes.
    """

    instrument_id: str
    state: NcdState
    cusip: str | None = None
    isin: str | None = None
    lei: str | None = None
    approval_status: str | None = None
    registry_verified: bool = False
    audit_record_created: bool = False
    settled: bool = False


@dataclass(frozen=True)
class GovernanceEvent:
    """An event this module says should be published. It publishes nothing."""

    event_type: NcdEvent
    severity: str
    correlation_id: str
    instrument_id: str
    detail: str
    timestamp: str = field(default_factory=_utcnow_iso)

    def as_dict(self) -> dict[str, Any]:
        return {
            "eventType": self.event_type.value,
            "severity": self.severity,
            "correlationId": self.correlation_id,
            "instrumentId": self.instrument_id,
            "detail": self.detail,
            "timestamp": self.timestamp,
            "source": AUDIT_SOURCE,
            "patch": PATCH_NAME,
        }


@dataclass(frozen=True)
class GovernanceDecision:
    """Immutable verdict. ``allowed`` is true only when every stage passed."""

    allowed: bool
    instrument_id: str
    from_state: NcdState
    to_state: NcdState
    correlation_id: str
    failed_stage: ValidationStage | None = None
    reasons: tuple[str, ...] = ()
    identifier_results: tuple[IdentifierResult, ...] = ()
    events: tuple[GovernanceEvent, ...] = ()
    audit_required: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "instrumentId": self.instrument_id,
            "fromState": self.from_state.value,
            "toState": self.to_state.value,
            "correlationId": self.correlation_id,
            "failedStage": self.failed_stage.value if self.failed_stage else None,
            "reasons": list(self.reasons),
            "identifierResults": [r.as_dict() for r in self.identifier_results],
            "events": [e.as_dict() for e in self.events],
            "auditRequired": self.audit_required,
            "patch": PATCH_NAME,
        }


class ImmutableAuditTrailError(RuntimeError):
    """Raised on any attempt to alter or delete an existing audit entry."""


class UniquenessViolation(RuntimeError):
    """Raised when instrumentId, ISIN or CUSIP collides with a known instrument."""


# --------------------------------------------------------------------------
# Engine
# --------------------------------------------------------------------------


def load_patch(path: Path | str | None = None) -> dict[str, Any]:
    """Load the governance patch. A malformed or inactive patch is fatal."""
    patch_path = Path(path) if path else DEFAULT_PATCH_PATH
    with patch_path.open("r", encoding="utf-8") as handle:
        patch = json.load(handle)
    if patch.get("patchName") != PATCH_NAME:
        raise ValueError(f"unexpected patch: {patch.get('patchName')!r}")
    if not patch.get("active", False):
        raise ValueError("governance patch is not active; refusing to run ungoverned")
    return patch


class NcdGovernanceEngine:
    """Evaluates lifecycle transitions against the patch. Refuses by default."""

    def __init__(self, patch: Mapping[str, Any] | None = None) -> None:
        self._patch = dict(patch) if patch is not None else load_patch()
        gate = self._patch.get("issuanceGate", {}).get("requiredConditions", {})
        self._required_approval_status = gate.get("approvalStatus", "Approved")
        self._require_registry = bool(gate.get("registryVerified", True))
        self._require_audit = bool(gate.get("auditRecordCreated", True))
        rules = self._patch.get("governance", {}).get("validationRules", {})
        self._require_cusip = bool(rules.get("requireCusipValidation", True))
        self._require_isin = bool(rules.get("requireIsinValidation", True))

    # -- individual stages -------------------------------------------------

    def verify_identifiers(self, instrument: NcdInstrument) -> list[IdentifierResult]:
        results: list[IdentifierResult] = []
        if self._require_cusip:
            results.append(validate_cusip(instrument.cusip))
        if self._require_isin:
            results.append(validate_isin(instrument.isin))
        if instrument.lei is not None:
            lei = str(instrument.lei).strip().upper()
            ok = len(lei) == LEI_LENGTH and lei.isalnum()
            results.append(
                IdentifierResult(
                    "lei",
                    lei,
                    ok,
                    None if ok else f"lei must be {LEI_LENGTH} alphanumeric characters",
                )
            )
        return results

    def transition_allowed(self, from_state: NcdState, to_state: NcdState) -> bool:
        return to_state in ALLOWED_TRANSITIONS.get(from_state, frozenset())

    # -- the decision ------------------------------------------------------

    def evaluate(
        self,
        instrument: NcdInstrument,
        to_state: NcdState,
        *,
        correlation_id: str,
    ) -> GovernanceDecision:
        """Run the patch's stages in order and return the first refusal."""
        if not correlation_id or not str(correlation_id).strip():
            raise ValueError("correlation_id is required for every decision")

        reasons: list[str] = []
        identifier_results = self.verify_identifiers(instrument)

        def refuse(stage: ValidationStage, event_type: NcdEvent) -> GovernanceDecision:
            detail = "; ".join(reasons)
            return GovernanceDecision(
                allowed=False,
                instrument_id=instrument.instrument_id,
                from_state=instrument.state,
                to_state=to_state,
                correlation_id=correlation_id,
                failed_stage=stage,
                reasons=tuple(reasons),
                identifier_results=tuple(identifier_results),
                events=(
                    GovernanceEvent(
                        event_type=event_type,
                        severity="Error",
                        correlation_id=correlation_id,
                        instrument_id=instrument.instrument_id,
                        detail=detail,
                    ),
                ),
                audit_required=True,
            )

        # 1. IdentifierVerification
        bad = [r for r in identifier_results if not r.valid]
        if bad:
            reasons.extend(r.reason or f"{r.identifier} invalid" for r in bad)
            return refuse(
                ValidationStage.IDENTIFIER_VERIFICATION,
                NcdEvent.IDENTIFIER_VERIFICATION_FAILED,
            )

        # 2. ApprovalValidation — only gates the move into Issued.
        if to_state is NcdState.ISSUED:
            if instrument.approval_status != self._required_approval_status:
                reasons.append(
                    "approvalStatus must be "
                    f"{self._required_approval_status!r}, got {instrument.approval_status!r}"
                )
            if self._require_registry and not instrument.registry_verified:
                # A valid check digit is arithmetic; this is the registration claim.
                reasons.append(
                    "registryVerified is false: identifier check digits do not "
                    "evidence registration with a numbering agency"
                )
            if reasons:
                return refuse(
                    ValidationStage.APPROVAL_VALIDATION,
                    NcdEvent.LIFECYCLE_VALIDATION_FAILED,
                )

        # 3. AuditCreation — required for every state change.
        if self._require_audit and not instrument.audit_record_created:
            reasons.append("auditRecordCreated is false; every state change needs one")
            return refuse(
                ValidationStage.AUDIT_CREATION, NcdEvent.LIFECYCLE_VALIDATION_FAILED
            )

        # 4. LifecycleTransition
        if not self.transition_allowed(instrument.state, to_state):
            reasons.append(
                f"transition {instrument.state.value} -> {to_state.value} is not permitted"
            )
            return refuse(
                ValidationStage.LIFECYCLE_TRANSITION,
                NcdEvent.LIFECYCLE_VALIDATION_FAILED,
            )

        return GovernanceDecision(
            allowed=True,
            instrument_id=instrument.instrument_id,
            from_state=instrument.state,
            to_state=to_state,
            correlation_id=correlation_id,
            reasons=(),
            identifier_results=tuple(identifier_results),
            events=(
                GovernanceEvent(
                    event_type=_success_event(to_state),
                    severity="Info",
                    correlation_id=correlation_id,
                    instrument_id=instrument.instrument_id,
                    detail=f"{instrument.state.value} -> {to_state.value}",
                ),
            ),
            audit_required=True,
        )

    # -- constraints -------------------------------------------------------

    def assert_unique(
        self, instrument: NcdInstrument, existing: Iterable[NcdInstrument]
    ) -> None:
        """instrumentId, ISIN and CUSIP are unique across the register."""
        for other in existing:
            if other.instrument_id == instrument.instrument_id:
                raise UniquenessViolation(
                    f"instrumentId {instrument.instrument_id!r} already exists"
                )
            if instrument.isin and other.isin == instrument.isin:
                raise UniquenessViolation(f"isin {instrument.isin!r} already exists")
            if instrument.cusip and other.cusip == instrument.cusip:
                raise UniquenessViolation(f"cusip {instrument.cusip!r} already exists")

    def assert_settlement_permitted(self, instrument: NcdInstrument) -> None:
        """Settlement requires the instrument to have been issued."""
        issued_states = {
            NcdState.ISSUED,
            NcdState.ACTIVE,
            NcdState.MATURED,
            NcdState.REDEEMED,
        }
        if instrument.state not in issued_states:
            raise ValueError(
                f"settlement requires an issued instrument; state is {instrument.state.value}"
            )

    def assert_redemption_permitted(self, instrument: NcdInstrument) -> None:
        """Redemption requires maturity first."""
        if instrument.state is not NcdState.MATURED:
            raise ValueError(
                f"redemption requires Matured; state is {instrument.state.value}"
            )


def _success_event(to_state: NcdState) -> NcdEvent:
    return {
        NcdState.PENDING_VALIDATION: NcdEvent.CREATED,
        NcdState.PENDING_APPROVAL: NcdEvent.IDENTIFIER_VALIDATED,
        NcdState.APPROVED: NcdEvent.APPROVAL_GRANTED,
        NcdState.ISSUED: NcdEvent.ISSUED,
        NcdState.MATURED: NcdEvent.MATURITY_REACHED,
        NcdState.REDEEMED: NcdEvent.PRINCIPAL_REDEEMED,
    }.get(to_state, NcdEvent.IDENTIFIER_VALIDATED)


class ImmutableAuditTrail:
    """Append-only audit log. Existing entries cannot be altered or removed."""

    def __init__(self) -> None:
        self._entries: list[dict[str, Any]] = []

    def append(self, decision: GovernanceDecision) -> dict[str, Any]:
        entry = dict(decision.as_dict())
        entry["recordedAt"] = _utcnow_iso()
        self._entries.append(entry)
        return dict(entry)

    @property
    def entries(self) -> Sequence[Mapping[str, Any]]:
        # Copies, so a caller mutating the result cannot rewrite history.
        return tuple(dict(entry) for entry in self._entries)

    def __len__(self) -> int:
        return len(self._entries)

    def __setitem__(self, *_: Any) -> None:
        raise ImmutableAuditTrailError("audit entries are immutable")

    def __delitem__(self, *_: Any) -> None:
        raise ImmutableAuditTrailError("audit entries cannot be deleted")
