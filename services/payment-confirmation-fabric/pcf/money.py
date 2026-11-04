"""Money primitives — decimal-safe conservation + double-entry validation
(addendum §115-§117).

Floating point is never used for money. All arithmetic is ``Decimal`` with
explicit scale; FX conversion persists the rate and rate source.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_EVEN
from typing import Any, Dict, List, Mapping, Optional

_MONEY_PLACES = Decimal("0.01")  # 2dp default; callers may pass scale


def money(value: Any, *, scale: str = "0.01") -> Decimal:
    """Parse a money value to Decimal with explicit scale — never float."""
    try:
        d = Decimal(str(value))
    except Exception:
        raise ValueError(f"not a money value: {value!r}")
    return d.quantize(Decimal(scale), rounding=ROUND_HALF_EVEN)


@dataclass(frozen=True)
class FxConversion:
    """§117 — every conversion records rate + rate source, deterministically."""

    from_currency: str
    to_currency: str
    rate: Decimal
    rate_source: str
    scale: str = "0.01"

    def convert(self, amount: Decimal) -> Decimal:
        return (amount * self.rate).quantize(Decimal(self.scale), rounding=ROUND_HALF_EVEN)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "from": self.from_currency,
            "to": self.to_currency,
            "rate": str(self.rate),
            "rateSource": self.rate_source,
        }


# ---------------------------------------------------------------------------
# §115 accounting conservation — source == destination + fees + fx + charges
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ConservationResult:
    conserved: bool
    source_value: Decimal
    destination_value: Decimal
    authorised_fees: Decimal
    authorised_fx_effect: Decimal
    intermediary_charges: Decimal
    residual: Decimal
    exception: Optional[str]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "conserved": self.conserved,
            "sourceValue": str(self.source_value),
            "destinationValue": str(self.destination_value),
            "authorisedFees": str(self.authorised_fees),
            "authorisedFxEffect": str(self.authorised_fx_effect),
            "intermediaryCharges": str(self.intermediary_charges),
            "residual": str(self.residual),
            "exception": self.exception,
        }


def conservation_check(
    *,
    source_value: Any,
    destination_value: Any,
    authorised_fees: Any = "0",
    authorised_fx_effect: Any = "0",
    intermediary_charges: Any = "0",
    tolerance: Any = "0.01",
) -> ConservationResult:
    """§115 — SOURCE = DESTINATION + FEES + FX + INTERMEDIARY CHARGES.
    Any unexplained residual raises VALUE_CONSERVATION_EXCEPTION."""
    s = money(source_value)
    d = money(destination_value)
    f = money(authorised_fees)
    fx = money(authorised_fx_effect)
    i = money(intermediary_charges)
    tol = money(tolerance)
    residual = s - d - f - fx - i
    conserved = abs(residual) <= tol
    return ConservationResult(
        conserved=conserved,
        source_value=s,
        destination_value=d,
        authorised_fees=f,
        authorised_fx_effect=fx,
        intermediary_charges=i,
        residual=residual,
        exception=None if conserved else "VALUE_CONSERVATION_EXCEPTION",
    )


# ---------------------------------------------------------------------------
# §116 double-entry invariants — amounts must reconcile, not just identifiers
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DoubleEntryCheck:
    """One debit/credit pair that must balance."""

    name: str
    debit: Decimal
    credit: Decimal

    @property
    def balanced(self) -> bool:
        return self.debit == self.credit


def double_entry_validate(
    pairs: Sequence[Mapping[str, Any]]
) -> Dict[str, Any]:
    """Validate debit/credit consistency across settlement, ledger, nostro
    and beneficiary legs. Identifier match alone never suffices."""
    checks: List[Dict[str, Any]] = []
    balanced = True
    for p in pairs:
        try:
            d = money(p.get("debit"))
            c = money(p.get("credit"))
        except ValueError as exc:
            checks.append({"name": p.get("name"), "balanced": False, "error": str(exc)})
            balanced = False
            continue
        ok = d == c
        balanced = balanced and ok
        checks.append(
            {"name": p.get("name"), "debit": str(d), "credit": str(c), "balanced": ok}
        )
    return {
        "balanced": balanced,
        "checks": checks,
        "exception": None if balanced else "DOUBLE_ENTRY_IMBALANCE",
    }
