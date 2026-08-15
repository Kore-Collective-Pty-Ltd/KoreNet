"""Kore Financial Pipeline — Dynamic Risk Engine (defense-in-depth risk scoring).

Computes an INDEPENDENT composite risk score for a validated KoreID/AML object
from observable features (transaction magnitude, country risk, vault type,
sanctions/PEP status and the declared risk band). It never trusts the object's
declared ``riskScore`` alone — it derives its own and lets callers cross-check the
two, exactly like the independent sanctions/PEP screening cross-check.

Deterministic, pure standard library, ``Decimal`` maths, KoreID-anchored
(``KID-PIPERISK-PIPE-*``). Read-only: it scores, it moves no money and mutates no
state. A structurally invalid object fails closed (raises) rather than scoring
optimistically.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Mapping, Tuple

try:  # services/shared on sys.path (tests + runtime container)
    import koreid
    from kore_financial_pipeline import (
        CountryRisk,
        KoreFinancialPipelineError,
        KoreIdAmlObject,
        KoreIdAmlValidator,
        RiskScore,
        SanctionsStatus,
        VaultType,
    )
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]
    from .kore_financial_pipeline import (  # type: ignore[no-redef]
        CountryRisk,
        KoreFinancialPipelineError,
        KoreIdAmlObject,
        KoreIdAmlValidator,
        RiskScore,
        SanctionsStatus,
        VaultType,
    )

__all__ = [
    "RiskBand",
    "RiskFactor",
    "RiskAssessment",
    "DynamicRiskEngine",
]

# score thresholds (inclusive lower bound) for each band
_HIGH_AT = Decimal("60")
_MEDIUM_AT = Decimal("30")
_MAX = Decimal("100")


class RiskBand(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass(frozen=True)
class RiskFactor:
    """One contributing factor and the points it added to the composite score."""

    name: str
    points: Decimal
    detail: str

    def as_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "points": str(self.points), "detail": self.detail}


@dataclass(frozen=True)
class RiskAssessment:
    """Independent composite risk verdict for a KoreID/AML object."""

    score: Decimal
    band: RiskBand
    factors: Tuple[RiskFactor, ...]
    declared: RiskScore
    anchor: str = ""

    @property
    def escalates_over_declared(self) -> bool:
        """True when the computed band is materially higher than declared.

        (declared LOW/MEDIUM but computed HIGH, or declared LOW but computed MEDIUM.)
        """
        order = {RiskScore.LOW: 0, RiskScore.MEDIUM: 1, RiskScore.HIGH: 2}
        band_order = {RiskBand.LOW: 0, RiskBand.MEDIUM: 1, RiskBand.HIGH: 2}
        return band_order[self.band] > order[self.declared]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "score": str(self.score),
            "band": self.band.value,
            "declared": self.declared.value,
            "escalates_over_declared": self.escalates_over_declared,
            "factors": [f.as_dict() for f in self.factors],
            "anchor": self.anchor,
        }


class DynamicRiskEngine:
    """Deterministic composite risk scorer for KoreID/AML objects.

    ``assess`` accepts either a raw mapping (validated first, fail-closed) or an
    already-validated :class:`KoreIdAmlObject`. Scoring is a transparent, additive
    model — every contributing factor is recorded on the result so the score is
    fully explainable (no opaque number).
    """

    # amount tier -> (threshold, points)
    _AMOUNT_TIERS: Tuple[Tuple[Decimal, Decimal, str], ...] = (
        (Decimal("1000000"), Decimal("30"), ">=1,000,000"),
        (Decimal("100000"), Decimal("15"), ">=100,000"),
        (Decimal("10000"), Decimal("5"), ">=10,000"),
    )
    _COUNTRY_POINTS = {
        CountryRisk.HIGH: Decimal("30"),
        CountryRisk.MEDIUM: Decimal("15"),
    }
    _VAULT_POINTS = {VaultType.ESCROW: Decimal("10"), VaultType.TREASURY: Decimal("5")}
    _DECLARED_POINTS = {RiskScore.HIGH: Decimal("20"), RiskScore.MEDIUM: Decimal("10")}

    def __init__(self, *, validator: KoreIdAmlValidator | None = None) -> None:
        self._validator = validator or KoreIdAmlValidator()

    def assess(self, obj_or_raw: KoreIdAmlObject | Mapping[str, Any]) -> RiskAssessment:
        if isinstance(obj_or_raw, KoreIdAmlObject):
            obj = obj_or_raw
        elif isinstance(obj_or_raw, Mapping):
            obj = self._validator.validate(obj_or_raw)
        else:  # fail-closed on anything else
            raise KoreFinancialPipelineError(
                "risk assess requires a KoreIdAmlObject or a mapping"
            )

        factors: List[RiskFactor] = []
        score = Decimal("0")

        # sanctions is a hard maximiser
        if obj.compliance.sanctions_status is SanctionsStatus.FLAGGED:
            factors.append(RiskFactor("sanctions", _MAX, "sanctions status FLAGGED"))
            score += _MAX

        if obj.compliance.pep_status:
            factors.append(
                RiskFactor("pep", Decimal("25"), "politically exposed person")
            )
            score += Decimal("25")

        cp = self._COUNTRY_POINTS.get(obj.compliance.country_risk)
        if cp is not None:
            factors.append(
                RiskFactor(
                    "country_risk",
                    cp,
                    f"country risk {obj.compliance.country_risk.value}",
                )
            )
            score += cp

        vp = self._VAULT_POINTS.get(obj.account.vault_type)
        if vp is not None:
            factors.append(
                RiskFactor("vault_type", vp, f"vault {obj.account.vault_type.value}")
            )
            score += vp

        amount = obj.transaction.amount
        for threshold, pts, label in self._AMOUNT_TIERS:
            if amount >= threshold:
                factors.append(RiskFactor("amount", pts, f"amount {label}"))
                score += pts
                break

        dp = self._DECLARED_POINTS.get(obj.risk.risk_score)
        if dp is not None:
            factors.append(
                RiskFactor(
                    "declared_risk",
                    dp,
                    f"declared riskScore {obj.risk.risk_score.value}",
                )
            )
            score += dp

        if score > _MAX:
            score = _MAX
        band = (
            RiskBand.HIGH
            if score >= _HIGH_AT
            else RiskBand.MEDIUM if score >= _MEDIUM_AT else RiskBand.LOW
        )
        anchor = koreid.mint(
            "PIPERISK",
            "PIPE",
            {
                "kore_id": obj.kore_id,
                "score": str(score),
                "band": band.value,
                "factors": [f.name for f in factors],
            },
        )
        return RiskAssessment(
            score=score,
            band=band,
            factors=tuple(factors),
            declared=obj.risk.risk_score,
            anchor=anchor,
        )
