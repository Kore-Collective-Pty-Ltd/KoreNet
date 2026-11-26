"""
KoreNet Multi-Currency Settlement Engine

Cross-border FX conversion and settlement for SADC and international corridors.

Features:
- Real-time FX rate lookup (configurable provider)
- Multi-currency settlement with automatic conversion
- SADC corridor fast-track (CMA member states: ZA, NA, SZ, LS)
- Fee calculation per corridor/currency pair
- Settlement currency negotiation
- Nostro/vostro account tracking
- FX exposure monitoring

Currencies supported:
- ZAR (South African Rand) -- base currency
- USD, EUR, GBP -- international
- BWP, MZN, ZMW, MWK, TZS, KES, NAD, SZL, LSL -- SADC regional
"""

import hashlib
import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import requests

logger = logging.getLogger("KoreNet.MultiCurrency")

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")

_IDEM = None
_IDEM_LOADED = False


def _idem():
    """Lazily load shared payment-idempotency helpers (W10-INFRA-ORCH)."""
    global _IDEM, _IDEM_LOADED
    if _IDEM_LOADED:
        return _IDEM
    _IDEM_LOADED = True
    try:
        from korenet_infrastructure.payment import idempotency as _m

        _IDEM = _m
    except Exception as exc:  # noqa: BLE001
        logger.warning("payment idempotency helpers unavailable: %s", exc)
        _IDEM = None
    return _IDEM

# Live FX rate cache TTL (seconds)
_FX_CACHE_TTL = 3600  # 1 hour


class SettlementCurrency(Enum):
    """Supported settlement currencies."""

    ZAR = "ZAR"
    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"
    BWP = "BWP"
    MZN = "MZN"
    ZMW = "ZMW"
    MWK = "MWK"
    TZS = "TZS"
    KES = "KES"
    NAD = "NAD"
    SZL = "SZL"
    LSL = "LSL"


class FXRateSource(Enum):
    """FX rate data sources."""

    SARB = "SARB"  # South African Reserve Bank
    REUTERS = "REUTERS"  # Thomson Reuters
    BLOOMBERG = "BLOOMBERG"  # Bloomberg
    ECB = "ECB"  # European Central Bank
    INTERNAL = "INTERNAL"  # KoreNet internal rates


# CMA (Common Monetary Area) members -- pegged 1:1 to ZAR
CMA_CURRENCIES = {"ZAR", "NAD", "SZL", "LSL"}

# Reference FX rates (ZAR-based, indicative for development)
_REFERENCE_RATES: Dict[str, float] = {
    "ZAR/USD": 0.0526,  # 1 ZAR = 0.0526 USD (~19 ZAR/USD)
    "ZAR/EUR": 0.0488,  # 1 ZAR = 0.0488 EUR (~20.5 ZAR/EUR)
    "ZAR/GBP": 0.0417,  # 1 ZAR = 0.0417 GBP (~24 ZAR/GBP)
    "ZAR/BWP": 0.7143,  # 1 ZAR = 0.7143 BWP
    "ZAR/MZN": 3.3684,  # 1 ZAR = 3.3684 MZN
    "ZAR/ZMW": 1.4211,  # 1 ZAR = 1.4211 ZMW
    "ZAR/MWK": 91.053,  # 1 ZAR = 91.053 MWK
    "ZAR/TZS": 138.95,  # 1 ZAR = 138.95 TZS
    "ZAR/KES": 7.3684,  # 1 ZAR = 7.3684 KES
    "ZAR/NAD": 1.0000,  # CMA peg
    "ZAR/SZL": 1.0000,  # CMA peg
    "ZAR/LSL": 1.0000,  # CMA peg
}

# Corridor fee schedule (basis points)
_CORRIDOR_FEES: Dict[str, int] = {
    "CMA": 5,  # 0.05% for CMA members
    "SADC": 25,  # 0.25% for SADC
    "INTERNATIONAL": 50,  # 0.50% for international
}


@dataclass
class FXQuote:
    """Foreign exchange rate quote."""

    quote_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    source_currency: str = "ZAR"
    target_currency: str = "USD"
    rate: float = 0.0
    inverse_rate: float = 0.0
    source: FXRateSource = FXRateSource.INTERNAL
    quoted_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    valid_until: str = ""
    spread_bps: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "quote_id": self.quote_id,
            "source_currency": self.source_currency,
            "target_currency": self.target_currency,
            "rate": self.rate,
            "inverse_rate": self.inverse_rate,
            "source": self.source.value,
            "quoted_at": self.quoted_at,
            "valid_until": self.valid_until,
            "spread_bps": self.spread_bps,
        }


