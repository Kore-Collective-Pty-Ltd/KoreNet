"""Azure Service Bus ↔ Teams Event-Bus Connector — sovereign production wiring.

Bridges Azure Service Bus topics to Microsoft Teams channels and KoreNet
sovereign event handlers.  Real SDK calls; no stubs; all secrets from
koreconfigsa via env vars (set by fcmo_env.sh).

Required env vars (from koreconfigsa):
  SERVICE_BUS_CONNECTION_STRING   — Azure Service Bus namespace connection string
  SERVICE_BUS_NAMESPACE           — FQDN  e.g. korenet-servicebus-premium.servicebus.windows.net
  TEAMS_WEBHOOK_<CHANNEL>        — one per Teams channel (see TeamsGraphIntegration)

Topic → Teams channel routing:
  vault-events           → Vault Alerts
  ncd-events             → NCD Notifications
  uetr-events            → UETR Tracking
  broadcast-events       → Broadcast Feed
  compliance-events      → Compliance Reports
  settlement-events      → PASA Settlement
  security-events        → Sentinel Alerts
  enforcement-events     → Kors Enforcement
  payshap-events         → PayShap Transactions
  pasa-events            → PASA Settlement
  agent-fleet-events     → Agent Fleet Status
  korenet-payment-errors → Payment Errors
"""

from __future__ import annotations

import json
import logging
import os
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("korenet.event_bus")


def _decrypt_messaging_body(raw: str) -> Optional[str]:
    """Decrypt a body sealed by KoreNet.Messaging.DefaultMessageEncryptor.

    Mirrors the .NET format: base64(AES-256-CBC, PKCS7) with key =
    SHA256(secret) and IV = SHA256(secret + "-IV")[:16]. The secret comes only
    from MESSAGING_ENCRYPTION_KEY (Key Vault-backed). Returns None when no key
    is configured or the body is not a valid ciphertext.
    """
    secret = os.environ.get("MESSAGING_ENCRYPTION_KEY")
    if not secret:
        return None
    try:
        import base64
        import binascii
        import hashlib

        from cryptography.hazmat.primitives import padding
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

        data = base64.b64decode(raw.strip(), validate=True)
        if not data or len(data) % 16:
            return None
        key = hashlib.sha256(secret.encode("utf-8")).digest()
        iv = hashlib.sha256((secret + "-IV").encode("utf-8")).digest()[:16]
        decryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
        padded = decryptor.update(data) + decryptor.finalize()
        unpadder = padding.PKCS7(128).unpadder()
        return (unpadder.update(padded) + unpadder.finalize()).decode("utf-8")
    except (binascii.Error, ValueError, UnicodeDecodeError, ImportError):
        return None


def _decode_message_body(raw: str) -> Dict:
    """Parse a Service Bus body as plaintext JSON, else as an encrypted body."""
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        plaintext = _decrypt_messaging_body(raw)
        if plaintext is None:
            raise
        return json.loads(plaintext)


# ---------------------------------------------------------------------------
# Azure Service Bus SDK — graceful fallback if not installed
# ---------------------------------------------------------------------------
try:
    from azure.servicebus import ServiceBusReceiveMode  # type: ignore
    from azure.servicebus import ServiceBusClient, ServiceBusMessage  # type: ignore

    _SB_AVAILABLE = True
except ImportError:
    _SB_AVAILABLE = False
    logger.warning(
        "azure-servicebus SDK not found — install with: pip install azure-servicebus"
    )


