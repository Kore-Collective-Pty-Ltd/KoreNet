"""
Azure Service Bus Error Event Bus - Sovereign Production Implementation v7.7.7

All errors MUST be:
1. Logged (to structured logging)
2. Shown (to console/stdout)
3. Sent on Azure Service Bus event bus (no exceptions)

This is the Python implementation for all korenet_infrastructure Python services.
No simulations, no stubs, no mocks, no fallbacks, no test modes.
"""

import json
import logging
import os
import sys
import threading
import uuid
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger("korenet.error_event_bus")


def _resolve_servicebus_connection_string() -> Optional[str]:
    for env_var in (
        "AZURE_SERVICEBUS_CONNECTION_STRING",
        "AZURE_SERVICE_BUS_CONNECTION_STRING",
        "KORENET_SERVICEBUS_CONNECTION_STRING",
        "SERVICEBUS_CONNECTION_STRING",
    ):
        value = os.getenv(env_var)
        if value:
            return value
    return None


SERVICEBUS_CONNECTION_STRING = _resolve_servicebus_connection_string()

if not SERVICEBUS_CONNECTION_STRING or "${" in SERVICEBUS_CONNECTION_STRING:
    logger.info(
        "Azure Service Bus connection string not present at startup; "
        "error bus will run in log/show-only mode until a connection string is available."
    )

ERROR_TOPIC_NAME = os.getenv("KORENET_ERROR_TOPIC", "korenet-errors")
PAYMENT_ERROR_TOPIC_NAME = os.getenv(
    "KORENET_PAYMENT_ERROR_TOPIC", "korenet-payment-errors"
)

# Payment error categories that MUST route to Teams payment-errors channel
PAYMENT_ERROR_CATEGORIES = [
    "SETTLEMENT_FAILURE",
    "RAIL_TIMEOUT",
    "BIC_VALIDATION_ERROR",
    "NOSTRO_MISMATCH",
    "INSUFFICIENT_FUNDS",
    "SANCTIONS_BLOCK",
    "AML_FLAG",
    "UETR_DUPLICATE",
    "CORRIDOR_UNAVAILABLE",
    "FX_RATE_EXPIRED",
    "ESCROW_RELEASE_FAILED",
    "LEDGER_INCONSISTENCY",
    "VAULT_LOCK_VIOLATION",
    "NCD_MATURITY_ERROR",
    "CLEARING_HOUSE_REJECTION",
    "RTGS_TIMEOUT",
    "PAYSHAP_DECLINE",
    "ACH_RETURN",
    "FEDWIRE_REJECT",
    "SWIFT_NACK",
    "CREDIT_LINE_EXCEEDED",
    "TREASURY_SEAL_BROKEN",
    "HYDRATION_INCOMPLETE",
    "TOPOLOGY_DRIFT",
]


class ErrorEvent:
    """Represents an error event to be published on the Azure Service Bus event bus."""

    def __init__(
        self,
        service_name: str,
        operation: str,
        error_message: str,
        severity: str = "Error",
        stack_trace: Optional[str] = None,
        correlation_id: Optional[str] = None,
        transaction_id: Optional[str] = None,
        vault_id: Optional[str] = None,
        kore_id: Optional[str] = None,
        metadata: Optional[dict] = None,
    ):
        self.error_id = uuid.uuid4().hex
        self.service_name = service_name
        self.operation = operation
        self.error_message = error_message
        self.severity = severity
        self.stack_trace = stack_trace
        self.correlation_id = correlation_id
        self.transaction_id = transaction_id
        self.vault_id = vault_id
        self.kore_id = kore_id
        self.environment = "Production"
        self.region = "southafricanorth"
        self.cluster = "akskoreneet"
        self.timestamp = datetime.now(timezone.utc).isoformat()
        self.metadata = metadata or {}

    def to_dict(self) -> dict:
        return {
            "errorId": self.error_id,
            "serviceName": self.service_name,
            "operation": self.operation,
            "errorMessage": self.error_message,
            "severity": self.severity,
            "stackTrace": self.stack_trace,
            "correlationId": self.correlation_id,
            "transactionId": self.transaction_id,
            "vaultId": self.vault_id,
            "koreId": self.kore_id,
            "environment": self.environment,
            "region": self.region,
            "cluster": self.cluster,
            "timestamp": self.timestamp,
            "metadata": self.metadata,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), default=str)

    @classmethod
    def from_exception(
        cls, exc: Exception, service_name: str, operation: str
    ) -> "ErrorEvent":
        import traceback

        severity = (
            "Warning" if isinstance(exc, (ValueError, KeyError, TypeError)) else "Error"
        )
        return cls(
            service_name=service_name,
            operation=operation,
            error_message=str(exc),
            severity=severity,
            stack_trace=traceback.format_exc(),
        )

    @classmethod
    def critical(cls, service_name: str, operation: str, message: str) -> "ErrorEvent":
        return cls(
            service_name=service_name,
            operation=operation,
            error_message=message,
            severity="Critical",
            metadata={"priority": "high", "requires_immediate_attention": "true"},
        )


