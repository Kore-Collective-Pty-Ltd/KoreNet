"""
KoreNet Sovereign Observability Module
=======================================
Provides sovereign-grade observability for all KoreNet Python services:

  - Structured JSON logging with mandatory correlationId, severity, source, timestamp
  - Correlation ID propagation via X-Correlation-Id / X-Kore-Id headers
  - Standardized /healthz and /readyz Flask endpoints
  - Error event routing to Azure Service Bus topics
  - KoreChain/ESC event publishing
  - Prometheus metrics endpoint (/metrics)
  - Audit trail logging

Usage in any Python service:
    from korenet_observability import KoreObservability, KoreSovereignLogger

    obs = KoreObservability(service_name="my-service", service_version="77.7.38")
    obs.init_app(app)  # Flask app

    log = KoreSovereignLogger("my-service")
    log.info("Payment processed", operation="process_payment", kore_id="K-123")
    await log.error_async("Payment failed", operation="process_payment", exc=e)
"""
from __future__ import annotations

import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from functools import wraps
from typing import Any, Dict, Optional

import requests as _requests
from flask import Flask, Response, g, jsonify, request

# ─── Service Bus Error Topics ─────────────────────────────────────────────────
ERROR_TOPICS: Dict[str, str] = {
    "payment": "korenet-payment-errors",
    "settlement": "korenet-settlement-errors",
    "compliance": "korenet-compliance-errors",
    "infrastructure": "korenet-infrastructure-errors",
    "vault": "korenet-vault-errors",
    "auth": "korenet-vault-errors",
}
DEFAULT_ERROR_TOPIC = "korenet-infrastructure-errors"

# ─── Chain Event Topics ────────────────────────────────────────────────────────
CHAIN_TOPICS: Dict[str, str] = {
    "chain": "korenet-chain-events",
    "escrow": "korenet-escrow-events",
    "settlement": "korenet-settlement-events",
    "payment": "korenet-payment-events",
    "vault": "korenet-vault-events",
    "compliance": "korenet-compliance-events",
}

_PROCESS_START = time.monotonic()


# ─── Structured JSON Logger ────────────────────────────────────────────────────

