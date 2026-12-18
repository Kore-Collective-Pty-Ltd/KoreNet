"""Kore Financial Pipeline integration — screening + settlement pre-routing gate.

Composes the KoreID / AML validator (``kore_financial_pipeline``) into two
additional pipeline controls, all shadow-mode (decide only; move no money):

  (c) Sanctions / PEP screening providers — a pluggable interface + an in-memory
      static provider for tests/dev. REAL sanctions/PEP list data is deliberately
      NOT bundled; wiring a live provider (OFAC / Dow Jones / etc.) is a separate,
      gated step. Screening cross-checks the object's DECLARED compliance against
      the provider and fails closed on any discrepancy (a "clear" claim that the
      provider flags escalates to BLOCK).

  (b) Settlement pre-routing gate — sits in front of the settlement engine. A
      settlement may only be routed when the KoreID/AML object validates, screens
      clean, and (optionally) matches the settlement's amount/currency. A BLOCK
      outcome hard-stops routing (fail-closed); REVIEW holds for enhanced due
      diligence; only CLEARED may proceed.

Doctrine: fail-closed (bad input / block RAISES or returns BLOCKED — never a silent
pass), money is ``Decimal``, KoreID-anchored, deterministic. Pure standard library.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, Callable, Dict, List, Mapping, Optional, Protocol, Tuple

try:  # services/shared on sys.path (tests + runtime container)
    import koreid
    from kore_financial_pipeline import (
        AmlDecision,
        Clearance,
        CountryRisk,
        KoreFinancialPipelineError,
        KoreIdAmlObject,
        KoreIdAmlValidator,
        RiskScore,
        SanctionsStatus,
    )
    from kore_pipeline_risk import RiskAssessment, RiskBand
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]
    from .kore_financial_pipeline import (  # type: ignore[no-redef]
        AmlDecision,
        Clearance,
        CountryRisk,
        KoreFinancialPipelineError,
        KoreIdAmlObject,
        KoreIdAmlValidator,
        RiskScore,
        SanctionsStatus,
    )
    from .kore_pipeline_risk import RiskAssessment, RiskBand  # type: ignore[no-redef]

# Canonical payment-truth controls (services/shared, optional import): every
# pre-routing gate verdict on a settlement initiation is recorded as an
# InternalOutcomeDecision, and gate results carry
# canonicalEvidenceClass=None — a CLEARED gate is an internal compliance
# opinion permitting routing, NEVER rail-settlement, destination-posting, or
# beneficiary-credit evidence.
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - package-style import fallback
    try:
        from . import truth_wiring as _tw  # type: ignore[no-redef]
    except ImportError:
        _tw = None

_DECISIONS = (
    _tw.DecisionRecorder(
        "kore-pipeline-integration",
        log_path=os.environ.get("KORE_PIPELINE_INTEGRATION_DECISION_LOG_PATH", "")
        .strip()
        or None,
        decider="korenet:shared-kore-pipeline-integration",
    )
    if _tw is not None
    else None
)

_KPI_TRUTH_NOTE = (
    "internal pre-routing gate verdict — compliance opinion only; not "
    "rail-settlement, destination-posting, or beneficiary-credit evidence"
)


def _record_decision(
    scope: str,
    decision: str,
    rule_id: str,
    evidence_ref: str = "",
    next_action: str = "",
) -> None:
    """Audit-only decision record; never blocks the gate."""
    if _DECISIONS is None:
        return
    try:
        _DECISIONS.record(
            scope=scope,
            decision=decision,
            rule_id=rule_id,
            evidence_ref=evidence_ref,
            next_authorised_action=next_action,
        )
    except Exception:  # noqa: BLE001 - audit must not break the gate
        pass

__all__ = [
    "ScreeningError",
    "ScreeningResult",
    "ScreeningProvider",
    "NullScreeningProvider",
    "StaticScreeningProvider",
    "GateOutcome",
    "GateResult",
    "RiskEngine",
    "SettlementPreRoutingGate",
    "GateBlockedError",
    "SettlementInitiateFn",
    "GatedInitiation",
    "GatedSettlementInitiator",
]


class ScreeningError(KoreFinancialPipelineError):
    """Fail-closed error for screening-provider violations."""


# ---------------------------------------------------------- (c) screening providers
@dataclass(frozen=True)
class ScreeningResult:
    """Independent screening verdict for a party (does NOT trust the object's claim)."""

    sanctions: SanctionsStatus
    is_pep: bool
    country_risk: CountryRisk
    matched_on: Tuple[str, ...]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "sanctions": self.sanctions.value,
            "is_pep": self.is_pep,
            "country_risk": self.country_risk.value,
            "matched_on": list(self.matched_on),
        }


