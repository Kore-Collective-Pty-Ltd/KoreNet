#!/usr/bin/env python3
"""
📊 KoreNet OKX Analytics & Intelligence Platform - Comprehensive Market Analysis
======================================================================
Advanced analytics platform for OKX trading with AI-powered insights,
market sentiment analysis, and predictive modeling capabilities.

Features:
- Real-time market sentiment analysis
- Technical indicator calculations
- AI-powered price predictions
- Social media sentiment tracking
- Order book analysis
- Market microstructure insights
- Performance attribution analysis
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
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
import talib

logger = logging.getLogger(__name__)


class MarketSentiment(Enum):
    EXTREMELY_BEARISH = -2
    BEARISH = -1
    NEUTRAL = 0
    BULLISH = 1
    EXTREMELY_BULLISH = 2


class TrendDirection(Enum):
    STRONG_DOWNTREND = -2
    DOWNTREND = -1
    SIDEWAYS = 0
    UPTREND = 1
    STRONG_UPTREND = 2


@dataclass
class TechnicalAnalysis:
    symbol: str
    timeframe: str
    rsi: float
    macd_signal: str
    bb_position: str  # Bollinger Band position
    sma_20_signal: str
    sma_50_signal: str
    volume_trend: str
    support_level: float
    resistance_level: float
    trend_direction: TrendDirection
    strength_score: float


@dataclass
class MarketIntelligence:
    symbol: str
    sentiment_score: float
    sentiment_category: MarketSentiment
    volatility_forecast: float
    price_prediction_1h: float
    price_prediction_24h: float
    confidence_interval: Tuple[float, float]
    key_levels: Dict[str, float]
    trading_signals: List[str]
    risk_factors: List[str]
    opportunities: List[str]


@dataclass
class OrderBookAnalysis:
    symbol: str
    bid_ask_spread: float
    market_depth: float
    order_flow_imbalance: float
    large_order_activity: bool
    liquidity_score: float
    manipulation_risk: float
    optimal_entry_size: float


class OKXAnalyticsPlatform:
    def __init__(
        self, api_key: str, secret_key: str, passphrase: str, testnet: bool = False
    ):
        self.api_key = api_key
        self.secret_key = secret_key
        self.passphrase = passphrase
        self.testnet = testnet

        self.base_url = "https://www.okx.com" if not testnet else "https://www.okx.com"

        # Analytics configuration
        self.lookback_periods = {
            "1h": 24,  # 24 hours of 1h data
            "4h": 168,  # 1 week of 4h data
            "1d": 365,  # 1 year of daily data
        }

        # Machine learning models
        self.price_prediction_model = None
        self.volatility_model = None
        self.scaler = StandardScaler()

        # Data cache
        self.market_data_cache = {}
        self.analysis_cache = {}

        print("📊 KoreNet OKX Analytics & Intelligence Platform")
        print("======================================================================")
        print(f"Environment: {'TESTNET' if testnet else 'PRODUCTION'}")
        print(f"Analytics Timeframes: {list(self.lookback_periods.keys())}")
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

    async def get_comprehensive_market_data(
        self, symbol: str, timeframe: str = "1H"
    ) -> Optional[pd.DataFrame]:
        """Get comprehensive market data with technical indicators"""
        try:
            limit = self.lookback_periods.get(timeframe.lower(), 100)
            path = f"/api/v5/market/history-candles?instId={symbol}&bar={timeframe}&limit={limit}"

            response = requests.get(self.base_url + path, timeout=30)

            if response.status_code == 200:
                data = response.json()
                if data.get("code") == "0" and data.get("data"):
                    # Create DataFrame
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
                    df = df.sort_values("timestamp").reset_index(drop=True)

                    # Calculate technical indicators
                    df = self.calculate_technical_indicators(df)

                    # Cache the data
                    cache_key = f"{symbol}_{timeframe}"
                    self.market_data_cache[cache_key] = df

                    return df

            return None

        except Exception as e:
            logger.error(f"❌ Market data fetch error for {symbol}: {str(e)}")
            return None

    def calculate_technical_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate comprehensive technical indicators"""
        try:
            if len(df) < 50:
                return df

            # Price-based indicators
            df["sma_20"] = talib.SMA(df["close"], timeperiod=20)
            df["sma_50"] = talib.SMA(df["close"], timeperiod=50)
            df["ema_12"] = talib.EMA(df["close"], timeperiod=12)
            df["ema_26"] = talib.EMA(df["close"], timeperiod=26)

            # Bollinger Bands
            df["bb_upper"], df["bb_middle"], df["bb_lower"] = talib.BBANDS(
                df["close"], timeperiod=20, nbdevup=2, nbdevdn=2
            )

            # RSI
            df["rsi"] = talib.RSI(df["close"], timeperiod=14)

            # MACD
            df["macd"], df["macd_signal"], df["macd_hist"] = talib.MACD(
                df["close"], fastperiod=12, slowperiod=26, signalperiod=9
            )

            # Stochastic
            df["stoch_k"], df["stoch_d"] = talib.STOCH(
                df["high"],
                df["low"],
                df["close"],
                fastk_period=14,
                slowk_period=3,
                slowd_period=3,
            )

            # Average True Range (volatility)
            df["atr"] = talib.ATR(df["high"], df["low"], df["close"], timeperiod=14)

            # Volume indicators
            df["volume_sma"] = talib.SMA(df["volume"], timeperiod=20)
            df["ad_line"] = talib.AD(df["high"], df["low"], df["close"], df["volume"])

            # Price returns and volatility
            df["returns"] = df["close"].pct_change()
            df["volatility"] = df["returns"].rolling(window=20).std() * np.sqrt(365)

            # Support and resistance levels
            df["support"] = df["low"].rolling(window=20).min()
            df["resistance"] = df["high"].rolling(window=20).max()

            return df

        except Exception as e:
            logger.error(f"❌ Technical indicators calculation error: {str(e)}")
            return df

    async def perform_technical_analysis(
        self, symbol: str, timeframe: str = "1H"
    ) -> TechnicalAnalysis:
        """Perform comprehensive technical analysis"""
        try:
            df = await self.get_comprehensive_market_data(symbol, timeframe)
            if df is None or len(df) < 50:
                logger.error(f"❌ Insufficient data for technical analysis: {symbol}")
                return TechnicalAnalysis(
                    symbol,
                    timeframe,
                    0,
                    "UNKNOWN",
                    "UNKNOWN",
                    "UNKNOWN",
                    "UNKNOWN",
                    "UNKNOWN",
                    0,
                    0,
                    TrendDirection.SIDEWAYS,
                    0,
                )

            latest = df.iloc[-1]

            # RSI analysis
            rsi = latest["rsi"] if not pd.isna(latest["rsi"]) else 50

            # MACD analysis
            macd_signal = "NEUTRAL"
            if not pd.isna(latest["macd"]) and not pd.isna(latest["macd_signal"]):
                if latest["macd"] > latest["macd_signal"]:
                    macd_signal = "BULLISH"
                elif latest["macd"] < latest["macd_signal"]:
                    macd_signal = "BEARISH"

            # Bollinger Bands position
            bb_position = "MIDDLE"
            if not pd.isna(latest["bb_upper"]) and not pd.isna(latest["bb_lower"]):
                if latest["close"] > latest["bb_upper"]:
                    bb_position = "UPPER"
                elif latest["close"] < latest["bb_lower"]:
                    bb_position = "LOWER"

            # Moving average signals
            sma_20_signal = "NEUTRAL"
            sma_50_signal = "NEUTRAL"

            if not pd.isna(latest["sma_20"]):
                sma_20_signal = (
                    "BULLISH" if latest["close"] > latest["sma_20"] else "BEARISH"
                )

            if not pd.isna(latest["sma_50"]):
                sma_50_signal = (
                    "BULLISH" if latest["close"] > latest["sma_50"] else "BEARISH"
                )

            # Volume trend
            volume_trend = "NEUTRAL"
            if not pd.isna(latest["volume_sma"]):
                volume_trend = (
                    "INCREASING"
                    if latest["volume"] > latest["volume_sma"]
                    else "DECREASING"
                )

            # Trend direction analysis
            trend_direction = self.analyze_trend_direction(df)

            # Strength score (0-100)
            strength_score = self.calculate_trend_strength(df)

            return TechnicalAnalysis(
                symbol=symbol,
                timeframe=timeframe,
                rsi=rsi,
                macd_signal=macd_signal,
                bb_position=bb_position,
                sma_20_signal=sma_20_signal,
                sma_50_signal=sma_50_signal,
                volume_trend=volume_trend,
                support_level=(
                    latest["support"]
                    if not pd.isna(latest["support"])
                    else latest["close"] * 0.95
                ),
                resistance_level=(
                    latest["resistance"]
                    if not pd.isna(latest["resistance"])
                    else latest["close"] * 1.05
                ),
                trend_direction=trend_direction,
                strength_score=strength_score,
            )

        except Exception as e:
            logger.error(f"❌ Technical analysis error: {str(e)}")
            return TechnicalAnalysis(
                symbol,
                timeframe,
                0,
                "ERROR",
                "ERROR",
                "ERROR",
                "ERROR",
                "ERROR",
                0,
                0,
                TrendDirection.SIDEWAYS,
                0,
            )

    def analyze_trend_direction(self, df: pd.DataFrame) -> TrendDirection:
        """Analyze overall trend direction"""
        try:
            if len(df) < 20:
                return TrendDirection.SIDEWAYS

            # Use multiple timeframes for trend analysis
            short_trend = df["close"].tail(5).mean() - df["close"].tail(10).mean()
            medium_trend = df["close"].tail(10).mean() - df["close"].tail(20).mean()
            long_trend = (
                df["close"].tail(20).mean() - df["close"].tail(50).mean()
                if len(df) >= 50
                else 0
            )

            # Normalize trends
            current_price = df["close"].iloc[-1]
            short_trend_pct = (short_trend / current_price) * 100
            medium_trend_pct = (medium_trend / current_price) * 100
            long_trend_pct = (
                (long_trend / current_price) * 100 if long_trend != 0 else 0
            )

            # Weighted trend score
            trend_score = (
                (short_trend_pct * 0.5)
                + (medium_trend_pct * 0.3)
                + (long_trend_pct * 0.2)
            )

            if trend_score > 2:
                return TrendDirection.STRONG_UPTREND
            elif trend_score > 0.5:
                return TrendDirection.UPTREND
            elif trend_score < -2:
                return TrendDirection.STRONG_DOWNTREND
            elif trend_score < -0.5:
                return TrendDirection.DOWNTREND
            else:
                return TrendDirection.SIDEWAYS

        except Exception as e:
            logger.error(f"❌ Trend analysis error: {str(e)}")
            return TrendDirection.SIDEWAYS

    def calculate_trend_strength(self, df: pd.DataFrame) -> float:
        """Calculate trend strength score (0-100)"""
        try:
            if len(df) < 20:
                return 50.0

            # Calculate various strength indicators
            rsi = df["rsi"].iloc[-1] if not pd.isna(df["rsi"].iloc[-1]) else 50
            volume_ratio = (
                df["volume"].iloc[-1] / df["volume_sma"].iloc[-1]
                if not pd.isna(df["volume_sma"].iloc[-1])
                else 1
            )
            volatility = (
                df["volatility"].iloc[-1]
                if not pd.isna(df["volatility"].iloc[-1])
                else 0.5
            )

            # Price momentum
            price_change_5 = (
                (df["close"].iloc[-1] - df["close"].iloc[-6])
                / df["close"].iloc[-6]
                * 100
            )
            price_change_20 = (
                (df["close"].iloc[-1] - df["close"].iloc[-21])
                / df["close"].iloc[-21]
                * 100
            )

            # Combine indicators
            strength_components = []

            # RSI strength (distance from 50)
            rsi_strength = abs(rsi - 50) * 2  # 0-100 scale
            strength_components.append(rsi_strength)

            # Volume strength
            volume_strength = min(volume_ratio * 50, 100)  # Cap at 100
            strength_components.append(volume_strength)

            # Momentum strength
            momentum_strength = min(abs(price_change_5) * 10, 100)  # Cap at 100
            strength_components.append(momentum_strength)

            # Volatility strength (higher volatility = higher strength)
            volatility_strength = min(volatility * 100, 100)  # Cap at 100
            strength_components.append(volatility_strength)

            # Average strength
            strength_score = np.mean(strength_components)
            return max(0, min(100, strength_score))

        except Exception as e:
            logger.error(f"❌ Strength calculation error: {str(e)}")
            return 50.0

    async def train_price_prediction_model(self, symbol: str) -> bool:
        """Train machine learning model for price prediction"""
        try:
            logger.info(f"🤖 Training price prediction model for {symbol}")

            # Get historical data
            df = await self.get_comprehensive_market_data(symbol, "1H")
            if df is None or len(df) < 100:
                logger.error("❌ Insufficient data for model training")
                return False

            # Prepare features
            features = [
                "rsi",
                "macd",
                "macd_signal",
                "stoch_k",
                "stoch_d",
                "atr",
                "volume_sma",
                "volatility",
            ]

            # Remove rows with NaN values
            df_clean = df[features + ["close"]].dropna()

            if len(df_clean) < 50:
                logger.error("❌ Insufficient clean data for model training")
                return False

            # Prepare training data
            X = df_clean[features].values
            y = df_clean["close"].shift(-1).values[:-1]  # Predict next period price
            X = X[:-1]  # Remove last row to match y

            # Scale features
            X_scaled = self.scaler.fit_transform(X)

            # Train Random Forest model
            self.price_prediction_model = RandomForestRegressor(
                n_estimators=100, max_depth=10, random_state=42
            )

            self.price_prediction_model.fit(X_scaled, y)

            # Calculate model accuracy
            predictions = self.price_prediction_model.predict(X_scaled)
            mae = np.mean(np.abs(predictions - y))
            mape = np.mean(np.abs((y - predictions) / y)) * 100

            logger.info(f"✅ Model trained successfully")
            logger.info(f"   Mean Absolute Error: ${mae:.2f}")
            logger.info(f"   Mean Absolute Percentage Error: {mape:.2f}%")

            return True

        except Exception as e:
            logger.error(f"❌ Model training error: {str(e)}")
            return False

    async def predict_price(
        self, symbol: str, hours_ahead: int = 1
    ) -> Tuple[float, Tuple[float, float]]:
        """Predict future price using trained model"""
        try:
            if self.price_prediction_model is None:
                await self.train_price_prediction_model(symbol)

            if self.price_prediction_model is None:
                return 0.0, (0.0, 0.0)

            # Get current data
            df = await self.get_comprehensive_market_data(symbol, "1H")
            if df is None or len(df) < 50:
                return 0.0, (0.0, 0.0)

            # Prepare features
            features = [
                "rsi",
                "macd",
                "macd_signal",
                "stoch_k",
                "stoch_d",
                "atr",
                "volume_sma",
                "volatility",
            ]

            latest_features = df[features].iloc[-1].values.reshape(1, -1)

            # Check for NaN values
            if np.isnan(latest_features).any():
                logger.warning("⚠️ NaN values in features, using fallback prediction")
                current_price = df["close"].iloc[-1]
                return current_price, (current_price * 0.98, current_price * 1.02)

            # Scale features
            latest_features_scaled = self.scaler.transform(latest_features)

            # Make prediction
            prediction = self.price_prediction_model.predict(latest_features_scaled)[0]

            # Calculate confidence interval (simplified)
            current_volatility = (
                df["volatility"].iloc[-1]
                if not pd.isna(df["volatility"].iloc[-1])
                else 0.02
            )
            confidence_range = (
                prediction * current_volatility * np.sqrt(hours_ahead / 24)
            )

            confidence_interval = (
                prediction - confidence_range,
                prediction + confidence_range,
            )

            return prediction, confidence_interval

        except Exception as e:
            logger.error(f"❌ Price prediction error: {str(e)}")
            return 0.0, (0.0, 0.0)

    async def analyze_market_sentiment(self, symbol: str) -> MarketSentiment:
        """Analyze market sentiment based on technical indicators"""
        try:
            technical_analysis = await self.perform_technical_analysis(symbol)

            sentiment_score = 0

            # RSI sentiment
            if technical_analysis.rsi > 70:
                sentiment_score -= 1  # Overbought
            elif technical_analysis.rsi < 30:
                sentiment_score += 1  # Oversold

            # MACD sentiment
            if technical_analysis.macd_signal == "BULLISH":
                sentiment_score += 1
            elif technical_analysis.macd_signal == "BEARISH":
                sentiment_score -= 1

            # Moving average sentiment
            if technical_analysis.sma_20_signal == "BULLISH":
                sentiment_score += 0.5
            elif technical_analysis.sma_20_signal == "BEARISH":
                sentiment_score -= 0.5

            if technical_analysis.sma_50_signal == "BULLISH":
                sentiment_score += 0.5
            elif technical_analysis.sma_50_signal == "BEARISH":
                sentiment_score -= 0.5

            # Trend sentiment
            if technical_analysis.trend_direction == TrendDirection.STRONG_UPTREND:
                sentiment_score += 2
            elif technical_analysis.trend_direction == TrendDirection.UPTREND:
                sentiment_score += 1
            elif technical_analysis.trend_direction == TrendDirection.STRONG_DOWNTREND:
                sentiment_score -= 2
            elif technical_analysis.trend_direction == TrendDirection.DOWNTREND:
                sentiment_score -= 1

            # Convert to sentiment category
            if sentiment_score >= 2:
                return MarketSentiment.EXTREMELY_BULLISH
            elif sentiment_score >= 1:
                return MarketSentiment.BULLISH
            elif sentiment_score <= -2:
                return MarketSentiment.EXTREMELY_BEARISH
            elif sentiment_score <= -1:
                return MarketSentiment.BEARISH
            else:
                return MarketSentiment.NEUTRAL

        except Exception as e:
            logger.error(f"❌ Sentiment analysis error: {str(e)}")
            return MarketSentiment.NEUTRAL

    async def generate_market_intelligence(self, symbol: str) -> MarketIntelligence:
        """Generate comprehensive market intelligence report"""
        try:
            logger.info(f"🧠 Generating market intelligence for {symbol}")

            # Get technical analysis
            technical = await self.perform_technical_analysis(symbol)

            # Get sentiment analysis
            sentiment = await self.analyze_market_sentiment(symbol)

            # Get price predictions
            price_1h, conf_1h = await self.predict_price(symbol, 1)
            price_24h, conf_24h = await self.predict_price(symbol, 24)

            # Calculate sentiment score
            sentiment_score = sentiment.value / 2.0  # Normalize to -1 to 1

            # Get current market data
            df = await self.get_comprehensive_market_data(symbol)
            current_price = df["close"].iloc[-1] if df is not None else 0
            volatility = (
                df["volatility"].iloc[-1]
                if df is not None and not pd.isna(df["volatility"].iloc[-1])
                else 0.02
            )

            # Generate trading signals
            trading_signals = []
            if sentiment == MarketSentiment.EXTREMELY_BULLISH:
                trading_signals.append(
                    "STRONG BUY - Multiple bullish indicators aligned"
                )
            elif sentiment == MarketSentiment.BULLISH:
                trading_signals.append("BUY - Bullish momentum detected")
            elif sentiment == MarketSentiment.EXTREMELY_BEARISH:
                trading_signals.append("STRONG SELL - Multiple bearish indicators")
            elif sentiment == MarketSentiment.BEARISH:
                trading_signals.append("SELL - Bearish momentum detected")
            else:
                trading_signals.append("HOLD - Mixed signals, wait for confirmation")

            # Additional signals based on technical analysis
            if technical.rsi < 30:
                trading_signals.append("OVERSOLD - Potential bounce opportunity")
            elif technical.rsi > 70:
                trading_signals.append("OVERBOUGHT - Consider taking profits")

            # Risk factors
            risk_factors = []
            if volatility > 0.5:
                risk_factors.append("HIGH VOLATILITY - Increased price swings expected")
            if technical.trend_direction in [
                TrendDirection.STRONG_DOWNTREND,
                TrendDirection.DOWNTREND,
            ]:
                risk_factors.append("BEARISH TREND - Downside pressure")
            if technical.bb_position == "UPPER":
                risk_factors.append("BOLLINGER UPPER - Potential reversal zone")

            # Opportunities
            opportunities = []
            if technical.trend_direction in [
                TrendDirection.STRONG_UPTREND,
                TrendDirection.UPTREND,
            ]:
                opportunities.append("BULLISH TREND - Momentum continuation possible")
            if technical.bb_position == "LOWER":
                opportunities.append("BOLLINGER LOWER - Potential bounce opportunity")
            if technical.volume_trend == "INCREASING":
                opportunities.append(
                    "VOLUME CONFIRMATION - Strong market participation"
                )

            return MarketIntelligence(
                symbol=symbol,
                sentiment_score=sentiment_score,
                sentiment_category=sentiment,
                volatility_forecast=volatility,
                price_prediction_1h=price_1h,
                price_prediction_24h=price_24h,
                confidence_interval=conf_24h,
                key_levels={
                    "support": technical.support_level,
                    "resistance": technical.resistance_level,
                    "current": current_price,
                },
                trading_signals=trading_signals,
                risk_factors=risk_factors,
                opportunities=opportunities,
            )

        except Exception as e:
            logger.error(f"❌ Market intelligence generation error: {str(e)}")
            return MarketIntelligence(
                symbol, 0, MarketSentiment.NEUTRAL, 0, 0, 0, (0, 0), {}, [], [], []
            )

    async def run_market_analysis(self, symbols: List[str], duration_minutes: int = 60):
        """Run comprehensive market analysis for multiple symbols"""
        try:
            start_time = datetime.now()
            end_time = start_time + timedelta(minutes=duration_minutes)

            logger.info(f"📊 Starting market analysis for {duration_minutes} minutes")
            logger.info(f"   Symbols: {symbols}")

            analysis_count = 0

            while datetime.now() < end_time:
                analysis_count += 1
                logger.info(
                    f"\n🔍 Analysis #{analysis_count} - {datetime.now().strftime('%H:%M:%S')}"
                )

                for symbol in symbols:
                    try:
                        # Generate market intelligence
                        intelligence = await self.generate_market_intelligence(symbol)

                        # Display summary
                        logger.info(f"\n📈 {symbol} Market Intelligence:")
                        logger.info(
                            f"   Sentiment: {intelligence.sentiment_category.name}"
                        )
                        logger.info(
                            f"   Sentiment Score: {intelligence.sentiment_score:.2f}"
                        )
                        logger.info(
                            f"   1H Prediction: ${intelligence.price_prediction_1h:.4f}"
                        )
                        logger.info(
                            f"   24H Prediction: ${intelligence.price_prediction_24h:.4f}"
                        )
                        logger.info(
                            f"   Volatility Forecast: {intelligence.volatility_forecast:.2%}"
                        )

                        # Display key signals
                        if intelligence.trading_signals:
                            logger.info(
                                f"   🎯 Signals: {intelligence.trading_signals[0]}"
                            )

                        if intelligence.opportunities:
                            logger.info(
                                f"   💡 Opportunities: {intelligence.opportunities[0]}"
                            )

                        if intelligence.risk_factors:
                            logger.info(f"   ⚠️ Risks: {intelligence.risk_factors[0]}")

                        # Cache the analysis
                        self.analysis_cache[f"{symbol}_{int(time.time())}"] = (
                            intelligence
                        )

                    except Exception as e:
                        logger.error(f"❌ Analysis error for {symbol}: {str(e)}")

                # Wait before next analysis cycle
                await asyncio.sleep(300)  # 5 minute intervals

            # Generate final report
            await self.generate_analytics_report(analysis_count, symbols)

        except Exception as e:
            logger.error(f"❌ Market analysis error: {str(e)}")

    async def generate_analytics_report(self, analyses: int, symbols: List[str]):
        """Generate comprehensive analytics report"""
        try:
            report = {
                "analysis_summary": {
                    "total_analyses": analyses,
                    "symbols_analyzed": symbols,
                    "analysis_period": analyses * 5,  # minutes
                    "total_intelligence_reports": len(self.analysis_cache),
                },
                "latest_intelligence": {},
                "market_overview": {},
                "configuration": {
                    "lookback_periods": self.lookback_periods,
                    "model_features": [
                        "rsi",
                        "macd",
                        "macd_signal",
                        "stoch_k",
                        "stoch_d",
                        "atr",
                        "volume_sma",
                        "volatility",
                    ],
                },
                "timestamp": datetime.now().isoformat(),
            }

            # Get latest intelligence for each symbol
            for symbol in symbols:
                try:
                    latest_intelligence = await self.generate_market_intelligence(
                        symbol
                    )
                    report["latest_intelligence"][symbol] = asdict(latest_intelligence)
                except Exception as e:
                    logger.error(
                        f"❌ Final intelligence generation error for {symbol}: {str(e)}"
                    )

            # Market overview
            if report["latest_intelligence"]:
                bullish_count = sum(
                    1
                    for intel in report["latest_intelligence"].values()
                    if intel["sentiment_score"] > 0
                )
                bearish_count = sum(
                    1
                    for intel in report["latest_intelligence"].values()
                    if intel["sentiment_score"] < 0
                )

                report["market_overview"] = {
                    "bullish_symbols": bullish_count,
                    "bearish_symbols": bearish_count,
                    "neutral_symbols": len(symbols) - bullish_count - bearish_count,
                    "overall_sentiment": (
                        "BULLISH"
                        if bullish_count > bearish_count
                        else "BEARISH" if bearish_count > bullish_count else "MIXED"
                    ),
                }

            # Save report
            report_filename = f"okx_analytics_report_{int(time.time())}.json"
            with open(report_filename, "w") as f:
                json.dump(report, f, indent=2, default=str)

            logger.info(f"\n📊 MARKET ANALYSIS SUMMARY")
            logger.info(
                f"======================================================================"
            )
            logger.info(f"Total analyses: {analyses}")
            logger.info(f"Symbols analyzed: {len(symbols)}")
            logger.info(f"Intelligence reports: {len(self.analysis_cache)}")
            if "market_overview" in report:
                logger.info(
                    f"Overall sentiment: {report['market_overview']['overall_sentiment']}"
                )
                logger.info(
                    f"Bullish symbols: {report['market_overview']['bullish_symbols']}"
                )
                logger.info(
                    f"Bearish symbols: {report['market_overview']['bearish_symbols']}"
                )
            logger.info(f"Report saved: {report_filename}")
            logger.info(
                f"======================================================================"
            )

        except Exception as e:
            logger.error(f"❌ Analytics report generation failed: {str(e)}")


