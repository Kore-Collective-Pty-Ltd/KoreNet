"""Platform wiring: Service Bus, Event Hub, Fleet, Graph, Fabric for SL production deploy."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[4]
EVIDENCE = (
    Path(os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "") or (REPO / "evidence"))
    / "sovereign-liquidity"
)
FLEET_INVENTORY = REPO / "config" / "fleet" / "service-inventory.option3.yaml"
AGENT_ID = "sovereign-liquidity-production-deploy"
SENTINEL_TOPIC = "sentinel-events"
INFRA_ERRORS_TOPIC = "korenet-infrastructure-errors"
TREASURY_TOPIC = "treasury-events"
TREASURY_TOPIC_FALLBACKS = (
    "approval-events",
    "krpt-events",
    "korenet-infrastructure-errors",
)
EH_HUB_DEFAULT = "korenet-infrastructure-errors"


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _publish_service_bus(topic: str, payload: dict[str, Any]) -> dict[str, Any]:
    conn = os.environ.get("SERVICE_BUS_CONNECTION_STRING", "").strip()
    if not conn:
        return {"topic": topic, "status": "SKIPPED_NO_CONFIG"}
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    try:
        from korenet_infrastructure.middleware.event_bus_connector import (
            EventBusConnector,
        )

        bus = EventBusConnector()
        return bus.publish(topic, payload)
    except Exception as exc:
        return {"topic": topic, "status": "ERROR", "reason": str(exc)[:300]}


def _treasury_topic_available() -> bool:
    """Return True when treasury-events exists in the configured Service Bus namespace."""
    conn = os.environ.get("SERVICE_BUS_CONNECTION_STRING", "").strip()
    if not conn:
        return False
    try:
        from azure.servicebus.management import (
            ServiceBusAdministrationClient,  # type: ignore
        )

        with ServiceBusAdministrationClient.from_connection_string(conn) as admin:
            admin.get_topic(TREASURY_TOPIC)
        return True
    except ImportError:
        return False
    except Exception:
        return False


def _publish_service_bus_resilient(
    topic: str,
    payload: dict[str, Any],
    *,
    fallbacks: tuple[str, ...] = (),
) -> dict[str, Any]:
    result = _publish_service_bus(topic, payload)
    if result.get("status") == "OK":
        return result
    for fallback in fallbacks:
        alt = _publish_service_bus(fallback, payload)
        if alt.get("status") == "OK":
            return {**alt, "fallbackFrom": topic, "requestedTopic": topic}
    return {**result, "requestedTopic": topic, "fallbacksAttempted": list(fallbacks)}


def _publish_treasury_event(payload: dict[str, Any]) -> dict[str, Any]:
    """Publish to treasury-events; skip fallbacks when the topic is provisioned."""
    treasury_provisioned = _treasury_topic_available()
    if treasury_provisioned:
        result = _publish_service_bus(TREASURY_TOPIC, payload)
        if result.get("status") == "OK":
            return {
                **result,
                "requestedTopic": TREASURY_TOPIC,
                "treasuryTopicProvisioned": True,
                "note": "treasury-events topic provisioned; direct publish (no fallback)",
            }
        return {
            **_publish_service_bus_resilient(
                TREASURY_TOPIC,
                payload,
                fallbacks=TREASURY_TOPIC_FALLBACKS,
            ),
            "treasuryTopicProvisioned": True,
            "note": "treasury-events topic exists but direct publish failed; fallbacks attempted",
        }
    return _publish_service_bus_resilient(
        TREASURY_TOPIC,
        payload,
        fallbacks=TREASURY_TOPIC_FALLBACKS,
    )


def _publish_event_hub(hub: str, payload: dict[str, Any]) -> dict[str, Any]:
    conn = os.environ.get("KORENET_EVENTHUB_CONNECTION_STRING", "").strip()
    if not conn:
        return {"hub": hub, "status": "SKIPPED_NO_CONFIG"}
    try:
        from azure.eventhub import EventData, EventHubProducerClient  # type: ignore

        body = json.dumps(payload).encode("utf-8")
        with EventHubProducerClient.from_connection_string(
            conn, eventhub_name=hub
        ) as client:
            batch = client.create_batch()
            batch.add(EventData(body))
            client.send_batch(batch)
        return {"hub": hub, "status": "OK"}
    except ImportError:
        return {"hub": hub, "status": "SDK_UNAVAILABLE"}
    except Exception as exc:
        return {"hub": hub, "status": "ERROR", "reason": str(exc)[:300]}


def _emit_fleet_heartbeat(
    *,
    correlation_id: str,
    runbook_id: str,
    dry_run: bool,
) -> dict[str, Any]:
    ts = _utcnow()
    payload = {
        "agentId": AGENT_ID,
        "runbookId": runbook_id,
        "correlationId": correlation_id,
        "timestamp": ts,
        "status": "DRY_RUN_ATTESTED" if dry_run else "ACTIVE",
        "heartbeatSubject": "agent.heartbeat",
    }
    if dry_run:
        return {
            "http": {"status": "SKIPPED"},
            "bus": {"status": "SKIPPED"},
            "payload": payload,
        }

    api_base = os.environ.get("KORENET_API_BASE", "https://api.korenet.cloud").rstrip(
        "/"
    )
    url = f"{api_base}/api/v1/fleet/agents/{AGENT_ID}/heartbeat"
    http_result: dict[str, Any]
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    try:
        from korenet_infrastructure.runbook.http_auth import auth_headers

        headers.update(auth_headers())
    except Exception:
        pass
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            http_result = {"status": "OK", "httpStatus": resp.status}
    except urllib.error.HTTPError as exc:
        http_result = {"status": "HTTP_ERROR", "httpStatus": exc.code}
    except (urllib.error.URLError, TimeoutError, OSError):
        http_result = {"status": "UNREACHABLE"}

    bus_result: dict[str, Any] = {"status": "SKIPPED_NO_CONFIG"}
    conn = os.environ.get("SERVICE_BUS_CONNECTION_STRING", "").strip()
    if conn:
        try:
            from azure.servicebus import (  # type: ignore
                ServiceBusClient,
                ServiceBusMessage,
            )

            envelope = {
                **payload,
                "subject": "agent.heartbeat",
                "source": "sovereign-liquidity-production-deploy-v1",
            }
            with ServiceBusClient.from_connection_string(conn) as client:
                sender = client.get_topic_sender(topic_name=SENTINEL_TOPIC)
                with sender:
                    sender.send_messages(ServiceBusMessage(json.dumps(envelope)))
            bus_result = {"topic": SENTINEL_TOPIC, "status": "OK"}
        except ImportError:
            bus_result = {"status": "SDK_UNAVAILABLE"}
        except Exception as exc:
            bus_result = {"status": "ERROR", "reason": str(exc)[:300]}

    return {
        "http": http_result,
        "bus": bus_result,
        "fleetInventoryPresent": FLEET_INVENTORY.is_file(),
        "note": (
            "Complements FleetHeartbeatReporterService HTTP + sentinel-events bus path "
            "documented in AGENTS.md Slice F."
        ),
    }


def _post_teams_alert(
    *,
    correlation_id: str,
    title: str,
    body: str,
    severity: str,
    dry_run: bool,
) -> dict[str, Any]:
    webhook = os.environ.get("TEAMS_WEBHOOK_URL", "").strip()
    if not webhook:
        return {"status": "SKIPPED_NO_WEBHOOK"}
    if dry_run:
        return {"status": "DRY_RUN_ATTESTED", "title": title, "severity": severity}

    card = {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": {
                    "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                    "type": "AdaptiveCard",
                    "version": "1.5",
                    "body": [
                        {
                            "type": "TextBlock",
                            "text": f"{title} - {severity}",
                            "weight": "Bolder",
                            "size": "Medium",
                        },
                        {"type": "TextBlock", "text": body, "wrap": True},
                        {
                            "type": "TextBlock",
                            "text": f"correlationId: {correlation_id}",
                            "size": "Small",
                        },
                    ],
                },
            }
        ],
    }
    try:
        req = urllib.request.Request(
            webhook,
            data=json.dumps(card).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return {"status": "OK", "httpStatus": resp.status}
    except urllib.error.HTTPError as exc:
        return {"status": "HTTP_ERROR", "httpStatus": exc.code}
    except Exception as exc:
        return {"status": "ERROR", "reason": str(exc)[:300]}


def wire_platform_integrations(
    *,
    correlation_id: str,
    runbook_id: str,
    dry_run: bool,
    overall_status: str,
    spendable: bool,
) -> dict[str, Any]:
    """Publish audit events, optional Event Hub telemetry, fleet heartbeat, Teams alert."""
    ts = _utcnow()
    event_id = f"EVT-{uuid.uuid4().hex[:12].upper()}"
    severity = "CRITICAL" if not spendable and not dry_run else "INFO"

    audit_payload = {
        "event_id": event_id,
        "event_type": "SOVEREIGN_LIQUIDITY_PRODUCTION_DEPLOY",
        "correlationId": correlation_id,
        "runbookId": runbook_id,
        "timestamp": ts,
        "severity": severity,
        "dryRun": dry_run,
        "spendable": spendable,
        "overallStatus": overall_status,
        "source": "wire_platform_integrations",
    }

    sb_infra = _publish_service_bus(
        INFRA_ERRORS_TOPIC if severity == "CRITICAL" else "korenet-ops-events",
        audit_payload,
    )
    sb_treasury = _publish_treasury_event(
        {**audit_payload, "event_type": "TREASURY_LIQUIDITY_DEPLOY"}
    )

    eh_hub = os.environ.get("KORENET_EVENTHUB_NAME", EH_HUB_DEFAULT)
    eh_payload = {
        **audit_payload,
        "type": "sovereign_liquidity.phase_complete",
        "specversion": "1.0",
        "note": "CloudEvents-compatible",
    }
    eh_result = _publish_event_hub(eh_hub, eh_payload)

    fleet = _emit_fleet_heartbeat(
        correlation_id=correlation_id,
        runbook_id=runbook_id,
        dry_run=dry_run,
    )

    teams_title = "Sovereign Liquidity Production Deploy"
    teams_body = (
        f"Runbook {runbook_id} completed with status {overall_status}. "
        f"SPENDABLE={spendable}. dryRun={dry_run}"
    )
    teams = _post_teams_alert(
        correlation_id=correlation_id,
        title=teams_title,
        body=teams_body,
        severity=severity,
        dry_run=dry_run,
    )

    graph_bus = _publish_service_bus(
        "korenet-graph-events",
        {**audit_payload, "channel": "OPS_TEAMS_ALERT_ATTESTED"},
    )

    return {
        "correlationId": correlation_id,
        "timestamp": ts,
        "eventId": event_id,
        "dryRun": dry_run,
        "overallStatus": overall_status,
        "spendable": spendable,
        "serviceBus": {
            "infrastructureErrors": sb_infra,
            "treasuryEvents": sb_treasury,
            "graphEvents": graph_bus,
        },
        "eventHub": {"hub": eh_hub, **eh_result},
        "fleet": fleet,
        "teams": teams,
        "fabricNote": "Fabric LICK/UV attestation sealed in pnr_arming.py go-live-arming-v1.json",
    }
