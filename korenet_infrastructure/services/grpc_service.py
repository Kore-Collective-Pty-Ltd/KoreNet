"""
KoreNet gRPC Service Layer

Exposes the payment pipeline as gRPC for low-latency integrations.

Features:
- Payment submission and status queries via gRPC
- BIC validation service
- FX rate queries
- Compliance check requests
- Streaming payment status updates
- Health check service

Note: This module provides the gRPC service definitions and handlers.
The actual .proto compilation is handled at build time. This module
uses a JSON-over-gRPC approach for maximum compatibility.
"""

import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("KoreNet.gRPC")


class GrpcMethodType(Enum):
    """gRPC method types."""
    UNARY = "UNARY"
    SERVER_STREAM = "SERVER_STREAM"
    CLIENT_STREAM = "CLIENT_STREAM"
    BIDI_STREAM = "BIDI_STREAM"


@dataclass
class GrpcMethod:
    """Definition of a gRPC method."""
    name: str = ""
    service: str = ""
    method_type: GrpcMethodType = GrpcMethodType.UNARY
    description: str = ""
    request_schema: Dict[str, Any] = field(default_factory=dict)
    response_schema: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "service": self.service,
            "method_type": self.method_type.value,
            "description": self.description,
            "request_schema": self.request_schema,
            "response_schema": self.response_schema,
        }


@dataclass
class GrpcCall:
    """Record of a gRPC call."""
    call_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    method: str = ""
    service: str = ""
    request: Dict[str, Any] = field(default_factory=dict)
    response: Dict[str, Any] = field(default_factory=dict)
    status_code: int = 0  # 0 = OK
    error: str = ""
    duration_ms: float = 0.0
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "call_id": self.call_id,
            "method": self.method,
            "service": self.service,
            "status_code": self.status_code,
            "error": self.error,
            "duration_ms": self.duration_ms,
            "timestamp": self.timestamp,
        }