# ---------------------------------------------------------------------------
# Topic → Teams channel routing table
# ---------------------------------------------------------------------------
TOPIC_CHANNEL_MAP: Dict[str, str] = {
    "vault-events": "Vault Alerts",
    "ncd-events": "NCD Notifications",
    "uetr-events": "UETR Tracking",
    "broadcast-events": "Broadcast Feed",
    "compliance-events": "Compliance Reports",
    "settlement-events": "PASA Settlement",
    "security-events": "Sentinel Alerts",
    "enforcement-events": "Kors Enforcement",
    "payshap-events": "PayShap Transactions",
    "pasa-events": "PASA Settlement",
    "agent-fleet-events": "Agent Fleet Status",
    "korenet-payment-errors": "Payment Errors",
    "ledger-events": "Sovereign Dashboard",
    "arming-transitions": "GBCC Command",
    "corridor-updates": "Topology Sync",
    "payment-finality": "PASA Settlement",
    "fcmo-events": "Genesis Pipeline",
    "gfo-events": "Genesis Pipeline",
    # Two-way integration topics — toggles, corridors, connectors,
    # middleware, rails, accounts, nostros, ledgers, control planes,
    # agents, personas, bots, teams
    "toggle-events": "Topology Sync",
    "corridor-events": "Topology Sync",
    "connector-events": "Topology Sync",
    "middleware-events": "Sovereign Dashboard",
    "rail-events": "PASA Settlement",
    "account-events": "Sovereign Dashboard",
    "nostro-events": "Vault Alerts",
    "persona-events": "Sovereign Dashboard",
    "bot-events": "Agent Fleet Status",
    "teams-events": "Sovereign Dashboard",
    "control-plane-events": "GBCC Command",
    # Error sub-topics
    "korenet-settlement-errors": "PASA Settlement",
    "korenet-compliance-errors": "Compliance Reports",
    "korenet-infrastructure-errors": "Sentinel Alerts",
    "korenet-vault-errors": "Vault Alerts",
    "korenet-agent-events": "Agent Fleet Status",
    "korenet-topology-sync": "Topology Sync",
    "korenet-nostro-sync": "Vault Alerts",
    "korenet-broadcast-events": "Broadcast Feed",
    "korenet-clearing-events": "PASA Settlement",
    "korenet-registry-events": "Sovereign Dashboard",
    "korenet-accreditation-events": "Sovereign Dashboard",
    # Operations channels (Teams integration routing)
    "treasury-events": "korenet-treasury",
    "krpt-events": "korenet-treasury",
    "approval-events": "korenet-treasury",
    "governance-events": "korenet-compliance",
    "audit-events": "korenet-compliance",
    "compliance-hold-events": "korenet-compliance",
    "operations-events": "korenet-ops",
    "korenet-ops-events": "korenet-ops",
    "gbcc-events": "korenet-gbcc",
    "gbcc-ops-events": "korenet-gbcc",
    "error-events": "korenet-errors",
    "forensic-events": "korenet-errors",
    "korenet-errors": "korenet-errors",
    "sentinel-alerts": "Sentinel Alerts",
    "artifact-generated": "Sovereign Dashboard",
    "payment-mirror-events": "korenet-paymentmirror",
    "trace-events": "korenet-paymentmirror",
    "payment-trace-events": "korenet-paymentmirror",
    "escalation-events": "bank-escalations",
    "bank-escalation-events": "bank-escalations",
    # Institution mesh, vault tiers, sovereign meshes
    "institution-bpm-events": "Institution BPM",
    "royal-vault-events": "Kore Nation",
    "corporate-vault-events": "Treasury Hub",
    "sovereign-vault-events": "Kingdom Sovereign",
    "royal.treasury.settled": "Kore Nation",
    "sovereign.operation.executed": "Kingdom Sovereign",
    "global-infinity-mesh-events": "Infinity Mesh",
    "infinity-vortex-events": "Infinity Vortex",
    "global-mesh-events": "GlobalMesh",
    "quantum-satellite-mesh-events": "Quantum Satellite Mesh",
    "grpc-events": "gRPC Transport",
    "korenet-infrastructure-events": "Sovereign Dashboard",
    "ull-events": "Sovereign Dashboard",
    "omega777-mesh-events": "Infinity Mesh",
    "quest-decision-log": "Quest Discovery",
    "korenet-github-events": "github-events",
    "korenet-graph-events": "graph-events",
    "sentinel-events": "heartbeat-monitor",
    "sovereign.block07.complete": "sovereign-genesis",
    "korenet-block07-events": "sovereign-genesis",
    "sovereign.genesis.complete": "sovereign-genesis",
    "sovereign.goLive.armed": "sovereign-genesis",
    "sovereign.goLive.sealed": "sovereign-genesis",
    "institution.sarb.inbound": "Central Bank Operations",
    "institution.sarb.outbound": "Central Bank Operations",
}

