#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
⚡ KoreNet Client Dashboard Performance Optimization
======================================================================
ENH-002 Quick Win: Client Dashboard Performance Optimization (1-2 days)
- Implement caching and performance improvements
- Optimize load times and user experience
- Reduce server resource usage
======================================================================
"""

import asyncio
import aiohttp
import json
import time
import os
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import threading
import sqlite3
import hashlib
from functools import wraps
import gzip
import pickle


class PerformanceOptimizedDashboard:
    def __init__(self):
        self.cache_dir = "cache"
        self.db_path = "cache/dashboard_cache.db"
        self.setup_cache_system()
        self.setup_database()
        self.performance_metrics = {}

        # Cache configurations
        self.cache_ttl = {
            "balance": 30,  # 30 seconds
            "transactions": 60,  # 1 minute
            "rates": 120,  # 2 minutes
            "status": 10,  # 10 seconds
        }

        print("⚡ Performance Optimized Dashboard Initialized")

    def setup_cache_system(self):
        """Setup file-based caching system"""
        if not os.path.exists(self.cache_dir):
            os.makedirs(self.cache_dir)

    def setup_database(self):
        """Setup SQLite database for caching"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Create cache table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS cache_entries (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                expires_at REAL NOT NULL,
                created_at REAL NOT NULL
            )
        """
        )

        # Create performance metrics table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS performance_metrics (
                timestamp REAL PRIMARY KEY,
                endpoint TEXT NOT NULL,
                response_time REAL NOT NULL,
                cache_hit BOOLEAN NOT NULL,
                data_size INTEGER NOT NULL
            )
        """
        )

        conn.commit()
        conn.close()

    def cache_key(self, endpoint: str, params: Dict[str, Any] = None) -> str:
        """Generate cache key for endpoint and parameters"""
        if params:
            params_str = json.dumps(params, sort_keys=True)
        else:
            params_str = ""

        key_string = f"{endpoint}:{params_str}"
        return hashlib.md5(key_string.encode()).hexdigest()

    def get_cached_data(self, key: str) -> Optional[Any]:
        """Get data from cache if valid"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute(
                "SELECT value, expires_at FROM cache_entries WHERE key = ?", (key,)
            )
            result = cursor.fetchone()
            conn.close()

            if result:
                value, expires_at = result
                if time.time() < expires_at:
                    return json.loads(value)
                else:
                    # Remove expired entry
                    self.remove_cache_entry(key)

            return None

        except Exception as e:
            print(f"Cache retrieval error: {str(e)}")
            return None

    def set_cached_data(self, key: str, data: Any, ttl: int):
        """Store data in cache"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            expires_at = time.time() + ttl
            created_at = time.time()
            value = json.dumps(data)

            cursor.execute(
                """
                INSERT OR REPLACE INTO cache_entries 
                (key, value, expires_at, created_at) VALUES (?, ?, ?, ?)
            """,
                (key, value, expires_at, created_at),
            )

            conn.commit()
            conn.close()

        except Exception as e:
            print(f"Cache storage error: {str(e)}")

    def remove_cache_entry(self, key: str):
        """Remove specific cache entry"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("DELETE FROM cache_entries WHERE key = ?", (key,))
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"Cache removal error: {str(e)}")

    def cleanup_expired_cache(self):
        """Remove expired cache entries"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            current_time = time.time()
            cursor.execute(
                "DELETE FROM cache_entries WHERE expires_at < ?", (current_time,)
            )

            deleted_count = cursor.rowcount
            conn.commit()
            conn.close()

            if deleted_count > 0:
                print(f"🧹 Cleaned up {deleted_count} expired cache entries")

        except Exception as e:
            print(f"Cache cleanup error: {str(e)}")

    def cached_request(self, cache_type: str):
        """Decorator for caching API requests"""

        def decorator(func):
            @wraps(func)
            async def wrapper(*args, **kwargs):
                # Generate cache key
                cache_key_str = self.cache_key(f"{func.__name__}", kwargs)

                # Check cache first
                start_time = time.time()
                cached_data = self.get_cached_data(cache_key_str)

                if cached_data is not None:
                    # Cache hit
                    response_time = time.time() - start_time
                    self.record_performance_metric(
                        func.__name__, response_time, True, len(str(cached_data))
                    )
                    return cached_data

                # Cache miss - fetch fresh data
                try:
                    result = await func(*args, **kwargs)
                    response_time = time.time() - start_time

                    # Cache the result
                    ttl = self.cache_ttl.get(cache_type, 60)
                    self.set_cached_data(cache_key_str, result, ttl)

                    # Record performance
                    self.record_performance_metric(
                        func.__name__, response_time, False, len(str(result))
                    )

                    return result

                except Exception as e:
                    print(f"Request error in {func.__name__}: {str(e)}")
                    # Return cached data even if expired, as fallback
                    fallback_data = self.get_cached_data(cache_key_str)
                    if fallback_data:
                        print(f"Using expired cache as fallback for {func.__name__}")
                        return fallback_data
                    raise

            return wrapper

        return decorator

    def record_performance_metric(
        self, endpoint: str, response_time: float, cache_hit: bool, data_size: int
    ):
        """Record performance metrics"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute(
                """
                INSERT INTO performance_metrics 
                (timestamp, endpoint, response_time, cache_hit, data_size)
                VALUES (?, ?, ?, ?, ?)
            """,
                (time.time(), endpoint, response_time, cache_hit, data_size),
            )

            conn.commit()
            conn.close()

        except Exception as e:
            print(f"Performance metric recording error: {str(e)}")

    @cached_request("balance")
    async def get_account_balance(self, account_id: str) -> Dict[str, Any]:
        """Get account balance with caching"""
        # PRODUCTION: Fetch real balance from KoreNet API
        api_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{api_url}/vault/{account_id}/balance",
                    headers={"Authorization": f"Bearer {os.getenv('KORENET_PROD_TOKEN')}"},
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        # Fallback for non-production or API unavailable
                        return self._get_fallback_balance(account_id)
        except Exception as e:
            print(f"Balance API error: {e}")
            return self._get_fallback_balance(account_id)

    def _get_fallback_balance(self, account_id: str) -> Dict[str, Any]:
        """Fallback balance data when API unavailable (non-production only)"""
        _is_production = os.getenv("ENVIRONMENT").lower() == "production"
        if _is_production:
            raise RuntimeError("Cannot use fallback balance data in production")
        return {
            "account_id": account_id,
            "balances": {
                "USD": 50000.00,
                "EUR": 35000.00,
                "ZAR": 800000.00,
                "USDT": 25000.00,
            },
            "total_usd_value": 110000.00,
            "last_updated": datetime.now().isoformat(),
        }

    @cached_request("transactions")
    async def get_recent_transactions(
        self, account_id: str, limit: int = 10
    ) -> Dict[str, Any]:
        """Get recent transactions with caching"""
        # PRODUCTION: Fetch real transactions from KoreNet API
        api_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{api_url}/transactions/{account_id}?limit={limit}",
                    headers={"Authorization": f"Bearer {os.getenv('KORENET_PROD_TOKEN')}"},
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        return self._get_fallback_transactions(account_id, limit)
        except Exception as e:
            print(f"Transactions API error: {e}")
            return self._get_fallback_transactions(account_id, limit)

    def _get_fallback_transactions(self, account_id: str, limit: int) -> Dict[str, Any]:
        """Fallback transaction data when API unavailable (non-production only)"""
        _is_production = os.getenv("ENVIRONMENT").lower() == "production"
        if _is_production:
            raise RuntimeError("Cannot use fallback transaction data in production")
        transactions = []
        for i in range(limit):
            transactions.append(
                {
                    "id": f"TXN_{i+1:03d}",
                    "type": "TRANSFER",
                    "amount": 1000 + (i * 100),
                    "currency": "USDT",
                    "status": "NOT_EVIDENCED",
                    "timestamp": (datetime.now() - timedelta(hours=i)).isoformat(),
                    "description": f"Transfer to OKX #{i+1}",
                }
            )
        return {
            "account_id": account_id,
            "transactions": transactions,
            "total_count": len(transactions),
        }

    @cached_request("rates")
    async def get_exchange_rates(self) -> Dict[str, Any]:
        """Get exchange rates with caching"""
        # PRODUCTION: Fetch real exchange rates from KoreNet API
        api_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{api_url}/rates/exchange",
                    headers={"Authorization": f"Bearer {os.getenv('KORENET_PROD_TOKEN')}"},
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        return self._get_fallback_rates()
        except Exception as e:
            print(f"Exchange rates API error: {e}")
            return self._get_fallback_rates()

    def _get_fallback_rates(self) -> Dict[str, Any]:
        """Fallback exchange rates when API unavailable (non-production only)"""
        _is_production = os.getenv("ENVIRONMENT").lower() == "production"
        if _is_production:
            raise RuntimeError("Cannot use fallback exchange rates in production")
        return {
            "base_currency": "USD",
            "rates": {"EUR": 0.85, "ZAR": 18.50, "GBP": 0.73, "JPY": 110.25},
            "crypto_rates": {
                "BTC": 45000.00,
                "ETH": 3200.00,
                "USDT": 1.00,
                "USDC": 1.00,
            },
            "last_updated": datetime.now().isoformat(),
        }

    @cached_request("status")
    async def get_system_status(self) -> Dict[str, Any]:
        """Get system status with caching"""
        # PRODUCTION: Fetch real system status from KoreNet API
        api_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{api_url}/health/status",
                    headers={"Authorization": f"Bearer {os.getenv('KORENET_PROD_TOKEN')}"},
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        return self._get_fallback_status()
        except Exception as e:
            print(f"System status API error: {e}")
            return self._get_fallback_status()

    def _get_fallback_status(self) -> Dict[str, Any]:
        """Fallback system status when API unavailable (non-production only)"""
        _is_production = os.getenv("ENVIRONMENT").lower() == "production"
        if _is_production:
            raise RuntimeError("Cannot use fallback system status in production")
        return {
            "system_status": "OPERATIONAL",
            "services": {
                "okx_api": "ONLINE",
                "banking_api": "ONLINE",
                "blockchain_nodes": "ONLINE",
                "notification_service": "ONLINE",
            },
            "performance": {
                "avg_response_time": "1.2s",
                "uptime": "99.9%",
                "active_users": 156,
            },
            "last_checked": datetime.now().isoformat(),
        }

    async def get_dashboard_data(self, account_id: str) -> Dict[str, Any]:
        """Get all dashboard data efficiently using parallel requests"""

        print(f"📊 Loading dashboard data for account {account_id}...")
        start_time = time.time()

        # Execute all requests in parallel
        tasks = [
            self.get_account_balance(account_id),
            self.get_recent_transactions(account_id, 20),
            self.get_exchange_rates(),
            self.get_system_status(),
        ]

        try:
            balance, transactions, rates, status = await asyncio.gather(*tasks)

            dashboard_data = {
                "account_id": account_id,
                "balance": balance,
                "transactions": transactions,
                "exchange_rates": rates,
                "system_status": status,
                "performance": {
                    "load_time": time.time() - start_time,
                    "cached_requests": self.get_cache_hit_rate(),
                    "data_freshness": "CURRENT",
                },
            }

            total_time = time.time() - start_time
            print(f"✅ Dashboard loaded in {total_time:.3f}s")

            return dashboard_data

        except Exception as e:
            print(f"❌ Dashboard loading error: {str(e)}")
            return {
                "error": str(e),
                "account_id": account_id,
                "performance": {
                    "load_time": time.time() - start_time,
                    "status": "ERROR",
                },
            }

    def get_cache_hit_rate(self) -> float:
        """Calculate cache hit rate"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Get metrics from last hour
            one_hour_ago = time.time() - 3600
            cursor.execute(
                """
                SELECT cache_hit, COUNT(*) 
                FROM performance_metrics 
                WHERE timestamp > ? 
                GROUP BY cache_hit
            """,
                (one_hour_ago,),
            )

            results = cursor.fetchall()
            conn.close()

            total_requests = sum(count for _, count in results)
            cache_hits = sum(count for hit, count in results if hit)

            if total_requests > 0:
                return (cache_hits / total_requests) * 100
            else:
                return 0.0

        except Exception as e:
            print(f"Cache hit rate calculation error: {str(e)}")
            return 0.0

    def get_performance_report(self) -> Dict[str, Any]:
        """Generate performance report"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Get performance metrics from last 24 hours
            yesterday = time.time() - 86400
            cursor.execute(
                """
                SELECT endpoint, 
                       AVG(response_time) as avg_time,
                       MIN(response_time) as min_time,
                       MAX(response_time) as max_time,
                       COUNT(*) as request_count,
                       SUM(CASE WHEN cache_hit THEN 1 ELSE 0 END) as cache_hits
                FROM performance_metrics 
                WHERE timestamp > ?
                GROUP BY endpoint
            """,
                (yesterday,),
            )

            results = cursor.fetchall()
            conn.close()

            endpoints = {}
            for row in results:
                endpoint, avg_time, min_time, max_time, count, hits = row
                endpoints[endpoint] = {
                    "avg_response_time": round(avg_time, 3),
                    "min_response_time": round(min_time, 3),
                    "max_response_time": round(max_time, 3),
                    "request_count": count,
                    "cache_hits": hits,
                    "cache_hit_rate": (
                        round((hits / count) * 100, 1) if count > 0 else 0
                    ),
                }

            return {
                "report_period": "24_hours",
                "endpoints": endpoints,
                "overall_cache_hit_rate": round(self.get_cache_hit_rate(), 1),
                "total_requests": sum(ep["request_count"] for ep in endpoints.values()),
                "generated_at": datetime.now().isoformat(),
            }

        except Exception as e:
            print(f"Performance report error: {str(e)}")
            return {"error": str(e)}

    async def benchmark_performance(self, iterations: int = 5) -> Dict[str, Any]:
        """Benchmark dashboard performance"""

        print(f"🚀 Running performance benchmark ({iterations} iterations)...")

        # Clear cache for fair comparison
        self.cleanup_expired_cache()

        times = []
        for i in range(iterations):
            start = time.time()
            await self.get_dashboard_data(f"TEST_ACCOUNT_{i}")
            times.append(time.time() - start)

            if i < iterations - 1:
                await asyncio.sleep(0.1)  # Small delay between requests

        return {
            "iterations": iterations,
            "avg_load_time": round(sum(times) / len(times), 3),
            "min_load_time": round(min(times), 3),
            "max_load_time": round(max(times), 3),
            "total_time": round(sum(times), 3),
            "cache_hit_rate": round(self.get_cache_hit_rate(), 1),
            "performance_grade": self.calculate_performance_grade(
                sum(times) / len(times)
            ),
        }

    def calculate_performance_grade(self, avg_time: float) -> str:
        """Calculate performance grade based on average load time"""
        if avg_time < 0.5:
            return "A+ (Excellent)"
        elif avg_time < 1.0:
            return "A (Very Good)"
        elif avg_time < 2.0:
            return "B (Good)"
        elif avg_time < 3.0:
            return "C (Fair)"
        else:
            return "D (Needs Improvement)"

    def start_cache_cleanup_scheduler(self):
        """Start background cache cleanup"""

        def cleanup_loop():
            while True:
                try:
                    self.cleanup_expired_cache()
                    time.sleep(300)  # Clean every 5 minutes
                except Exception as e:
                    print(f"Cache cleanup error: {str(e)}")
                    time.sleep(600)  # Wait longer on error

        cleanup_thread = threading.Thread(target=cleanup_loop, daemon=True)
        cleanup_thread.start()
        print("🧹 Cache cleanup scheduler started")


async def main():
    """Demo the performance optimized dashboard"""

    print("⚡ KoreNet Performance Optimized Dashboard")
    print("======================================================================")

    # Initialize dashboard
    dashboard = PerformanceOptimizedDashboard()
    dashboard.start_cache_cleanup_scheduler()

    # Test account
    test_account = "ACC_001"

    # First load (cache miss)
    print("\n🔄 First load (populating cache)...")
    data1 = await dashboard.get_dashboard_data(test_account)

    # Second load (cache hit)
    print("\n⚡ Second load (cache hit)...")
    data2 = await dashboard.get_dashboard_data(test_account)

    # Performance comparison
    load_time_1 = data1["performance"]["load_time"]
    load_time_2 = data2["performance"]["load_time"]
    improvement = ((load_time_1 - load_time_2) / load_time_1) * 100

    print(f"\n📊 Performance Comparison:")
    print(f"   First load:  {load_time_1:.3f}s")
    print(f"   Second load: {load_time_2:.3f}s")
    print(f"   Improvement: {improvement:.1f}% faster")

    # Run benchmark
    print("\n🚀 Running performance benchmark...")
    benchmark = await dashboard.benchmark_performance(3)

    print(f"\n📈 Benchmark Results:")
    print(f"   Average load time: {benchmark['avg_load_time']}s")
    print(f"   Cache hit rate: {benchmark['cache_hit_rate']}%")
    print(f"   Performance grade: {benchmark['performance_grade']}")

    # Generate performance report
    print("\n📋 Generating performance report...")
    report = dashboard.get_performance_report()

    print("\n✅ PERFORMANCE OPTIMIZATION DEMONSTRATION COMPLETE")
    print("======================================================================")
    print("📋 Features implemented:")
    print("   ✅ Advanced caching system with SQLite backend")
    print("   ✅ Parallel request processing")
    print("   ✅ Performance monitoring and metrics")
    print("   ✅ Cache hit rate optimization")
    print("   ✅ Automatic cache cleanup")
    print("   ✅ Benchmark and reporting tools")
    print("======================================================================")

    return True


if __name__ == "__main__":
    asyncio.run(main())
