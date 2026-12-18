"""Exact-decimal FX conversion to the base currency.

Rates are given as pairs "BASE/QUOTE" where the rate is units of QUOTE per 1
unit of BASE. Conversion is exact (decimal.Decimal); a missing rate raises
rather than guessing (fail-closed — never fabricate a rate). Same-currency
conversion is identity. Inverse pairs are honoured.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Dict, List

from .models import FxRate


class FxError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class FxConverter:
    def __init__(self, rates: List[FxRate], base_currency: str) -> None:
        self._base = base_currency.upper()
        # direct[(from,to)] = units of `to` per 1 `from`
        self._direct: Dict[tuple, Decimal] = {}
        for r in rates:
            try:
                a, b = r.pair.upper().split("/")
            except ValueError:
                continue
            if r.rate <= 0:
                continue
            self._direct[(a, b)] = r.rate
            self._direct[(b, a)] = Decimal("1") / r.rate

    def to_base(self, amount: Decimal, currency: str) -> Decimal:
        ccy = currency.upper()
        if ccy == self._base:
            return amount
        # amount in `ccy`; want base. Need units of base per 1 ccy = rate(ccy->base).
        rate = self._direct.get((ccy, self._base))
        if rate is None:
            raise FxError(
                "FX_RATE_MISSING",
                f"No FX rate to convert {ccy} to base {self._base}.",
            )
        return (amount * rate).quantize(Decimal("0.01"))