# Severity-level colour map for Adaptive Cards.
# Covers both the legacy Python severities (ERROR/WARNING/DEBUG) and the
# canonical eventbus-message-schema.v1 enum (CRITICAL/HIGH/MEDIUM/LOW/INFO).
_SEVERITY_COLOUR: Dict[str, str] = {
    "CRITICAL": "Attention",
    "ERROR": "Attention",
    "HIGH": "Attention",
    "WARNING": "Warning",
    "MEDIUM": "Warning",
    "INFO": "Good",
    "LOW": "Default",
    "DEBUG": "Default",
}

# Map legacy Python severities onto the eventbus-message-schema.v1 enum.
_SEVERITY_V1: Dict[str, str] = {
    "CRITICAL": "CRITICAL",
    "ERROR": "HIGH",
    "HIGH": "HIGH",
    "WARNING": "MEDIUM",
    "MEDIUM": "MEDIUM",
    "INFO": "INFO",
    "DEBUG": "LOW",
    "LOW": "LOW",
}


def _resolve_conn_str() -> str:
    """Read Azure Service Bus connection string from env (koreconfigsa).

    Env first (production path — CSI/env injection, or fcmo_env.sh already
    sourced). When no env var is set, falls back to reading the secret
    directly from the configured Key Vault so local runs hydrate themselves
    instead of silently publishing nothing.
    """
    for key in (
        "SERVICE_BUS_CONNECTION_STRING",
        "AZURE_SERVICE_BUS_CONNECTION_STRING",
        "SERVICEBUS_CONNECTION_STRING",
    ):
        conn = os.environ.get(key, "").strip()
        if conn:
            if key != "SERVICE_BUS_CONNECTION_STRING":
                os.environ.setdefault("SERVICE_BUS_CONNECTION_STRING", conn)
            return conn
    conn = _resolve_conn_str_from_keyvault()
    if conn:
        os.environ.setdefault("SERVICE_BUS_CONNECTION_STRING", conn)
        return conn
    logger.error(
        "SERVICE_BUS_CONNECTION_STRING not set — "
        "ensure fcmo_env.sh has been sourced and koreconfigsa secrets are loaded"
    )
    return ""


def _resolve_conn_str_from_keyvault() -> str:
    """Best-effort Key Vault hydration of the Service Bus connection string.

    Mirrors fcmo_env.sh: tries the same secret names in order. Requires the
    azure-keyvault-secrets/azure-identity SDKs and a caller identity with
    secret read on the vault. Never raises — a miss leaves the env unset.
    """
    vault_uri = (
        os.environ.get("AZURE_KEYVAULT_URI")
        or os.environ.get("KORENET_KEYVAULT_URI")
        or "https://koreconfigsa.vault.azure.net"
    ).strip()
    try:
        from azure.identity import DefaultAzureCredential  # type: ignore
        from azure.keyvault.secrets import SecretClient  # type: ignore
    except ImportError:
        return ""
    try:
        client = SecretClient(vault_url=vault_uri, credential=DefaultAzureCredential())
        for secret_name in (
            "ServiceBus-ConnectionString",
            "SERVICEBUS-CONNECTION-STRING",
            "sb-connection-string",
        ):
            try:
                secret = client.get_secret(secret_name)
            except Exception:
                continue
            value = (secret.value or "").strip()
            if value:
                logger.info(
                    "Service Bus connection hydrated from Key Vault %s", secret_name
                )
                return value
    except Exception as exc:  # noqa: BLE001 - hydration must never break init
        logger.warning("Key Vault Service Bus hydration failed: %s", exc)
    return ""


