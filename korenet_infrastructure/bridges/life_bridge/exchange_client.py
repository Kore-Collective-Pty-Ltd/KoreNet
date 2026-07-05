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
        return _request("POST", "/api/v1/exchange/kraken/order", payload)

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
        return _request("POST", "/api/v1/exchange/kraken/withdraw", payload)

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
        return _request(
            "POST",
            "/api/v1/exchange/fulfill/eth",
            {
                "orderId": order_id,
                "amount": str(amount),
                "destinationAddress": destination_address,
                "network": network,
                "sourceExchange": source_exchange,
            },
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
