"""HTTP client to ExchangeLiquidity.Module for bridge exchange execution."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
import urllib.error
import urllib.request
from decimal import Decimal
from typing import Any, Dict, List, Optional

from .models import BridgeError, BridgeErrorCode

logger = logging.getLogger("KoreNet.LifeBridge.ExchangeClient")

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


def _guarded_post(
    payment_id: str,
    instruction: Dict[str, Any],
    channel: str,
    call,
):
    """Claim a money-moving leg, run ``call()``, finish with honest outcome.

    ``call`` is a zero-arg callable performing the transport POST. Fail
    closed: guard unavailable or non-proceed claim raises BridgeError
    before any bytes leave the process.
    """
    idem = _idem()
    if idem is None:
        raise BridgeError(
            BridgeErrorCode.EXCHANGE_ROUTE_FAILED,
            "payment idempotency guard unavailable — refusing dispatch",
            http_status=503,
        )
    guard = idem.new_payment_guard()
    claim, claim_err = idem.claim_or_none(
        guard, payment_id, instruction, channel=channel)
    if claim is None or getattr(claim, "status", None) != "proceed":
        cstatus = getattr(claim, "status", "error") if claim is not None else "error"
        raise BridgeError(
            BridgeErrorCode.EXCHANGE_ROUTE_FAILED,
            f"idempotency claim {cstatus} for {payment_id}: "
            f"{getattr(claim, 'detail', '') or claim_err}",
            http_status=409,
        )
    try:
        result = call()
    except Exception as exc:
        idem.finish_leg(
            guard, payment_id, instruction,
            idem.leg_failure_outcome(str(exc)),
            detail=f"{type(exc).__name__}: {exc}",
        )
        raise
    # Transport accepted the instruction (2xx, no exception) -> acknowledged.
    idem.finish_leg(guard, payment_id, instruction, idem.STATUS_ACKNOWLEDGED,
                    detail="exchange module accepted dispatch")
    return result


_DEFAULT_BASE = "http://exchangeliquidity.korenet.svc:8080"


def _base_url() -> str:
    return (
        os.environ.get("EXCHANGE_LIQUIDITY_URL")
        or os.environ.get("EXCHANGE_LIQUIDITY_HTTP_URL")
        or _DEFAULT_BASE
    ).rstrip("/")


def _lick_headers(body: str = "") -> Dict[str, str]:
    key = os.environ.get("KORE_LICK_HMAC_KEY", "").strip()
    if not key:
        return {"Content-Type": "application/json"}
    ts = str(int(time.time()))
    sig = hmac.new(
        key.encode("utf-8"),
        f"{ts}{body}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return {
        "Content-Type": "application/json",
        "x-lick-ts": ts,
        "x-lick-sig": sig,
    }


def _request(
    method: str,
    path: str,
    payload: Optional[Dict[str, Any]] = None,
    *,
    timeout: int = 60,
) -> Dict[str, Any]:
    url = f"{_base_url()}{path}"
    body = json.dumps(payload or {})
    headers = _lick_headers(body if method != "GET" else "")
    req = urllib.request.Request(
        url,
        data=body.encode("utf-8") if method != "GET" else None,
        headers=headers,
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise BridgeError(
            BridgeErrorCode.EXCHANGE_ROUTE_FAILED,
            f"ExchangeLiquidity HTTP {exc.code}: {detail}",
            http_status=502,
        ) from exc
    except urllib.error.URLError as exc:
        raise BridgeError(
            BridgeErrorCode.EXCHANGE_ROUTE_FAILED,
            f"ExchangeLiquidity unreachable at {url}: {exc.reason}",
            http_status=503,
        ) from exc


class ExchangeLiquidityClient:
    """Production client for ExchangeLiquidity.Module REST bridge surface."""

    def health(self) -> Dict[str, Any]:
        return _request("GET", "/health")

    def get_kraken_balance(self, asset: str) -> Dict[str, Any]:
        return _request("GET", f"/api/v1/exchange/kraken/balance/{asset.upper()}")

    def get_exchange_rates(
        self, base_asset: str, quote_asset: str, exchanges: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        ex = exchanges or ["kraken"]
        return _request(
            "POST",
            "/api/v1/exchange/rates",
            {
                "baseAsset": base_asset.upper(),
                "quoteAsset": quote_asset.upper(),
                "exchanges": ex,
            },
        )

    def place_kraken_order(
        self,
        *,
        base_asset: str,
        quote_asset: str,
        side: str,
        order_type: str,
        volume: Decimal,
        price: Optional[Decimal],
        client_order_id: str,
    ) -> Dict[str, Any]:
        payload = {
            "baseAsset": base_asset.upper(),
            "quoteAsset": quote_asset.upper(),
            "side": side.lower(),
            "orderType": order_type.lower(),
            "volume": str(volume),
            "clientOrderId": client_order_id,
        }
        if price is not None:
            payload["price"] = str(price)
        # Durable claim keyed on caller-supplied client_order_id (stable
        # obligation identity); payload is the economic instruction.
        return _guarded_post(
            f"LB-KRAKEN-ORDER:{client_order_id}",
            dict(payload),
            "life_bridge_kraken_order",
            lambda: _request("POST", "/api/v1/exchange/kraken/order", payload),
        )

    def get_kraken_order_status(self, order_id: str) -> Dict[str, Any]:
        return _request("GET", f"/api/v1/exchange/kraken/order/{order_id}")

    def get_kraken_withdrawal_methods(self, asset: str, network: str) -> Dict[str, Any]:
        return _request(
            "GET",
            f"/api/v1/exchange/kraken/withdrawal-methods/{asset.upper()}/{network.lower()}",
        )

    def withdraw_from_kraken(
        self,
        *,
        asset: str,
        amount: Decimal,
        destination_address: str,
        network: str,
        withdrawal_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        payload = {
            "asset": asset.upper(),
            "amount": str(amount),
            "destinationAddress": destination_address,
            "network": network.lower(),
        }
        if withdrawal_key:
            payload["withdrawalKey"] = withdrawal_key
        # No caller-supplied id exists — identity is the stable economic
        # tuple (asset+amount+destination+network); an identical repeat
        # withdrawal is the same obligation (fail-closed dedupe).
        eco = "|".join([
            payload["asset"], payload["amount"],
            payload["destinationAddress"], payload["network"],
        ])
        import hashlib as _hl

        return _guarded_post(
            "LB-KRAKEN-WD:" + _hl.sha256(eco.encode("utf-8")).hexdigest()[:32],
            dict(payload),
            "life_bridge_kraken_withdraw",
            lambda: _request("POST", "/api/v1/exchange/kraken/withdraw", payload),
        )

    def get_kraken_withdrawal_status(
        self, asset: str, withdrawal_reference: str
    ) -> Dict[str, Any]:
        return _request(
            "GET",
            f"/api/v1/exchange/kraken/withdrawal/{asset.upper()}/{withdrawal_reference}",
        )

    def fulfill_eth_order(
        self,
        *,
        order_id: str,
        amount: Decimal,
        destination_address: str,
        network: str = "ethereum",
        source_exchange: str = "kraken",
    ) -> Dict[str, Any]:
        payload = {
            "orderId": order_id,
            "amount": str(amount),
            "destinationAddress": destination_address,
            "network": network,
            "sourceExchange": source_exchange,
        }
        # Durable claim keyed on order_id (stable obligation identity).
        return _guarded_post(
            f"LB-FULFILL-ETH:{order_id}",
            dict(payload),
            "life_bridge_fulfill_eth",
            lambda: _request("POST", "/api/v1/exchange/fulfill/eth", payload),
        )

    def get_kraken_ledger(
        self, asset: str, ledger_type: str = "all", limit: int = 50
    ) -> Dict[str, Any]:
        return _request(
            "GET",
            f"/api/v1/exchange/kraken/ledger/{asset.upper()}?type={ledger_type}&limit={limit}",
        )


_client: Optional[ExchangeLiquidityClient] = None


def get_exchange_client() -> ExchangeLiquidityClient:
    global _client
    if _client is None:
        _client = ExchangeLiquidityClient()
    return _client
