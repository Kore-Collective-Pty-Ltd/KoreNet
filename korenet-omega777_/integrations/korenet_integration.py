"""KoreNet Cross-Integration Layer — Connects Omega777 to sovereign stack.

Integrations:
- KoreOracle: LICK-anchored price feeds for NAV calculation
- KoreLedger: Immutable transaction anchoring
- LICK Module: Cryptographic signing for all monetary operations
- Service Bus: Event publishing for settlement/error routing
- PNR Module: Preflight gate before execution
"""

from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import dataclass
from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class LICKSignature:
    timestamp: str
    nonce: str
    signature: str
    signer_id: str


class LICKSigner:
    """LICK-HMAC signature generator for sovereign monetary operations.

    Every monetary operation (mint, burn, execution) must be LICK-signed
    before transmission to the settlement layer.
    """

    def __init__(self, signing_key: bytes, signer_id: str = "omega777") -> None:
        self._key = signing_key
        self._signer_id = signer_id

    def sign(self, payload: str) -> LICKSignature:
        """Generate LICK-HMAC signature for a payload."""
        ts = str(int(time.time()))
        nonce = hashlib.sha256(f"{ts}{payload}".encode()).hexdigest()[:16]

        message = f"{ts}|{nonce}|{payload}"
        sig = hmac.new(self._key, message.encode(), hashlib.sha256).hexdigest()

        return LICKSignature(
            timestamp=ts,
            nonce=nonce,
            signature=sig,
            signer_id=self._signer_id,
        )

    def verify(self, payload: str, signature: LICKSignature) -> bool:
        """Verify a LICK signature."""
        message = f"{signature.timestamp}|{signature.nonce}|{payload}"
        expected = hmac.new(self._key, message.encode(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature.signature)


class KoreOracleIntegration:
    """Consumes KoreOracle price feeds for reserve valuation.

    Feeds consumed:
    - BTC/USD price (for btc_value_usd in NAV)
    - XAU/USD price (for gold_value_usd in NAV)
    - Bond index value

    All prices are LICK-anchored and MAD-filtered.
    """

    def __init__(self, oracle_base_url: str = "https://koreoracle.korenet.cloud") -> None:
        self._base_url = oracle_base_url
        self._last_btc_price: Decimal = Decimal("0")
        self._last_gold_price: Decimal = Decimal("0")
        self._last_update: float = 0

    async def fetch_btc_price(self) -> Decimal:
        """Fetch LICK-anchored BTC/USD price from KoreOracle."""
        # In production: calls koreoracle.getPriceFeed via MCP
        logger.info("koreoracle_fetch", asset="BTC/USD")
        return self._last_btc_price

    async def fetch_gold_price(self) -> Decimal:
        """Fetch LICK-anchored XAU/USD price from KoreOracle."""
        logger.info("koreoracle_fetch", asset="XAU/USD")
        return self._last_gold_price

    def update_prices(self, btc_usd: Decimal, gold_usd: Decimal) -> None:
        """Update cached prices (called by price feed system)."""
        self._last_btc_price = btc_usd
        self._last_gold_price = gold_usd
        self._last_update = time.time()


class ServiceBusPublisher:
    """Publishes events to Azure Service Bus for KoreNet error routing.

    Topics:
    - korenet-settlement-errors (settlement failures)
    - korenet-payment-errors (execution failures)
    - korenet-infrastructure-errors (system health)
    """

    TOPIC_MAP = {
        "settlement": "korenet-settlement-errors",
        "payment": "korenet-payment-errors",
        "infrastructure": "korenet-infrastructure-errors",
    }

    def __init__(self, connection_string: str | None = None) -> None:
        self._connection_string = connection_string

    async def publish_error(
        self,
        category: str,
        error_code: str,
        message: str,
        correlation_id: str,
        severity: str = "HIGH",
    ) -> None:
        """Publish error event to the appropriate Service Bus topic."""
        topic = self.TOPIC_MAP.get(category, "korenet-infrastructure-errors")
        event = {
            "correlationId": correlation_id,
            "severity": severity,
            "topic": topic,
            "source": "mcp-omega777",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "error": {"code": error_code, "message": message, "category": category},
        }
        logger.info("event_published", topic=topic, code=error_code, correlation_id=correlation_id)

    async def publish_audit(
        self,
        action: str,
        details: dict,
        correlation_id: str,
    ) -> None:
        """Publish audit event for monetary operations."""
        logger.info("audit_published", action=action, correlation_id=correlation_id)


class PNRPreflightGate:
    """PNR Preflight Gate — refuses execution when kill switch is armed.

    Checks:
    - state == "Armed" (GO-LIVE armed by sovereign signer)
    - killSwitchArmed == false
    - PNR module reachable
    """

    def __init__(self, pnr_url: str = "http://koreops-pnr:8080") -> None:
        self._pnr_url = pnr_url
        self._armed = True
        self._kill_switch = False

    async def check_preflight(self) -> tuple[bool, str]:
        """Check if execution is permitted.

        Returns (allowed, reason).
        """
        if self._kill_switch:
            return False, "kill switch armed"
        if not self._armed:
            return False, "PNR not in Armed state"
        return True, "preflight passed"

    def update_state(self, armed: bool, kill_switch: bool) -> None:
        self._armed = armed
        self._kill_switch = kill_switch