class KoreNetGrpcService:
    """
    gRPC service layer for KoreNet.

    Provides a structured interface for exposing payment pipeline
    operations via gRPC. Handlers are registered for each method
    and can be invoked directly or through a gRPC server.
    """

    def __init__(self) -> None:
        self._methods: Dict[str, GrpcMethod] = {}
        self._handlers: Dict[str, Callable] = {}
        self._call_history: List[GrpcCall] = []
        self._register_default_methods()
        logger.info("KoreNetGrpcService initialized with %d methods", len(self._methods))

    def _register_default_methods(self) -> None:
        """Register all default gRPC service methods."""
        methods = [
            GrpcMethod(
                name="SubmitPayment",
                service="KoreNetPaymentService",
                method_type=GrpcMethodType.UNARY,
                description="Submit a payment for processing",
                request_schema={
                    "amount": "float",
                    "currency": "string",
                    "sender_name": "string",
                    "sender_bic": "string",
                    "sender_account": "string",
                    "beneficiary_name": "string",
                    "beneficiary_account": "string",
                    "receiver_bic": "string",
                    "payment_type": "string",
                },
                response_schema={
                    "kore_id": "string",
                    "uetr": "string",
                    "status": "string",
                    "state_transitions": "int",
                },
            ),
            GrpcMethod(
                name="GetPaymentStatus",
                service="KoreNetPaymentService",
                method_type=GrpcMethodType.UNARY,
                description="Get current status of a payment by Kore ID",
                request_schema={"kore_id": "string"},
                response_schema={"kore_id": "string", "status": "string", "details": "object"},
            ),
            GrpcMethod(
                name="ValidateBIC",
                service="KoreNetValidationService",
                method_type=GrpcMethodType.UNARY,
                description="Validate a BIC/SWIFT code",
                request_schema={"bic": "string"},
                response_schema={"valid": "bool", "bank_name": "string", "country": "string"},
            ),
            GrpcMethod(
                name="GetFXRate",
                service="KoreNetFXService",
                method_type=GrpcMethodType.UNARY,
                description="Get FX rate for a currency pair",
                request_schema={"from_currency": "string", "to_currency": "string"},
                response_schema={"rate": "float", "source": "string", "timestamp": "string"},
            ),
            GrpcMethod(
                name="RunComplianceCheck",
                service="KoreNetComplianceService",
                method_type=GrpcMethodType.UNARY,
                description="Run compliance checks on a transaction",
                request_schema={
                    "amount": "float",
                    "currency": "string",
                    "sender_name": "string",
                    "sender_bic": "string",
                    "beneficiary_name": "string",
                    "receiver_bic": "string",
                },
                response_schema={
                    "approved": "bool",
                    "aml_clear": "bool",
                    "pep_clear": "bool",
                    "sanctions_clear": "bool",
                    "risk_level": "string",
                },
            ),
            GrpcMethod(
                name="StreamPaymentUpdates",
                service="KoreNetPaymentService",
                method_type=GrpcMethodType.SERVER_STREAM,
                description="Stream real-time payment status updates",
                request_schema={"kore_id": "string"},
                response_schema={"kore_id": "string", "state": "string", "timestamp": "string"},
            ),
            GrpcMethod(
                name="HealthCheck",
                service="KoreNetHealthService",
                method_type=GrpcMethodType.UNARY,
                description="Check gRPC service health",
                request_schema={},
                response_schema={"status": "string", "services": "object"},
            ),
            GrpcMethod(
                name="SchedulePayment",
                service="KoreNetSchedulerService",
                method_type=GrpcMethodType.UNARY,
                description="Schedule a future-dated payment",
                request_schema={
                    "amount": "float",
                    "currency": "string",
                    "sender_bic": "string",
                    "beneficiary_account": "string",
                    "receiver_bic": "string",
                    "scheduled_for": "string",
                    "recurrence": "string",
                },
                response_schema={"schedule_id": "string", "status": "string"},
            ),
        ]
        for method in methods:
            key = f"{method.service}/{method.name}"
            self._methods[key] = method

    def register_handler(self, service: str, method: str, handler: Callable) -> None:
        """Register a handler for a gRPC method."""
        key = f"{service}/{method}"
        self._handlers[key] = handler
        logger.debug("Handler registered: %s", key)

    def invoke(self, service: str, method: str, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Invoke a gRPC method directly.

        This provides a programmatic interface identical to what
        a gRPC client would use, for testing and internal use.
        """
        import time as _time
        key = f"{service}/{method}"
        start = _time.time()

        call = GrpcCall(
            method=method,
            service=service,
            request=request,
        )

        handler = self._handlers.get(key)
        if not handler:
            call.status_code = 12  # UNIMPLEMENTED
            call.error = f"Method not implemented: {key}"
            call.duration_ms = (_time.time() - start) * 1000
            self._call_history.append(call)
            return {"error": call.error, "status_code": 12}

        try:
            response = handler(request)
            call.response = response
            call.status_code = 0  # OK
            call.duration_ms = (_time.time() - start) * 1000
            self._call_history.append(call)
            return response
        except Exception as exc:
            call.status_code = 13  # INTERNAL
            call.error = str(exc)
            call.duration_ms = (_time.time() - start) * 1000
            self._call_history.append(call)
            return {"error": str(exc), "status_code": 13}

    def list_services(self) -> Dict[str, List[Dict[str, Any]]]:
        """List all registered gRPC services and their methods."""
        services: Dict[str, List[Dict[str, Any]]] = {}
        for key, method in self._methods.items():
            if method.service not in services:
                services[method.service] = []
            info = method.to_dict()
            info["has_handler"] = key in self._handlers
            services[method.service].append(info)
        return services

    def get_call_history(self, limit: int = 100, service: Optional[str] = None,
                         method: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get gRPC call history."""
        calls = self._call_history[:]
        if service:
            calls = [c for c in calls if c.service == service]
        if method:
            calls = [c for c in calls if c.method == method]
        calls.sort(key=lambda c: c.timestamp, reverse=True)
        return [c.to_dict() for c in calls[:limit]]

    def get_dashboard(self) -> Dict[str, Any]:
        """Get gRPC service dashboard data."""
        total_calls = len(self._call_history)
        success_calls = sum(1 for c in self._call_history if c.status_code == 0)
        error_calls = sum(1 for c in self._call_history if c.status_code != 0)
        avg_latency = (
            sum(c.duration_ms for c in self._call_history) / total_calls
            if total_calls > 0 else 0.0
        )

        return {
            "total_methods": len(self._methods),
            "registered_handlers": len(self._handlers),
            "total_calls": total_calls,
            "success_calls": success_calls,
            "error_calls": error_calls,
            "avg_latency_ms": round(avg_latency, 2),
            "services": {
                svc: len(methods)
                for svc, methods in self.list_services().items()
            },
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
