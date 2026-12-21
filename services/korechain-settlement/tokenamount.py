"""KoreChain token amount value object — integer base units (never float).

On-chain / tokenized value is represented in the smallest indivisible unit (like
wei), as a Python ``int``. This makes token arithmetic exact and overflow-free by
construction — there is no floating point anywhere. A human-readable value is
derived only for display using the token's ``decimals``.

Doctrine: NO_SILENT_FAILURES — negative results, decimals mismatch, and symbol
mismatch all RAISE (``TokenError``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Dict

__all__ = ["TokenError", "TokenAmount"]

_INT_RE = re.compile(r"^-?\d+$")


class TokenError(Exception):
    """Raised on any invalid token amount / operation (fail-closed)."""


@dataclass(frozen=True)
class TokenAmount:
    """An exact token amount in base units (smallest indivisible unit)."""

    base_units: int
    decimals: int
    symbol: str

    def __post_init__(self) -> None:
        if not isinstance(self.base_units, int) or isinstance(self.base_units, bool):
            raise TokenError("base_units must be an int (never float)")
        if self.base_units < 0:
            raise TokenError("token amount cannot be negative")
        if not (0 <= self.decimals <= 30):
            raise TokenError(f"invalid decimals: {self.decimals}")
        if not self.symbol or not self.symbol.isupper():
            raise TokenError(f"invalid symbol: {self.symbol!r}")

    @classmethod
    def from_display(cls, display: str, decimals: int, symbol: str) -> "TokenAmount":
        """Parse a human display value (e.g. '10.5') into exact base units."""
        s = str(display).strip()
        if "." in s:
            whole, frac = s.split(".", 1)
        else:
            whole, frac = s, ""
        if not _INT_RE.match(whole or "0") or (frac and not frac.isdigit()):
            raise TokenError(f"invalid display amount: {display!r}")
        if len(frac) > decimals:
            raise TokenError(f"{display!r} has more precision than {decimals} decimals")
        frac_padded = (frac + "0" * decimals)[:decimals]
        base = int(whole or "0") * (10 ** decimals) + int(frac_padded or "0")
        return cls(base, decimals, symbol.upper())

    def _check(self, other: "TokenAmount") -> None:
        if not isinstance(other, TokenAmount):
            raise TokenError("operand is not a TokenAmount")
        if other.symbol != self.symbol or other.decimals != self.decimals:
            raise TokenError(f"token mismatch: {self.symbol}/{self.decimals} vs "
                             f"{other.symbol}/{other.decimals}")

    def add(self, other: "TokenAmount") -> "TokenAmount":
        self._check(other)
        return TokenAmount(self.base_units + other.base_units, self.decimals, self.symbol)

    def subtract(self, other: "TokenAmount") -> "TokenAmount":
        self._check(other)
        result = self.base_units - other.base_units
        if result < 0:
            raise TokenError("insufficient balance (would go negative)")
        return TokenAmount(result, self.decimals, self.symbol)

    @property
    def is_zero(self) -> bool:
        return self.base_units == 0

    def to_display(self) -> str:
        q = Decimal(self.base_units) / (Decimal(10) ** self.decimals)
        return str(q.quantize(Decimal(1).scaleb(-self.decimals)))

    def to_dict(self) -> Dict[str, Any]:
        return {"baseUnits": str(self.base_units), "decimals": self.decimals,
                "symbol": self.symbol, "display": self.to_display()}