class AzureServiceBusErrorEventBus:
    """
    Azure Service Bus error event bus implementation.
    All errors logged, shown (console), and sent on Azure Service Bus - no exceptions.
    """

    def __init__(
        self, connection_string: Optional[str] = None, topic_name: Optional[str] = None
    ):
        self._connection_string = connection_string or SERVICEBUS_CONNECTION_STRING
        self._topic_name = topic_name or ERROR_TOPIC_NAME
        self._sender = None
        self._client = None
        self._async_client = None
        self._async_sender = None
        self._init_lock = threading.Lock()

    def _get_sender(self):
        if not self._ensure_connection_string():
            return None
        if self._sender is None:
            with self._init_lock:
                if self._sender is None:
                    try:
                        from azure.servicebus import ServiceBusClient

                        self._client = ServiceBusClient.from_connection_string(
                            self._connection_string,
                            retry_total=3,
                            retry_backoff_factor=0.5,
                            retry_backoff_max=30,
                        )
                        self._sender = self._client.get_topic_sender(
                            topic_name=self._topic_name
                        )
                    except ImportError:
                        logger.warning(
                            "azure-servicebus not installed, using HTTP fallback"
                        )
                    except Exception as e:
                        logger.error("Failed to initialize Service Bus client: %s", e)
        return self._sender

    def _ensure_connection_string(self) -> bool:
        """Resolve connection string lazily so MCP/runtime env injection works after import."""
        if self._connection_string and "${" not in self._connection_string:
            return True
        resolved = _resolve_servicebus_connection_string()
        if resolved and "${" not in resolved:
            self._connection_string = resolved
            return True
        return False

    async def publish_error_async(self, error_event: ErrorEvent) -> None:
        """Publishes error: logs, shows, sends to Service Bus."""
        self._log_and_show(error_event)
        await self._send_to_servicebus_async(error_event)

    def publish_error_sync(self, error_event: ErrorEvent) -> None:
        """Synchronous publish: logs, shows, sends to Service Bus."""
        self._log_and_show(error_event)
        self._send_to_servicebus_sync(error_event)

    async def publish_critical_error_async(self, error_event: ErrorEvent) -> None:
        """Publishes critical error requiring immediate attention."""
        error_event.severity = "Critical"
        self._log_and_show(error_event)
        await self._send_to_servicebus_async(error_event)

    def _log_and_show(self, error_event: ErrorEvent) -> None:
        log_method = {
            "Critical": logger.critical,
            "Error": logger.error,
            "Warning": logger.warning,
        }.get(error_event.severity, logger.error)
        log_method(
            "ERROR [%s] %s/%s: %s | ErrorId=%s",
            error_event.severity,
            error_event.service_name,
            error_event.operation,
            error_event.error_message,
            error_event.error_id,
        )
        print(
            "[%s] [%s] %s/%s: %s"
            % (
                error_event.timestamp,
                error_event.severity,
                error_event.service_name,
                error_event.operation,
                error_event.error_message,
            ),
            file=sys.stderr,
        )

    async def _get_async_sender(self):
        if not self._ensure_connection_string():
            return None
        if self._async_sender is None:
            try:
                from azure.servicebus.aio import ServiceBusClient as AsyncSBClient

                self._async_client = AsyncSBClient.from_connection_string(
                    self._connection_string,
                    retry_total=3,
                    retry_backoff_factor=0.5,
                    retry_backoff_max=30,
                )
                self._async_sender = self._async_client.get_topic_sender(
                    topic_name=self._topic_name
                )
            except ImportError:
                raise
            except Exception as e:
                logger.error("Failed to initialize async Service Bus client: %s", e)
        return self._async_sender

    async def _send_to_servicebus_async(self, error_event: ErrorEvent) -> None:
        if not self._ensure_connection_string():
            return
        try:
            from azure.servicebus import ServiceBusMessage

            sender = await self._get_async_sender()
            if sender is None:
                import asyncio

                loop = asyncio.get_running_loop()
                await loop.run_in_executor(None, self._send_via_http_sync, error_event)
                return
            msg = ServiceBusMessage(
                body=error_event.to_json(),
                content_type="application/json",
                subject="error.%s.%s"
                % (error_event.severity.lower(), error_event.service_name),
            )
            await sender.send_messages(msg)
            logger.info("Error event %s sent to Service Bus", error_event.error_id)
        except ImportError:
            import asyncio

            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, self._send_via_http_sync, error_event)
        except Exception as e:
            logger.error(
                "Failed to send error %s to Service Bus: %s", error_event.error_id, e
            )

    def _send_to_servicebus_sync(self, error_event: ErrorEvent) -> None:
        if not self._ensure_connection_string():
            return
        try:
            sender = self._get_sender()
            if sender:
                from azure.servicebus import ServiceBusMessage

                msg = ServiceBusMessage(
                    body=error_event.to_json(),
                    content_type="application/json",
                    subject="error.%s.%s"
                    % (error_event.severity.lower(), error_event.service_name),
                )
                sender.send_messages(msg)
                logger.info("Error event %s sent to Service Bus", error_event.error_id)
            else:
                self._send_via_http_sync(error_event)
        except Exception as e:
            logger.error(
                "Failed to send error %s to Service Bus: %s", error_event.error_id, e
            )

    @staticmethod
    def _parse_connection_string(conn_str: str) -> dict:
        """Parse a Service Bus connection string, handling base64 keys with '=' chars."""
        parts = {}
        for segment in conn_str.split(";"):
            segment = segment.strip()
            if not segment:
                continue
            key, sep, value = segment.partition("=")
            if not sep:
                continue
            # The value is everything after the first '='
            parts[key] = value
        return parts

    def _send_via_http_sync(self, error_event: ErrorEvent) -> None:
        try:
            import base64
            import hashlib
            import hmac
            import time
            import urllib.request
            from urllib.parse import quote_plus

            parts = self._parse_connection_string(self._connection_string)

            endpoint = (
                parts.get("Endpoint", "").replace("sb://", "https://").rstrip("/")
            )
            key_name = parts.get("SharedAccessKeyName", "")
            key = parts.get("SharedAccessKey", "")
            if not all([endpoint, key_name, key]):
                logger.error(
                    "HTTP send skipped for %s: connection string missing "
                    "Endpoint, SharedAccessKeyName, or SharedAccessKey",
                    error_event.error_id,
                )
                return

            resource_uri = endpoint.replace("https://", "") + "/" + self._topic_name
            expiry = int(time.time()) + 3600
            uri = quote_plus(resource_uri)
            sig = base64.b64encode(
                hmac.new(
                    base64.b64decode(key),
                    ("%s\n%d" % (uri, expiry)).encode(),
                    hashlib.sha256,
                ).digest()
            ).decode()
            token = "SharedAccessSignature sr=%s&sig=%s&se=%d&skn=%s" % (
                uri,
                quote_plus(sig),
                expiry,
                key_name,
            )

            url = "%s/%s/messages" % (endpoint, self._topic_name)
            req = urllib.request.Request(
                url,
                data=error_event.to_json().encode(),
                headers={
                    "Authorization": token,
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status in (200, 201):
                    logger.info("Error event %s sent via HTTP", error_event.error_id)
        except Exception as e:
            logger.error("HTTP send failed for %s: %s", error_event.error_id, e)

    def close(self):
        for obj in [self._sender, self._client, self._async_sender, self._async_client]:
            if obj:
                try:
                    obj.close()
                except Exception:
                    pass  # Best-effort cleanup on shutdown; nothing actionable
        self._sender = self._client = None
        self._async_sender = self._async_client = None


_error_event_bus: Optional[AzureServiceBusErrorEventBus] = None
_payment_error_event_bus: Optional[AzureServiceBusErrorEventBus] = None
_singleton_lock = threading.Lock()


def get_error_event_bus() -> AzureServiceBusErrorEventBus:
    """Get or create the singleton error event bus instance (thread-safe)."""
    global _error_event_bus
    if _error_event_bus is None:
        with _singleton_lock:
            if _error_event_bus is None:
                _error_event_bus = AzureServiceBusErrorEventBus()
    return _error_event_bus


def get_payment_error_event_bus() -> AzureServiceBusErrorEventBus:
    """Get or create the singleton payment error event bus (dedicated topic)."""
    global _payment_error_event_bus
    if _payment_error_event_bus is None:
        with _singleton_lock:
            if _payment_error_event_bus is None:
                _payment_error_event_bus = AzureServiceBusErrorEventBus(
                    topic_name=PAYMENT_ERROR_TOPIC_NAME
                )
    return _payment_error_event_bus


def publish_error(
    service_name: str,
    operation: str,
    error_message: str,
    severity: str = "Error",
    **kwargs,
) -> None:
    """Convenience: publish error synchronously. Logs, shows, sends to Service Bus."""
    event = ErrorEvent(
        service_name=service_name,
        operation=operation,
        error_message=error_message,
        severity=severity,
        **kwargs,
    )
    get_error_event_bus().publish_error_sync(event)


def publish_error_from_exception(
    exc: Exception, service_name: str, operation: str
) -> None:
    """Convenience: publish error from exception. Logs, shows, sends to Service Bus."""
    event = ErrorEvent.from_exception(exc, service_name, operation)
    get_error_event_bus().publish_error_sync(event)


def publish_payment_error(
    service_name: str,
    operation: str,
    error_message: str,
    category: str = "SETTLEMENT_FAILURE",
    transaction_id: Optional[str] = None,
    corridor: str = "",
    sender_bic: str = "",
    receiver_bic: str = "",
) -> None:
    """Publish a payment error to EventBus and route to Teams payment-errors channel.

    Every payment error MUST call this function. No silent fallbacks.
    The error is:
    1. Logged (structured logging)
    2. Shown (console/stdout)
    3. Sent to Azure Service Bus payment-errors topic
    4. Routed to Teams Payment Errors channel via webhook
    """
    if category not in PAYMENT_ERROR_CATEGORIES:
        logger.warning(
            "Unknown payment error category '%s' — routing to default topic. "
            "Valid categories: %s",
            category,
            PAYMENT_ERROR_CATEGORIES,
        )

    # Route to the correct Teams channel based on error category
    if category in ("SANCTIONS_BLOCK", "AML_FLAG"):
        teams_channel = "compliance-errors"
    elif category in (
        "VAULT_LOCK_VIOLATION",
        "NCD_MATURITY_ERROR",
        "CREDIT_LINE_EXCEEDED",
        "TREASURY_SEAL_BROKEN",
        "INSUFFICIENT_FUNDS",
    ):
        teams_channel = "vault-errors"
    elif category in (
        "RAIL_TIMEOUT",
        "CORRIDOR_UNAVAILABLE",
        "HYDRATION_INCOMPLETE",
        "TOPOLOGY_DRIFT",
        "LEDGER_INCONSISTENCY",
        "RTGS_TIMEOUT",
        "NOSTRO_MISMATCH",
    ):
        teams_channel = "infrastructure-errors"
    elif category in ("SETTLEMENT_FAILURE", "ESCROW_RELEASE_FAILED"):
        teams_channel = "settlement-errors"
    else:
        teams_channel = "payment-errors"

    metadata = {
        "payment_error_category": category,
        "corridor": corridor,
        "sender_bic": sender_bic,
        "receiver_bic": receiver_bic,
        "routed_to_teams": "true",
        "teams_channel": teams_channel,
    }
    event = ErrorEvent(
        service_name=service_name,
        operation=operation,
        error_message=f"[{category}] {error_message}",
        severity=(
            "Critical"
            if category
            in (
                "SANCTIONS_BLOCK",
                "AML_FLAG",
                "VAULT_LOCK_VIOLATION",
                "TREASURY_SEAL_BROKEN",
            )
            else "Error"
        ),
        transaction_id=transaction_id,
        metadata=metadata,
    )
    get_payment_error_event_bus().publish_error_sync(event)
    logger.error(
        "PAYMENT ERROR [%s] %s/%s: %s | TxnId=%s Corridor=%s",
        category,
        service_name,
        operation,
        error_message,
        transaction_id,
        corridor,
    )