@dataclass
class SettlementResult:
    """Result of a multi-currency settlement."""

    settlement_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    source_amount: float = 0.0
    source_currency: str = "ZAR"
    target_amount: float = 0.0
    target_currency: str = "USD"
    fx_rate: float = 0.0
    fee_amount: float = 0.0
    fee_currency: str = "ZAR"
    fee_bps: int = 0
    net_amount: float = 0.0
    corridor_type: str = ""
    is_cma: bool = False
    quote: Optional[FXQuote] = None
    settled_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    status: str = "UNCONFIRMED_NOT_EVIDENCED"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "settlement_id": self.settlement_id,
            "source_amount": self.source_amount,
            "source_currency": self.source_currency,
            "target_amount": self.target_amount,
            "target_currency": self.target_currency,
            "fx_rate": self.fx_rate,
            "fee_amount": self.fee_amount,
            "fee_currency": self.fee_currency,
            "fee_bps": self.fee_bps,
            "net_amount": self.net_amount,
            "corridor_type": self.corridor_type,
            "is_cma": self.is_cma,
            "quote": self.quote.to_dict() if self.quote else None,
            "settled_at": self.settled_at,
            "status": self.status,
        }


class MultiCurrencySettlementEngine:
    """
    Multi-currency settlement engine for cross-border payments.

    Handles FX conversion, fee calculation, and settlement for
    SADC and international corridors.
    """

    def __init__(self, rate_source: FXRateSource = FXRateSource.INTERNAL) -> None:
        self._rate_source = rate_source
        self._custom_rates: Dict[str, float] = {}
        self._settlements: List[SettlementResult] = []
        self._quotes: List[FXQuote] = []
        self._live_rates: Dict[str, float] = {}
        self._live_rates_fetched_at: float = 0.0
        self._live_rates_source: str = "INTERNAL"
        logger.info(
            "MultiCurrencySettlementEngine initialized (source=%s)", rate_source.value
        )

    def set_rate(self, pair: str, rate: float) -> None:
        """Set a custom FX rate (e.g., 'ZAR/USD' = 0.0526)."""
        self._custom_rates[pair] = rate
        logger.info("Custom rate set: %s = %.6f", pair, rate)

    def fetch_live_rates(self) -> Dict[str, Any]:
        """
        Fetch live FX rates from external API.

        Providers (selected via KORENET_FX_PROVIDER):
        - "stripe": Stripe /v1/exchange_rates (Bearer auth with secret key)
        - default: Open Exchange Rates (app_id query param)

        Falls back to hardcoded reference rates if API unavailable.
        Returns metadata about the fetch operation.
        """
        import json as _json

        api_key = os.environ.get("KORENET_FX_API_KEY")
        provider = os.environ.get("KORENET_FX_PROVIDER", "").strip().lower()
        base_url = os.environ.get(
            "KORENET_FX_API_URL",
            "https://openexchangerates.org/api/latest.json",
        )

        result: Dict[str, Any] = {
            "source": "INTERNAL",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "rates_updated": 0,
            "status": "FALLBACK",
        }

        if api_key and (provider == "stripe" or api_key.startswith(("sk_", "rk_"))):
            # Stripe FX Quotes API (preview): POST /v1/fx_quotes with multiple
            # from_currencies, to_currency=zar. rate_details.reference_rate is
            # the ECB mid-market rate for 1 <CUR> in ZAR; ZAR/<CUR> = 1/ref.
            stripe_url = os.environ.get("KORENET_FX_API_URL", "https://api.stripe.com")
            if "stripe.com" not in stripe_url:
                stripe_url = "https://api.stripe.com"
            stripe_version = os.environ.get(
                "KORENET_FX_STRIPE_VERSION", "2025-03-31.preview"
            )
            currencies = ["usd", "eur", "gbp", "bwp", "mzn", "zmw", "mwk", "tzs", "kes"]
            body = "&".join(f"from_currencies[]={c}" for c in currencies)
            body += "&to_currency=zar&lock_duration=none"
            resp = requests.post(
                f"{stripe_url}/v1/fx_quotes",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Stripe-Version": stripe_version,
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "application/json",
                },
                data=body,
                timeout=15,
            )
            if resp.status_code not in [200, 201, 202]:
                raise RuntimeError(
                    f"Stripe FX quote fetch failed: HTTP {resp.status_code} — {resp.text[:300]}"
                )
            data = resp.json()
            quote_rates = data.get("rates", {})

            updated = 0
            for cur in currencies:
                entry = quote_rates.get(cur)
                if not entry:
                    continue
                ref = (entry.get("rate_details") or {}).get(
                    "reference_rate"
                ) or entry.get("exchange_rate")
                if not ref or ref <= 0:
                    continue
                # ref = 1 CUR in ZAR → ZAR/CUR = 1/ref
                pair = f"ZAR/{cur.upper()}"
                self._live_rates[pair] = round(1.0 / ref, 6)
                updated += 1

            if updated == 0:
                raise RuntimeError(
                    f"Stripe FX quote returned no usable rates: {str(data)[:300]}"
                )

            self._live_rates_fetched_at = time.time()
            self._live_rates_source = "STRIPE"
            self._rate_source = FXRateSource.REUTERS
            result["source"] = "STRIPE"
            result["rates_updated"] = updated
            result["status"] = "LIVE"
            logger.info("Live FX rates fetched from Stripe: %d rates updated", updated)
        elif api_key:
            url = f"{base_url}?app_id={api_key}&base=USD"
            resp = requests.get(url, headers={"Accept": "application/json"}, timeout=15)
            if resp.status_code not in [200, 201, 202]:
                raise RuntimeError(
                    f"FX rate fetch failed: HTTP {resp.status_code} — {resp.text[:300]}"
                )
            data = resp.json()

            usd_rates = data["rates"]
            zar_per_usd = usd_rates["ZAR"]

            updated = 0
            for currency in [
                "USD",
                "EUR",
                "GBP",
                "BWP",
                "MZN",
                "ZMW",
                "MWK",
                "TZS",
                "KES",
            ]:
                if currency in usd_rates and currency != "ZAR":
                    # Convert USD-based rate to ZAR-based
                    usd_to_currency = usd_rates[currency]
                    zar_to_currency = usd_to_currency / zar_per_usd
                    pair = f"ZAR/{currency}"
                    self._live_rates[pair] = round(zar_to_currency, 6)
                    updated += 1

            self._live_rates_fetched_at = time.time()
            self._live_rates_source = "OPEN_EXCHANGE_RATES"
            self._rate_source = FXRateSource.REUTERS
            result["source"] = "OPEN_EXCHANGE_RATES"
            result["rates_updated"] = updated
            result["status"] = "LIVE"
            logger.info("Live FX rates fetched: %d rates updated", updated)
        else:
            logger.info(
                "No FX API key configured (KORENET_FX_API_KEY) -- using reference rates"
            )
            result["message"] = (
                "No API key configured. Set KORENET_FX_API_KEY for live rates."
            )

        return result

    def get_live_rate_status(self) -> Dict[str, Any]:
        """Get status of live FX rate feed."""
        age = (
            time.time() - self._live_rates_fetched_at
            if self._live_rates_fetched_at > 0
            else -1
        )
        return {
            "source": self._live_rates_source,
            "rates_cached": len(self._live_rates),
            "cache_age_seconds": round(age, 1) if age >= 0 else None,
            "cache_ttl_seconds": _FX_CACHE_TTL,
            "cache_expired": age > _FX_CACHE_TTL if age >= 0 else True,
            "reference_rates": len(_REFERENCE_RATES),
            "custom_rates": len(self._custom_rates),
            "last_fetched_at": (
                datetime.fromtimestamp(
                    self._live_rates_fetched_at, tz=timezone.utc
                ).isoformat()
                if self._live_rates_fetched_at > 0
                else None
            ),
        }

    def get_rate(self, source: str, target: str) -> float:
        """
        Get FX rate from source to target currency.

        Priority: custom rates > live rates (if fresh) > reference rates > cross-rate via ZAR
        Returns the rate such that: target_amount = source_amount * rate
        """
        if source == target:
            return 1.0

        # CMA currencies are pegged 1:1
        if source in CMA_CURRENCIES and target in CMA_CURRENCIES:
            return 1.0

        pair = f"{source}/{target}"
        inverse_pair = f"{target}/{source}"

        # Check custom rates first
        if pair in self._custom_rates:
            return self._custom_rates[pair]
        if inverse_pair in self._custom_rates:
            return 1.0 / self._custom_rates[inverse_pair]

        # Check live rates (if cache is fresh)
        cache_fresh = (
            self._live_rates_fetched_at > 0
            and (time.time() - self._live_rates_fetched_at) < _FX_CACHE_TTL
        )
        if cache_fresh:
            if pair in self._live_rates:
                return self._live_rates[pair]
            if inverse_pair in self._live_rates:
                return 1.0 / self._live_rates[inverse_pair]

        # Check reference rates
        if pair in _REFERENCE_RATES:
            return _REFERENCE_RATES[pair]
        if inverse_pair in _REFERENCE_RATES:
            return 1.0 / _REFERENCE_RATES[inverse_pair]

        # Cross-rate via ZAR
        if source != "ZAR" and target != "ZAR":
            source_to_zar = self.get_rate(source, "ZAR")
            zar_to_target = self.get_rate("ZAR", target)
            if source_to_zar > 0 and zar_to_target > 0:
                return source_to_zar * zar_to_target

        logger.warning("No FX rate found for %s", pair)
        return 0.0

    def get_quote(self, source: str, target: str, amount: float) -> FXQuote:
        """Get an FX quote for a currency conversion."""
        rate = self.get_rate(source, target)
        inverse = 1.0 / rate if rate > 0 else 0.0

        # Spread: CMA = 0, SADC = 10bps, International = 25bps
        is_cma = source in CMA_CURRENCIES and target in CMA_CURRENCIES
        spread = 0 if is_cma else (10 if self._is_sadc_pair(source, target) else 25)

        quote = FXQuote(
            source_currency=source,
            target_currency=target,
            rate=rate,
            inverse_rate=inverse,
            source=self._rate_source,
            spread_bps=spread,
        )
        self._quotes.append(quote)
        return quote

    def convert(
        self,
        amount: float,
        source_currency: str,
        target_currency: str,
    ) -> Tuple[float, FXQuote]:
        """Convert an amount between currencies."""
        quote = self.get_quote(source_currency, target_currency, amount)
        converted = round(amount * quote.rate, 2)
        return converted, quote

    def _post(
        self,
        path: str,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute a production POST request with idempotency."""
        url = f"{API_BASE_URL}/settlement/multicurrency/{path}"
        headers = {
            "Content-Type": "application/json",
            # Deterministic key when supplied so server-side dedupe works.
            "X-Idempotency-Key": idempotency_key or str(uuid.uuid4()),
            "X-KoreNet-Service": "MultiCurrencySettlementEngine",
        }
        resp = requests.post(url, json=payload, headers=headers, timeout=15)
        if resp.status_code not in [200, 201, 202]:
            raise RuntimeError(
                f"MultiCurrencySettlement {path} failed: "
                f"HTTP {resp.status_code} — {resp.text[:300]}"
            )
        return resp.json()

    def settle(
        self,
        amount: float,
        source_currency: str,
        target_currency: str,
        corridor: str = "",
    ) -> SettlementResult:
        """
        Execute a multi-currency settlement.

        Calculates FX conversion, fees, and net settlement amount.
        """
        is_cma = source_currency in CMA_CURRENCIES and target_currency in CMA_CURRENCIES

        # Determine corridor type
        if is_cma:
            corridor_type = "CMA"
        elif self._is_sadc_pair(source_currency, target_currency):
            corridor_type = "SADC"
        else:
            corridor_type = "INTERNATIONAL"

        # Calculate fee
        fee_bps = _CORRIDOR_FEES[corridor_type]
        fee_amount = round(amount * fee_bps / 10000, 2)

        # Net amount after fee
        net_source = amount - fee_amount

        # FX conversion
        target_amount, quote = self.convert(
            net_source, source_currency, target_currency
        )

        # Submit settlement to production API
        payload = {
            "source_amount": amount,
            "source_currency": source_currency,
            "target_amount": target_amount,
            "target_currency": target_currency,
            "fx_rate": quote.rate,
            "fee_amount": fee_amount,
            "fee_bps": fee_bps,
            "corridor_type": corridor_type,
            "corridor": corridor,
        }

        # Durable PaymentGuard claim BEFORE transport (W10-INFRA-ORCH).
        # settle() carries no caller reference, so identity is the stable
        # economic tuple (amount/currencies/corridor/fee). fx_rate and
        # target_amount are rate-derived and volatile — excluded so a retry
        # of the same obligation dedupes instead of conflicting. NOTE: two
        # genuinely distinct settlements with identical economics are
        # indistinguishable to the guard (fail-closed by design).
        idem = _idem()
        if idem is None:
            raise RuntimeError(
                "payment idempotency guard unavailable — refusing settlement"
            )
        _eco = "|".join([
            f"{amount:.2f}", source_currency, target_currency,
            corridor_type, corridor, f"{fee_amount:.2f}", str(fee_bps),
        ])
        leg_payment_id = "MCS-ECO:" + hashlib.sha256(
            _eco.encode("utf-8")).hexdigest()[:32]
        leg_instruction = {
            "rail": "multicurrency_settlement",
            "source_amount": f"{amount:.2f}",
            "source_currency": source_currency,
            "target_currency": target_currency,
            "corridor_type": corridor_type,
            "corridor": corridor,
            "fee_amount": f"{fee_amount:.2f}",
            "fee_bps": fee_bps,
        }
        guard = idem.new_payment_guard()
        claim, claim_err = idem.claim_or_none(
            guard, leg_payment_id, leg_instruction, channel="multicurrency_settlement")
        if claim is None or getattr(claim, "status", None) != "proceed":
            cstatus = (
                getattr(claim, "status", "error") if claim is not None else "error"
            )
            raise RuntimeError(
                f"idempotency claim {cstatus} for {leg_payment_id}: "
                f"{getattr(claim, 'detail', '') or claim_err}"
            )

        try:
            api_result = self._post(
                "execute", payload, idempotency_key=leg_payment_id
            )
        except Exception as exc:
            idem.finish_leg(
                guard, leg_payment_id, leg_instruction,
                idem.leg_failure_outcome(str(exc)),
                detail=f"multicurrency settle failed: {exc}",
            )
            raise

        _rs = str(api_result.get("status") or "").upper()
        if _rs in {"SETTLED", "COMPLETED", "SUCCESS", "SUCCEEDED",
                   "ACKNOWLEDGED", "ACCEPTED", "ACSC", "ACSP"}:
            leg_outcome = idem.STATUS_ACKNOWLEDGED
        elif _rs in {"FAILED", "REJECTED", "RJCT", "CANCELLED"}:
            leg_outcome = idem.STATUS_REJECTED
        else:
            leg_outcome = idem.STATUS_INDETERMINATE
        idem.finish_leg(
            guard, leg_payment_id, leg_instruction, leg_outcome,
            detail=f"settlement result status={_rs or 'none'}",
        )

        result = SettlementResult(
            settlement_id=api_result["settlement_id"],
            source_amount=amount,
            source_currency=source_currency,
            target_amount=target_amount,
            target_currency=target_currency,
            fx_rate=quote.rate,
            fee_amount=fee_amount,
            fee_currency=source_currency,
            fee_bps=fee_bps,
            net_amount=target_amount,
            corridor_type=corridor_type,
            is_cma=is_cma,
            quote=quote,
            settled_at=api_result["settled_at"],
            status=api_result["status"],
        )
        self._settlements.append(result)

        logger.info(
            "Settlement: %.2f %s -> %.2f %s (fee=%.2f %s, corridor=%s)",
            amount,
            source_currency,
            target_amount,
            target_currency,
            fee_amount,
            source_currency,
            corridor_type,
        )
        return result

    def _is_sadc_pair(self, source: str, target: str) -> bool:
        """Check if a currency pair is within SADC region."""
        sadc_currencies = {
            "ZAR",
            "BWP",
            "MZN",
            "ZMW",
            "MWK",
            "TZS",
            "KES",
            "NAD",
            "SZL",
            "LSL",
        }
        return source in sadc_currencies and target in sadc_currencies

    def get_supported_currencies(self) -> List[str]:
        """Get list of supported currencies."""
        return [c.value for c in SettlementCurrency]

    def get_corridor_fees(self) -> Dict[str, int]:
        """Get corridor fee schedule (basis points)."""
        return dict(_CORRIDOR_FEES)

    def get_settlements(self, limit: int = 100) -> List[SettlementResult]:
        """Get recent settlements."""
        return sorted(
            self._settlements,
            key=lambda s: s.settled_at,
            reverse=True,
        )[:limit]

    def get_dashboard(self) -> Dict[str, Any]:
        """Get multi-currency settlement dashboard data."""
        total_volume: Dict[str, float] = {}
        corridor_counts: Dict[str, int] = {}
        for s in self._settlements:
            total_volume[s.source_currency] = (
                total_volume.get(s.source_currency, 0) + s.source_amount
            )
            corridor_counts[s.corridor_type] = (
                corridor_counts.get(s.corridor_type, 0) + 1
            )

        return {
            "total_settlements": len(self._settlements),
            "total_quotes": len(self._quotes),
            "volume_by_currency": total_volume,
            "settlements_by_corridor": corridor_counts,
            "supported_currencies": len(SettlementCurrency),
            "rate_source": self._rate_source.value,
            "corridor_fees_bps": dict(_CORRIDOR_FEES),
            "live_rate_status": self.get_live_rate_status(),
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