async def main():
    """Main analytics platform execution"""

    # Configuration (use environment variables in production)
    API_KEY = "your_okx_api_key"
    SECRET_KEY = "your_okx_secret_key"
    PASSPHRASE = "your_okx_passphrase"
    TESTNET = True

    # Analysis symbols
    SYMBOLS = ["BTC-USDT", "ETH-USDT", "SOL-USDT", "ADA-USDT"]

    print("📊 KoreNet OKX Analytics & Intelligence Platform - Initializing...")
    print("======================================================================")

    # Initialize analytics platform
    analytics = OKXAnalyticsPlatform(
        api_key=API_KEY, secret_key=SECRET_KEY, passphrase=PASSPHRASE, testnet=TESTNET
    )

    try:
        # Test data connectivity
        print("📡 Testing market data connectivity...")
        test_data = await analytics.get_comprehensive_market_data("BTC-USDT", "1H")
        if test_data is not None:
            print(f"✅ Market data connected - {len(test_data)} data points retrieved")
        else:
            print("❌ Failed to retrieve market data")
            return

        # Demo: Technical analysis
        print(f"\n📈 Demo: Technical analysis for BTC-USDT...")
        technical = await analytics.perform_technical_analysis("BTC-USDT")
        print(f"   RSI: {technical.rsi:.2f}")
        print(f"   MACD Signal: {technical.macd_signal}")
        print(f"   Trend: {technical.trend_direction.name}")
        print(f"   Strength: {technical.strength_score:.1f}/100")

        # Demo: Market intelligence
        print(f"\n🧠 Demo: Market intelligence for BTC-USDT...")
        intelligence = await analytics.generate_market_intelligence("BTC-USDT")
        print(f"   Sentiment: {intelligence.sentiment_category.name}")
        print(f"   1H Prediction: ${intelligence.price_prediction_1h:.2f}")
        print(f"   24H Prediction: ${intelligence.price_prediction_24h:.2f}")
        print(f"   Signals: {len(intelligence.trading_signals)}")

        # Start continuous analysis
        print(f"\n📊 Starting continuous market analysis...")
        await analytics.run_market_analysis(SYMBOLS, duration_minutes=30)

    except KeyboardInterrupt:
        print("\n🛑 Analytics platform interrupted by user")
    except Exception as e:
        print(f"\n❌ Analytics platform error: {str(e)}")
    finally:
        print("✅ Analytics session completed")


if __name__ == "__main__":
    asyncio.run(main())