class EventBusConnector:
    """Sovereign Azure Service Bus ↔ Teams event-bus connector.

    Provides:
    - publish(topic, payload)     — publish sovereign event to Service Bus topic
    - subscribe(topic, handler)   — start background receiver thread for a topic
    - stop()                      — gracefully stop all receiver threads
    - broadcast_to_teams(event)   — route an event dict to the correct Teams channel
    """

    def __init__(self) -> None:
        self.connector_id = f"EBC-{uuid.uuid4().hex[:8].upper()}"
        self._conn_str = _resolve_conn_str()
        self._receivers: Dict[str, threading.Thread] = {}
        self._stop_events: Dict[str, threading.Event] = {}
        self._handlers: Dict[str, List[Callable[[Dict], None]]] = {}
        self._teams: Optional[Any] = None  # TeamsGraphIntegration instance, injected

    # ------------------------------------------------------------------
    # Teams integration injection
    # ------------------------------------------------------------------

    def attach_teams(self, teams_integration: Any) -> None:
        """Attach a TeamsGraphIntegration instance for automatic channel routing."""
        self._teams = teams_integration
        logger.info(
            "EventBusConnector[%s] attached to TeamsGraphIntegration", self.connector_id
        )

    # ------------------------------------------------------------------
    # Publish
    # ------------------------------------------------------------------

    def publish(self, topic_name: str, payload: Dict) -> Dict:
        """Publish a sovereign event to an Azure Service Bus topic.

        Adds standard envelope fields (event_id, timestamp, source) plus the
        config/fleet/eventbus-message-schema.v1.json fields every message must
        carry: schemaVersion, eventType, correlationId, causationId, topic.
        Legacy keys are preserved so existing receivers keep working.
        """
        if not self._conn_str:
            logger.error(
                "Service Bus publish dropped topic=%s — no connection string resolved",
                topic_name,
            )
            return {"status": "NO_CONNECTION_STRING", "topic": topic_name}

        event_id = payload.get("event_id") or f"EVT-{uuid.uuid4().hex[:12].upper()}"
        correlation_id = (
            payload.get("correlationId") or payload.get("correlation_id") or event_id
        )
        causation_id = payload.get("causationId") or payload.get("causation_id")
        tenant_id = payload.get("tenantId") or payload.get("tenant_id")
        event_type = (
            payload.get("eventType") or payload.get("event_type") or "domain.event"
        )
        raw_severity = str(payload.get("severity", "INFO")).upper()
        severity = _SEVERITY_V1.get(raw_severity, "INFO")

        envelope = {
            # --- eventbus-message-schema.v1 required fields ---
            "schemaVersion": 1,
            "eventType": event_type,
            "correlationId": str(correlation_id),
            "causationId": causation_id,
            "tenantId": tenant_id,
            "severity": severity,
            "source": payload.get("source", "korenet-sovereign"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "topic": topic_name,
            # --- legacy fields kept for backward-compatible consumers ---
            "event_id": event_id,
            "event_type": event_type,
            **{
                k: v
                for k, v in payload.items()
                if k
                not in (
                    "schemaVersion",
                    "eventType",
                    "correlationId",
                    "causationId",
                    "tenantId",
                    "severity",
                    "source",
                    "timestamp",
                    "topic",
                    "correlation_id",
                    "causation_id",
                    "tenant_id",
                )
            },
        }

        if _SB_AVAILABLE:
            try:
                with ServiceBusClient.from_connection_string(
                    self._conn_str,
                    retry_total=3,
                    retry_backoff_factor=0.5,
                    retry_backoff_max=30,
                ) as client:
                    sender = client.get_topic_sender(topic_name=topic_name)
                    with sender:
                        msg = ServiceBusMessage(
                            json.dumps(envelope),
                            content_type="application/json",
                            # Deterministic broker message id — the same logical
                            # event republished (retry path) dedupes via
                            # duplicate detection instead of double-posting.
                            message_id=str(event_id),
                            correlation_id=str(correlation_id),
                            subject=str(event_type),
                        )
                        msg.application_properties = {
                            "schemaVersion": 1,
                            "correlationId": str(correlation_id),
                            "causationId": causation_id,
                            "tenantId": tenant_id,
                            "severity": severity,
                        }
                        sender.send_messages(msg)
                logger.debug(
                    "Published to topic=%s event_id=%s",
                    topic_name,
                    envelope["event_id"],
                )
                return {
                    "status": "OK",
                    "topic": topic_name,
                    "event_id": envelope["event_id"],
                }
            except Exception as exc:
                logger.error("Service Bus publish error topic=%s: %s", topic_name, exc)
                return {
                    "status": "ERROR",
                    "topic": topic_name,
                    "reason": str(exc)[:300],
                }
        else:
            logger.warning(
                "Service Bus SDK unavailable; event topic=%s dropped (install azure-servicebus)",
                topic_name,
            )
            return {"status": "SDK_UNAVAILABLE", "topic": topic_name}

    # ------------------------------------------------------------------
    # Subscribe (background receiver thread)
    # ------------------------------------------------------------------

    def subscribe(
        self,
        topic_name: str,
        subscription_name: str,
        handler: Callable[[Dict], None],
    ) -> bool:
        """Start a background thread that receives messages from a Service Bus topic subscription.

        Messages are deserialized and dispatched to *handler*.
        Teams routing is applied automatically if attach_teams() was called.

        Returns True if the thread started successfully.
        """
        if not self._conn_str:
            logger.error(
                "Cannot subscribe to %s — SERVICE_BUS_CONNECTION_STRING not set",
                topic_name,
            )
            return False
        if not _SB_AVAILABLE:
            logger.error("Cannot subscribe — azure-servicebus SDK not installed")
            return False

        key = f"{topic_name}/{subscription_name}"
        if key in self._receivers and self._receivers[key].is_alive():
            logger.info("Already subscribed to %s", key)
            return True

        if topic_name not in self._handlers:
            self._handlers[topic_name] = []
        self._handlers[topic_name].append(handler)

        stop_event = threading.Event()
        self._stop_events[key] = stop_event

        thread = threading.Thread(
            target=self._receive_loop,
            args=(topic_name, subscription_name, handler, stop_event),
            name=f"sb-receiver-{key}",
            daemon=True,
        )
        self._receivers[key] = thread
        thread.start()
        logger.info(
            "EventBusConnector[%s] started receiver thread for %s",
            self.connector_id,
            key,
        )
        return True

    def _receive_loop(
        self,
        topic_name: str,
        subscription_name: str,
        handler: Callable[[Dict], None],
        stop_event: threading.Event,
    ) -> None:
        """Background receive loop — runs until stop_event is set."""
        logger.info(
            "Receiver loop started: topic=%s sub=%s", topic_name, subscription_name
        )
        while not stop_event.is_set():
            try:
                with ServiceBusClient.from_connection_string(self._conn_str) as client:
                    receiver = client.get_subscription_receiver(
                        topic_name=topic_name,
                        subscription_name=subscription_name,
                        receive_mode=ServiceBusReceiveMode.PEEK_LOCK,
                        max_wait_time=5,
                    )
                    with receiver:
                        for msg in receiver:
                            if stop_event.is_set():
                                break
                            try:
                                raw = str(msg)
                                payload: Dict = _decode_message_body(raw)
                            except (json.JSONDecodeError, Exception) as parse_err:
                                logger.warning(
                                    "Message parse error topic=%s: %s — dead-lettering",
                                    topic_name,
                                    parse_err,
                                )
                                try:
                                    receiver.dead_letter_message(
                                        msg,
                                        reason="unparseable-payload",
                                        error_description=str(parse_err)[:300],
                                    )
                                except Exception as dlq_err:
                                    logger.error(
                                        "Dead-letter failed topic=%s: %s — abandoning",
                                        topic_name,
                                        dlq_err,
                                    )
                                    receiver.abandon_message(msg)
                                continue

                            # Dispatch to handler
                            try:
                                handler(payload)
                            except Exception as hdl_err:
                                logger.error(
                                    "Handler error topic=%s: %s", topic_name, hdl_err
                                )
                                # Error-routing law: handler failures are
                                # reported, not log-and-lost. Guard against
                                # recursion when the failing topic IS the
                                # error topic.
                                if topic_name != "korenet-infrastructure-errors":
                                    self._report_handler_error(
                                        topic_name,
                                        subscription_name,
                                        hdl_err,
                                        payload,
                                    )
                                # Abandon — lock returns to the broker and the
                                # message is redelivered; after the topic's
                                # MaxDeliveryCount it dead-letters itself.
                                # Completing here was the old silent-drop bug.
                                try:
                                    receiver.abandon_message(msg)
                                except Exception as ab_err:
                                    logger.error(
                                        "Abandon failed topic=%s: %s",
                                        topic_name,
                                        ab_err,
                                    )
                                continue

                            # Auto-route to Teams channel
                            if self._teams:
                                try:
                                    self._auto_route_to_teams(topic_name, payload)
                                except Exception as route_err:
                                    logger.error(
                                        "Teams auto-route failed topic=%s: %s",
                                        topic_name,
                                        route_err,
                                    )

                            receiver.complete_message(msg)

            except Exception as loop_err:
                if not stop_event.is_set():
                    logger.error(
                        "Receiver loop error topic=%s: %s — retrying in 5s",
                        topic_name,
                        loop_err,
                    )
                    stop_event.wait(5)

    def _report_handler_error(
        self,
        topic_name: str,
        subscription_name: str,
        error: Exception,
        payload: Dict,
    ) -> None:
        """Route a receiver-handler failure to korenet-infrastructure-errors.

        Satisfies the error-routing law (all errors -> EventBus event); the
        Teams fan-out for that topic maps to Sentinel Alerts via
        TOPIC_CHANNEL_MAP. Never raises — reporting must not break the loop.
        """
        try:
            self.publish(
                "korenet-infrastructure-errors",
                {
                    "event_type": "error.raised",
                    "severity": "ERROR",
                    "causationId": payload.get("correlationId")
                    or payload.get("correlation_id")
                    or payload.get("event_id"),
                    "data": {
                        "code": "EVENT_HANDLER_FAILURE",
                        "message": (
                            f"handler failed on {topic_name}/{subscription_name}: "
                            f"{error}"
                        )[:1900],
                        "category": "infrastructure",
                        "retryable": True,
                    },
                    "context": {
                        "failedTopic": topic_name,
                        "subscription": subscription_name,
                        "eventId": payload.get("event_id")
                        or payload.get("correlationId"),
                    },
                },
            )
        except Exception as rep_err:  # noqa: BLE001 - never break the loop
            logger.error(
                "Failed to route handler error to infrastructure-errors topic: %s",
                rep_err,
            )

    # ------------------------------------------------------------------
    # Teams auto-routing
    # ------------------------------------------------------------------

    def _auto_route_to_teams(self, topic_name: str, payload: Dict) -> None:
        """Route a Service Bus message to the appropriate Teams channel."""
        channel = TOPIC_CHANNEL_MAP.get(topic_name)
        if not channel or not self._teams:
            return

        event_type = (
            payload.get("event_type")
            or payload.get("eventType")
            or topic_name.upper().replace("-", "_")
        )
        severity = str(payload.get("severity", "INFO")).upper()
        colour = _SEVERITY_COLOUR.get(severity, "Default")
        event_id = (
            payload.get("event_id")
            or payload.get("correlationId")
            or payload.get("correlation_id")
            or "N/A"
        )
        timestamp = (
            payload.get("timestamp")
            or payload.get("timestampUtc")
            or datetime.now(timezone.utc).isoformat()
        )

        card = {
            "type": "AdaptiveCard",
            "version": "1.4",
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "body": [
                {
                    "type": "TextBlock",
                    "text": f"KoreNet Event — {event_type}",
                    "weight": "Bolder",
                    "size": "Medium",
                    "color": colour,
                },
                {
                    "type": "FactSet",
                    "facts": [
                        {"title": "Topic", "value": topic_name},
                        {"title": "Event ID", "value": event_id},
                        {"title": "Severity", "value": severity},
                        {"title": "Timestamp", "value": timestamp},
                    ],
                },
                {
                    "type": "TextBlock",
                    "text": payload.get("message", json.dumps(payload)[:300]),
                    "wrap": True,
                    "isSubtle": True,
                },
                {
                    "type": "TextBlock",
                    "text": f"LICK-signed · KoreNet v7.7.7 · {self.connector_id}",
                    "isSubtle": True,
                    "size": "Small",
                },
            ],
        }
        self._teams.send_to_teams(channel, event_type, card_data=card)

    def broadcast_to_teams(self, event: Dict) -> Dict:
        """Manually broadcast a sovereign event dict to its Teams channel.

        The event dict should contain: topic, event_type, severity, message.
        """
        topic = event.get("topic", "broadcast-events")
        if not self._teams:
            return {"status": "ERROR", "reason": "TeamsGraphIntegration not attached"}
        self._auto_route_to_teams(topic, event)
        return {"status": "BROADCAST_SENT", "topic": topic}

    # ------------------------------------------------------------------
    # Sovereignty-specific publish shortcuts
    # ------------------------------------------------------------------

    def publish_settlement_event(
        self,
        transaction_id: str,
        amount: float,
        currency: str,
        sender_bic: str,
        receiver_bic: str,
        rail: str = "RTGS",
        status: str = "COMPLETE",
    ) -> Dict:
        """Publish a settlement-complete event to settlement-events topic."""
        return self.publish(
            "settlement-events",
            {
                "event_type": "SETTLEMENT_COMPLETE",
                "severity": "INFO",
                "transaction_id": transaction_id,
                "amount": amount,
                "currency": currency,
                "sender_bic": sender_bic,
                "receiver_bic": receiver_bic,
                "rail": rail,
                "status": status,
                "message": (
                    f"Settlement {status}: {currency} {amount:,.2f} | "
                    f"{sender_bic} → {receiver_bic} via {rail}"
                ),
            },
        )

    def publish_arming_transition(
        self,
        entity_id: str,
        from_state: str,
        to_state: str,
        tier: int,
        triggered_by: str = "sovereign-orchestrator",
    ) -> Dict:
        """Publish an arming-transition event."""
        return self.publish(
            "arming-transitions",
            {
                "event_type": "ARMING_TRANSITION",
                "severity": "INFO",
                "entity_id": entity_id,
                "from_state": from_state,
                "to_state": to_state,
                "tier": tier,
                "triggered_by": triggered_by,
                "message": (
                    f"Arming: {entity_id} transitioned {from_state} → {to_state} "
                    f"(tier {tier}) via {triggered_by}"
                ),
            },
        )

    def publish_compliance_alert(
        self,
        alert_type: str,
        entity_id: str,
        description: str,
        severity: str = "ERROR",
    ) -> Dict:
        """Publish a compliance/AML/sanctions alert."""
        return self.publish(
            "compliance-events",
            {
                "event_type": "COMPLIANCE_ALERT",
                "severity": severity,
                "alert_type": alert_type,
                "entity_id": entity_id,
                "description": description,
                "message": f"COMPLIANCE [{alert_type}]: {entity_id} — {description}",
            },
        )

    def publish_fcmo_phase(
        self,
        phase: int,
        phase_name: str,
        status: str,
        duration_ms: int = 0,
        details: Optional[Dict] = None,
    ) -> Dict:
        """Publish an FCMO phase completion event."""
        return self.publish(
            "fcmo-events",
            {
                "event_type": "FCMO_PHASE_COMPLETE",
                "severity": "INFO",
                "phase": phase,
                "phase_name": phase_name,
                "status": status,
                "duration_ms": duration_ms,
                "details": details or {},
                "message": (
                    f"FCMO Phase {phase} ({phase_name}): {status} in {duration_ms}ms"
                ),
            },
        )

    def publish_payment_error(
        self,
        error_category: str,
        transaction_id: str,
        description: str,
        severity: str = "ERROR",
        metadata: Optional[Dict] = None,
    ) -> Dict:
        """Publish a payment error — routes to Payment Errors channel."""
        return self.publish(
            "korenet-payment-errors",
            {
                "event_type": "PAYMENT_ERROR",
                "severity": severity,
                "error_category": error_category,
                "transaction_id": transaction_id,
                "description": description,
                "metadata": metadata or {},
                "message": (
                    f"PAYMENT ERROR [{error_category}] txn={transaction_id}: {description}"
                ),
            },
        )

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def stop(self) -> None:
        """Signal all receiver threads to stop and wait for them to finish."""
        for key, stop_event in self._stop_events.items():
            stop_event.set()
        for key, thread in self._receivers.items():
            thread.join(timeout=10)
            if thread.is_alive():
                logger.warning("Receiver thread %s did not stop within 10s", key)
        logger.info("EventBusConnector[%s] stopped all receivers", self.connector_id)

    def get_status(self) -> Dict:
        return {
            "connector_id": self.connector_id,
            "version": "7.7.7-SOVEREIGN",
            "sb_sdk_available": _SB_AVAILABLE,
            "connection_string_set": bool(self._conn_str),
            "active_receivers": {k: v.is_alive() for k, v in self._receivers.items()},
            "topics_mapped": len(TOPIC_CHANNEL_MAP),
            "teams_attached": self._teams is not None,
        }
