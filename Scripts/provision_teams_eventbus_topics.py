#!/usr/bin/env python3
"""Provision all EventBus topics mapped to Teams channels on korenet-servicebus-premium.

Creates topics from TOPIC_CHANNEL_MAP + MCP wireup + bus registry + channel
catalog. Ensures teams-dispatcher subscription on every Teams-routed topic.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)
logging.getLogger("azure").setLevel(logging.WARNING)
logging.getLogger("azure.core").setLevel(logging.WARNING)

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "infra" / "teams" / "eventbus-channels.json"
TEAMS_SUBSCRIPTION = "teams-dispatcher"


def _collect_topics() -> set[str]:
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "Scripts"))

    import provision_mcp_bus_wireup as wireup

    from korenet_infrastructure.middleware.event_bus_connector import TOPIC_CHANNEL_MAP

    topics: set[str] = set(TOPIC_CHANNEL_MAP.keys())
    topics.update(wireup.BOND_SB_TOPICS)

    if CATALOG_PATH.exists():
        catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        for ch in catalog.get("channels") or []:
            for topic in ch.get("eventbusTopics") or []:
                if topic:
                    topics.add(str(topic))

    try:
        from korenet_infrastructure.messaging.bus_registry import sovereign_chain_topics

        topics.update(sovereign_chain_topics())
    except Exception:
        pass

    registry_path = ROOT / "config" / "messaging" / "korenet-bus-registry.yaml"
    if registry_path.exists():
        try:
            import yaml

            data = yaml.safe_load(registry_path.read_text(encoding="utf-8")) or {}
            for tier_topics in (data.get("tiers") or {}).values():
                topics.update(tier_topics or [])
        except Exception as exc:
            log.warning("Could not load bus registry: %s", exc)

    return {t for t in topics if t}


def _resolve_conn_str() -> str:
    for key in (
        "SERVICE_BUS_CONNECTION_STRING",
        "BOND_SERVICEBUS_CONNECTION_STRING",
        "AZURE_SERVICEBUS_CONNECTION_STRING",
        "SERVICEBUS_CONNECTION_STRING",
    ):
        val = os.environ.get(key, "").strip()
        if val:
            return val
    try:
        from korenet_infrastructure.messaging.bus_registry import (
            resolve_connection_string,
        )

        return resolve_connection_string() or ""
    except Exception:
        return ""


def _ensure_topic(admin, topic: str, created: list, skipped: list) -> None:
    try:
        admin.get_topic(topic)
        skipped.append(topic)
        return
    except Exception:
        pass
    try:
        admin.create_topic(topic)
        created.append(topic)
        log.info("CREATED topic: %s", topic)
    except Exception as exc:
        if "already" in str(exc).lower() or "conflict" in str(exc).lower():
            skipped.append(topic)
        else:
            log.error("FAILED topic %s: %s", topic, exc)


def _ensure_subscription(
    admin, topic: str, sub: str, created: list, skipped: list
) -> None:
    try:
        admin.get_subscription(topic, sub)
        skipped.append(f"{topic}/{sub}")
        return
    except Exception:
        pass
    try:
        admin.create_subscription(topic, sub)
        created.append(f"{topic}/{sub}")
        log.info("CREATED sub: %s/%s", topic, sub)
    except Exception as exc:
        if "already" in str(exc).lower() or "conflict" in str(exc).lower():
            skipped.append(f"{topic}/{sub}")
        else:
            log.error("FAILED sub %s/%s: %s", topic, sub, exc)


def run() -> int:
    conn = _resolve_conn_str()
    if not conn:
        log.error("SERVICE_BUS_CONNECTION_STRING not set")
        return 1

    topics = sorted(_collect_topics())
    log.info("Provisioning %d topics on korenet-servicebus-premium...", len(topics))

    try:
        from azure.servicebus.management import ServiceBusAdministrationClient
    except ImportError:
        log.error("pip install azure-servicebus")
        return 1

    admin = ServiceBusAdministrationClient.from_connection_string(conn)
    topics_created: list[str] = []
    topics_skipped: list[str] = []
    subs_created: list[str] = []
    subs_skipped: list[str] = []

    for topic in topics:
        _ensure_topic(admin, topic, topics_created, topics_skipped)
        _ensure_subscription(
            admin, topic, TEAMS_SUBSCRIPTION, subs_created, subs_skipped
        )

    summary = {
        "topicsTotal": len(topics),
        "topicsCreated": len(topics_created),
        "topicsSkipped": len(topics_skipped),
        "teamsDispatcherCreated": len(subs_created),
        "teamsDispatcherSkipped": len(subs_skipped),
    }
    log.info("=== Teams EventBus topic provision complete ===")
    log.info("%s", json.dumps(summary))
    if topics_created:
        log.info("New topics: %s", topics_created[:20])
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
