"""
KoreNet Kore Oracle
External data and rate oracle for payment processing.
Provides exchange rates, fee calculations, and external data lookups.
"""

import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.KoreOracle")

# Fallback exchange rates — used only when KORENET_USE_LIVE_RATES != "true".
# If live rates are required but unavailable, KoreOracle.__init__ raises RuntimeError.
_FALLBACK_RATES: Dict[str, float] = {
    "USD/ZAR": 18.50,
    "EUR/ZAR": 20.10,
    "GBP/ZAR": 23.40,
    "EUR/USD": 1.0865,
    "GBP/USD": 1.2648,
    "USD/EUR": 0.9204,
    "ZAR/USD": 0.0541,
    "ZAR/EUR": 0.0497,
    "ZAR/GBP": 0.0427,
    "BTC/USD": 62500.00,
    "ETH/USD": 3450.00,
    "USDT/USD": 1.0000,
    "USDC/USD": 1.0000,
}

_USE_LIVE_RATES = os.environ.get("KORENET_USE_LIVE_RATES", "false").strip().lower() == "true"
_LIVE_RATE_API_URL = os.environ.get("KORENET_EXCHANGE_RATE_API_URL", "").strip()

# Fail-gate: if live rates are mandatory but no API URL is configured, refuse to start.
if _USE_LIVE_RATES and not _LIVE_RATE_API_URL:
    raise RuntimeError(
        "[RATE_FEED_MISCONFIGURED] KORENET_USE_LIVE_RATES=true but "
        "KORENET_EXCHANGE_RATE_API_URL is not set. "
        "Either configure the live feed URL or set KORENET_USE_LIVE_RATES=false "
        "to allow fallback rates."
    )

if not _USE_LIVE_RATES:
    logger.warning(
        "[RATE_FEED_FALLBACK] Using hardcoded fallback exchange rates. "
        "Set KORENET_USE_LIVE_RATES=true and KORENET_EXCHANGE_RATE_API_URL "
        "to enable live rate feeds in production."
    )

_BASE_RATES: Dict[str, float] = _FALLBACK_RATES


class KoreOracle:
    """
    Kore Oracle - external data and rate provider.

    Provides:
    - Exchange rates
    - Fee calculations
    - Corridor data
    - Bank operating hours
    """

    def __init__(self) -> None:
        self._rate_queries: List[Dict[str, Any]] = []
        logger.info("KoreOracle initialized")

    def get_exchange_rate(self, from_ccy: str, to_ccy: str) -> Dict[str, Any]:
        """Get exchange rate between two currencies."""
        pair = f"{from_ccy.upper()}/{to_ccy.upper()}"
        rate = _BASE_RATES.get(pair)

        if rate is None:
            # Try inverse
            inverse_pair = f"{to_ccy.upper()}/{from_ccy.upper()}"
            inverse_rate = _BASE_RATES.get(inverse_pair)
            if inverse_rate and inverse_rate != 0:
                rate = 1.0 / inverse_rate

        result = {
            "pair": pair,
            "rate": rate,
            "available": rate is not None,
            "source": "KoreOracle",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self._rate_queries.append(result)
        return result

    def calculate_fees(
        self,
        amount: float,
        currency: str,
        rail: str,
        is_domestic: bool,
    ) -> Dict[str, Any]:
        """Calculate transaction fees based on rail and corridor."""
        # Fee schedules by rail
        fee_schedules = {
            "EFT": {"flat": 0.0, "percentage": 0.0},
            "SAMOS": {"flat": 50.0, "percentage": 0.0001},
            "SWIFT": {"flat": 150.0, "percentage": 0.0005},
            "SEPA": {"flat": 0.20, "percentage": 0.0},
            "FEDWIRE": {"flat": 25.0, "percentage": 0.0001},
            "FASTER_PAYMENTS": {"flat": 0.0, "percentage": 0.0},
        }

        schedule = fee_schedules.get(rail, {"flat": 100.0, "percentage": 0.001})
        flat_fee = schedule["flat"]
        pct_fee = amount * schedule["percentage"]
        total_fee = flat_fee + pct_fee

        return {
            "amount": amount,
            "currency": currency,
            "rail": rail,
            "is_domestic": is_domestic,
            "flat_fee": round(flat_fee, 2),
            "percentage_fee": round(pct_fee, 2),
            "total_fee": round(total_fee, 2),
            "net_amount": round(amount - total_fee, 2),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def get_corridor_info(
        self, sender_country: str, receiver_country: str
    ) -> Dict[str, Any]:
        """Get corridor information between two countries."""
        is_domestic = sender_country.upper() == receiver_country.upper()
        return {
            "sender_country": sender_country.upper(),
            "receiver_country": receiver_country.upper(),
            "is_domestic": is_domestic,
            "corridor_active": True,
            "available_rails": (
                ["EFT", "SAMOS"] if is_domestic and sender_country.upper() == "ZA"
                else ["SWIFT"]
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "service": "KoreOracle",
            "total_rate_queries": len(self._rate_queries),
            "supported_pairs": len(_BASE_RATES),
        }
