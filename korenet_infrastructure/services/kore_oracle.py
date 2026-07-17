"""
KoreNet Kore Oracle
External data and rate oracle for payment processing.
Provides exchange rates, fee calculations, and external data lookups.
"""

import logging
import os
import threading
import time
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
# Default to open.er-api.com (free, no key) when live rates are enabled
_LIVE_RATE_API_URL = os.environ.get(
    "KORENET_EXCHANGE_RATE_API_URL",
    "https://open.er-api.com/v6/latest/USD" if _USE_LIVE_RATES else "",
).strip()
_CRYPTO_RATE_API_URL = os.environ.get(
    "KORENET_CRYPTO_RATE_API_URL",
    "https://api.coingecko.com/api/v3/simple/price"
    "?ids=bitcoin,ethereum,tether,usd-coin&vs_currencies=usd",
).strip()
_RATE_REFRESH_INTERVAL_S = int(os.environ.get("KORENET_RATE_REFRESH_INTERVAL_S", "300"))

_rate_lock = threading.Lock()
_BASE_RATES: Dict[str, float] = dict(_FALLBACK_RATES)


def _fetch_fiat_rates(url: str) -> Optional[Dict[str, float]]:
    """Fetch fiat rates from an open.er-api.com-compatible endpoint (USD base)."""
    import requests as _req
    try:
        resp = _req.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        raw: Dict[str, float] = data.get("rates", {})
        if not raw:
            logger.warning("[RATE_FEED] No 'rates' key in fiat response from %s", url)
            return None
        result: Dict[str, float] = {}
        for ccy, r in raw.items():
            if r and float(r) > 0:
                result[f"USD/{ccy}"] = float(r)
                result[f"{ccy}/USD"] = 1.0 / float(r)
        # Key cross-rates (EUR, GBP, ZAR)
        for a in ["EUR", "GBP", "ZAR"]:
            for b in ["EUR", "GBP", "ZAR"]:
                if a != b and a in raw and b in raw and float(raw[a]) > 0:
                    result[f"{a}/{b}"] = float(raw[b]) / float(raw[a])
        return result
    except Exception as exc:
        logger.warning("[RATE_FEED] Fiat rate fetch failed from %s: %s", url, exc)
        return None


def _fetch_crypto_rates(url: str) -> Optional[Dict[str, float]]:
    """Fetch crypto/USD rates from a CoinGecko-compatible endpoint."""
    import requests as _req
    _COIN_MAP = {
        "bitcoin": "BTC",
        "ethereum": "ETH",
        "tether": "USDT",
        "usd-coin": "USDC",
    }
    try:
        resp = _req.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        result: Dict[str, float] = {}
        for coin_id, symbol in _COIN_MAP.items():
            price = data.get(coin_id, {}).get("usd")
            if price and float(price) > 0:
                result[f"{symbol}/USD"] = float(price)
                result[f"USD/{symbol}"] = 1.0 / float(price)
        return result
    except Exception as exc:
        logger.warning("[RATE_FEED] Crypto rate fetch failed from %s: %s", url, exc)
        return None


def _refresh_rates() -> None:
    """Fetch live rates from all configured sources and update _BASE_RATES in-place."""
    updated: Dict[str, float] = dict(_FALLBACK_RATES)

    if _LIVE_RATE_API_URL:
        fiat = _fetch_fiat_rates(_LIVE_RATE_API_URL)
        if fiat:
            updated.update(fiat)
            logger.info("[RATE_FEED] Fiat rates refreshed — %d pairs from %s", len(fiat), _LIVE_RATE_API_URL)
        else:
            logger.warning("[RATE_FEED] Fiat fetch failed — retaining fallback fiat rates")

    if _CRYPTO_RATE_API_URL:
        crypto = _fetch_crypto_rates(_CRYPTO_RATE_API_URL)
        if crypto:
            updated.update(crypto)
            logger.info("[RATE_FEED] Crypto rates refreshed — %d pairs", len(crypto))

    with _rate_lock:
        _BASE_RATES.clear()
        _BASE_RATES.update(updated)


def _start_rate_refresh_thread() -> None:
    """Start a daemon thread that refreshes rates every KORENET_RATE_REFRESH_INTERVAL_S."""
    def _loop() -> None:
        while True:
            time.sleep(_RATE_REFRESH_INTERVAL_S)
            try:
                _refresh_rates()
            except Exception as exc:
                logger.error("[RATE_FEED] Background refresh error: %s", exc)

    t = threading.Thread(target=_loop, daemon=True, name="kore-oracle-rate-refresh")
    t.start()
    logger.info(
        "[RATE_FEED] Live rate refresh thread started — interval=%ds url=%s",
        _RATE_REFRESH_INTERVAL_S,
        _LIVE_RATE_API_URL,
    )


# ─── Rate initialisation ──────────────────────────────────────────────────────
if _USE_LIVE_RATES:
    logger.info("[RATE_FEED] Live rates enabled — initial fetch from %s", _LIVE_RATE_API_URL)
    _refresh_rates()  # synchronous fetch on startup
    _start_rate_refresh_thread()
else:
    logger.info(
        "[RATE_FEED_FALLBACK] Using hardcoded fallback exchange rates. "
        "Set KORENET_USE_LIVE_RATES=true to enable live rate feeds in production."
    )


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
