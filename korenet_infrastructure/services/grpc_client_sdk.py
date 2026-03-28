"""
KoreNet gRPC Client SDK

Python client library for the KoreNet gRPC service layer.

Features:
- Type-safe method invocations
- Automatic retry with configurable backoff
- Response deserialization
- Error handling with gRPC status codes
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.gRPC.Client")


@dataclass
class GrpcClientConfig:
    """Configuration for the gRPC client."""
    host: str = "localhost"
    port: int = 50051
    timeout_seconds: float = 30.0
    max_retries: int = 3
    retry_backoff_base: float = 1.0
    retry_backoff_max: float = 10.0
    api_base_url: str = ""
    auth_token: str = ""
    metadata: Dict[str, str] = field(default_factory=dict)


@dataclass
class GrpcResponse:
    """Response from a gRPC call."""
    data: Dict[str, Any] = field(default_factory=dict)
    status_code: int = 0
    error: str = ""
    duration_ms: float = 0.0
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @property
    def ok(self) -> bool:
        return self.status_code == 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "data": self.data,
            "status_code": self.status_code,
            "error": self.error,
            "ok": self.ok,
            "duration_ms": self.duration_ms,
            "request_id": self.request_id,
            "timestamp": self.timestamp,
        }


class KoreNetClient:
    """
    gRPC client SDK for KoreNet.

    Provides a type-safe interface for calling KoreNet gRPC services.
    Can connect via REST gateway or direct gRPC.

    Usage:
        client = KoreNetClient(config=GrpcClientConfig(
            api_base_url="http://localhost:8000",
            auth_token="your-jwt-token",
        ))
        resp = client.submit_payment(amount=10.0, currency="ZAR", ...)
        rate = client.get_fx_rate("ZAR", "USD")
    """

    def __init__(self, config: Optional[GrpcClientConfig] = None) -> None:
        self._config = config or GrpcClientConfig()
        self._call_count = 0
        self._error_count = 0
        self._total_latency_ms = 0.0
        logger.info("KoreNetClient initialized (host=%s:%d)", self._config.host, self._config.port)

    def _invoke(self, service: str, method: str, request: Dict[str, Any]) -> GrpcResponse:
        """Invoke a gRPC method with retry logic."""
        start = time.time()
        last_error = ""

        for attempt in range(1, self._config.max_retries + 1):
            try:
                result = self._do_invoke(service, method, request)
                duration = (time.time() - start) * 1000
                self._call_count += 1
                self._total_latency_ms += duration

                if "error" in result and result.get("status_code", 0) != 0:
                    resp = GrpcResponse(
                        data=result,
                        status_code=result.get("status_code", 13),
                        error=result.get("error", ""),
                        duration_ms=duration,
                    )
                    self._error_count += 1
                    return resp

                return GrpcResponse(data=result, duration_ms=duration)
            except Exception as exc:
                last_error = str(exc)
                if attempt < self._config.max_retries:
                    delay = min(
                        self._config.retry_backoff_base * (2 ** (attempt - 1)),
                        self._config.retry_backoff_max,
                    )
                    time.sleep(delay)

        duration = (time.time() - start) * 1000
        self._call_count += 1
        self._error_count += 1
        self._total_latency_ms += duration
        return GrpcResponse(
            status_code=14,
            error=f"All {self._config.max_retries} retries failed: {last_error}",
            duration_ms=duration,
        )

    def _do_invoke(self, service: str, method: str, request: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a single gRPC invocation via REST gateway."""
        import json
        import urllib.request
        import urllib.error

        if not self._config.api_base_url:
            return {"error": "No API base URL configured", "status_code": 14}

        url = f"{self._config.api_base_url}/api/v1/grpc/invoke"
        payload = json.dumps({
            "service": service,
            "method": method,
            "request": request,
        })
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "KoreNet-gRPC-Client-SDK/7777.7.7",
        }
        if self._config.auth_token:
            headers["Authorization"] = f"Bearer {self._config.auth_token}"
        for k, v in self._config.metadata.items():
            headers[k] = v

        req = urllib.request.Request(url, data=payload.encode(), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=self._config.timeout_seconds) as resp:
            return json.loads(resp.read().decode())

    def submit_payment(
        self,
        amount: float,
        currency: str = "ZAR",
        sender_name: str = "",
        sender_bic: str = "",
        sender_account: str = "",
        beneficiary_name: str = "",
        beneficiary_account: str = "",
        receiver_bic: str = "",
        payment_type: str = "EFT",
    ) -> GrpcResponse:
        """Submit a payment for processing."""
        return self._invoke("KoreNetPaymentService", "SubmitPayment", {
            "amount": amount, "currency": currency,
            "sender_name": sender_name, "sender_bic": sender_bic,
            "sender_account": sender_account,
            "beneficiary_name": beneficiary_name,
            "beneficiary_account": beneficiary_account,
            "receiver_bic": receiver_bic, "payment_type": payment_type,
        })

    def get_payment_status(self, kore_id: str) -> GrpcResponse:
        """Get payment status by Kore ID."""
        return self._invoke("KoreNetPaymentService", "GetPaymentStatus", {"kore_id": kore_id})

    def validate_bic(self, bic: str) -> GrpcResponse:
        """Validate a BIC/SWIFT code."""
        return self._invoke("KoreNetValidationService", "ValidateBIC", {"bic": bic})

    def get_fx_rate(self, from_currency: str, to_currency: str) -> GrpcResponse:
        """Get FX rate for a currency pair."""
        return self._invoke("KoreNetFXService", "GetFXRate", {
            "from_currency": from_currency, "to_currency": to_currency,
        })

    def run_compliance_check(
        self,
        amount: float,
        currency: str = "ZAR",
        sender_name: str = "",
        sender_bic: str = "",
        beneficiary_name: str = "",
        receiver_bic: str = "",
    ) -> GrpcResponse:
        """Run compliance checks on a transaction."""
        return self._invoke("KoreNetComplianceService", "RunComplianceCheck", {
            "amount": amount, "currency": currency,
            "sender_name": sender_name, "sender_bic": sender_bic,
            "beneficiary_name": beneficiary_name, "receiver_bic": receiver_bic,
        })

    def schedule_payment(
        self,
        amount: float,
        currency: str = "ZAR",
        sender_bic: str = "",
        beneficiary_account: str = "",
        receiver_bic: str = "",
        scheduled_for: str = "",
        recurrence: str = "ONCE",
    ) -> GrpcResponse:
        """Schedule a future-dated payment."""
        return self._invoke("KoreNetSchedulerService", "SchedulePayment", {
            "amount": amount, "currency": currency,
            "sender_bic": sender_bic, "beneficiary_account": beneficiary_account,
            "receiver_bic": receiver_bic,
            "scheduled_for": scheduled_for, "recurrence": recurrence,
        })

    def health_check(self) -> GrpcResponse:
        """Check gRPC service health."""
        return self._invoke("KoreNetHealthService", "HealthCheck", {})

    def get_metrics(self) -> Dict[str, Any]:
        """Get SDK usage metrics."""
        return {
            "total_calls": self._call_count,
            "error_count": self._error_count,
            "success_count": self._call_count - self._error_count,
            "error_rate": (
                self._error_count / self._call_count
                if self._call_count > 0 else 0.0
            ),
            "avg_latency_ms": (
                self._total_latency_ms / self._call_count
                if self._call_count > 0 else 0.0
            ),
            "config": {
                "host": self._config.host,
                "port": self._config.port,
                "max_retries": self._config.max_retries,
            },
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_metrics()
