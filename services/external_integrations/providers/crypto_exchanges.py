#!/usr/bin/env python3
"""
Crypto Exchange Manager for KoreNet External Integration Service
Manages all cryptocurrency exchange integrations through Fabric-first architecture
"""

import asyncio
import json
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import aiohttp
import hashlib
import hmac
from urllib.parse import urljoin


class CryptoExchangeManager:
    """
    Manager for all cryptocurrency exchange integrations
    Supports: OVEX, OKX, Coinbase, Kraken, Binance, NOWPayments, SpectraCoin
    """

    def __init__(self, fabric_channel_manager):
        self.logger = logging.getLogger(__name__)
        self.fabric_channel_manager = fabric_channel_manager

        # Exchange configurations
        self.exchanges = {
            "ovex": {
                "name": "OVEX",
                "api_base": "https://api.ovex.io/v2",
                "websocket": "wss://stream.ovex.io",
                "supported_pairs": ["BTC/ZAR", "ETH/ZAR", "LTC/ZAR", "XRP/ZAR"],
            },
            "okx": {
                "name": "OKX",
                "api_base": "https://www.okx.com/api/v5",
                "websocket": "wss://ws.okx.com:8443/ws/v5/public",
                "supported_pairs": ["BTC-USDT", "ETH-USDT", "LTC-USDT", "XRP-USDT"],
            },
            "coinbase": {
                "name": "Coinbase Pro",
                "api_base": "https://api.pro.coinbase.com",
                "websocket": "wss://ws-feed.pro.coinbase.com",
                "supported_pairs": ["BTC-USD", "ETH-USD", "LTC-USD", "XRP-USD"],
            },
            "kraken": {
                "name": "Kraken",
                "api_base": "https://api.kraken.com/0",
                "websocket": "wss://ws.kraken.com",
                "supported_pairs": ["XXBTZUSD", "XETHZUSD", "XLTCZUSD", "XXRPZUSD"],
            },
            "binance": {
                "name": "Binance",
                "api_base": "https://api.binance.com/api/v3",
                "websocket": "wss://stream.binance.com:9443/ws",
                "supported_pairs": ["BTCUSDT", "ETHUSDT", "LTCUSDT", "XRPUSDT"],
            },
            "nowpayments": {
                "name": "NOWPayments",
                "api_base": "https://api.nowpayments.io/v1",
                "supported_currencies": ["BTC", "ETH", "LTC", "XRP", "USDT", "USDC"],
            },
            "spectracoin": {
                "name": "SpectraCoin",
                "api_base": "https://spectrocoin.com/api",
                "supported_currencies": ["BTC", "ETH", "LTC", "XRP", "EUR", "USD"],
            },
        }

        # Active sessions
        self.sessions: Dict[str, aiohttp.ClientSession] = {}

    async def initialize_provider(self, exchange_id: str) -> bool:
        """Initialize specific crypto exchange"""

        try:
            if exchange_id not in self.exchanges:
                self.logger.error(f"Unknown crypto exchange: {exchange_id}")
                return False

            exchange = self.exchanges[exchange_id]

            # Create HTTP session
            self.sessions[exchange_id] = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                headers={
                    "User-Agent": f"KoreNet-{exchange['name']}-Integration/1.0",
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                },
            )

            # Test API connection
            health = await self._test_exchange_connection(exchange_id)
            if health:
                self.logger.info(f"Successfully initialized {exchange['name']}")
                return True
            else:
                self.logger.error(f"Failed to connect to {exchange['name']}")
                return False

        except Exception as e:
            self.logger.error(f"Error initializing {exchange_id}: {e}")
            return False

    async def _test_exchange_connection(self, exchange_id: str) -> bool:
        """Test connection to crypto exchange"""

        try:
            exchange = self.exchanges[exchange_id]
            session = self.sessions[exchange_id]

            # Exchange-specific health check endpoints
            health_endpoints = {
                "ovex": "/server_time",
                "okx": "/public/time",
                "coinbase": "/time",
                "kraken": "/public/SystemStatus",
                "binance": "/ping",
                "nowpayments": "/status",
                "spectracoin": "/public/time",
            }

            endpoint = health_endpoints.get(exchange_id, "/")

            async with session.get(urljoin(exchange["api_base"], endpoint)) as response:
                return response.status == 200

        except Exception as e:
            self.logger.error(f"Health check failed for {exchange_id}: {e}")
            return False

    async def process_transaction(
        self, exchange_id: str, transaction_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process cryptocurrency transaction"""

        try:
            # Log transaction in Fabric
            await self._log_crypto_transaction(
                exchange_id, "initiated", transaction_data
            )

            transaction_type = transaction_data.get("type", "trade")

            if transaction_type == "trade":
                result = await self._process_trade(exchange_id, transaction_data)
            elif transaction_type == "deposit":
                result = await self._process_deposit(exchange_id, transaction_data)
            elif transaction_type == "withdrawal":
                result = await self._process_withdrawal(exchange_id, transaction_data)
            elif transaction_type == "payment":
                result = await self._process_crypto_payment(
                    exchange_id, transaction_data
                )
            else:
                raise ValueError(f"Unknown transaction type: {transaction_type}")

            # Log completion in Fabric
            await self._log_crypto_transaction(exchange_id, "completed", result)

            return result

        except Exception as e:
            # Log error in Fabric
            await self._log_crypto_transaction(exchange_id, "failed", {"error": str(e)})
            return {
                "success": False,
                "error": str(e),
                "exchange": exchange_id,
                "transaction_type": transaction_data.get("type", "unknown"),
            }

    async def _process_trade(
        self, exchange_id: str, trade_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process cryptocurrency trade"""

        # Implementation would vary by exchange
        # This is a generic template

        return {
            "success": True,
            "trade_id": f"{exchange_id}-{datetime.now().timestamp()}",
            "exchange": exchange_id,
            "pair": trade_data.get("pair"),
            "side": trade_data.get("side"),
            "amount": trade_data.get("amount"),
            "price": trade_data.get("price"),
            "status": "pending",
        }

    async def _process_deposit(
        self, exchange_id: str, deposit_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process cryptocurrency deposit"""

        return {
            "success": True,
            "deposit_id": f"{exchange_id}-DEP-{datetime.now().timestamp()}",
            "exchange": exchange_id,
            "currency": deposit_data.get("currency"),
            "amount": deposit_data.get("amount"),
            "address": "generated_deposit_address",
            "status": "pending_confirmation",
        }

    async def _process_withdrawal(
        self, exchange_id: str, withdrawal_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process cryptocurrency withdrawal"""

        return {
            "success": True,
            "withdrawal_id": f"{exchange_id}-WITH-{datetime.now().timestamp()}",
            "exchange": exchange_id,
            "currency": withdrawal_data.get("currency"),
            "amount": withdrawal_data.get("amount"),
            "address": withdrawal_data.get("address"),
            "status": "pending_approval",
        }

    async def _process_crypto_payment(
        self, exchange_id: str, payment_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process cryptocurrency payment (for NOWPayments, SpectraCoin)"""

        return {
            "success": True,
            "payment_id": f"{exchange_id}-PAY-{datetime.now().timestamp()}",
            "exchange": exchange_id,
            "currency": payment_data.get("currency"),
            "amount": payment_data.get("amount"),
            "recipient": payment_data.get("recipient"),
            "status": "processing",
        }

    @staticmethod
    def _unsupported_exchange_rates(
        exchange_id: str, pairs: List[str]
    ) -> Dict[str, Any]:
        """Fail-closed rates for an exchange with no live ticker integration.

        Never emits fake zero prices; marks each pair unavailable so a 0 can never
        be mistaken for a real rate. Callers should use the canonical KoreOracle
        price feed for unsupported venues.
        """
        ts = datetime.now(timezone.utc).isoformat()
        return {
            pair: {
                "available": False,
                "error": "unsupported_exchange",
                "exchange": exchange_id,
                "detail": (
                    f"No live ticker integration for '{exchange_id}'. "
                    "Use the KoreOracle price feed."
                ),
                "timestamp": ts,
            }
            for pair in pairs
        }

    @staticmethod
    def _has_live_rate(rates: Dict[str, Any]) -> bool:
        """True only if at least one pair carries a real (non-placeholder) rate."""
        return any(
            isinstance(r, dict) and "last" in r and r.get("available", True)
            for r in rates.values()
        )

    async def get_exchange_rates(
        self, exchange_id: str, pairs: List[str]
    ) -> Dict[str, Any]:
        """Get current exchange rates from real exchange APIs"""
        import os

        try:
            if exchange_id not in self.sessions:
                await self.initialize_provider(exchange_id)

            session = self.sessions.get(exchange_id)
            exchange = self.exchanges.get(exchange_id)
            rates = {}

            if exchange_id == "ovex":
                ovex_api_key = os.getenv("OVEX_API_KEY")
                for pair in pairs:
                    try:
                        async with session.get(
                            f"{exchange['api_base']}/tickers/{pair.replace('/', '_').lower()}"
                        ) as response:
                            if response.status == 200:
                                data = await response.json()
                                rates[pair] = {
                                    "bid": float(data.get("bid", 0)),
                                    "ask": float(data.get("ask", 0)),
                                    "last": float(data.get("last", 0)),
                                    "volume": float(data.get("volume", 0)),
                                    "timestamp": datetime.now(timezone.utc).isoformat(),
                                }
                    except Exception as e:
                        self.logger.warning(f"Failed to get OVEX rate for {pair}: {e}")

            elif exchange_id == "binance":
                for pair in pairs:
                    try:
                        symbol = pair.replace("-", "").replace("/", "")
                        async with session.get(
                            f"{exchange['api_base']}/ticker/bookTicker?symbol={symbol}"
                        ) as response:
                            if response.status == 200:
                                data = await response.json()
                                rates[pair] = {
                                    "bid": float(data.get("bidPrice", 0)),
                                    "ask": float(data.get("askPrice", 0)),
                                    "last": (
                                        float(data.get("bidPrice", 0))
                                        + float(data.get("askPrice", 0))
                                    )
                                    / 2,
                                    "timestamp": datetime.now(timezone.utc).isoformat(),
                                }
                    except Exception as e:
                        self.logger.warning(
                            f"Failed to get Binance rate for {pair}: {e}"
                        )

            elif exchange_id == "okx":
                for pair in pairs:
                    try:
                        inst_id = pair.replace("/", "-")
                        async with session.get(
                            f"{exchange['api_base']}/market/ticker?instId={inst_id}"
                        ) as response:
                            if response.status == 200:
                                data = await response.json()
                                ticker_data = data.get("data", [{}])[0]
                                rates[pair] = {
                                    "bid": float(ticker_data.get("bidPx", 0)),
                                    "ask": float(ticker_data.get("askPx", 0)),
                                    "last": float(ticker_data.get("last", 0)),
                                    "volume": float(ticker_data.get("vol24h", 0)),
                                    "timestamp": datetime.now(timezone.utc).isoformat(),
                                }
                    except Exception as e:
                        self.logger.warning(f"Failed to get OKX rate for {pair}: {e}")

            elif exchange_id == "coinbase":
                for pair in pairs:
                    try:
                        product_id = pair.replace("/", "-")
                        async with session.get(
                            f"{exchange['api_base']}/products/{product_id}/ticker"
                        ) as response:
                            if response.status == 200:
                                data = await response.json()
                                rates[pair] = {
                                    "bid": float(data.get("bid", 0)),
                                    "ask": float(data.get("ask", 0)),
                                    "last": float(data.get("price", 0)),
                                    "volume": float(data.get("volume", 0)),
                                    "timestamp": datetime.now(timezone.utc).isoformat(),
                                }
                    except Exception as e:
                        self.logger.warning(
                            f"Failed to get Coinbase rate for {pair}: {e}"
                        )

            elif exchange_id == "kraken":
                for pair in pairs:
                    try:
                        async with session.get(
                            f"{exchange['api_base']}/public/Ticker?pair={pair}"
                        ) as response:
                            if response.status == 200:
                                data = await response.json()
                                result = data.get("result", {})
                                if result:
                                    ticker_key = list(result.keys())[0]
                                    ticker_data = result[ticker_key]
                                    rates[pair] = {
                                        "bid": float(ticker_data.get("b", [0])[0]),
                                        "ask": float(ticker_data.get("a", [0])[0]),
                                        "last": float(ticker_data.get("c", [0])[0]),
                                        "volume": float(
                                            ticker_data.get("v", [0, 0])[1]
                                        ),
                                        "timestamp": datetime.now(
                                            timezone.utc
                                        ).isoformat(),
                                    }
                    except Exception as e:
                        self.logger.warning(
                            f"Failed to get Kraken rate for {pair}: {e}"
                        )

            else:
                rates.update(self._unsupported_exchange_rates(exchange_id, pairs))

            return {
                "success": self._has_live_rate(rates),
                "exchange": exchange_id,
                "rates": rates,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            self.logger.error(f"Failed to get exchange rates from {exchange_id}: {e}")
            return {"success": False, "error": str(e), "exchange": exchange_id}

    async def _log_crypto_transaction(
        self, exchange_id: str, status: str, data: Dict[str, Any]
    ):
        """Log crypto transaction in Fabric"""

        try:
            log_data = {
                "action": "log_crypto_transaction",
                "exchange_id": exchange_id,
                "status": status,
                "data": data,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            await self.fabric_channel_manager.invoke_chaincode(
                channel_name="external-integrations",
                chaincode_name="external-integration-chaincode",
                function_name="LogCryptoTransaction",
                args=[json.dumps(log_data)],
            )

        except Exception as e:
            self.logger.error(f"Failed to log crypto transaction in Fabric: {e}")

    async def cleanup(self):
        """Cleanup crypto exchange sessions"""

        for exchange_id, session in self.sessions.items():
            if session:
                await session.close()

        self.sessions.clear()
        self.logger.info("Crypto exchange manager cleanup completed")
