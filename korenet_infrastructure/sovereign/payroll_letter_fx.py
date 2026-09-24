# -*- coding: utf-8 -*-
"""Display-only USD to local currency conversion for payroll letters and payslips."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

_CURRENCY_SYMBOLS = {
    "USD": "$",
    "ZAR": "R\u00a0",
    "GBP": "\u00a3",
    "EUR": "\u20ac",
    "HKD": "HK$",
    "AUD": "A$",
    "CAD": "C$",
    "CHF": "CHF\u00a0",
    "JPY": "\u00a5",
    "CNY": "\u00a5",
    "NGN": "\u20a6",
    "KES": "KSh\u00a0",
    "GHS": "GH\u20b5",
    "ZMW": "ZMW\u00a0",
    "BWP": "P\u00a0",
    "MZN": "MT\u00a0",
    "TZS": "TSh\u00a0",
    "UGX": "USh\u00a0",
    "RWF": "RWF\u00a0",
    "MUR": "\u20a8",
    "ETB": "Br\u00a0",
    "XOF": "CFA\u00a0",
    "XAF": "FCFA\u00a0",
}


@dataclass(frozen=True)
class PayrollLetterFxQuote:
    """FX quote used for letter display (not payment execution)."""

    target_currency: str
    rate: float
    pair: str
    source: str
    as_of: str

    def disclosure_line(self) -> str:
        ccy = self.target_currency
        as_of_short = self.as_of[:10] if len(self.as_of) >= 10 else self.as_of
        return (
            f"Benefit amounts converted at 1 USD = {self.rate:,.4f} {ccy} "
            f"({self.source}, {as_of_short} UTC). "
            "Display only - payment amounts unchanged."
        )


_oracle: Any = None


def _oracle_client() -> Any:
    global _oracle
    if _oracle is None:
        try:
            from korenet_infrastructure.services.kore_oracle import KoreOracle

            _oracle = KoreOracle()
        except Exception:
            # The KoreOracle client is not packaged in every runtime (e.g. the
            # crm-portal image). FX disclosure is display-only and must never
            # block payslip/letter generation, so degrade gracefully instead of
            # raising. The ``False`` sentinel avoids retrying the import per call.
            _oracle = False
    return _oracle or None


def currency_symbol(ccy: str) -> str:
    key = (ccy or "USD").upper()
    return _CURRENCY_SYMBOLS.get(key, f"{key} ")


def fmt_local_amount(ccy: str, amount: float) -> str:
    sym = currency_symbol(ccy)
    return f"{sym}{float(amount or 0):,.2f} {ccy.upper()}"


def fmt_usd_amount(amount: float) -> str:
    return f"${float(amount or 0):,.2f} USD"


def get_usd_to_local_quote(target_ccy: str) -> Optional[PayrollLetterFxQuote]:
    """
    Return FX quote for: local_amount = usd_amount * rate.

    Uses KoreOracle (fallback or live when KORENET_USE_LIVE_RATES=true).
    """
    ccy = (target_ccy or "USD").upper()
    if ccy == "USD":
        return None

    oracle = _oracle_client()
    if oracle is None:
        return None

    result = oracle.get_exchange_rate("USD", ccy)
    rate = result.get("rate")
    if rate is None or float(rate) <= 0:
        return None

    return PayrollLetterFxQuote(
        target_currency=ccy,
        rate=float(rate),
        pair=f"USD/{ccy}",
        source=str(result.get("source") or "KoreOracle"),
        as_of=str(result.get("timestamp") or datetime.now(timezone.utc).isoformat()),
    )


def convert_usd_to_local(
    amount_usd: float, target_ccy: str
) -> tuple[float, Optional[PayrollLetterFxQuote]]:
    """Convert a USD-denominated benefit/salary figure to local currency for display."""
    usd = float(amount_usd or 0)
    ccy = (target_ccy or "USD").upper()
    if ccy == "USD":
        return usd, None

    quote = get_usd_to_local_quote(ccy)
    if quote is None:
        return usd, None

    local = round(usd * quote.rate, 2)
    return local, quote


def _amounts_stored_as_usd() -> bool:
    """When true, CRM salary_usd/benefit values are USD and need FX for non-USD payroll."""
    return os.environ.get("KORENET_PAYROLL_AMOUNTS_ARE_USD", "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def amount_to_payroll_currency(
    amount: float,
    payroll_ccy: str,
    *,
    convert_from_usd: bool | None = None,
) -> tuple[float, Optional[PayrollLetterFxQuote]]:
    """
    Normalize CRM payroll amounts into the employee payroll currency.

    Default: ``salary_usd`` is already in payroll currency when currency != USD
    (matches payroll run / emergency payroll execution). Set
    ``KORENET_PAYROLL_AMOUNTS_ARE_USD=true`` to force USD→local conversion.
    """
    ccy = (payroll_ccy or "USD").upper()
    amt = float(amount or 0)
    if ccy == "USD":
        return amt, None
    if convert_from_usd if convert_from_usd is not None else _amounts_stored_as_usd():
        return convert_usd_to_local(amt, ccy)
    return amt, None


def fmt_benefit_amount_display(
    amount_usd: float,
    target_ccy: str,
    *,
    period: str = "month",
    show_usd_reference: bool = True,
) -> str:
    """Format a benefit value for letters/payslips in the employee payroll currency."""
    ccy = (target_ccy or "USD").upper()
    usd = float(amount_usd or 0)
    local, quote = amount_to_payroll_currency(usd, ccy)

    period_suffix = f" / {period}" if period else ""
    if ccy == "USD" or quote is None:
        return f"{fmt_usd_amount(usd)}{period_suffix}"

    main = f"{fmt_local_amount(ccy, local)}{period_suffix}"
    if show_usd_reference:
        main += f" (USD {usd:,.2f} @ {quote.rate:,.4f} {ccy}/USD)"
    return main


def fx_disclosure_for_currency(target_ccy: str) -> str:
    """Single-line FX footnote for letter templates; empty when USD or rate unavailable."""
    quote = get_usd_to_local_quote(target_ccy)
    if quote is None:
        return ""
    return quote.disclosure_line()