class ScreeningProvider(Protocol):
    """Pluggable sanctions/PEP/country-risk screening interface.

    A real implementation wraps OFAC/UN/EU sanctions + a PEP database + a
    country-risk table. Implementations MUST be deterministic for a given input
    and MUST fail closed (raise) rather than return an optimistic "clear" on error.
    """

    def screen(self, *, name: str, country: str) -> ScreeningResult: ...


class NullScreeningProvider:
    """No-op provider: returns clear/non-PEP/low. Used when no live provider is wired.

    This does NOT assert anyone is clean — it means "no independent screening was
    performed", so the gate treats a NullProvider result as advisory only and still
    honours the object's own declared compliance (which the validator already gates).
    """

    performs_screening = False

    def screen(self, *, name: str, country: str) -> ScreeningResult:
        return ScreeningResult(
            sanctions=SanctionsStatus.CLEAR,
            is_pep=False,
            country_risk=CountryRisk.LOW,
            matched_on=(),
        )


class StaticScreeningProvider:
    """Deterministic in-memory provider for tests/dev — NO real list data.

    Seed it with explicit sanctioned names, PEP names and high-risk countries. This
    is an integration-point demonstrator ONLY; production must swap in a real,
    access-controlled provider (gated).
    """

    performs_screening = True

    def __init__(
        self,
        *,
        sanctioned_names: Optional[List[str]] = None,
        pep_names: Optional[List[str]] = None,
        high_risk_countries: Optional[List[str]] = None,
    ) -> None:
        self._sanctioned = {n.strip().upper() for n in (sanctioned_names or [])}
        self._pep = {n.strip().upper() for n in (pep_names or [])}
        self._high_risk = {c.strip().upper() for c in (high_risk_countries or [])}

    def screen(self, *, name: str, country: str) -> ScreeningResult:
        if not name:
            raise ScreeningError("screening requires a non-empty name")
        key = name.strip().upper()
        ctry = country.strip().upper()
        matched: List[str] = []
        sanctioned = key in self._sanctioned
        if sanctioned:
            matched.append(f"sanctions:{name}")
        is_pep = key in self._pep
        if is_pep:
            matched.append(f"pep:{name}")
        crisk = CountryRisk.HIGH if ctry in self._high_risk else CountryRisk.LOW
        if crisk is CountryRisk.HIGH:
            matched.append(f"country:{ctry}")
        return ScreeningResult(
            sanctions=SanctionsStatus.FLAGGED if sanctioned else SanctionsStatus.CLEAR,
            is_pep=is_pep,
            country_risk=crisk,
            matched_on=tuple(matched),
        )


# --------------------------------------------------- (b) settlement pre-routing gate
class GateOutcome(str, Enum):
    CLEARED = "CLEARED"  # may route to settlement
    HOLD_FOR_REVIEW = "HOLD_FOR_REVIEW"  # EDD required before routing
    BLOCKED = "BLOCKED"  # hard stop — must NOT route


@dataclass(frozen=True)
class GateResult:
    outcome: GateOutcome
    clearance: Clearance
    reasons: Tuple[str, ...]
    discrepancies: Tuple[str, ...]
    screening: Optional[ScreeningResult]
    aml: AmlDecision
    anchor: str
    risk: Optional[RiskAssessment] = None

    @property
    def may_route(self) -> bool:
        return self.outcome is GateOutcome.CLEARED

    def as_dict(self) -> Dict[str, Any]:
        return {
            "outcome": self.outcome.value,
            "may_route": self.may_route,
            "clearance": self.clearance.value,
            "reasons": list(self.reasons),
            "discrepancies": list(self.discrepancies),
            "screening": self.screening.as_dict() if self.screening else None,
            "risk": self.risk.as_dict() if self.risk else None,
            "aml_anchor": self.aml.anchor,
            "anchor": self.anchor,
            "canonicalEvidenceClass": None,
            "truthNote": _KPI_TRUTH_NOTE,
        }


def _money(value: Any, *, field_name: str) -> Decimal:
    try:
        amount = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:  # noqa: BLE001
        raise KoreFinancialPipelineError(
            f"{field_name} is not a valid decimal: {value!r}"
        ) from exc
    if amount < 0:
        raise KoreFinancialPipelineError(f"{field_name} must not be negative")
    return amount


class RiskEngine(Protocol):
    """Independent risk scorer (e.g. ``kore_pipeline_risk.DynamicRiskEngine``).

    ``assess(obj)`` returns a :class:`RiskAssessment` for a validated
    KoreIdAmlObject. Injected rather than imported concretely so the gate stays
    decoupled and testable.
    """

    def assess(self, obj: Any) -> RiskAssessment: ...


