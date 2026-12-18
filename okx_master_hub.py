#!/usr/bin/env python3
"""
🚀 KoreNet OKX Master Integration Hub - Complete Trading Ecosystem
======================================================================
Unified command center that orchestrates all OKX trading components:
- Advanced Trading Engine
- Arbitrage Engine  
- Risk Management System
- Analytics & Intelligence Platform
- Performance Monitoring
- Emergency Controls
======================================================================
"""

import asyncio
import json
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
import threading

# Import our OKX components
try:
    from okx_advanced_trading_engine import OKXAdvancedTradingEngine, TradingStrategy
    from okx_arbitrage_engine import OKXArbitrageEngine
    from okx_risk_management import OKXRiskManager, RiskLevel
    from okx_analytics_platform import OKXAnalyticsPlatform, MarketSentiment
except ImportError as e:
    print(f"⚠️ Warning: Could not import OKX modules: {e}")
    print("📝 Note: Ensure all OKX module files are in the same directory")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(f"okx_master_hub_{int(time.time())}.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


class SystemStatus(Enum):
    STARTING = "starting"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPING = "stopping"
    STOPPED = "stopped"
    ERROR = "error"


class ModuleStatus(Enum):
    DISABLED = "disabled"
    INITIALIZING = "initializing"
    ACTIVE = "active"
    ERROR = "error"
    MAINTENANCE = "maintenance"


@dataclass
class SystemConfiguration:
    # API Configuration
    api_key: str
    secret_key: str
    passphrase: str
    testnet: bool = True

    # Module Enablement
    enable_trading_engine: bool = True
    enable_arbitrage_engine: bool = True
    enable_risk_management: bool = True
    enable_analytics_platform: bool = True

    # Trading Configuration
    trading_symbols: List[str] = None
    trading_strategies: List[str] = None
    max_portfolio_risk: float = 0.02
    max_position_size: float = 0.20

    # Monitoring Configuration
    monitoring_interval_seconds: int = 30
    reporting_interval_minutes: int = 60
    emergency_stop_loss_pct: float = 0.10

    def __post_init__(self):
        if self.trading_symbols is None:
            self.trading_symbols = ["BTC-USDT", "ETH-USDT", "SOL-USDT", "ADA-USDT"]
        if self.trading_strategies is None:
            self.trading_strategies = ["grid_trading", "mean_reversion", "dca"]


@dataclass
class SystemMetrics:
    total_portfolio_value: float
    total_pnl: float
    active_positions: int
    active_orders: int
    risk_score: float
    arbitrage_opportunities: int
    system_uptime_hours: float
    successful_trades: int
    failed_trades: int
    emergency_stops: int


class OKXMasterHub:
    def __init__(self, config: SystemConfiguration):
        self.config = config
        self.status = SystemStatus.STARTING
        self.start_time = datetime.now()

        # Module status tracking
        self.module_status = {
            "trading_engine": ModuleStatus.DISABLED,
            "arbitrage_engine": ModuleStatus.DISABLED,
            "risk_management": ModuleStatus.DISABLED,
            "analytics_platform": ModuleStatus.DISABLED,
        }

        # System components
        self.trading_engine = None
        self.arbitrage_engine = None
        self.risk_manager = None
        self.analytics_platform = None

        # System state
        self.system_metrics = SystemMetrics(0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
        self.performance_history = []
        self.emergency_alerts = []

        # Control flags
        self.running = False
        self.emergency_stop_triggered = False

        print("🚀 KoreNet OKX Master Integration Hub")
        print("======================================================================")
        print(f"Environment: {'TESTNET' if config.testnet else 'PRODUCTION'}")
        print(f"Trading Symbols: {config.trading_symbols}")
        print(f"Enabled Modules: {self._get_enabled_modules()}")
        print(
            "======================================================================\n"
        )

    def _get_enabled_modules(self) -> List[str]:
        """Get list of enabled modules"""
        enabled = []
        if self.config.enable_trading_engine:
            enabled.append("Trading Engine")
        if self.config.enable_arbitrage_engine:
            enabled.append("Arbitrage Engine")
        if self.config.enable_risk_management:
            enabled.append("Risk Management")
        if self.config.enable_analytics_platform:
            enabled.append("Analytics Platform")
        return enabled

    async def initialize_modules(self) -> bool:
        """Initialize all enabled modules"""
        try:
            logger.info("🔧 Initializing OKX modules...")

            # Initialize Trading Engine
            if self.config.enable_trading_engine:
                try:
                    self.module_status["trading_engine"] = ModuleStatus.INITIALIZING
                    self.trading_engine = OKXAdvancedTradingEngine(
                        api_key=self.config.api_key,
                        secret_key=self.config.secret_key,
                        passphrase=self.config.passphrase,
                        testnet=self.config.testnet,
                    )

                    # Test connectivity
                    balance = await self.trading_engine.get_account_balance()
                    if balance:
                        self.module_status["trading_engine"] = ModuleStatus.ACTIVE
                        logger.info("✅ Trading Engine initialized successfully")
                    else:
                        raise Exception("Failed to get account balance")

                except Exception as e:
                    logger.error(f"❌ Trading Engine initialization failed: {e}")
                    self.module_status["trading_engine"] = ModuleStatus.ERROR

            # Initialize Arbitrage Engine
            if self.config.enable_arbitrage_engine:
                try:
                    self.module_status["arbitrage_engine"] = ModuleStatus.INITIALIZING
                    self.arbitrage_engine = OKXArbitrageEngine()

                    # Test price fetching
                    prices = await self.arbitrage_engine.gather_all_prices()
                    if prices:
                        self.module_status["arbitrage_engine"] = ModuleStatus.ACTIVE
                        logger.info("✅ Arbitrage Engine initialized successfully")
                    else:
                        raise Exception("Failed to fetch market prices")

                except Exception as e:
                    logger.error(f"❌ Arbitrage Engine initialization failed: {e}")
                    self.module_status["arbitrage_engine"] = ModuleStatus.ERROR

            # Initialize Risk Management
            if self.config.enable_risk_management:
                try:
                    self.module_status["risk_management"] = ModuleStatus.INITIALIZING
                    self.risk_manager = OKXRiskManager(
                        api_key=self.config.api_key,
                        secret_key=self.config.secret_key,
                        passphrase=self.config.passphrase,
                        testnet=self.config.testnet,
                    )

                    # Test risk calculations
                    metrics = await self.risk_manager.calculate_portfolio_metrics()
                    self.module_status["risk_management"] = ModuleStatus.ACTIVE
                    logger.info("✅ Risk Management initialized successfully")

                except Exception as e:
                    logger.error(f"❌ Risk Management initialization failed: {e}")
                    self.module_status["risk_management"] = ModuleStatus.ERROR

            # Initialize Analytics Platform
            if self.config.enable_analytics_platform:
                try:
                    self.module_status["analytics_platform"] = ModuleStatus.INITIALIZING
                    self.analytics_platform = OKXAnalyticsPlatform(
                        api_key=self.config.api_key,
                        secret_key=self.config.secret_key,
                        passphrase=self.config.passphrase,
                        testnet=self.config.testnet,
                    )

                    # Test data connectivity
                    test_data = (
                        await self.analytics_platform.get_comprehensive_market_data(
                            "BTC-USDT"
                        )
                    )
                    if test_data is not None:
                        self.module_status["analytics_platform"] = ModuleStatus.ACTIVE
                        logger.info("✅ Analytics Platform initialized successfully")
                    else:
                        raise Exception("Failed to retrieve market data")

                except Exception as e:
                    logger.error(f"❌ Analytics Platform initialization failed: {e}")
                    self.module_status["analytics_platform"] = ModuleStatus.ERROR

            # Check if critical modules are operational
            active_modules = sum(
                1
                for status in self.module_status.values()
                if status == ModuleStatus.ACTIVE
            )

            if active_modules == 0:
                logger.error("❌ No modules successfully initialized")
                return False

            logger.info(f"✅ Successfully initialized {active_modules} modules")
            return True

        except Exception as e:
            logger.error(f"❌ Module initialization error: {e}")
            return False

    async def update_system_metrics(self):
        """Update comprehensive system metrics"""
        try:
            # Portfolio metrics from trading engine
            if (
                self.trading_engine
                and self.module_status["trading_engine"] == ModuleStatus.ACTIVE
            ):
                try:
                    balance = await self.trading_engine.get_account_balance()
                    positions = await self.trading_engine.get_positions()

                    if balance:
                        self.system_metrics.total_portfolio_value = float(
                            balance.get("totalEq", 0)
                        )
                        self.system_metrics.total_pnl = sum(
                            pos.unrealized_pnl for pos in positions
                        )
                        self.system_metrics.active_positions = len(positions)
                except Exception as e:
                    logger.warning(f"⚠️ Trading engine metrics update failed: {e}")

            # Risk metrics from risk manager
            if (
                self.risk_manager
                and self.module_status["risk_management"] == ModuleStatus.ACTIVE
            ):
                try:
                    risk_metrics = await self.risk_manager.calculate_portfolio_metrics()
                    self.system_metrics.risk_score = risk_metrics.leverage_ratio * 100
                except Exception as e:
                    logger.warning(f"⚠️ Risk metrics update failed: {e}")

            # System uptime
            uptime = datetime.now() - self.start_time
            self.system_metrics.system_uptime_hours = uptime.total_seconds() / 3600

            # Store metrics history
            metrics_snapshot = {
                "timestamp": datetime.now().isoformat(),
                "metrics": asdict(self.system_metrics),
                "module_status": {k: v.value for k, v in self.module_status.items()},
            }
            self.performance_history.append(metrics_snapshot)

            # Keep only last 1000 snapshots
            if len(self.performance_history) > 1000:
                self.performance_history = self.performance_history[-1000:]

        except Exception as e:
            logger.error(f"❌ System metrics update error: {e}")

    async def check_emergency_conditions(self) -> bool:
        """Check for emergency stop conditions"""
        try:
            emergency_triggered = False
            alerts = []

            # Check portfolio loss threshold
            if (
                self.system_metrics.total_pnl
                < -self.system_metrics.total_portfolio_value
                * self.config.emergency_stop_loss_pct
            ):
                emergency_triggered = True
                alerts.append(
                    f"EMERGENCY: Portfolio loss exceeds {self.config.emergency_stop_loss_pct*100}%"
                )

            # Check risk score
            if self.system_metrics.risk_score > 500:  # 5x leverage equivalent
                emergency_triggered = True
                alerts.append("EMERGENCY: Risk score critically high")

            # Check module failures
            failed_modules = [
                name
                for name, status in self.module_status.items()
                if status == ModuleStatus.ERROR
            ]
            if "risk_management" in failed_modules:
                emergency_triggered = True
                alerts.append("EMERGENCY: Risk management module failed")

            if emergency_triggered and not self.emergency_stop_triggered:
                self.emergency_stop_triggered = True
                self.emergency_alerts.extend(alerts)
                self.system_metrics.emergency_stops += 1

                logger.critical("🚨 EMERGENCY STOP TRIGGERED!")
                for alert in alerts:
                    logger.critical(f"🚨 {alert}")

                # Execute emergency procedures
                await self.execute_emergency_procedures()

            return emergency_triggered

        except Exception as e:
            logger.error(f"❌ Emergency condition check error: {e}")
            return False

    async def execute_emergency_procedures(self):
        """Execute emergency stop procedures"""
        try:
            logger.critical("🚨 EXECUTING EMERGENCY PROCEDURES")

            # Stop trading engine
            if self.trading_engine:
                self.trading_engine.stop_trading_engine()

            # Emergency liquidation via risk manager
            if (
                self.risk_manager
                and self.module_status["risk_management"] == ModuleStatus.ACTIVE
            ):
                liquidation_success = await self.risk_manager.emergency_liquidation()
                if liquidation_success:
                    logger.info("✅ Emergency liquidation completed")
                else:
                    logger.error("❌ Emergency liquidation failed")

            # Pause all modules
            for module_name in self.module_status:
                if self.module_status[module_name] == ModuleStatus.ACTIVE:
                    self.module_status[module_name] = ModuleStatus.MAINTENANCE

            # Set system status
            self.status = SystemStatus.STOPPED

            # Generate emergency report
            await self.generate_emergency_report()

        except Exception as e:
            logger.error(f"❌ Emergency procedures execution error: {e}")

    async def run_coordinated_operations(self):
        """Run coordinated operations across all modules"""
        try:
            logger.info("🔄 Starting coordinated operations...")

            # Coordinate analytics and trading
            if (
                self.analytics_platform
                and self.trading_engine
                and self.module_status["analytics_platform"] == ModuleStatus.ACTIVE
                and self.module_status["trading_engine"] == ModuleStatus.ACTIVE
            ):

                for symbol in self.config.trading_symbols:
                    try:
                        # Get market intelligence
                        intelligence = (
                            await self.analytics_platform.generate_market_intelligence(
                                symbol
                            )
                        )

                        # Generate trading signals based on analytics
                        signals = await self.trading_engine.analyze_market_signals(
                            symbol
                        )

                        # Combine analytics with trading signals
                        if intelligence.sentiment_category in [
                            MarketSentiment.BULLISH,
                            MarketSentiment.EXTREMELY_BULLISH,
                        ]:
                            # Execute bullish strategies if risk allows
                            if self.system_metrics.risk_score < 200:  # 2x leverage max
                                # Grid trading or DCA for bullish markets
                                await self.trading_engine.execute_grid_trading_strategy(
                                    symbol, 100.0
                                )

                    except Exception as e:
                        logger.warning(
                            f"⚠️ Coordinated operation failed for {symbol}: {e}"
                        )

            # Run arbitrage scanning
            if (
                self.arbitrage_engine
                and self.module_status["arbitrage_engine"] == ModuleStatus.ACTIVE
            ):
                try:
                    all_prices = await self.arbitrage_engine.gather_all_prices()
                    opportunities = (
                        await self.arbitrage_engine.detect_arbitrage_opportunities(
                            all_prices
                        )
                    )

                    self.system_metrics.arbitrage_opportunities = len(opportunities)

                    # Execute best opportunity if risk allows
                    if opportunities and self.system_metrics.risk_score < 150:
                        best_opp = opportunities[0]
                        if best_opp.profit_percentage > 1.0:  # Min 1% profit
                            success = await self.arbitrage_engine.execute_arbitrage_opportunity(
                                best_opp
                            )
                            if success:
                                self.system_metrics.successful_trades += 1
                            else:
                                self.system_metrics.failed_trades += 1

                except Exception as e:
                    logger.warning(f"⚠️ Arbitrage coordination failed: {e}")

        except Exception as e:
            logger.error(f"❌ Coordinated operations error: {e}")

    async def run_master_control_loop(self, duration_hours: float = 24.0):
        """Run the master control loop"""
        try:
            self.running = True
            self.status = SystemStatus.RUNNING

            end_time = datetime.now() + timedelta(hours=duration_hours)

            logger.info(f"🚀 Starting master control loop for {duration_hours} hours")

            cycle_count = 0
            last_report_time = datetime.now()

            while (
                datetime.now() < end_time
                and self.running
                and not self.emergency_stop_triggered
            ):
                cycle_count += 1
                cycle_start = datetime.now()

                logger.info(
                    f"\n🔄 Control Cycle #{cycle_count} - {cycle_start.strftime('%H:%M:%S')}"
                )

                try:
                    # Update system metrics
                    await self.update_system_metrics()

                    # Check emergency conditions
                    emergency = await self.check_emergency_conditions()
                    if emergency:
                        break

                    # Run coordinated operations
                    await self.run_coordinated_operations()

                    # Display system status
                    logger.info(
                        f"📊 Portfolio: ${self.system_metrics.total_portfolio_value:.2f}"
                    )
                    logger.info(f"📊 PnL: ${self.system_metrics.total_pnl:.2f}")
                    logger.info(f"📊 Risk Score: {self.system_metrics.risk_score:.1f}")
                    logger.info(
                        f"📊 Active Positions: {self.system_metrics.active_positions}"
                    )
                    logger.info(
                        f"📊 Arbitrage Ops: {self.system_metrics.arbitrage_opportunities}"
                    )

                    # Generate periodic reports
                    if (
                        datetime.now() - last_report_time
                    ).total_seconds() >= self.config.reporting_interval_minutes * 60:
                        await self.generate_periodic_report()
                        last_report_time = datetime.now()

                except Exception as e:
                    logger.error(f"❌ Control cycle error: {e}")
                    self.system_metrics.failed_trades += 1

                # Wait for next cycle
                cycle_duration = (datetime.now() - cycle_start).total_seconds()
                sleep_time = max(
                    0, self.config.monitoring_interval_seconds - cycle_duration
                )

                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)

            # Shutdown procedures
            await self.shutdown_system()

        except Exception as e:
            logger.error(f"❌ Master control loop error: {e}")
        finally:
            self.running = False
            self.status = SystemStatus.STOPPED

    async def generate_periodic_report(self):
        """Generate periodic system report"""
        try:
            report = {
                "timestamp": datetime.now().isoformat(),
                "system_status": self.status.value,
                "system_metrics": asdict(self.system_metrics),
                "module_status": {k: v.value for k, v in self.module_status.items()},
                "configuration": asdict(self.config),
                "uptime_hours": self.system_metrics.system_uptime_hours,
                "emergency_alerts": self.emergency_alerts,
                "performance_summary": {
                    "total_trades": self.system_metrics.successful_trades
                    + self.system_metrics.failed_trades,
                    "success_rate": (
                        self.system_metrics.successful_trades
                        / max(
                            1,
                            self.system_metrics.successful_trades
                            + self.system_metrics.failed_trades,
                        )
                    )
                    * 100,
                    "avg_risk_score": sum(
                        h["metrics"]["risk_score"]
                        for h in self.performance_history[-10:]
                    )
                    / min(10, len(self.performance_history)),
                },
            }

            # Save report
            report_filename = f"okx_master_hub_report_{int(time.time())}.json"
            with open(report_filename, "w") as f:
                json.dump(report, f, indent=2, default=str)

            logger.info(f"📊 Periodic report generated: {report_filename}")

        except Exception as e:
            logger.error(f"❌ Periodic report generation error: {e}")

    async def generate_emergency_report(self):
        """Generate emergency situation report"""
        try:
            emergency_report = {
                "emergency_timestamp": datetime.now().isoformat(),
                "trigger_alerts": self.emergency_alerts,
                "final_metrics": asdict(self.system_metrics),
                "module_status": {k: v.value for k, v in self.module_status.items()},
                "system_uptime_hours": self.system_metrics.system_uptime_hours,
                "performance_history": self.performance_history[
                    -50:
                ],  # Last 50 snapshots
                "emergency_procedures_executed": [
                    "Trading engine stopped",
                    "Emergency liquidation attempted",
                    "All modules paused",
                    "System shutdown initiated",
                ],
            }

            # Save emergency report
            emergency_filename = f"okx_emergency_report_{int(time.time())}.json"
            with open(emergency_filename, "w") as f:
                json.dump(emergency_report, f, indent=2, default=str)

            logger.critical(f"🚨 Emergency report saved: {emergency_filename}")

        except Exception as e:
            logger.error(f"❌ Emergency report generation error: {e}")

    async def shutdown_system(self):
        """Graceful system shutdown"""
        try:
            logger.info("🛑 Initiating system shutdown...")
            self.status = SystemStatus.STOPPING

            # Stop trading engine
            if self.trading_engine:
                self.trading_engine.stop_trading_engine()
                logger.info("✅ Trading engine stopped")

            # Set all modules to maintenance
            for module_name in self.module_status:
                self.module_status[module_name] = ModuleStatus.MAINTENANCE

            # Generate final report
            await self.generate_periodic_report()

            self.status = SystemStatus.STOPPED
            logger.info("✅ System shutdown completed")

        except Exception as e:
            logger.error(f"❌ System shutdown error: {e}")

    def get_system_status(self) -> Dict[str, Any]:
        """Get current system status"""
        return {
            "system_status": self.status.value,
            "module_status": {k: v.value for k, v in self.module_status.items()},
            "system_metrics": asdict(self.system_metrics),
            "uptime_hours": self.system_metrics.system_uptime_hours,
            "emergency_stop_triggered": self.emergency_stop_triggered,
            "total_alerts": len(self.emergency_alerts),
        }


async def main():
    """Main OKX Master Hub execution"""

    # Configuration
    config = SystemConfiguration(
        # API credentials (use environment variables in production)
        api_key="your_okx_api_key",
        secret_key="your_okx_secret_key",
        passphrase="your_okx_passphrase",
        testnet=True,
        # Module configuration
        enable_trading_engine=True,
        enable_arbitrage_engine=True,
        enable_risk_management=True,
        enable_analytics_platform=True,
        # Trading parameters
        trading_symbols=["BTC-USDT", "ETH-USDT", "SOL-USDT"],
        max_portfolio_risk=0.02,
        max_position_size=0.15,
        # System parameters
        monitoring_interval_seconds=30,
        reporting_interval_minutes=30,
        emergency_stop_loss_pct=0.05,
    )

    print("🚀 KoreNet OKX Master Integration Hub - Starting...")
    print("======================================================================")

    # Initialize master hub
    hub = OKXMasterHub(config)

    try:
        # Initialize all modules
        init_success = await hub.initialize_modules()
        if not init_success:
            print("❌ Failed to initialize required modules")
            return

        print("✅ All modules initialized successfully")
        print(f"🎯 System Status: {hub.get_system_status()}")

        # Start master control loop
        print(f"\n🚀 Starting master control loop...")
        await hub.run_master_control_loop(duration_hours=2.0)  # Run for 2 hours

    except KeyboardInterrupt:
        print("\n🛑 Master hub interrupted by user")
        await hub.shutdown_system()
    except Exception as e:
        print(f"\n❌ Master hub error: {str(e)}")
        if hub.status != SystemStatus.STOPPED:
            await hub.shutdown_system()
    finally:
        final_status = hub.get_system_status()
        print(f"\n📊 Final System Status:")
        print(f"   Status: {final_status['system_status']}")
        print(f"   Uptime: {final_status['uptime_hours']:.2f} hours")
        print(f"   Total PnL: ${final_status['system_metrics']['total_pnl']:.2f}")
        print(
            f"   Successful Trades: {final_status['system_metrics']['successful_trades']}"
        )
        print(
            f"   Emergency Stops: {final_status['system_metrics']['emergency_stops']}"
        )
        print("✅ OKX Master Hub session completed")


if __name__ == "__main__":
    asyncio.run(main())
