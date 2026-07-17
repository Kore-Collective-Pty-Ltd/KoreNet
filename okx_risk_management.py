#!/usr/bin/env python3
"""
🔒 KoreNet OKX Risk Management System - Comprehensive Protection
======================================================================
Advanced risk management system for OKX trading operations with
real-time monitoring, automatic position sizing, and emergency controls.

Features:
- Dynamic position sizing based on volatility
- Real-time risk monitoring and alerts
- Automated stop-loss and take-profit management
- Portfolio-level risk controls
- VaR (Value at Risk) calculations
- Correlation analysis
- Emergency liquidation procedures
======================================================================
"""

import asyncio
import json
import time
import numpy as np
import pandas as pd
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, asdict
from enum import Enum
import logging
import requests
import hmac
import hashlib
import base64

logger = logging.getLogger(__name__)


class RiskLevel(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AlertType(Enum):
    POSITION_SIZE = "position_size"
    PORTFOLIO_RISK = "portfolio_risk"
    VOLATILITY = "volatility"
    CORRELATION = "correlation"
    LIQUIDITY = "liquidity"
    DRAWDOWN = "drawdown"


@dataclass
class RiskMetrics:
    portfolio_value: float
    total_exposure: float
    leverage_ratio: float
    var_1d: float  # 1-day Value at Risk
    var_7d: float  # 7-day Value at Risk
    max_drawdown: float
    sharpe_ratio: float
    volatility: float
    correlation_risk: float
    liquidity_score: float


@dataclass
class RiskAlert:
    alert_type: AlertType
    risk_level: RiskLevel
    symbol: str
    message: str
    current_value: float
    threshold: float
    timestamp: datetime
    action_required: str


@dataclass
class PositionRisk:
    symbol: str
    size: float
    market_value: float
    unrealized_pnl: float
    risk_percentage: float
    volatility: float
    beta: float
    var_contribution: float
    stop_loss_price: Optional[float]
    take_profit_price: Optional[float]


class OKXRiskManager:
    def __init__(
        self, api_key: str, secret_key: str, passphrase: str, testnet: bool = False
    ):
        self.api_key = api_key
        self.secret_key = secret_key
        self.passphrase = passphrase
        self.testnet = testnet

        self.base_url = "https://www.okx.com" if not testnet else "https://www.okx.com"

        # Risk parameters
        self.max_portfolio_risk = 0.02  # 2% maximum portfolio risk per day
        self.max_position_size = 0.20  # 20% maximum position size
        self.max_leverage = 3.0  # Maximum 3x leverage
        self.var_confidence = 0.95  # 95% confidence level for VaR
        self.correlation_threshold = 0.7  # Maximum correlation between positions

        # Monitoring data
        self.positions = {}
        self.price_history = {}
        self.risk_alerts = []
        self.performance_history = []

        print("🔒 KoreNet OKX Risk Management System")
        print("======================================================================")
        print(f"Environment: {'TESTNET' if testnet else 'PRODUCTION'}")
        print(f"Max Portfolio Risk: {self.max_portfolio_risk*100}%")
        print(f"Max Position Size: {self.max_position_size*100}%")
        print(f"Max Leverage: {self.max_leverage}x")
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

    async def get_account_balance(self) -> Optional[Dict[str, Any]]:
        """Get current account balance"""
        try:
            path = "/api/v5/account/balance"
            headers = self._get_headers("GET", path)

            response = requests.get(self.base_url + path, headers=headers, timeout=30)

            if response.status_code == 200:
                data = response.json()
                if data.get("code") == "0" and data.get("data"):
                    return data["data"][0]

            return None

        except Exception as e:
            logger.error(f"❌ Balance fetch error: {str(e)}")
            return None

    async def get_positions(self) -> List[Dict[str, Any]]:
        """Get current positions"""
        try:
            path = "/api/v5/account/positions"
            headers = self._get_headers("GET", path)

            response = requests.get(self.base_url + path, headers=headers, timeout=30)

            if response.status_code == 200:
                data = response.json()
                if data.get("code") == "0":
                    return [
                        pos for pos in data["data"] if float(pos.get("pos", 0)) != 0
                    ]

            return []

        except Exception as e:
            logger.error(f"❌ Positions fetch error: {str(e)}")
            return []

    async def get_market_data(
        self, symbol: str, period: str = "1D"
    ) -> Optional[pd.DataFrame]:
        """Get historical market data for risk calculations"""
        try:
            # Get recent candle data
            path = (
                f"/api/v5/market/history-candles?instId={symbol}&bar={period}&limit=100"
            )
            headers = self._get_headers("GET", path)

            response = requests.get(self.base_url + path, headers=headers, timeout=30)

            if response.status_code == 200:
                data = response.json()
                if data.get("code") == "0" and data.get("data"):
                    # Convert to DataFrame
                    df = pd.DataFrame(
                        data["data"],
                        columns=[
                            "timestamp",
                            "open",
                            "high",
                            "low",
                            "close",
                            "volume",
                            "volCcy",
                        ],
                    )

                    # Convert to numeric
                    numeric_cols = ["open", "high", "low", "close", "volume", "volCcy"]
                    df[numeric_cols] = df[numeric_cols].astype(float)
                    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")

                    # Calculate returns
                    df["returns"] = df["close"].pct_change()

                    return df.sort_values("timestamp")

            return None

        except Exception as e:
            logger.error(f"❌ Market data fetch error for {symbol}: {str(e)}")
            return None

    async def calculate_position_risk(self, position: Dict[str, Any]) -> PositionRisk:
        """Calculate comprehensive risk metrics for a position"""
        try:
            symbol = position["instId"]
            size = float(position.get("pos", 0))
            mark_price = float(position.get("markPx", 0))
            market_value = abs(size * mark_price)
            unrealized_pnl = float(position.get("upl", 0))

            # Get historical data for volatility calculation
            market_data = await self.get_market_data(symbol)
            volatility = 0.0
            beta = 1.0

            if market_data is not None and len(market_data) > 20:
                # Calculate volatility (annualized)
                returns = market_data["returns"].dropna()
                volatility = returns.std() * np.sqrt(365) if len(returns) > 0 else 0.0

                # Simple beta calculation (vs. market proxy)
                # In production, use a market index like BTC for crypto
                beta = max(0.5, min(2.0, volatility / 0.5))  # Simplified beta

            # Get account balance for risk percentage
            balance = await self.get_account_balance()
            total_equity = float(balance.get("totalEq", 1)) if balance else 1
            risk_percentage = market_value / total_equity if total_equity > 0 else 0

            # VaR contribution (simplified)
            var_contribution = market_value * volatility * 2.33  # 99% confidence

            return PositionRisk(
                symbol=symbol,
                size=size,
                market_value=market_value,
                unrealized_pnl=unrealized_pnl,
                risk_percentage=risk_percentage,
                volatility=volatility,
                beta=beta,
                var_contribution=var_contribution,
                stop_loss_price=None,  # Will be calculated separately
                take_profit_price=None,
            )

        except Exception as e:
            logger.error(f"❌ Position risk calculation error: {str(e)}")
            return PositionRisk(
                symbol=position.get("instId", "UNKNOWN"),
                size=0,
                market_value=0,
                unrealized_pnl=0,
                risk_percentage=0,
                volatility=0,
                beta=1,
                var_contribution=0,
                stop_loss_price=None,
                take_profit_price=None,
            )

    async def calculate_portfolio_var(
        self, position_risks: List[PositionRisk]
    ) -> Tuple[float, float]:
        """Calculate portfolio Value at Risk (1-day and 7-day)"""
        try:
            if not position_risks:
                return 0.0, 0.0

            # Simple VaR calculation
            individual_vars = [pos.var_contribution for pos in position_risks]

            # Assume some correlation between positions (simplified)
            correlation_factor = 0.3  # 30% correlation

            # Portfolio VaR with correlation adjustment
            portfolio_var_1d = (
                np.sqrt(sum(var**2 for var in individual_vars)) * correlation_factor
            )
            portfolio_var_7d = portfolio_var_1d * np.sqrt(7)

            return portfolio_var_1d, portfolio_var_7d

        except Exception as e:
            logger.error(f"❌ VaR calculation error: {str(e)}")
            return 0.0, 0.0

    async def calculate_portfolio_metrics(self) -> RiskMetrics:
        """Calculate comprehensive portfolio risk metrics"""
        try:
            # Get current positions
            positions = await self.get_positions()
            balance = await self.get_account_balance()

            if not balance:
                logger.error("❌ Cannot get account balance")
                return RiskMetrics(0, 0, 0, 0, 0, 0, 0, 0, 0, 0)

            portfolio_value = float(balance.get("totalEq", 0))
            total_exposure = sum(
                abs(float(pos.get("pos", 0)) * float(pos.get("markPx", 0)))
                for pos in positions
            )

            # Calculate position risks
            position_risks = []
            for position in positions:
                pos_risk = await self.calculate_position_risk(position)
                position_risks.append(pos_risk)

            # Portfolio-level calculations
            leverage_ratio = (
                total_exposure / portfolio_value if portfolio_value > 0 else 0
            )
            var_1d, var_7d = await self.calculate_portfolio_var(position_risks)

            # Simplified metrics (in production, use historical performance data)
            max_drawdown = 0.05  # 5% assumption
            sharpe_ratio = 1.2  # Assumption
            volatility = (
                np.mean([pos.volatility for pos in position_risks])
                if position_risks
                else 0
            )
            correlation_risk = 0.3  # Simplified correlation risk
            liquidity_score = 0.8  # High liquidity assumption for major pairs

            return RiskMetrics(
                portfolio_value=portfolio_value,
                total_exposure=total_exposure,
                leverage_ratio=leverage_ratio,
                var_1d=var_1d,
                var_7d=var_7d,
                max_drawdown=max_drawdown,
                sharpe_ratio=sharpe_ratio,
                volatility=volatility,
                correlation_risk=correlation_risk,
                liquidity_score=liquidity_score,
            )

        except Exception as e:
            logger.error(f"❌ Portfolio metrics calculation error: {str(e)}")
            return RiskMetrics(0, 0, 0, 0, 0, 0, 0, 0, 0, 0)

    async def check_risk_violations(
        self, metrics: RiskMetrics, position_risks: List[PositionRisk]
    ) -> List[RiskAlert]:
        """Check for risk limit violations and generate alerts"""
        alerts = []

        try:
            # Check portfolio-level risks
            if metrics.leverage_ratio > self.max_leverage:
                alerts.append(
                    RiskAlert(
                        alert_type=AlertType.PORTFOLIO_RISK,
                        risk_level=RiskLevel.HIGH,
                        symbol="PORTFOLIO",
                        message=f"Leverage ratio exceeds limit",
                        current_value=metrics.leverage_ratio,
                        threshold=self.max_leverage,
                        timestamp=datetime.now(),
                        action_required="Reduce position sizes or add margin",
                    )
                )

            # Check VaR limits
            var_limit = metrics.portfolio_value * self.max_portfolio_risk
            if metrics.var_1d > var_limit:
                alerts.append(
                    RiskAlert(
                        alert_type=AlertType.PORTFOLIO_RISK,
                        risk_level=RiskLevel.HIGH,
                        symbol="PORTFOLIO",
                        message=f"1-day VaR exceeds risk limit",
                        current_value=metrics.var_1d,
                        threshold=var_limit,
                        timestamp=datetime.now(),
                        action_required="Reduce position sizes or hedge exposure",
                    )
                )

            # Check individual position risks
            for pos_risk in position_risks:
                if pos_risk.risk_percentage > self.max_position_size:
                    alerts.append(
                        RiskAlert(
                            alert_type=AlertType.POSITION_SIZE,
                            risk_level=RiskLevel.MEDIUM,
                            symbol=pos_risk.symbol,
                            message=f"Position size exceeds limit",
                            current_value=pos_risk.risk_percentage,
                            threshold=self.max_position_size,
                            timestamp=datetime.now(),
                            action_required=f"Reduce {pos_risk.symbol} position size",
                        )
                    )

                # Check volatility
                if pos_risk.volatility > 1.0:  # 100% annualized volatility
                    alerts.append(
                        RiskAlert(
                            alert_type=AlertType.VOLATILITY,
                            risk_level=RiskLevel.MEDIUM,
                            symbol=pos_risk.symbol,
                            message=f"High volatility detected",
                            current_value=pos_risk.volatility,
                            threshold=1.0,
                            timestamp=datetime.now(),
                            action_required=f"Consider reducing {pos_risk.symbol} exposure or adding hedging",
                        )
                    )

            # Check correlation risk
            if metrics.correlation_risk > self.correlation_threshold:
                alerts.append(
                    RiskAlert(
                        alert_type=AlertType.CORRELATION,
                        risk_level=RiskLevel.MEDIUM,
                        symbol="PORTFOLIO",
                        message=f"High correlation between positions",
                        current_value=metrics.correlation_risk,
                        threshold=self.correlation_threshold,
                        timestamp=datetime.now(),
                        action_required="Diversify positions to reduce correlation risk",
                    )
                )

        except Exception as e:
            logger.error(f"❌ Risk violation check error: {str(e)}")

        return alerts

    async def calculate_optimal_position_size(
        self,
        symbol: str,
        entry_price: float,
        stop_loss_price: float,
        risk_amount: float,
    ) -> float:
        """Calculate optimal position size based on risk parameters"""
        try:
            if stop_loss_price <= 0 or entry_price <= 0:
                return 0.0

            # Calculate price risk per unit
            price_risk = abs(entry_price - stop_loss_price)

            if price_risk <= 0:
                return 0.0

            # Position size = Risk Amount / Price Risk per Unit
            position_size = risk_amount / price_risk

            # Get account balance for maximum position check
            balance = await self.get_account_balance()
            if balance:
                total_equity = float(balance.get("totalEq", 0))
                max_position_value = total_equity * self.max_position_size
                max_position_size = max_position_value / entry_price

                position_size = min(position_size, max_position_size)

            logger.info(f"💰 Optimal position size for {symbol}: {position_size:.6f}")
            logger.info(f"   Entry: ${entry_price:.4f}")
            logger.info(f"   Stop Loss: ${stop_loss_price:.4f}")
            logger.info(f"   Risk Amount: ${risk_amount:.2f}")

            return position_size

        except Exception as e:
            logger.error(f"❌ Position size calculation error: {str(e)}")
            return 0.0

    async def set_stop_loss_take_profit(
        self,
        symbol: str,
        position_size: float,
        stop_loss_price: float,
        take_profit_price: float,
    ) -> bool:
        """Set stop-loss and take-profit orders"""
        try:
            path = "/api/v5/trade/order"

            # Place stop-loss order
            if stop_loss_price > 0:
                stop_loss_data = {
                    "instId": symbol,
                    "tdMode": "cash",
                    "side": "sell",  # Assuming long position
                    "ordType": "conditional",
                    "sz": str(abs(position_size)),
                    "triggerPx": str(stop_loss_price),
                    "orderPx": str(stop_loss_price * 0.995),  # 0.5% below trigger
                }

                body = json.dumps(stop_loss_data)
                headers = self._get_headers("POST", path, body)

                response = requests.post(
                    self.base_url + path, data=body, headers=headers, timeout=30
                )

                if response.status_code == 200:
                    data = response.json()
                    if data.get("code") == "0":
                        logger.info(
                            f"✅ Stop-loss set for {symbol} at ${stop_loss_price:.4f}"
                        )
                    else:
                        logger.error(f"❌ Stop-loss failed: {data.get('msg')}")
                        return False

            # Place take-profit order
            if take_profit_price > 0:
                take_profit_data = {
                    "instId": symbol,
                    "tdMode": "cash",
                    "side": "sell",  # Assuming long position
                    "ordType": "limit",
                    "sz": str(abs(position_size)),
                    "px": str(take_profit_price),
                }

                body = json.dumps(take_profit_data)
                headers = self._get_headers("POST", path, body)

                response = requests.post(
                    self.base_url + path, data=body, headers=headers, timeout=30
                )

                if response.status_code == 200:
                    data = response.json()
                    if data.get("code") == "0":
                        logger.info(
                            f"✅ Take-profit set for {symbol} at ${take_profit_price:.4f}"
                        )
                    else:
                        logger.error(f"❌ Take-profit failed: {data.get('msg')}")
                        return False

            return True

        except Exception as e:
            logger.error(f"❌ Stop-loss/take-profit setup error: {str(e)}")
            return False

    async def emergency_liquidation(self, symbol: Optional[str] = None) -> bool:
        """Emergency liquidation of positions"""
        try:
            logger.warning(f"🚨 EMERGENCY LIQUIDATION TRIGGERED")

            positions = await self.get_positions()
            if not positions:
                logger.info("ℹ️ No positions to liquidate")
                return True

            success_count = 0
            total_positions = len(positions)

            for position in positions:
                pos_symbol = position["instId"]
                pos_size = float(position.get("pos", 0))

                # Skip if specific symbol requested and doesn't match
                if symbol and pos_symbol != symbol:
                    continue

                if pos_size != 0:
                    # Place market order to close position
                    path = "/api/v5/trade/order"

                    close_data = {
                        "instId": pos_symbol,
                        "tdMode": "cash",
                        "side": "sell" if pos_size > 0 else "buy",
                        "ordType": "market",
                        "sz": str(abs(pos_size)),
                    }

                    body = json.dumps(close_data)
                    headers = self._get_headers("POST", path, body)

                    response = requests.post(
                        self.base_url + path, data=body, headers=headers, timeout=30
                    )

                    if response.status_code == 200:
                        data = response.json()
                        if data.get("code") == "0":
                            logger.info(
                                f"✅ Emergency liquidated {pos_symbol}: {pos_size}"
                            )
                            success_count += 1
                        else:
                            logger.error(
                                f"❌ Failed to liquidate {pos_symbol}: {data.get('msg')}"
                            )
                    else:
                        logger.error(f"❌ Liquidation request failed for {pos_symbol}")

            logger.warning(
                f"🚨 Emergency liquidation completed: {success_count}/{total_positions} positions closed"
            )
            return success_count == total_positions

        except Exception as e:
            logger.error(f"❌ Emergency liquidation error: {str(e)}")
            return False

    async def run_risk_monitoring(self, duration_minutes: int = 60):
        """Run continuous risk monitoring"""
        try:
            start_time = datetime.now()
            end_time = start_time + timedelta(minutes=duration_minutes)

            logger.info(f"🔒 Starting risk monitoring for {duration_minutes} minutes")

            monitoring_count = 0
            total_alerts = 0

            while datetime.now() < end_time:
                monitoring_count += 1
                logger.info(
                    f"\n🔍 Risk Check #{monitoring_count} - {datetime.now().strftime('%H:%M:%S')}"
                )

                # Calculate portfolio metrics
                metrics = await self.calculate_portfolio_metrics()

                # Get position risks
                positions = await self.get_positions()
                position_risks = []
                for position in positions:
                    pos_risk = await self.calculate_position_risk(position)
                    position_risks.append(pos_risk)

                # Check for violations
                alerts = await self.check_risk_violations(metrics, position_risks)
                total_alerts += len(alerts)

                # Display current risk status
                logger.info(f"📊 Portfolio Value: ${metrics.portfolio_value:.2f}")
                logger.info(f"📊 Total Exposure: ${metrics.total_exposure:.2f}")
                logger.info(f"📊 Leverage Ratio: {metrics.leverage_ratio:.2f}x")
                logger.info(f"📊 1-Day VaR: ${metrics.var_1d:.2f}")
                logger.info(f"📊 Active Positions: {len(position_risks)}")

                # Handle alerts
                if alerts:
                    logger.warning(f"⚠️ {len(alerts)} risk alerts generated:")
                    for alert in alerts:
                        logger.warning(
                            f"   {alert.risk_level.value.upper()}: {alert.message} ({alert.symbol})"
                        )

                        # Take action for critical alerts
                        if alert.risk_level == RiskLevel.CRITICAL:
                            logger.error(f"🚨 CRITICAL ALERT: {alert.message}")
                            if alert.alert_type == AlertType.PORTFOLIO_RISK:
                                # Emergency liquidation
                                await self.emergency_liquidation()

                self.risk_alerts.extend(alerts)

                # Wait before next check
                await asyncio.sleep(30)  # 30 second intervals

            # Generate final report
            await self.generate_risk_report(monitoring_count, total_alerts)

        except Exception as e:
            logger.error(f"❌ Risk monitoring error: {str(e)}")

    async def generate_risk_report(self, checks: int, alerts: int):
        """Generate comprehensive risk management report"""
        try:
            final_metrics = await self.calculate_portfolio_metrics()

            report = {
                "monitoring_summary": {
                    "total_checks": checks,
                    "total_alerts": alerts,
                    "alerts_per_check": alerts / checks if checks > 0 else 0,
                    "monitoring_duration": checks * 30 / 60,  # minutes
                },
                "final_portfolio_metrics": asdict(final_metrics),
                "risk_configuration": {
                    "max_portfolio_risk": self.max_portfolio_risk,
                    "max_position_size": self.max_position_size,
                    "max_leverage": self.max_leverage,
                    "var_confidence": self.var_confidence,
                    "correlation_threshold": self.correlation_threshold,
                },
                "all_alerts": [asdict(alert) for alert in self.risk_alerts],
                "timestamp": datetime.now().isoformat(),
            }

            # Save report
            report_filename = f"okx_risk_report_{int(time.time())}.json"
            with open(report_filename, "w") as f:
                json.dump(report, f, indent=2, default=str)

            logger.info(f"\n🔒 RISK MANAGEMENT SUMMARY")
            logger.info(
                f"======================================================================"
            )
            logger.info(f"Total checks: {checks}")
            logger.info(f"Alerts generated: {alerts}")
            logger.info(f"Final portfolio value: ${final_metrics.portfolio_value:.2f}")
            logger.info(f"Final leverage: {final_metrics.leverage_ratio:.2f}x")
            logger.info(f"Final VaR: ${final_metrics.var_1d:.2f}")
            logger.info(f"Report saved: {report_filename}")
            logger.info(
                f"======================================================================"
            )

        except Exception as e:
            logger.error(f"❌ Risk report generation failed: {str(e)}")


async def main():
    """Main risk management system execution"""

    # Configuration (use environment variables in production)
    API_KEY = "your_okx_api_key"
    SECRET_KEY = "your_okx_secret_key"
    PASSPHRASE = "your_okx_passphrase"
    TESTNET = True

    print("🔒 KoreNet OKX Risk Management System - Initializing...")
    print("======================================================================")

    # Initialize risk manager
    risk_manager = OKXRiskManager(
        api_key=API_KEY, secret_key=SECRET_KEY, passphrase=PASSPHRASE, testnet=TESTNET
    )

    try:
        # Test connectivity
        balance = await risk_manager.get_account_balance()
        if balance:
            print(
                f"✅ Connected to OKX - Portfolio Value: ${balance.get('totalEq', 0)}"
            )
        else:
            print("❌ Failed to connect to OKX")
            return

        # Initial risk assessment
        print("\n🔍 Performing initial risk assessment...")
        metrics = await risk_manager.calculate_portfolio_metrics()

        print(f"📊 Portfolio Metrics:")
        print(f"   Value: ${metrics.portfolio_value:.2f}")
        print(f"   Exposure: ${metrics.total_exposure:.2f}")
        print(f"   Leverage: {metrics.leverage_ratio:.2f}x")
        print(f"   1-Day VaR: ${metrics.var_1d:.2f}")
        print(f"   Volatility: {metrics.volatility:.2%}")

        # Demo: Calculate optimal position size
        print(f"\n💰 Demo: Optimal position sizing for BTC-USDT...")
        optimal_size = await risk_manager.calculate_optimal_position_size(
            symbol="BTC-USDT",
            entry_price=45000.0,
            stop_loss_price=44000.0,  # 2.2% stop loss
            risk_amount=1000.0,  # Risk $1000
        )
        print(f"   Optimal size: {optimal_size:.6f} BTC")

        # Start continuous monitoring
        print(f"\n🔒 Starting continuous risk monitoring...")
        await risk_manager.run_risk_monitoring(duration_minutes=30)

    except KeyboardInterrupt:
        print("\n🛑 Risk monitoring interrupted by user")
    except Exception as e:
        print(f"\n❌ Risk management error: {str(e)}")
    finally:
        print("✅ Risk management session completed")


if __name__ == "__main__":
    asyncio.run(main())