class SettlementPreRoutingGate:
    """Pre-routing AML gate that sits in front of the settlement engine (#b).

    ``evaluate`` validates the KoreID/AML object, applies the validator's clearance,
    cross-checks independent screening (#c), and optionally verifies the object's
    transaction matches the settlement amount/currency. It NEVER initiates a
    settlement — it returns a :class:`GateResult` the caller (e.g. koresettle's
    SettlementEngine.initiate) must honour: only ``CLEARED`` may route.
    """

    def __init__(
        self,
        *,
        validator: Optional[KoreIdAmlValidator] = None,
        screening_provider: Optional[ScreeningProvider] = None,
        risk_engine: Optional["RiskEngine"] = None,
    ) -> None:
        self._validator = validator or KoreIdAmlValidator()
        self._screen = screening_provider or NullScreeningProvider()
        self._risk_engine = risk_engine

    def evaluate(
        self,
        aml_raw: Mapping[str, Any],
        *,
        settlement_amount: Any = None,
        settlement_currency: Optional[str] = None,
    ) -> GateResult:
        aml = self._validator.assess(aml_raw)
        obj = aml.obj
        reasons: List[str] = list(aml.reasons)
        discrepancies: List[str] = []

        # Independent screening cross-check (#c) — never trust the declared claim.
        screening: Optional[ScreeningResult] = None
        performs = getattr(self._screen, "performs_screening", True)
        if performs:
            screening = self._screen.screen(
                name=obj.legal_name, country=obj.jurisdiction
            )
            if (
                screening.sanctions is SanctionsStatus.FLAGGED
                and obj.compliance.sanctions_status is SanctionsStatus.CLEAR
            ):
                discrepancies.append(
                    "screening FLAGGED sanctions but object declared CLEAR"
                )
            if screening.is_pep and not obj.compliance.pep_status:
                discrepancies.append(
                    "screening identified PEP but object declared pepStatus=false"
                )
            if (
                screening.country_risk is CountryRisk.HIGH
                and obj.compliance.country_risk is not CountryRisk.HIGH
            ):
                discrepancies.append(
                    "screening rates country HIGH risk but object declared lower"
                )

        # Optional settlement-consistency check (pre-routing correctness).
        if settlement_amount is not None:
            amt = _money(settlement_amount, field_name="settlement_amount")
            if amt != obj.transaction.amount:
                discrepancies.append(
                    f"settlement amount {amt} != AML tx amount {obj.transaction.amount}"
                )
        if settlement_currency is not None:
            cur = str(settlement_currency).upper()
            if cur != obj.transaction.currency:
                discrepancies.append(
                    f"settlement currency {cur} != AML tx currency "
                    f"{obj.transaction.currency}"
                )

        # Independent dynamic-risk cross-check — never trust the declared riskScore.
        risk: Optional[RiskAssessment] = None
        if self._risk_engine is not None:
            risk = self._risk_engine.assess(obj)
            if risk.escalates_over_declared:
                discrepancies.append(
                    f"risk engine rates {risk.band.value.upper()} "
                    f"(score {risk.score}) but object declared "
                    f"{obj.risk.risk_score.value}"
                )

        # Final outcome — fail-closed.
        sanctions_block = aml.clearance is Clearance.BLOCK or (
            screening is not None and screening.sanctions is SanctionsStatus.FLAGGED
        )
        if sanctions_block or any("sanctions" in d.lower() for d in discrepancies):
            outcome = GateOutcome.BLOCKED
            reasons.append("pre-routing BLOCKED — sanctions hard stop / discrepancy")
        elif aml.clearance is Clearance.REVIEW or discrepancies:
            outcome = GateOutcome.HOLD_FOR_REVIEW
            if discrepancies:
                reasons.append("held: screening/settlement discrepancy requires review")
        else:
            outcome = GateOutcome.CLEARED
            reasons.append("pre-routing CLEARED — may route to settlement")

        anchor = koreid.mint(
            "PREGATE",
            "PIPE",
            {
                "aml_anchor": aml.anchor,
                "outcome": outcome.value,
                "discrepancies": discrepancies,
                "screened": bool(screening and screening.matched_on),
            },
        )
        result = GateResult(
            outcome=outcome,
            clearance=aml.clearance,
            reasons=tuple(reasons),
            discrepancies=tuple(discrepancies),
            screening=screening,
            aml=aml,
            anchor=anchor,
            risk=risk,
        )
        # Canonical payment-truth: durable internal decision per gate verdict.
        _record_decision(
            scope=f"pre-routing-gate:{obj.kore_id}",
            decision=(
                "accept_for_purpose"
                if outcome is GateOutcome.CLEARED
                else "fail_closed"
            ),
            rule_id="settlement_pre_routing_gate.evaluate",
            evidence_ref=anchor if outcome is GateOutcome.CLEARED else "",
            next_action=(
                "gate CLEARED — settlement initiation may proceed"
                if outcome is GateOutcome.CLEARED
                else "gate not CLEARED — settlement initiation refused "
                "(fail-closed)"
            ),
        )
        return result


