#!/usr/bin/env python3
"""
EventBus feedback loop for KoreNet production rollouts.

Subscribes to Azure Service Bus topics to receive real-time rollout
events and anomaly signals.  Acts on deployment health signals by
logging status and optionally triggering rollback via the Kubernetes API.

Requires:
  - azure-servicebus
  - azure-identity

Authentication uses DefaultAzureCredential (Managed Identity in AKS,
or Service Principal via AZURE_CLIENT_ID / AZURE_CLIENT_SECRET /
AZURE_TENANT_ID environment variables).
"""

import json
import logging
import os
import signal
import sys
from datetime import datetime, timezone

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

SERVICE_BUS_NAMESPACE = os.getenv(
    "SERVICE_BUS_NAMESPACE", "korenet-servicebus-premium.servicebus.windows.net"
)
TOPIC_NAME = os.getenv("ROLLOUT_TOPIC", "rollout-events")
SUBSCRIPTION_NAME = os.getenv("ROLLOUT_SUBSCRIPTION", "feedback-loop")

_shutdown = False


def _handle_signal(signum: int, _frame: object) -> None:
    global _shutdown
    logger.info("Received signal %d — shutting down gracefully", signum)
    _shutdown = True


signal.signal(signal.SIGINT, _handle_signal)
signal.signal(signal.SIGTERM, _handle_signal)


def process_rollout_event(message_body: dict) -> None:
    """Process a single rollout event from the Service Bus topic."""
    event_type = message_body.get("eventType", "UNKNOWN")
    deployment = message_body.get("deployment", "unknown")
    status = message_body.get("status", "unknown")
    timestamp = message_body.get("timestamp", datetime.now(timezone.utc).isoformat())

    logger.info(
        "Rollout event: type=%s deployment=%s status=%s ts=%s",
        event_type,
        deployment,
        status,
        timestamp,
    )

    if event_type == "ANOMALY_DETECTED":
        severity = message_body.get("severity", "unknown")
        details = message_body.get("details", "")
        logger.warning(
            "ANOMALY detected in %s (severity=%s): %s", deployment, severity, details
        )

        if severity in ("critical", "high"):
            logger.error(
                "Critical anomaly in %s — triggering rollback investigation",
                deployment,
            )
            trigger_rollback_investigation(deployment, message_body)

    elif event_type == "DEPLOYMENT_HEALTHY":
        logger.info("Deployment %s is healthy", deployment)

    elif event_type == "DEPLOYMENT_DEGRADED":
        logger.warning("Deployment %s is degraded — monitoring closely", deployment)


def trigger_rollback_investigation(deployment: str, event_data: dict) -> None:
    """Log critical anomaly for operator review.  Automatic rollback requires
    explicit operator approval — this function raises visibility."""
    logger.error(
        "ROLLBACK INVESTIGATION REQUIRED for %s: %s",
        deployment,
        json.dumps(event_data, default=str),
    )


def run_feedback_loop() -> None:
    """Main loop: subscribe to Service Bus topic and process events."""
    from azure.identity import DefaultAzureCredential
    from azure.servicebus import ServiceBusClient

    credential = DefaultAzureCredential()
    client = ServiceBusClient(
        fully_qualified_namespace=SERVICE_BUS_NAMESPACE,
        credential=credential,
    )

    logger.info(
        "Connected to Service Bus %s — listening on %s/%s",
        SERVICE_BUS_NAMESPACE,
        TOPIC_NAME,
        SUBSCRIPTION_NAME,
    )

    with client:
        receiver = client.get_subscription_receiver(
            topic_name=TOPIC_NAME,
            subscription_name=SUBSCRIPTION_NAME,
        )
        with receiver:
            while not _shutdown:
                messages = receiver.receive_messages(
                    max_message_count=10, max_wait_time=5
                )
                if not messages:
                    continue

                for msg in messages:
                    try:
                        body = json.loads(str(msg))
                        process_rollout_event(body)
                        receiver.complete_message(msg)
                    except Exception as exc:
                        logger.error("Failed to process message: %s", exc)
                        receiver.abandon_message(msg)

    logger.info("Feedback loop shut down cleanly.")


def main() -> None:
    if not SERVICE_BUS_NAMESPACE:
        logger.error(
            "SERVICE_BUS_NAMESPACE is not set. "
            "Cannot start feedback loop without Service Bus configuration."
        )
        sys.exit(1)

    logger.info("Starting rollout feedback loop...")
    run_feedback_loop()


if __name__ == "__main__":
    main()
