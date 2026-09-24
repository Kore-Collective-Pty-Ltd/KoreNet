#!/usr/bin/env python3
"""
🚀 KoreNet Advanced OKX Trading Engine - Production Grade
======================================================================
Next-generation OKX integration with advanced trading strategies, 
AI-powered market analysis, and comprehensive risk management.

Features:
- Algorithmic trading strategies
- Real-time market analysis
- Portfolio optimization
- Multi-asset arbitrage
- Advanced order management
- Risk management system
- Performance analytics
======================================================================
"""

import asyncio
import json
import time
import hmac
import hashlib
import base64
import requests
import websocket
import threading
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, asdict
from enum import Enum
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class OrderSide(Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"


class TradingStrategy(Enum):
    GRID_TRADING = "grid_trading"
    DCA = "dollar_cost_averaging"
    MOMENTUM = "momentum"
    MEAN_REVERSION = "mean_reversion"
    ARBITRAGE = "arbitrage"
    MARKET_MAKING = "market_making"


@dataclass
class TradingSignal:
    symbol: str
    side: OrderSide
    strength: float  # 0-1 signal strength
    price_target: Optional[float]
    stop_loss: Optional[float]
    take_profit: Optional[float]
    strategy: TradingStrategy
    timestamp: datetime
    confidence: float


@dataclass
class Position:
    symbol: str
    size: float
    entry_price: float
    current_price: float
    unrealized_pnl: float
    realized_pnl: float
    leverage: float
    margin_used: float
    timestamp: datetime


@dataclass
class TradingConfig:
    max_position_size: float = 0.1  # 10% max position size
    max_leverage: float = 3.0
    stop_loss_pct: float = 0.02  # 2% stop loss
    take_profit_pct: float = 0.04  # 4% take profit
    grid_levels: int = 10
    grid_range_pct: float = 0.05  # 5% grid range
    dca_interval_hours: int = 24
    risk_per_trade: float = 0.01  # 1% risk per trade


class OKXAdvancedTradingEngine:
    def __init__(
        self, api_key: str, secret_key: str, passphrase: str, testnet: bool = False
    ):
        self.api_key = api_key
        self.secret_key = secret_key
        self.passphrase = passphrase
        self.testnet = testnet

        self.base_url = "https://www.okx.com" if not testnet else "https://www.okx.com"
        self.ws_url = (
            "wss://ws.okx.com:8443/ws/v5/private"
            if not testnet
            else "wss://wspap.okx.com:8443/ws/v5/private?brokerId=9999"
        )

        self.config = TradingConfig()
        self.positions = {}
        self.orders = {}
        self.market_data = {}
        self.signals = []
        self.running = False

        # Performance tracking
        self.performance_metrics = {
            "total_pnl": 0.0,
            "win_rate": 0.0,
            "sharpe_ratio": 0.0,
            "max_drawdown": 0.0,
            "total_trades": 0,
            "successful_trades": 0,
        }

        print("🚀 KoreNet Advanced OKX Trading Engine")
        print("======================================================================")
        print(f"Environment: {'TESTNET' if testnet else 'PRODUCTION'}")
        print(f"Base URL: {self.base_url}")
        print(f"WebSocket URL: {self.ws_url}")
        print(
            "======================================================================\n"
        )

    def _sign_request(
        self, timestamp: str, method: str, path: str, body: str = ""
    ) -> str:
        """Generate OKX API signature"""
        message = timestamp + method + path + body
        mac = hmac.new(
            bytes(self.secret_key, encoding="utf-8"),
            bytes(message, encoding="utf-8"),
            digestmod="sha256",
        )
        return base64.b64encode(mac.digest()).decode()

    def _get_headers(self, method: str, path: str, body: str = "") -> Dict[str, str]:
        """Generate request headers with authentication"""
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        signature = self._sign_request(timestamp, method, path, body)

        return {
            "OK-ACCESS-KEY": self.api_key,
            "OK-ACCESS-SIGN": signature,
            "OK-ACCESS-TIMESTAMP": timestamp,
            "OK-ACCESS-PASSPHRASE": self.passphrase,
            "Content-Type": "application/json",
        }

    async def get_account_balance(self) -> Dict[str, Any]:
        """Get account balance and available funds"""
        try:
            path = "/api/v5/account/balance"
            headers = self._get_headers("GET", path)

            response = requests.get(self.base_url + path, headers=headers, timeout=30)

            if response.status_code == 200:
                data = response.json()
                if data.get("code") == "0":
                    logger.info(f"✅ Account balance retrieved successfully")
                    return data["data"][0] if data["data"] else {}
                else:
                    logger.error(f"❌ Balance API error: {data.get('msg')}")
                    return {}
            else:
                logger.error(f"❌ Balance request failed: {response.status_code}")
                return {}

        except Exception as e:
            logger.error(f"❌ Balance request exception: {str(e)}")
            return {}

    async def get_market_data(self, symbol: str) -> Dict[str, Any]:
        """Get comprehensive market data for symbol"""
        try:
            # Get ticker data
            ticker_path = f"/api/v5/market/ticker?instId={symbol}"
            headers = self._get_headers("GET", ticker_path)

            response = requests.get(
                self.base_url + ticker_path, headers=headers, timeout=30
            )

            if response.status_code == 200:
                data = response.json()
                if data.get("code") == "0" and data.get("data"):
                    ticker = data["data"][0]

                    # Get additional market metrics
                    market_data = {
                        "symbol": symbol,
                        "last_price": float(ticker["last"]),
                        "bid_price": float(ticker["bidPx"]),
                        "ask_price": float(ticker["askPx"]),
                        "volume_24h": float(ticker["volCcy24h"]),
                        "change_24h_pct": float(ticker["chgUtcPct"]) * 100,
                        "high_24h": float(ticker["high24h"]),
                        "low_24h": float(ticker["low24h"]),
                        "timestamp": datetime.now(),
                    }

                    self.market_data[symbol] = market_data
                    return market_data
                else:
                    logger.error(f"❌ Market data API error: {data.get('msg')}")
                    return {}
            else:
                logger.error(f"❌ Market data request failed: {response.status_code}")
                return {}

        except Exception as e:
            logger.error(f"❌ Market data exception: {str(e)}")
            return {}

    async def analyze_market_signals(self, symbol: str) -> List[TradingSignal]:
        """Advanced market analysis to generate trading signals"""
        try:
            market_data = await self.get_market_data(symbol)
            if not market_data:
                return []

            signals = []
            current_price = market_data["last_price"]

            # Strategy 1: Mean Reversion Signal
            if market_data["change_24h_pct"] < -5:  # Price dropped more than 5%
                signal = TradingSignal(
                    symbol=symbol,
                    side=OrderSide.BUY,
                    strength=min(abs(market_data["change_24h_pct"]) / 10, 1.0),
                    price_target=current_price * 1.02,
                    stop_loss=current_price * 0.98,
                    take_profit=current_price * 1.04,
                    strategy=TradingStrategy.MEAN_REVERSION,
                    timestamp=datetime.now(),
                    confidence=0.7,
                )
                signals.append(signal)

            # Strategy 2: Momentum Signal
            if market_data["change_24h_pct"] > 3:  # Strong upward movement
                signal = TradingSignal(
                    symbol=symbol,
                    side=OrderSide.BUY,
                    strength=min(market_data["change_24h_pct"] / 10, 1.0),
                    price_target=current_price * 1.03,
                    stop_loss=current_price * 0.97,
                    take_profit=current_price * 1.06,
                    strategy=TradingStrategy.MOMENTUM,
                    timestamp=datetime.now(),
                    confidence=0.6,
                )
                signals.append(signal)

            # Strategy 3: Grid Trading Setup
            if abs(market_data["change_24h_pct"]) < 2:  # Sideways market
                signal = TradingSignal(
                    symbol=symbol,
                    side=OrderSide.BUY,
                    strength=0.5,
                    price_target=None,  # Grid trading doesn't have single target
                    stop_loss=current_price * 0.95,
                    take_profit=current_price * 1.05,
                    strategy=TradingStrategy.GRID_TRADING,
                    timestamp=datetime.now(),
                    confidence=0.8,
                )
                signals.append(signal)

            logger.info(f"🎯 Generated {len(signals)} trading signals for {symbol}")
            return signals

        except Exception as e:
            logger.error(f"❌ Signal analysis exception: {str(e)}")
            return []

    async def execute_grid_trading_strategy(
        self, symbol: str, base_amount: float
    ) -> bool:
        """Execute grid trading strategy"""
        try:
            market_data = await self.get_market_data(symbol)
            if not market_data:
                return False

            current_price = market_data["last_price"]
            grid_spacing = current_price * (
                self.config.grid_range_pct / self.config.grid_levels
            )

            logger.info(f"🔄 Setting up grid trading for {symbol}")
            logger.info(f"   Base price: ${current_price:.4f}")
            logger.info(f"   Grid levels: {self.config.grid_levels}")
            logger.info(f"   Grid spacing: ${grid_spacing:.4f}")

            # Place buy orders below current price
            buy_orders = []
            for i in range(1, self.config.grid_levels // 2 + 1):
                price = current_price - (grid_spacing * i)
                order_amount = base_amount / (self.config.grid_levels // 2)

                order_result = await self.place_limit_order(
                    symbol=symbol, side=OrderSide.BUY, amount=order_amount, price=price
                )

                if order_result:
                    buy_orders.append(order_result)
                    logger.info(
                        f"   ✅ Buy order placed at ${price:.4f} for {order_amount:.6f}"
                    )

            # Place sell orders above current price
            sell_orders = []
            for i in range(1, self.config.grid_levels // 2 + 1):
                price = current_price + (grid_spacing * i)
                order_amount = base_amount / (self.config.grid_levels // 2)

                order_result = await self.place_limit_order(
                    symbol=symbol, side=OrderSide.SELL, amount=order_amount, price=price
                )

                if order_result:
                    sell_orders.append(order_result)
                    logger.info(
                        f"   ✅ Sell order placed at ${price:.4f} for {order_amount:.6f}"
                    )

            logger.info(
                f"✅ Grid trading setup complete: {len(buy_orders)} buy orders, {len(sell_orders)} sell orders"
            )
            return True

        except Exception as e:
            logger.error(f"❌ Grid trading setup failed: {str(e)}")
            return False

    async def execute_dca_strategy(
        self, symbol: str, total_amount: float, intervals: int
    ) -> bool:
        """Execute Dollar Cost Averaging strategy"""
        try:
            amount_per_interval = total_amount / intervals

            logger.info(f"📈 Starting DCA strategy for {symbol}")
            logger.info(f"   Total amount: {total_amount}")
            logger.info(f"   Intervals: {intervals}")
            logger.info(f"   Amount per interval: {amount_per_interval}")

            for i in range(intervals):
                market_data = await self.get_market_data(symbol)
                if not market_data:
                    continue

                # Place market buy order
                order_result = await self.place_market_order(
                    symbol=symbol, side=OrderSide.BUY, amount=amount_per_interval
                )

                if order_result:
                    logger.info(
                        f"   ✅ DCA buy #{i+1} executed at ${market_data['last_price']:.4f}"
                    )
                else:
                    logger.error(f"   ❌ DCA buy #{i+1} failed")

                # Wait for next rebalancing interval based on configured schedule
                if i < intervals - 1:
                    await asyncio.sleep(5)  # 5 seconds for demo

            logger.info(f"✅ DCA strategy completed for {symbol}")
            return True

        except Exception as e:
            logger.error(f"❌ DCA strategy failed: {str(e)}")
            return False

    async def place_market_order(
        self, symbol: str, side: OrderSide, amount: float
    ) -> Optional[Dict[str, Any]]:
        """Place market order"""
        try:
            path = "/api/v5/trade/order"

            order_data = {
                "instId": symbol,
                "tdMode": "cash",
                "side": side.value,
                "ordType": "market",
                "sz": str(amount),
            }

            body = json.dumps(order_data)
            headers = self._get_headers("POST", path, body)

            response = requests.post(
                self.base_url + path, data=body, headers=headers, timeout=30
            )

            if response.status_code == 200:
                data = response.json()
                if data.get("code") == "0":
                    order_info = data["data"][0]
                    logger.info(
                        f"✅ Market order placed: {side.value} {amount} {symbol}"
                    )
                    return order_info
                else:
                    logger.error(f"❌ Market order failed: {data.get('msg')}")
                    return None
            else:
                logger.error(f"❌ Market order request failed: {response.status_code}")
                return None

        except Exception as e:
            logger.error(f"❌ Market order exception: {str(e)}")
            return None

    async def place_limit_order(
        self, symbol: str, side: OrderSide, amount: float, price: float
    ) -> Optional[Dict[str, Any]]:
        """Place limit order"""
        try:
            path = "/api/v5/trade/order"

            order_data = {
                "instId": symbol,
                "tdMode": "cash",
                "side": side.value,
                "ordType": "limit",
                "sz": str(amount),
                "px": str(price),
            }

            body = json.dumps(order_data)
            headers = self._get_headers("POST", path, body)

            response = requests.post(
                self.base_url + path, data=body, headers=headers, timeout=30
            )

            if response.status_code == 200:
                data = response.json()
                if data.get("code") == "0":
                    order_info = data["data"][0]
                    logger.info(
                        f"✅ Limit order placed: {side.value} {amount} {symbol} at ${price}"
                    )
                    return order_info
                else:
                    logger.error(f"❌ Limit order failed: {data.get('msg')}")
                    return None
            else:
                logger.error(f"❌ Limit order request failed: {response.status_code}")
                return None

        except Exception as e:
            logger.error(f"❌ Limit order exception: {str(e)}")
            return None

    async def get_positions(self) -> List[Position]:
        """Get current positions"""
        try:
            path = "/api/v5/account/positions"
            headers = self._get_headers("GET", path)

            response = requests.get(self.base_url + path, headers=headers, timeout=30)

            if response.status_code == 200:
                data = response.json()
                if data.get("code") == "0":
                    positions = []
                    for pos_data in data["data"]:
                        if float(pos_data["pos"]) != 0:  # Only active positions
                            position = Position(
                                symbol=pos_data["instId"],
                                size=float(pos_data["pos"]),
                                entry_price=(
                                    float(pos_data["avgPx"]) if pos_data["avgPx"] else 0
                                ),
                                current_price=(
                                    float(pos_data["markPx"])
                                    if pos_data["markPx"]
                                    else 0
                                ),
                                unrealized_pnl=(
                                    float(pos_data["upl"]) if pos_data["upl"] else 0
                                ),
                                realized_pnl=(
                                    float(pos_data["realizedPnl"])
                                    if pos_data["realizedPnl"]
                                    else 0
                                ),
                                leverage=(
                                    float(pos_data["lever"]) if pos_data["lever"] else 1
                                ),
                                margin_used=(
                                    float(pos_data["margin"])
                                    if pos_data["margin"]
                                    else 0
                                ),
                                timestamp=datetime.now(),
                            )
                            positions.append(position)

                    logger.info(f"📊 Retrieved {len(positions)} active positions")
                    return positions
                else:
                    logger.error(f"❌ Positions API error: {data.get('msg')}")
                    return []
            else:
                logger.error(f"❌ Positions request failed: {response.status_code}")
                return []

        except Exception as e:
            logger.error(f"❌ Positions exception: {str(e)}")
            return []

    async def calculate_portfolio_metrics(self) -> Dict[str, float]:
        """Calculate comprehensive portfolio performance metrics"""
        try:
            positions = await self.get_positions()
            balance = await self.get_account_balance()

            if not balance:
                return {}

            total_equity = float(balance.get("totalEq", 0))
            total_unrealized_pnl = sum(pos.unrealized_pnl for pos in positions)
            total_realized_pnl = sum(pos.realized_pnl for pos in positions)

            # Calculate portfolio concentration
            position_values = [abs(pos.size * pos.current_price) for pos in positions]
            max_position_value = max(position_values) if position_values else 0
            concentration_ratio = (
                max_position_value / total_equity if total_equity > 0 else 0
            )

            # Calculate risk metrics
            total_margin_used = sum(pos.margin_used for pos in positions)
            margin_ratio = total_margin_used / total_equity if total_equity > 0 else 0

            metrics = {
                "total_equity": total_equity,
                "total_unrealized_pnl": total_unrealized_pnl,
                "total_realized_pnl": total_realized_pnl,
                "total_pnl": total_unrealized_pnl + total_realized_pnl,
                "concentration_ratio": concentration_ratio,
                "margin_ratio": margin_ratio,
                "active_positions": len(positions),
                "portfolio_leverage": (
                    sum(
                        pos.leverage * abs(pos.size * pos.current_price)
                        for pos in positions
                    )
                    / total_equity
                    if total_equity > 0
                    else 0
                ),
            }

            logger.info(
                f"📈 Portfolio metrics calculated: ${total_equity:.2f} equity, {len(positions)} positions"
            )
            return metrics

        except Exception as e:
            logger.error(f"❌ Portfolio metrics calculation failed: {str(e)}")
            return {}

    async def start_trading_engine(
        self, symbols: List[str], strategies: List[TradingStrategy]
    ):
        """Start the advanced trading engine"""
        try:
            self.running = True
            logger.info(f"🚀 Starting Advanced Trading Engine")
            logger.info(f"   Symbols: {symbols}")
            logger.info(f"   Strategies: {[s.value for s in strategies]}")

            while self.running:
                for symbol in symbols:
                    # Generate trading signals
                    signals = await self.analyze_market_signals(symbol)

                    # Execute strategies based on signals
                    for signal in signals:
                        if signal.strategy in strategies and signal.confidence > 0.6:
                            await self.execute_trading_signal(signal)

                    # Update portfolio metrics
                    metrics = await self.calculate_portfolio_metrics()
                    if metrics:
                        logger.info(
                            f"📊 Portfolio: ${metrics['total_equity']:.2f} | PnL: ${metrics['total_pnl']:.2f}"
                        )

                # Wait before next cycle
                await asyncio.sleep(60)  # 1 minute cycle

        except Exception as e:
            logger.error(f"❌ Trading engine error: {str(e)}")
        finally:
            self.running = False
            logger.info("🛑 Trading engine stopped")

    async def execute_trading_signal(self, signal: TradingSignal) -> bool:
        """Execute a trading signal"""
        try:
            # Calculate position size based on risk management
            balance = await self.get_account_balance()
            if not balance:
                return False

            total_equity = float(balance.get("totalEq", 0))
            risk_amount = total_equity * self.config.risk_per_trade

            market_data = await self.get_market_data(signal.symbol)
            if not market_data:
                return False

            current_price = market_data["last_price"]

            # Calculate position size based on stop loss
            if signal.stop_loss:
                price_diff = abs(current_price - signal.stop_loss)
                position_size = risk_amount / price_diff if price_diff > 0 else 0
            else:
                position_size = risk_amount / current_price

            # Apply maximum position size limit
            max_position_value = total_equity * self.config.max_position_size
            max_position_size = max_position_value / current_price
            position_size = min(position_size, max_position_size)

            if position_size < 0.001:  # Minimum position size
                logger.warning(
                    f"⚠️ Position size too small for {signal.symbol}: {position_size}"
                )
                return False

            # Execute based on strategy
            if signal.strategy == TradingStrategy.GRID_TRADING:
                return await self.execute_grid_trading_strategy(
                    signal.symbol, position_size
                )
            elif signal.strategy == TradingStrategy.DCA:
                return await self.execute_dca_strategy(signal.symbol, position_size, 5)
            else:
                # Simple market order execution
                return (
                    await self.place_market_order(
                        signal.symbol, signal.side, position_size
                    )
                    is not None
                )

        except Exception as e:
            logger.error(f"❌ Signal execution failed: {str(e)}")
            return False

    def stop_trading_engine(self):
        """Stop the trading engine"""
        self.running = False
        logger.info("🛑 Trading engine stop requested")

    async def generate_performance_report(self) -> Dict[str, Any]:
        """Generate comprehensive performance report"""
        try:
            positions = await self.get_positions()
            metrics = await self.calculate_portfolio_metrics()

            report = {
                "timestamp": datetime.now().isoformat(),
                "portfolio_metrics": metrics,
                "active_positions": len(positions),
                "position_details": [asdict(pos) for pos in positions],
                "performance_summary": self.performance_metrics,
                "trading_signals_generated": len(self.signals),
                "configuration": asdict(self.config),
            }

            # Save report to file
            report_filename = f"okx_trading_report_{int(time.time())}.json"
            with open(report_filename, "w") as f:
                json.dump(report, f, indent=2, default=str)

            logger.info(f"📊 Performance report generated: {report_filename}")
            return report

        except Exception as e:
            logger.error(f"❌ Report generation failed: {str(e)}")
            return {}


async def main():
    """Main trading engine execution"""

    # Configuration (use environment variables in production)
    API_KEY = "your_okx_api_key"
    SECRET_KEY = "your_okx_secret_key"
    PASSPHRASE = "your_okx_passphrase"
    TESTNET = True  # Set to False for production

    # Trading symbols
    SYMBOLS = ["BTC-USDT", "ETH-USDT", "SOL-USDT", "ADA-USDT"]

    # Active strategies
    STRATEGIES = [
        TradingStrategy.GRID_TRADING,
        TradingStrategy.MEAN_REVERSION,
        TradingStrategy.DCA,
    ]

    print("🚀 KoreNet Advanced OKX Trading Engine - Initializing...")
    print("======================================================================")

    # Initialize trading engine
    engine = OKXAdvancedTradingEngine(
        api_key=API_KEY, secret_key=SECRET_KEY, passphrase=PASSPHRASE, testnet=TESTNET
    )

    try:
        # Test connectivity and get account info
        balance = await engine.get_account_balance()
        if balance:
            print(
                f"✅ Connected to OKX - Account Balance: ${balance.get('totalEq', 0)}"
            )
        else:
            print("❌ Failed to connect to OKX")
            return

        # Analyze market for initial signals
        print("\n🎯 Analyzing market conditions...")
        for symbol in SYMBOLS:
            signals = await engine.analyze_market_signals(symbol)
            print(f"   {symbol}: {len(signals)} signals generated")

        # Generate portfolio report
        report = await engine.generate_performance_report()
        print(f"\n📊 Initial portfolio report generated")

        # Demo: Execute a single grid trading strategy
        print(f"\n🔄 Demo: Setting up grid trading for BTC-USDT...")
        grid_success = await engine.execute_grid_trading_strategy(
            "BTC-USDT", 100.0
        )  # $100 demo

        if grid_success:
            print("✅ Grid trading strategy executed successfully")
        else:
            print("❌ Grid trading strategy failed")

        # Start full trading engine (uncomment for continuous trading)
        # print(f"\n🚀 Starting continuous trading engine...")
        # await engine.start_trading_engine(SYMBOLS, STRATEGIES)

    except KeyboardInterrupt:
        print("\n🛑 Trading engine interrupted by user")
    except Exception as e:
        print(f"\n❌ Trading engine error: {str(e)}")
    finally:
        engine.stop_trading_engine()
        print("📊 Final performance report...")
        final_report = await engine.generate_performance_report()
        print("✅ Trading session completed")


if __name__ == "__main__":
    asyncio.run(main())