class KoreSovereignLogger:
    """
    Sovereign structured logger for KoreNet Python services.
    Every log line is a JSON object with correlationId, severity, source, timestamp.
    Never use print() or unstructured logging in production paths.
    """

    def __init__(self, service_name: str, service_version: str = "77.7.38"):
        self._service = service_name
        self._version = service_version
        self._inner = logging.getLogger(service_name)
        self._sb_conn = (
            os.getenv("AZURE_SERVICEBUS_CONNECTION_STRING")
            or os.getenv("KORENET_SERVICEBUS_CONNECTION_STRING")
        )

    def _correlation_id(self) -> str:
        try:
            return g.get("correlation_id") or "no-correlation"  # type: ignore[attr-defined]
        except RuntimeError:
            return "no-correlation"

    def _entry(
        self,
        severity: str,
        message: str,
        operation: str,
        **extra: Any,
    ) -> Dict[str, Any]:
        return {
            "severity": severity,
            "message": message,
            "operation": operation,
            "source": self._service,
            "version": self._version,
            "correlationId": self._correlation_id(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **{k: v for k, v in extra.items() if v is not None},
        }

    def info(self, message: str, operation: str = "general", **ctx: Any) -> None:
        entry = self._entry("INFO", message, operation, **ctx)
        self._inner.info(json.dumps(entry))

    def warning(self, message: str, operation: str = "general", **ctx: Any) -> None:
        entry = self._entry("WARNING", message, operation, **ctx)
        self._inner.warning(json.dumps(entry))

    def error(
        self,
        message: str,
        operation: str = "general",
        exc: Optional[Exception] = None,
        category: str = "infrastructure",
        **ctx: Any,
    ) -> None:
        entry = self._entry("ERROR", message, operation, **ctx)
        if exc is not None:
            import traceback
            entry["error"] = {
                "type": type(exc).__name__,
                "message": str(exc),
                "stackTrace": traceback.format_exc(),
            }
        self._inner.error(json.dumps(entry))
        self._publish_error_event(entry, category, severity="Error")

    def critical(
        self,
        message: str,
        operation: str = "general",
        exc: Optional[Exception] = None,
        category: str = "infrastructure",
        **ctx: Any,
    ) -> None:
        entry = self._entry("CRITICAL", message, operation, **ctx)
        if exc is not None:
            import traceback
            entry["error"] = {
                "type": type(exc).__name__,
                "message": str(exc),
                "stackTrace": traceback.format_exc(),
            }
        self._inner.critical(json.dumps(entry))
        self._publish_error_event(entry, category, severity="Critical")

    def audit(
        self,
        action: str,
        resource: str,
        outcome: str,
        actor_id: Optional[str] = None,
        kore_id: Optional[str] = None,
        **metadata: Any,
    ) -> None:
        entry = {
            "type": "audit",
            "auditId": uuid.uuid4().hex,
            "correlationId": self._correlation_id(),
            "action": action,
            "resource": resource,
            "outcome": outcome,
            "actorId": actor_id,
            "koreId": kore_id,
            "serviceName": self._service,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "metadata": {k: v for k, v in metadata.items() if v is not None},
        }
        self._inner.info(json.dumps(entry))

    def chain_event(
        self,
        event_type: str,
        event_id: Optional[str] = None,
        topic: str = "chain",
        **payload: Any,
    ) -> None:
        eid = event_id or uuid.uuid4().hex
        entry = {
            "type": "chain_event",
            "eventType": event_type,
            "eventId": eid,
            "correlationId": self._correlation_id(),
            "serviceName": self._service,
            "topic": CHAIN_TOPICS.get(topic, CHAIN_TOPICS["chain"]),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": {k: v for k, v in payload.items() if v is not None},
        }
        self._inner.info(json.dumps(entry))
        self._publish_chain_event(entry, topic)

    # ─── Internal Service Bus publishing ──────────────────────────────────────

    def _publish_error_event(
        self, entry: Dict[str, Any], category: str, severity: str = "Error"
    ) -> None:
        if not self._sb_conn:
            return
        topic = ERROR_TOPICS.get(category, DEFAULT_ERROR_TOPIC)
        event = {
            "correlationId": entry.get("correlationId"),
            "severity": severity,
            "topic": topic,
            "source": self._service,
            "timestamp": entry.get("timestamp"),
            "error": {
                "code": entry.get("operation", "unknown"),
                "message": entry.get("message"),
                "category": category,
            },
            "context": entry.get("error"),
        }
        self._send_to_servicebus(topic, event)

    def _publish_chain_event(self, entry: Dict[str, Any], topic_key: str) -> None:
        if not self._sb_conn:
            return
        topic = CHAIN_TOPICS.get(topic_key, CHAIN_TOPICS["chain"])
        self._send_to_servicebus(topic, entry)

    def _send_to_servicebus(self, topic: str, payload: Dict[str, Any]) -> None:
        """Fire-and-forget Service Bus publish via REST API."""
        try:
            # Parse connection string for namespace
            parts = dict(
                p.split("=", 1) for p in self._sb_conn.split(";") if "=" in p
            )
            namespace = parts.get("Endpoint", "").replace("sb://", "").rstrip("/")
            sas_name = parts.get("SharedAccessKeyName", "")
            sas_key = parts.get("SharedAccessKey", "")
            if not all([namespace, sas_name, sas_key]):
                return

            import base64, hmac, hashlib, urllib.parse, time
            expiry = int(time.time()) + 300
            uri = f"https://{namespace}/{topic}/messages"
            string_to_sign = urllib.parse.quote_plus(uri) + "\n" + str(expiry)
            key_bytes = base64.b64decode(sas_key)
            sig = base64.b64encode(
                hmac.new(key_bytes, string_to_sign.encode("utf-8"), hashlib.sha256).digest()
            ).decode("utf-8")
            token = (
                f"SharedAccessSignature sr={urllib.parse.quote_plus(uri)}"
                f"&sig={urllib.parse.quote_plus(sig)}"
                f"&se={expiry}&skn={sas_name}"
            )
            _requests.post(
                uri,
                data=json.dumps(payload),
                headers={"Authorization": token, "Content-Type": "application/json"},
                timeout=5,
            )
        except Exception:
            pass  # Never throw — logging must not break the service


# ─── Correlation Context ───────────────────────────────────────────────────────

class CorrelationContext:
    """Flask g-scoped correlation context helpers."""

    HEADER_CORRELATION_ID = "X-Correlation-Id"
    HEADER_REQUEST_ID = "X-Request-Id"
    HEADER_KORE_ID = "X-Kore-Id"
    HEADER_UETR = "X-UETR"
    HEADER_CORRIDOR = "X-Corridor"
    HEADER_TRACE_ID = "X-Trace-Id"

    @classmethod
    def extract_or_create(cls) -> str:
        cid = (
            request.headers.get(cls.HEADER_CORRELATION_ID)
            or request.headers.get(cls.HEADER_REQUEST_ID)
            or uuid.uuid4().hex
        )
        g.correlation_id = cid
        g.kore_id = request.headers.get(cls.HEADER_KORE_ID)
        g.uetr = request.headers.get(cls.HEADER_UETR)
        g.corridor = request.headers.get(cls.HEADER_CORRIDOR)
        g.trace_id = request.headers.get(cls.HEADER_TRACE_ID)
        return cid


# ─── KoreObservability Flask integration ─────────────────────────────────────

class KoreObservability:
    """
    Master observability initializer for Flask services.
    Call obs.init_app(app) in your Flask service setup to get:
      - /healthz endpoint
      - /readyz endpoint
      - /metrics endpoint (Prometheus-compatible)
      - Correlation ID propagation for every request
      - Structured access logging
    """

    def __init__(
        self,
        service_name: str,
        service_version: str = "77.7.38",
        health_checks: Optional[Dict[str, Any]] = None,
    ):
        self.service_name = service_name
        self.service_version = service_version
        self.health_checks = health_checks or {}
        self.logger = KoreSovereignLogger(service_name, service_version)
        self._request_count = 0
        self._error_count = 0

    def init_app(self, app: Flask) -> None:
        app.before_request(self._before_request)
        app.after_request(self._after_request)

        # Register health and metrics endpoints
        @app.route("/healthz")
        @app.route("/health")
        def healthz():  # type: ignore[return]
            return self._health_response(readiness=False)

        @app.route("/readyz")
        def readyz():  # type: ignore[return]
            return self._health_response(readiness=True)

        @app.route("/metrics")
        def metrics():  # type: ignore[return]
            uptime = int(time.monotonic() - _PROCESS_START)
            body = (
                f"# HELP korenet_requests_total Total HTTP requests\n"
                f"# TYPE korenet_requests_total counter\n"
                f'korenet_requests_total{{service="{self.service_name}"}} {self._request_count}\n'
                f"# HELP korenet_errors_total Total error count\n"
                f"# TYPE korenet_errors_total counter\n"
                f'korenet_errors_total{{service="{self.service_name}"}} {self._error_count}\n'
                f"# HELP korenet_uptime_seconds Service uptime in seconds\n"
                f"# TYPE korenet_uptime_seconds gauge\n"
                f'korenet_uptime_seconds{{service="{self.service_name}",version="{self.service_version}"}} {uptime}\n'
                f"# HELP korenet_service_up Service up indicator\n"
                f"# TYPE korenet_service_up gauge\n"
                f'korenet_service_up{{service="{self.service_name}"}} 1\n'
            )
            return Response(body, mimetype="text/plain")

        self.logger.info(
            f"{self.service_name} v{self.service_version} observability initialized",
            operation="init_app",
        )

    def _before_request(self) -> None:
        g.request_start = time.monotonic()
        cid = CorrelationContext.extract_or_create()
        g.correlation_id = cid
        self._request_count += 1

    def _after_request(self, response: Response) -> Response:
        duration_ms = int((time.monotonic() - g.get("request_start", time.monotonic())) * 1000)
        path = request.path
        exempt = {"/healthz", "/health", "/readyz", "/metrics", "/favicon.ico"}
        if path not in exempt and not path.startswith("/static"):
            self.logger.info(
                f"{request.method} {path} → {response.status_code} ({duration_ms}ms)",
                operation="http_request",
                method=request.method,
                path=path,
                status_code=response.status_code,
                duration_ms=duration_ms,
            )
            if response.status_code >= 500:
                self._error_count += 1

        # Propagate correlation ID in response
        cid = g.get("correlation_id")
        if cid:
            response.headers.set("X-Correlation-Id", cid)
        return response

    def _health_response(self, readiness: bool = False) -> Response:
        uptime = int(time.monotonic() - _PROCESS_START)
        checks: Dict[str, Any] = {}

        if readiness:
            for name, check_fn in self.health_checks.items():
                try:
                    result = check_fn()
                    checks[name] = {"status": "healthy" if result else "unhealthy"}
                except Exception as exc:
                    checks[name] = {"status": "unhealthy", "error": str(exc)}

        overall = "healthy"
        if readiness and any(c.get("status") != "healthy" for c in checks.values()):
            overall = "unhealthy"

        payload = {
            "status": overall,
            "scope": "readiness" if readiness else "process_liveness",
            "note": (
                None
                if checks
                else "no dependency checks registered — process liveness only; "
                "asserts nothing about upstreams, replicas, or settlement state"
            ),
            "serviceName": self.service_name,
            "version": self.service_version,
            "correlationId": g.get("correlation_id", uuid.uuid4().hex),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "uptimeSeconds": uptime,
            "environment": os.getenv("FLASK_ENV", "production"),
            "region": os.getenv("AZURE_REGION", "southafricanorth"),
            "cluster": os.getenv("CLUSTER_NAME", "korenetprod"),
            "components": checks,
        }
        status_code = 200 if overall == "healthy" else 503
        return Response(
            json.dumps(payload),
            status=status_code,
            mimetype="application/json",
        )


# ─── Decorator: sovereign error boundary ─────────────────────────────────────

def sovereign_boundary(
    log: KoreSovereignLogger,
    operation: str,
    category: str = "infrastructure",
):
    """
    Decorator that wraps a Flask route or service function with sovereign error handling.
    Any unhandled exception is logged as CRITICAL, published to Service Bus, and re-raised.

    Usage:
        @app.route("/pay")
        @sovereign_boundary(log, "process_payment", "payment")
        def pay():
            ...
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except Exception as exc:
                log.critical(
                    f"Unhandled exception in {operation}: {exc}",
                    operation=operation,
                    exc=exc,
                    category=category,
                )
                raise
        return wrapper
    return decorator
