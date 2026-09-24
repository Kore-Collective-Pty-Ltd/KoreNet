"""Reserve Feed — Live reserve valuation pipeline for the NAV Oracle.

Pulls LICK-anchored BTC/USD and XAU/USD prices from KoreOracle, values the
configured reserve holdings, and pushes a fresh ReserveSnapshot into the
NAV Oracle on every cycle.

FAIL-CLOSED: any fetch/validation error skips the update — the NAV Oracle
goes stale and downstream engines (arbitrage, monetary controller) refuse
to act. No fabricated prices, ever.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import os
import time
import uuid
from dataclasses import dataclass
from decimal import Decimal

import httpx
import structlog

from .nav_oracle import NAVOracle, ReserveSnapshot

logger = structlog.get_logger(__name__)

_JWT_ISSUER = "korenet.cloud"
_JWT_AUDIENCE = "api.korenet.cloud"
_JWT_TTL_S = 300


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


@dataclass(frozen=True)
class ReserveHoldings:
    """Physical reserve holdings (quantities, not USD values)."""

    fiat_usd: Decimal
    btc_qty: Decimal
    gold_oz: Decimal
    bond_value_usd: Decimal
    circulating_supply: Decimal

    @staticmethod
    def from_env() -> "ReserveHoldings":
        return ReserveHoldings(
            fiat_usd=Decimal(os.getenv("OMEGA_RESERVE_FIAT_USD", "0")),
            btc_qty=Decimal(os.getenv("OMEGA_RESERVE_BTC_QTY", "0")),
            gold_oz=Decimal(os.getenv("OMEGA_RESERVE_GOLD_OZ", "0")),
            bond_value_usd=Decimal(os.getenv("OMEGA_RESERVE_BOND_USD", "0")),
            circulating_supply=Decimal(os.getenv("OMEGA_CIRCULATING_SUPPLY", "0")),
        )


class KoreOracleClient:
    """Authenticated client for KoreOracle FX rate endpoints.

    Auth: self-minted HS256 service JWT (shared KoreNet JWT secret), matching
    korenet_infrastructure.services.auth validation
    (iss=korenet.cloud, aud=api.korenet.cloud, HS256).
    """

    def __init__(self, base_url: str, jwt_secret: bytes, timeout_s: float = 10.0) -> None:
        if not jwt_secret:
            raise ValueError("JWT secret must not be empty")
        self._base_url = base_url.rstrip("/")
        self._secret = jwt_secret
        self._timeout_s = timeout_s
        self._cached_token: str = ""
        self._token_exp: int = 0

    def _mint_jwt(self) -> str:
        """Mint a short-lived HS256 service token; cached until near expiry."""
        now = int(time.time())
        if self._cached_token and now < self._token_exp - 30:
            return self._cached_token

        header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
        payload = _b64url(
            json.dumps(
                {
                    "sub": "omega777-reserve-feed",
                    "username": "omega777",
                    "role": "AUDITOR",
                    "permissions": ["monitor:read", "swift:read", "settlement:read"],
                    "iss": _JWT_ISSUER,
                    "aud": _JWT_AUDIENCE,
                    "iat": now,
                    "exp": now + _JWT_TTL_S,
                    "jti": str(uuid.uuid4()),
                    "token_type": "access",
                }
            ).encode()
        )
        signing_input = f"{header}.{payload}"
        signature = _b64url(
            hmac.new(self._secret, signing_input.encode(), hashlib.sha256).digest()
        )
        self._cached_token = f"{signing_input}.{signature}"
        self._token_exp = now + _JWT_TTL_S
        return self._cached_token

    def _headers(self, correlation_id: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._mint_jwt()}",
            "x-correlation-id": correlation_id,
            "Accept": "application/json",
        }

    async def fetch_rate(self, source: str, target: str) -> Decimal:
        """Fetch a single FX rate (e.g. BTC/USD). Raises on any failure."""
        correlation_id = str(uuid.uuid4())
        path = f"/api/v1/fx/rates/{source}/{target}"
        headers = self._headers(correlation_id)

        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            response = await client.get(f"{self._base_url}{path}", headers=headers)

        if response.status_code != 200:
            raise RuntimeError(
                f"KoreOracle {response.status_code} for {source}/{target} "
                f"[correlationId={correlation_id}]: {response.text[:256]}"
            )

        body = response.json()
        rate_raw = body.get("rate") or body.get("price") or body.get("value")
        if rate_raw is None:
            raise RuntimeError(
                f"KoreOracle response missing rate field for {source}/{target} "
                f"[correlationId={correlation_id}]: {str(body)[:256]}"
            )

        rate = Decimal(str(rate_raw))
        if rate <= 0:
            raise RuntimeError(
                f"KoreOracle returned non-positive rate {rate} for {source}/{target} "
                f"[correlationId={correlation_id}]"
            )
        logger.info(
            "oracle_rate_fetched",
            pair=f"{source}/{target}",
            rate=str(rate),
            correlation_id=correlation_id,
        )
        return rate


class ReserveFeed:
    """Periodic reserve valuation loop feeding the NAV Oracle.

    Cycle:
    1. Fetch BTC/USD and XAU/USD from KoreOracle (LICK-signed)
    2. Value holdings: fiat + btc_qty*BTC + gold_oz*XAU + bonds
    3. Push ReserveSnapshot to NAV Oracle

    Fail-closed: any error skips the snapshot; NAV staleness halts trading.
    """

    def __init__(
        self,
        nav_oracle: NAVOracle,
        oracle_client: KoreOracleClient,
        holdings: ReserveHoldings,
        interval_s: float = 15.0,
    ) -> None:
        self._nav_oracle = nav_oracle
        self._client = oracle_client
        self._holdings = holdings
        self._interval_s = interval_s
        self._running = False
        self._cycles = 0
        self._failures = 0

    @property
    def stats(self) -> dict:
        return {"cycles": self._cycles, "failures": self._failures, "running": self._running}

    def update_holdings(self, holdings: ReserveHoldings) -> None:
        self._holdings = holdings
        logger.info("reserve_holdings_updated")

    async def run(self) -> None:
        self._running = True
        logger.info("reserve_feed_started", interval_s=self._interval_s)
        while self._running:
            try:
                await self._cycle()
            except Exception as e:
                self._failures += 1
                logger.error("reserve_feed_cycle_failed", error=str(e))
            await asyncio.sleep(self._interval_s)

    async def _cycle(self) -> None:
        self._cycles += 1

        if self._holdings.circulating_supply <= 0:
            logger.warning("reserve_feed_no_supply_configured")
            return

        # Only fetch prices for assets actually held — fail-closed still applies:
        # a fetch failure for a held asset aborts the snapshot entirely.
        btc_usd = (
            await self._client.fetch_rate("BTC", "USD")
            if self._holdings.btc_qty > 0
            else Decimal("0")
        )
        xau_usd = (
            await self._client.fetch_rate("XAU", "USD")
            if self._holdings.gold_oz > 0
            else Decimal("0")
        )

        snapshot = ReserveSnapshot(
            fiat_reserves_usd=self._holdings.fiat_usd,
            btc_value_usd=self._holdings.btc_qty * btc_usd,
            gold_value_usd=self._holdings.gold_oz * xau_usd,
            bond_value_usd=self._holdings.bond_value_usd,
            circulating_supply=self._holdings.circulating_supply,
        )
        self._nav_oracle.update_reserves(snapshot)

    def stop(self) -> None:
        self._running = False
        logger.info("reserve_feed_stopped", cycles=self._cycles, failures=self._failures)


def build_reserve_feed(nav_oracle: NAVOracle) -> ReserveFeed | None:
    """Construct a ReserveFeed from environment. Returns None when not configured.

    Required env:
    - KORE_ORACLE_ENDPOINT (e.g. http://korenet-akskoreneet-koreoracle.korenet.svc.cluster.local:8080)
    - KORENET_JWT_SECRET (shared KoreNet JWT signing secret)
    """
    endpoint = os.getenv("KORE_ORACLE_ENDPOINT", "")
    jwt_secret = os.getenv("KORENET_JWT_SECRET", "") or os.getenv("JWT_SECRET", "")
    if not endpoint or not jwt_secret:
        logger.warning(
            "reserve_feed_not_configured",
            has_endpoint=bool(endpoint),
            has_jwt_secret=bool(jwt_secret),
        )
        return None

    interval_s = float(os.getenv("OMEGA_RESERVE_FEED_INTERVAL_S", "15"))
    client = KoreOracleClient(endpoint, jwt_secret.encode())
    holdings = ReserveHoldings.from_env()
    return ReserveFeed(nav_oracle, client, holdings, interval_s=interval_s)
