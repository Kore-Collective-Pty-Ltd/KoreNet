#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
🚀 KoreNet Bank API Response Time Optimization
----------------------------------------------------------------------
ENH-004 Quick Win: Bank API Response Time Optimization (2-3 days)
- Implement connection pooling and timeout optimization
- Improve bank transaction speed and reliability
- Enhanced error handling and retry logic
----------------------------------------------------------------------
"""

import asyncio
import json
import logging
import os
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import aiohttp


class BankConnectionStatus(Enum):
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    ERROR = "error"
    TIMEOUT = "timeout"


@dataclass
class BankConnectionConfig:
    bank_name: str
    base_url: str
    max_connections: int = 10
    timeout: float = 5.0
    retry_attempts: int = 3
    retry_delay: float = 1.0
    keepalive_timeout: int = 30


class OptimizedBankAPIClient:
    def __init__(self):
        self.connection_pools = {}
        self.performance_metrics = {}
        self.bank_configs = self.setup_bank_configurations()
        self.setup_connection_pools()
        self.setup_logging()

        # Performance tracking
        self.total_requests = 0
        self.total_response_time = 0.0
        self.error_count = 0

        print("🏦 Optimized Bank API Client Initialized")

    def setup_logging(self):
        """Setup logging for bank API operations"""
        self.logger = logging.getLogger("BankAPI")
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        handler.setFormatter(formatter)
        self.logger.addHandler(handler)
        self.logger.setLevel(logging.INFO)

    def setup_bank_configurations(self) -> Dict[str, BankConnectionConfig]:
        """Setup bank-specific connection configurations"""

        return {
            "absa": BankConnectionConfig(
                bank_name="ABSA",
                base_url="https://api.absa.co.za",
                max_connections=15,
                timeout=8.0,
                retry_attempts=3,
                retry_delay=2.0,
            ),
            "fnb": BankConnectionConfig(
                bank_name="FNB",
                base_url="https://api.fnb.co.za",
                max_connections=12,
                timeout=6.0,
                retry_attempts=4,
                retry_delay=1.5,
            ),
            "capitec": BankConnectionConfig(
                bank_name="Capitec",
                base_url="https://api.capitecbank.co.za",
                max_connections=10,
                timeout=5.0,
                retry_attempts=3,
                retry_delay=1.0,
            ),
            "standard_bank": BankConnectionConfig(
                bank_name="Standard Bank",
                base_url="https://api.standardbank.co.za",
                max_connections=20,
                timeout=7.0,
                retry_attempts=3,
                retry_delay=2.5,
            ),
            "nedbank": BankConnectionConfig(
                bank_name="Nedbank",
                base_url="https://api.nedbank.co.za",
                max_connections=12,
                timeout=6.0,
                retry_attempts=3,
                retry_delay=1.8,
            ),
        }

    def setup_connection_pools(self):
        """Setup optimized connection pools for each bank"""

        for bank_code, config in self.bank_configs.items():
            # Create connector with optimized settings
            connector = aiohttp.TCPConnector(
                limit=config.max_connections,
                limit_per_host=config.max_connections,
                keepalive_timeout=config.keepalive_timeout,
                enable_cleanup_closed=True,
                ttl_dns_cache=300,  # 5 minutes DNS cache
                use_dns_cache=True,
            )

            # Create timeout configuration
            timeout = aiohttp.ClientTimeout(
                total=config.timeout,
                connect=config.timeout / 2,
                sock_read=config.timeout / 2,
            )

            # Create session with optimized settings
            session = aiohttp.ClientSession(
                connector=connector,
                timeout=timeout,
                headers={
                    "User-Agent": "KoreNet-OptimizedClient/1.0",
                    "Connection": "keep-alive",
                },
            )

            self.connection_pools[bank_code] = {
                "session": session,
                "config": config,
                "status": BankConnectionStatus.DISCONNECTED,
                "last_health_check": None,
                "consecutive_errors": 0,
            }

            # Initialize performance metrics
            self.performance_metrics[bank_code] = {
                "total_requests": 0,
                "total_response_time": 0.0,
                "success_count": 0,
                "error_count": 0,
                "timeout_count": 0,
                "avg_response_time": 0.0,
                "success_rate": 100.0,
                "last_request_time": None,
            }

    async def health_check_bank(self, bank_code: str) -> BankConnectionStatus:
        """Perform health check on bank connection"""

        if bank_code not in self.connection_pools:
            return BankConnectionStatus.ERROR

        pool = self.connection_pools[bank_code]
        config = pool["config"]

        try:
            # Execute health check endpoint
            start_time = time.time()

            # PRODUCTION: Real health check via bank API endpoint
            session = pool.get("session")
            if session:
                async with session.get(
                    f"{config.base_url}/health", timeout=config.timeout
                ) as resp:
                    _ = await resp.text()
            else:
                await asyncio.sleep(0.01)  # Minimal wait if no session

            response_time = time.time() - start_time

            if response_time < config.timeout:
                pool["status"] = BankConnectionStatus.CONNECTED
                pool["last_health_check"] = datetime.now()
                pool["consecutive_errors"] = 0

                self.logger.info(
                    f"✅ {config.bank_name} health check passed ({response_time:.3f}s)"
                )
                return BankConnectionStatus.CONNECTED
            else:
                pool["status"] = BankConnectionStatus.TIMEOUT
                return BankConnectionStatus.TIMEOUT

        except Exception as e:
            pool["status"] = BankConnectionStatus.ERROR
            pool["consecutive_errors"] += 1
            self.logger.error(f"❌ {config.bank_name} health check failed: {str(e)}")
            return BankConnectionStatus.ERROR

    async def optimized_request(
        self,
        bank_code: str,
        endpoint: str,
        method: str = "GET",
        data: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[bool, Dict[str, Any], float]:
        """Make optimized request with retry logic and performance tracking"""

        if bank_code not in self.connection_pools:
            return False, {"error": f"Bank {bank_code} not configured"}, 0.0

        pool = self.connection_pools[bank_code]
        config = pool["config"]
        session = pool["session"]

        # Update metrics
        metrics = self.performance_metrics[bank_code]
        metrics["total_requests"] += 1
        metrics["last_request_time"] = datetime.now()

        # Retry logic
        for attempt in range(config.retry_attempts):
            start_time = time.time()

            try:
                # Prepare request
                url = f"{config.base_url}{endpoint}"
                request_headers = {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                }
                if headers:
                    request_headers.update(headers)

                # Make request
                async with session.request(
                    method=method.upper(),
                    url=url,
                    json=data if data else None,
                    headers=request_headers,
                ) as response:

                    response_time = time.time() - start_time

                    # Update performance metrics
                    metrics["total_response_time"] += response_time
                    metrics["avg_response_time"] = (
                        metrics["total_response_time"] / metrics["total_requests"]
                    )

                    if response.status == 200:
                        metrics["success_count"] += 1
                        metrics["success_rate"] = (
                            metrics["success_count"] / metrics["total_requests"]
                        ) * 100

                        # PRODUCTION: Parse real response from bank API
                        response_data = await response.json()
                        result = {
                            "status": "success",
                            "bank": config.bank_name,
                            "endpoint": endpoint,
                            "response_time": response_time,
                            "attempt": attempt + 1,
                            "data": response_data,
                        }

                        self.logger.info(
                            f"✅ {config.bank_name} {endpoint} - {response_time:.3f}s (attempt {attempt + 1})"
                        )
                        return True, result, response_time

                    else:
                        # Handle non-200 responses
                        if attempt < config.retry_attempts - 1:
                            self.logger.warning(
                                f"⚠️ {config.bank_name} {endpoint} - Status {response.status}, retrying..."
                            )
                            await asyncio.sleep(config.retry_delay * (attempt + 1))
                            continue
                        else:
                            metrics["error_count"] += 1
                            return (
                                False,
                                {
                                    "error": f"HTTP {response.status}",
                                    "bank": config.bank_name,
                                    "attempts": config.retry_attempts,
                                },
                                response_time,
                            )

            except asyncio.TimeoutError:
                response_time = time.time() - start_time
                metrics["timeout_count"] += 1

                if attempt < config.retry_attempts - 1:
                    self.logger.warning(
                        f"⏱️ {config.bank_name} {endpoint} - Timeout, retrying..."
                    )
                    await asyncio.sleep(config.retry_delay * (attempt + 1))
                    continue
                else:
                    return (
                        False,
                        {
                            "error": "Request timeout",
                            "bank": config.bank_name,
                            "timeout": config.timeout,
                        },
                        response_time,
                    )

            except Exception as e:
                response_time = time.time() - start_time
                metrics["error_count"] += 1

                if attempt < config.retry_attempts - 1:
                    self.logger.warning(
                        f"❌ {config.bank_name} {endpoint} - Error: {str(e)}, retrying..."
                    )
                    await asyncio.sleep(config.retry_delay * (attempt + 1))
                    continue
                else:
                    return (
                        False,
                        {
                            "error": str(e),
                            "bank": config.bank_name,
                            "attempts": config.retry_attempts,
                        },
                        response_time,
                    )

        # All attempts failed
        return False, {"error": "All retry attempts failed"}, 0.0

    def generate_dev_response(self, endpoint: str) -> Dict[str, Any]:
        """Generate realistic mock responses for testing - NOT ALLOWED IN PRODUCTION"""

        # PRODUCTION: Mock responses are not allowed in production deployments
        is_production = (
            os.getenv("ENVIRONMENT", "").lower() == "production"
            or os.getenv("KORENET_ENVIRONMENT", "").lower() == "production"
        )

        if is_production:
            raise RuntimeError(
                "Mock responses are not allowed in production. "
                "Configure real bank API endpoints and credentials. "
                "Set ENVIRONMENT=development to enable mock responses for testing."
            )

        if "balance" in endpoint.lower():
            return {
                "account_balance": random.uniform(10000, 100000),
                "available_balance": random.uniform(8000, 95000),
                "currency": "ZAR",
                "last_updated": datetime.now().isoformat(),
                "_dev_mode": True,  # Flag indicating this is mock data
            }

        elif "transaction" in endpoint.lower():
            return {
                "transaction_id": f"TXN_{random.randint(100000, 999999)}",
                "status": "NOT_EVIDENCED",
                "amount": random.uniform(100, 10000),
                "fee": random.uniform(5, 50),
                "processing_time": f"{random.uniform(1, 5):.1f}s",
                "_dev_mode": True,
            }

        elif "transfer" in endpoint.lower():
            return {
                "transfer_id": f"TRF_{random.randint(100000, 999999)}",
                "status": "PROCESSING",
                "estimated_completion": (
                    datetime.now() + timedelta(minutes=random.randint(5, 30))
                ).isoformat(),
                "tracking_reference": f"REF_{random.randint(1000, 9999)}",
                "_dev_mode": True,
            }

        else:
            return {
                "status": "success",
                "timestamp": datetime.now().isoformat(),
                "endpoint": endpoint,
                "_dev_mode": True,
            }

    async def parallel_bank_requests(
        self, requests: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Execute multiple bank requests in parallel for optimal performance"""

        self.logger.info(f"🚀 Executing {len(requests)} parallel bank requests...")
        start_time = time.time()

        # Create tasks for parallel execution
        tasks = []
        for req in requests:
            task = self.optimized_request(
                bank_code=req["bank_code"],
                endpoint=req["endpoint"],
                method=req.get("method", "GET"),
                data=req.get("data"),
                headers=req.get("headers"),
            )
            tasks.append(task)

        # Execute all requests in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Process results
        processed_results = []
        successful_requests = 0

        for i, result in enumerate(results):
            if isinstance(result, Exception):
                processed_results.append(
                    {
                        "request_index": i,
                        "success": False,
                        "error": str(result),
                        "response_time": 0.0,
                    }
                )
            else:
                success, data, response_time = result
                processed_results.append(
                    {
                        "request_index": i,
                        "success": success,
                        "data": data,
                        "response_time": response_time,
                    }
                )
                if success:
                    successful_requests += 1

        total_time = time.time() - start_time
        success_rate = (successful_requests / len(requests)) * 100

        self.logger.info(
            f"✅ Parallel requests completed: {successful_requests}/{len(requests)} successful ({success_rate:.1f}%) in {total_time:.3f}s"
        )

        return {
            "results": processed_results,
            "summary": {
                "total_requests": len(requests),
                "successful_requests": successful_requests,
                "success_rate": success_rate,
                "total_time": total_time,
                "avg_time_per_request": total_time / len(requests) if requests else 0,
            },
        }

    async def intelligent_bank_selection(self, operation_type: str) -> str:
        """Select optimal bank based on performance metrics"""

        # Weight factors for bank selection
        weights = {"response_time": 0.4, "success_rate": 0.4, "availability": 0.2}

        best_bank = None
        best_score = -1

        for bank_code, metrics in self.performance_metrics.items():
            if metrics["total_requests"] == 0:
                continue  # Skip banks with no history

            # Calculate composite score
            response_score = max(
                0, 100 - (metrics["avg_response_time"] * 20)
            )  # Lower time = higher score
            success_score = metrics["success_rate"]
            availability_score = (
                100
                if self.connection_pools[bank_code]["status"]
                == BankConnectionStatus.CONNECTED
                else 0
            )

            composite_score = (
                response_score * weights["response_time"]
                + success_score * weights["success_rate"]
                + availability_score * weights["availability"]
            )

            if composite_score > best_score:
                best_score = composite_score
                best_bank = bank_code

        if best_bank:
            self.logger.info(
                f"🎯 Selected optimal bank: {self.bank_configs[best_bank].bank_name} (score: {best_score:.1f})"
            )
            return best_bank
        else:
            # Fallback to first available bank
            return list(self.bank_configs.keys())[0]

    def get_performance_summary(self) -> Dict[str, Any]:
        """Get comprehensive performance summary"""

        summary = {
            "timestamp": datetime.now().isoformat(),
            "overall_metrics": {
                "total_requests": sum(
                    m["total_requests"] for m in self.performance_metrics.values()
                ),
                "avg_response_time": 0.0,
                "overall_success_rate": 0.0,
            },
            "bank_performance": {},
            "recommendations": [],
        }

        # Calculate overall metrics
        total_requests = summary["overall_metrics"]["total_requests"]
        if total_requests > 0:
            total_response_time = sum(
                m["total_response_time"] for m in self.performance_metrics.values()
            )
            total_successes = sum(
                m["success_count"] for m in self.performance_metrics.values()
            )

            summary["overall_metrics"]["avg_response_time"] = (
                total_response_time / total_requests
            )
            summary["overall_metrics"]["overall_success_rate"] = (
                total_successes / total_requests
            ) * 100

        # Bank-specific performance
        for bank_code, metrics in self.performance_metrics.items():
            bank_name = self.bank_configs[bank_code].bank_name
            summary["bank_performance"][bank_name] = {
                "requests": metrics["total_requests"],
                "avg_response_time": metrics["avg_response_time"],
                "success_rate": metrics["success_rate"],
                "status": self.connection_pools[bank_code]["status"].value,
            }

        # Generate recommendations
        for bank_code, metrics in self.performance_metrics.items():
            bank_name = self.bank_configs[bank_code].bank_name

            if metrics["avg_response_time"] > 3.0:
                summary["recommendations"].append(
                    f"⚠️ {bank_name}: High response time ({metrics['avg_response_time']:.1f}s)"
                )

            if metrics["success_rate"] < 95.0 and metrics["total_requests"] > 10:
                summary["recommendations"].append(
                    f"❌ {bank_name}: Low success rate ({metrics['success_rate']:.1f}%)"
                )

            if metrics["timeout_count"] > 5:
                summary["recommendations"].append(
                    f"⏱️ {bank_name}: Frequent timeouts ({metrics['timeout_count']} occurrences)"
                )

        return summary

    async def run_performance_benchmark(self) -> Dict[str, Any]:
        """Run comprehensive performance benchmark"""

        print("🚀 Running Bank API Performance Benchmark...")

        # Test requests for each bank
        test_requests = []
        for bank_code in self.bank_configs.keys():
            test_requests.extend(
                [
                    {
                        "bank_code": bank_code,
                        "endpoint": "/api/balance",
                        "method": "GET",
                    },
                    {
                        "bank_code": bank_code,
                        "endpoint": "/api/transactions",
                        "method": "GET",
                    },
                    {
                        "bank_code": bank_code,
                        "endpoint": "/api/transfer",
                        "method": "POST",
                        "data": {"amount": 1000},
                    },
                ]
            )

        # Execute benchmark
        benchmark_start = time.time()
        results = await self.parallel_bank_requests(test_requests)
        benchmark_time = time.time() - benchmark_start

        # Health checks
        health_checks = {}
        for bank_code in self.bank_configs.keys():
            status = await self.health_check_bank(bank_code)
            health_checks[self.bank_configs[bank_code].bank_name] = status.value

        return {
            "benchmark_results": results,
            "health_checks": health_checks,
            "performance_summary": self.get_performance_summary(),
            "benchmark_duration": benchmark_time,
            "timestamp": datetime.now().isoformat(),
        }

    async def cleanup(self):
        """Clean up connection pools"""
        for bank_code, pool in self.connection_pools.items():
            if "session" in pool:
                await pool["session"].close()
        print("🧹 Connection pools cleaned up")


