"""Kore Financial Pipeline — KoreID / AML Data Object validator (shadow-mode).

Operationalizes the "KORE FINANCIAL PIPELINE" board reference packet as
enforceable, fail-closed code. Kore is the identity + control + routing plane;
bank vaults are the money + settlement layer; treasury is the final registry of
record. This module VALIDATES a KoreID / AML data object against the pipeline's
System Principles and produces an AML clearance decision + a traceability anchor.
It does NOT move money, touch a vault, or execute settlement (shadow-mode).

Core flow (traceability spine, Principle 5):
    All activity -> Kore (identity + control + routing) -> Bank vaults
    (nostro/vostro/escrow/treasury) -> Execution -> Settlement -> Treasury -> Reporting

System Principles enforced (fail-closed):
  1. KoreID is required for every entity (root identity anchor) —
     NO_FIELD_WITHOUT_KOREID_REJECT: object, source, destination, bank all need a KoreID.
  2. Kore controls identity, access and routing — the route MUST enter through "kore".
  3. Banks control funds/vaults/execution/settlement — vaultType is a bank vault kind.
  4. A single routing path applies; NO BYPASS — the path must be an ordered subsequence
     of the canonical stage order and must begin at "kore".
  5. Full traceability — a KoreID content anchor commits to the whole validated object.

Doctrine: money is ``Decimal`` (never float); bad/insufficient input RAISES
(NO_SILENT_FAILURES); sanctions-flagged fails CLOSED to BLOCK. Pure standard library.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

try:  # services/shared on sys.path (tests + runtime container)
    import koreid
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

# Canonical payment-truth controls (services/shared, optional import): AML
# clearance verdicts on payment-adjacent objects are recorded as
# InternalOutcomeDecisions, and decision dicts carry
# canonicalEvidenceClass=None — a compliance clearance is an internal opinion,
# NEVER rail-settlement, destination-posting, or beneficiary-credit evidence.
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - package-style import fallback
    try:
        from . import truth_wiring as _tw  # type: ignore[no-redef]
    except ImportError:
        _tw = None

_DECISIONS = (
    _tw.DecisionRecorder(
        "kore-financial-pipeline",
        log_path=os.environ.get("KORE_FINANCIAL_PIPELINE_DECISION_LOG_PATH", "")
        .strip()
        or None,
        decider="korenet:shared-kore-financial-pipeline",
    )
    if _tw is not None
    else None
)

_KFP_TRUTH_NOTE = (
    "internal AML/compliance clearance — not rail-settlement, "
    "destination-posting, or beneficiary-credit evidence"
)


def _record_decision(
    scope: str,
    decision: str,
    rule_id: str,
    evidence_ref: str = "",
    next_action: str = "",
) -> None:
    """Audit-only decision record; never blocks the pipeline."""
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
    except Exception:  # noqa: BLE001 - audit must not break the pipeline
        pass

__all__ = [
    "KoreFinancialPipelineError",
    "EntityType",
    "VaultType",
    "RiskScore",
    "SanctionsStatus",
    "CountryRisk",
    "Clearance",
    "Account",
    "Transaction",
    "Routing",
    "Risk",
    "Compliance",
    "KoreIdAmlObject",
    "AmlDecision",
    "KoreIdAmlValidator",
]


class KoreFinancialPipelineError(Exception):
    """Fail-closed error for any KoreID / AML validation violation."""


# --------------------------------------------------------------------------- enums
class EntityType(str, Enum):
    PERSON = "person"
    BANK = "bank"
    ORG = "org"

    @classmethod
    def coerce(cls, v: Any) -> "EntityType":
        try:
            return cls(str(v).lower())
        except ValueError as exc:  # noqa: BLE001
            raise KoreFinancialPipelineError(
                f"entityType must be person|bank|org, got {v!r}"
            ) from exc


class VaultType(str, Enum):
    NOSTRO = "nostro"
    VOSTRO = "vostro"
    ESCROW = "escrow"
    TREASURY = "treasury"

    @classmethod
    def coerce(cls, v: Any) -> "VaultType":
        try:
            return cls(str(v).lower())
        except ValueError as exc:  # noqa: BLE001
            raise KoreFinancialPipelineError(
                f"vaultType must be nostro|vostro|escrow|treasury, got {v!r}"
            ) from exc


class RiskScore(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

    @classmethod
    def coerce(cls, v: Any) -> "RiskScore":
        try:
            return cls(str(v).lower())
        except ValueError as exc:  # noqa: BLE001
            raise KoreFinancialPipelineError(
                f"riskScore must be low|medium|high, got {v!r}"
            ) from exc


class SanctionsStatus(str, Enum):
    CLEAR = "clear"
    FLAGGED = "flagged"

    @classmethod
    def coerce(cls, v: Any) -> "SanctionsStatus":
        try:
            return cls(str(v).lower())
        except ValueError as exc:  # noqa: BLE001
            raise KoreFinancialPipelineError(
                f"sanctionsStatus must be clear|flagged, got {v!r}"
            ) from exc


class CountryRisk(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

    @classmethod
    def coerce(cls, v: Any) -> "CountryRisk":
        try:
            return cls(str(v).lower())
        except ValueError as exc:  # noqa: BLE001
            raise KoreFinancialPipelineError(
                f"countryRisk must be low|medium|high, got {v!r}"
            ) from exc


class Clearance(str, Enum):
    """AML clearance verdict — fail-closed."""

    ALLOW = "ALLOW"  # clear; may proceed to routing
    REVIEW = "REVIEW"  # enhanced due diligence required before proceeding
    BLOCK = "BLOCK"  # sanctions-flagged / hard stop


# The canonical single routing path (Principle 4). Every route is an ordered
# subsequence of these stages and MUST begin at "kore" (Principle 2 — no bypass).
CANONICAL_STAGES: Tuple[str, ...] = (
    "kore",
    "vault",
    "execution",
    "settlement",
    "treasury",
    "reporting",
)


# --------------------------------------------------------------------------- helpers
def _require(raw: Mapping[str, Any], key: str, *, field_name: str) -> Any:
    if key not in raw or raw[key] in (None, ""):
        raise KoreFinancialPipelineError(f"{field_name} is required")
    return raw[key]


def _require_kore_id(value: Any, *, field_name: str) -> str:
    """Principle 1 — every entity carries a KoreID (root identity anchor)."""
    if value in (None, ""):
        raise KoreFinancialPipelineError(
            f"{field_name} KoreID is required (NO_FIELD_WITHOUT_KOREID_REJECT)"
        )
    return str(value).strip()


def _money(value: Any, *, field_name: str = "amount") -> Decimal:
    try:
        amount = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:  # noqa: BLE001
        raise KoreFinancialPipelineError(
            f"{field_name} is not a valid decimal: {value!r}"
        ) from exc
    if amount != amount:  # NaN guard
        raise KoreFinancialPipelineError(f"{field_name} must not be NaN")
    if amount < 0:
        raise KoreFinancialPipelineError(f"{field_name} must not be negative: {amount}")
    return amount


def _currency(value: Any) -> str:
    cur = str(value).upper()
    if len(cur) != 3 or not cur.isalpha():
        raise KoreFinancialPipelineError(
            f"currency must be an ISO 4217 alpha-3 code: {value!r}"
        )
    return cur


def _country(value: Any) -> str:
    c = str(value).upper()
    if len(c) != 2 or not c.isalpha():
        raise KoreFinancialPipelineError(
            f"jurisdiction must be an ISO 3166-1 alpha-2 code: {value!r}"
        )
    return c


def _timestamp(value: Any) -> str:
    text = str(value).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except (ValueError, TypeError) as exc:  # noqa: BLE001
        raise KoreFinancialPipelineError(
            f"timestamp must be ISO-8601: {value!r}"
        ) from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def _validate_path(path: Sequence[Any]) -> Tuple[str, ...]:
    """Principle 2 + 4 — single routing path, enters through 'kore', no bypass."""
    if not path:
        raise KoreFinancialPipelineError("routing.path is required")
    stages = tuple(str(p).strip().lower() for p in path)
    if stages[0] != "kore":
        raise KoreFinancialPipelineError(
            "routing bypass rejected: path MUST enter through 'kore' "
            f"(Kore controls routing); got {list(stages)}"
        )
    # Must be an ordered subsequence of the canonical stage order (no unknown hops,
    # no out-of-order hops, no repeats out of sequence).
    idx = -1
    for stage in stages:
        if stage not in CANONICAL_STAGES:
            raise KoreFinancialPipelineError(
                f"unknown routing stage {stage!r}; allowed: {list(CANONICAL_STAGES)}"
            )
        nxt = CANONICAL_STAGES.index(stage)
        if nxt <= idx:
            raise KoreFinancialPipelineError(
                f"routing path not in canonical order at {stage!r} "
                f"(single-path, no-bypass); path={list(stages)}"
            )
        idx = nxt
    return stages


# --------------------------------------------------------------------------- model
@dataclass(frozen=True)
class Account:
    bank_kore_id: str
    vault_type: VaultType

    def as_dict(self) -> Dict[str, Any]:
        return {"bankKoreId": self.bank_kore_id, "vaultType": self.vault_type.value}


@dataclass(frozen=True)
class Transaction:
    transaction_id: str
    amount: Decimal
    currency: str
    timestamp: str
    source_kore_id: str
    destination_kore_id: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "transactionId": self.transaction_id,
            "amount": str(self.amount),
            "currency": self.currency,
            "timestamp": self.timestamp,
            "sourceKoreId": self.source_kore_id,
            "destinationKoreId": self.destination_kore_id,
        }


@dataclass(frozen=True)
class Routing:
    kore_route_id: str
    path: Tuple[str, ...]

    def as_dict(self) -> Dict[str, Any]:
        return {"koreRouteId": self.kore_route_id, "path": list(self.path)}


@dataclass(frozen=True)
class Risk:
    risk_score: RiskScore
    expected_behavior: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "riskScore": self.risk_score.value,
            "expectedBehavior": self.expected_behavior,
        }


@dataclass(frozen=True)
class Compliance:
    sanctions_status: SanctionsStatus
    pep_status: bool
    country_risk: CountryRisk

    def as_dict(self) -> Dict[str, Any]:
        return {
            "sanctionsStatus": self.sanctions_status.value,
            "pepStatus": self.pep_status,
            "countryRisk": self.country_risk.value,
        }


@dataclass(frozen=True)
class KoreIdAmlObject:
    kore_id: str
    entity_type: EntityType
    legal_name: str
    jurisdiction: str
    account: Account
    transaction: Transaction
    routing: Routing
    risk: Risk
    compliance: Compliance

    def as_dict(self) -> Dict[str, Any]:
        return {
            "koreId": self.kore_id,
            "entityType": self.entity_type.value,
            "legalName": self.legal_name,
            "jurisdiction": self.jurisdiction,
            "account": self.account.as_dict(),
            "transaction": self.transaction.as_dict(),
            "routing": self.routing.as_dict(),
            "risk": self.risk.as_dict(),
            "compliance": self.compliance.as_dict(),
        }


@dataclass(frozen=True)
class AmlDecision:
    """Clearance decision + traceability anchor for a validated KoreID/AML object."""

    valid: bool
    clearance: Clearance
    reasons: Tuple[str, ...]
    trace: Tuple[str, ...]
    anchor: str
    obj: KoreIdAmlObject

    def as_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "clearance": self.clearance.value,
            "reasons": list(self.reasons),
            "trace": list(self.trace),
            "anchor": self.anchor,
            "object": self.obj.as_dict(),
            "canonicalEvidenceClass": None,
            "truthNote": _KFP_TRUTH_NOTE,
        }


# ----------------------------------------------------------------------- validator
class KoreIdAmlValidator:
    """Validate a KoreID / AML data object and produce an AML clearance decision.

    ``validate`` fail-closes on any structural violation and returns a typed
    :class:`KoreIdAmlObject`. ``assess`` additionally applies the AML clearance gate
    (sanctions-flagged -> BLOCK; PEP / high country-risk / high risk-score ->
    REVIEW; otherwise ALLOW) and anchors the whole object with a KoreID for
    end-to-end traceability (Principle 5).
    """

    def validate(self, raw: Mapping[str, Any]) -> KoreIdAmlObject:
        if not isinstance(raw, Mapping):
            raise KoreFinancialPipelineError("KoreID/AML object must be a mapping")

        kore_id = _require_kore_id(raw.get("koreId"), field_name="koreId")
        entity_type = EntityType.coerce(
            _require(raw, "entityType", field_name="entityType")
        )
        legal_name = str(_require(raw, "legalName", field_name="legalName")).strip()
        jurisdiction = _country(
            _require(raw, "jurisdiction", field_name="jurisdiction")
        )

        acct_raw = _require(raw, "account", field_name="account")
        account = Account(
            bank_kore_id=_require_kore_id(
                acct_raw.get("bankKoreId"), field_name="account.bankKoreId"
            ),
            vault_type=VaultType.coerce(
                _require(acct_raw, "vaultType", field_name="account.vaultType")
            ),
        )

        tx_raw = _require(raw, "transaction", field_name="transaction")
        transaction = Transaction(
            transaction_id=str(
                _require(
                    tx_raw, "transactionId", field_name="transaction.transactionId"
                )
            ).strip(),
            amount=_money(tx_raw.get("amount", "0"), field_name="transaction.amount"),
            currency=_currency(
                _require(tx_raw, "currency", field_name="transaction.currency")
            ),
            timestamp=_timestamp(
                _require(tx_raw, "timestamp", field_name="transaction.timestamp")
            ),
            source_kore_id=_require_kore_id(
                tx_raw.get("sourceKoreId"), field_name="transaction.sourceKoreId"
            ),
            destination_kore_id=_require_kore_id(
                tx_raw.get("destinationKoreId"),
                field_name="transaction.destinationKoreId",
            ),
        )

        rt_raw = _require(raw, "routing", field_name="routing")
        routing = Routing(
            kore_route_id=_require_kore_id(
                rt_raw.get("koreRouteId"), field_name="routing.koreRouteId"
            ),
            path=_validate_path(rt_raw.get("path") or ()),
        )

        risk_raw = _require(raw, "risk", field_name="risk")
        risk = Risk(
            risk_score=RiskScore.coerce(
                _require(risk_raw, "riskScore", field_name="risk.riskScore")
            ),
            expected_behavior=str(
                _require(
                    risk_raw, "expectedBehavior", field_name="risk.expectedBehavior"
                )
            ).strip(),
        )

        comp_raw = _require(raw, "compliance", field_name="compliance")
        pep = comp_raw.get("pepStatus", False)
        if not isinstance(pep, bool):
            raise KoreFinancialPipelineError("compliance.pepStatus must be a boolean")
        compliance = Compliance(
            sanctions_status=SanctionsStatus.coerce(
                _require(
                    comp_raw, "sanctionsStatus", field_name="compliance.sanctionsStatus"
                )
            ),
            pep_status=pep,
            country_risk=CountryRisk.coerce(
                _require(comp_raw, "countryRisk", field_name="compliance.countryRisk")
            ),
        )

        return KoreIdAmlObject(
            kore_id=kore_id,
            entity_type=entity_type,
            legal_name=legal_name,
            jurisdiction=jurisdiction,
            account=account,
            transaction=transaction,
            routing=routing,
            risk=risk,
            compliance=compliance,
        )

    def assess(self, raw: Mapping[str, Any]) -> AmlDecision:
        obj = self.validate(raw)
        reasons: List[str] = []

        # AML clearance gate — fail-closed on sanctions.
        if obj.compliance.sanctions_status is SanctionsStatus.FLAGGED:
            clearance = Clearance.BLOCK
            reasons.append("sanctions status FLAGGED — hard stop (fail-closed)")
        else:
            edd = False
            if obj.compliance.pep_status:
                edd = True
                reasons.append("PEP — enhanced due diligence required")
            if obj.compliance.country_risk is CountryRisk.HIGH:
                edd = True
                reasons.append("high country risk — enhanced due diligence required")
            if obj.risk.risk_score is RiskScore.HIGH:
                edd = True
                reasons.append("high risk score — enhanced due diligence required")
            clearance = Clearance.REVIEW if edd else Clearance.ALLOW
            if not edd:
                reasons.append("sanctions clear, low residual risk — cleared to route")

        # Traceability spine (Principle 5): identity -> routing stages -> registry.
        trace = (
            f"identity:{obj.kore_id}",
            f"source:{obj.transaction.source_kore_id}",
            f"destination:{obj.transaction.destination_kore_id}",
            f"bank:{obj.account.bank_kore_id}",
            f"vault:{obj.account.vault_type.value}",
            *(f"route:{stage}" for stage in obj.routing.path),
            f"tx:{obj.transaction.transaction_id}",
        )

        anchor = koreid.mint(
            "KOREAML",
            "PIPE",
            {
                "object": obj.as_dict(),
                "clearance": clearance.value,
                "reasons": reasons,
            },
        )
        decision = AmlDecision(
            valid=True,
            clearance=clearance,
            reasons=tuple(reasons),
            trace=trace,
            anchor=anchor,
            obj=obj,
        )
        blocked = clearance is Clearance.BLOCK
        _record_decision(
            scope=f"aml-assessment:{obj.kore_id}",
            decision="fail_closed" if blocked else "accept_for_purpose",
            rule_id="kore_id_aml_validator.assess",
            evidence_ref=anchor if not blocked else "",
            next_action=(
                "hard-stop: do not route the payment object"
                if blocked
                else "clearance recorded; payment object may proceed to routing "
                "(clearance is internal compliance evidence only)"
            ),
        )
        return decision