# ------------------------------------------------ enforcement: gated settlement init
class GateBlockedError(KoreFinancialPipelineError):
    """Raised when the pre-routing gate refuses to clear a settlement (fail-closed).

    Carries the :class:`GateResult` so the caller can inspect the outcome, reasons
    and discrepancies. The settlement was NOT initiated.
    """

    def __init__(self, result: "GateResult") -> None:
        self.result = result
        super().__init__(
            f"settlement pre-routing {result.outcome.value}: "
            + "; ".join(result.reasons or ("blocked",))
        )


class SettlementInitiateFn(Protocol):
    """The settlement engine's initiate entrypoint (e.g. ``SettlementEngine.initiate``).

    Matches ``settlement_modernization.SettlementEngine.initiate`` / its state machine:
    keyword-only debtor/creditor/amount/currency/corridor/rail plus optional extras.
    Injected rather than imported so this control stays decoupled from any one engine.
    """

    def __call__(
        self,
        *,
        debtor: str,
        creditor: str,
        amount: Any,
        currency: str,
        corridor: str,
        rail: str,
        **kwargs: Any,
    ) -> Any: ...


@dataclass(frozen=True)
class GatedInitiation:
    """Result of a gate-cleared settlement initiation."""

    gate: GateResult
    settlement: Any  # whatever the injected engine's initiate returns

    def as_dict(self) -> Dict[str, Any]:
        settlement: Any
        if hasattr(self.settlement, "as_dict"):
            settlement = self.settlement.as_dict()
        else:
            settlement = getattr(self.settlement, "id", repr(self.settlement))
        return {"gate": self.gate.as_dict(), "settlement": settlement}


class GatedSettlementInitiator:
    """Fail-closed enforcement wrapper that sits in front of the settlement engine.

    This is the real wiring of control (b): a settlement can ONLY be initiated when the
    :class:`SettlementPreRoutingGate` returns ``CLEARED``. On ``HOLD_FOR_REVIEW`` or
    ``BLOCKED`` it raises :class:`GateBlockedError` and the injected engine's ``initiate``
    is **never called** — no money-movement path is reachable past a non-cleared gate.

    The engine is injected as a callable (``SettlementInitiateFn``) so this control does
    not import or depend on any specific settlement implementation. On CLEAR it maps the
    validated KoreID/AML object onto the engine's initiate contract:
    debtor = transaction.sourceKoreId, creditor = transaction.destinationKoreId,
    amount/currency from the validated transaction (so the money figures are the
    gate-checked ones), and threads the AML + gate anchors into ``metadata`` for
    end-to-end traceability.
    """

    def __init__(
        self,
        initiate: SettlementInitiateFn,
        *,
        gate: Optional[SettlementPreRoutingGate] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        if not callable(initiate):
            raise KoreFinancialPipelineError(
                "GatedSettlementInitiator requires a callable settlement initiate fn"
            )
        self._initiate = initiate
        self._gate = gate or SettlementPreRoutingGate()
        self._sink = event_sink

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def initiate(
        self,
        aml_raw: Mapping[str, Any],
        *,
        corridor: str,
        rail: str,
        priority: Any = None,
        uetr: Optional[str] = None,
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> GatedInitiation:
        """Evaluate the gate, then initiate the settlement iff CLEARED (fail-closed)."""
        obj = None
        result = self._gate.evaluate(aml_raw)
        obj = result.aml.obj

        if result.outcome is not GateOutcome.CLEARED:
            self._emit(
                "pipeline.gate.settlement_refused",
                {
                    "outcome": result.outcome.value,
                    "anchor": result.anchor,
                    "discrepancies": list(result.discrepancies),
                },
            )
            raise GateBlockedError(result)

        kwargs: Dict[str, Any] = {
            "debtor": obj.transaction.source_kore_id,
            "creditor": obj.transaction.destination_kore_id,
            "amount": obj.transaction.amount,
            "currency": obj.transaction.currency,
            "corridor": corridor,
            "rail": rail,
            "metadata": {
                **dict(metadata or {}),
                "aml_anchor": result.aml.anchor,
                "gate_anchor": result.anchor,
                "kore_id": obj.kore_id,
            },
        }
        if priority is not None:
            kwargs["priority"] = priority
        if uetr is not None:
            kwargs["uetr"] = uetr

        settlement = self._initiate(**kwargs)
        self._emit(
            "pipeline.gate.settlement_initiated",
            {
                "outcome": result.outcome.value,
                "gate_anchor": result.anchor,
                "settlement_id": getattr(settlement, "id", None),
            },
        )
        return GatedInitiation(gate=result, settlement=settlement)