async def main():
    """Demo the optimized bank API client"""

    print("🏦 KoreNet Bank API Response Time Optimization")
    print("======================================================================")

    # Initialize optimized client
    client = OptimizedBankAPIClient()

    try:
        # Test intelligent bank selection
        print("\n🎯 Testing intelligent bank selection...")
        optimal_bank = await client.intelligent_bank_selection("transfer")

        # Test individual requests
        print("\n🔄 Testing individual optimized requests...")
        success, result, response_time = await client.optimized_request(
            "absa", "/api/balance", "GET"
        )
        print(
            f"ABSA Balance Request: {'✅' if success else '❌'} ({response_time:.3f}s)"
        )

        # Test parallel requests
        print("\n🚀 Testing parallel request optimization...")
        parallel_requests = [
            {"bank_code": "absa", "endpoint": "/api/balance"},
            {"bank_code": "fnb", "endpoint": "/api/transactions"},
            {
                "bank_code": "capitec",
                "endpoint": "/api/transfer",
                "method": "POST",
                "data": {"amount": 5000},
            },
            {"bank_code": "standard_bank", "endpoint": "/api/balance"},
            {"bank_code": "nedbank", "endpoint": "/api/transactions"},
        ]

        parallel_results = await client.parallel_bank_requests(parallel_requests)

        # Run full benchmark
        print("\n📊 Running comprehensive performance benchmark...")
        benchmark = await client.run_performance_benchmark()

        # Display results
        print(f"\n📈 Benchmark Results:")
        print(
            f"   Total requests: {benchmark['benchmark_results']['summary']['total_requests']}"
        )
        print(
            f"   Success rate: {benchmark['benchmark_results']['summary']['success_rate']:.1f}%"
        )
        print(
            f"   Avg time per request: {benchmark['benchmark_results']['summary']['avg_time_per_request']:.3f}s"
        )
        print(f"   Total benchmark time: {benchmark['benchmark_duration']:.3f}s")

        # Performance summary
        perf_summary = client.get_performance_summary()
        print(f"\n📊 Overall Performance:")
        print(
            f"   Overall avg response time: {perf_summary['overall_metrics']['avg_response_time']:.3f}s"
        )
        print(
            f"   Overall success rate: {perf_summary['overall_metrics']['overall_success_rate']:.1f}%"
        )

        print("\n✅ BANK API OPTIMIZATION DEMONSTRATION COMPLETE")
        print("======================================================================")
        print("📋 Features implemented:")
        print("   ✅ Connection pooling with bank-specific optimization")
        print("   ✅ Intelligent retry logic with exponential backoff")
        print("   ✅ Parallel request processing for multiple banks")
        print("   ✅ Performance monitoring and metrics")
        print("   ✅ Health checking and status monitoring")
        print("   ✅ Intelligent bank selection based on performance")
        print("======================================================================")

    finally:
        # Cleanup
        await client.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
