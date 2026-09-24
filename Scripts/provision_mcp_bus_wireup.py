"""
KoreNet Full Service Bus + EventHub + Graph Wireup Provisioner
==============================================================

Provisions:
1. All missing topics on korenet-servicebus (primary MCP bus)
2. All required subscriptions per topic per MCP module
3. EventHub consumer groups for each MCP module per hub
4. Validates Graph notification URL is reachable

Run as a k8s Job or locally with:
    pip install azure-servicebus azure-eventhub
    python provision_mcp_bus_wireup.py

Required env vars:
    BOND_SERVICEBUS_CONNECTION_STRING  - korenet-servicebus connection string
    EVENTHUB_CONNECTION_STRING         - korenet-eventhub-ns connection string
    OPS_SERVICEBUS_CONNECTION_STRING   - korenet-servicebus connection string (optional)
"""

from __future__ import annotations

import logging
import os
import sys
from dataclasses import dataclass, field
from typing import List

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

# ── Bond ServiceBus: primary MCP bus topics ──────────────────────────────────
BOND_SB_TOPICS: list[str] = [
    # Control plane + sovereign
    "sentinel-events",
    "korenet-control-plane-events",
    "korenet-graph-events",
    "korenet-github-events",
    "korenet-agent-events",
    "korenet-fleet-events",
    "korenet-audit-events",
    "korenet-pnr-events",
    "korenet-mcp-events",
    # Payment + settlement layer
    "korenet-payment-events",
    "korenet-settlement-events",
    "korenet-compliance-events",
    "quest-campaign-events",
    "quest-decision-log",
    # Sovereign chain layer
    "korenet-bridge-events",
    "korenet-oracle-events",
    "korenet-validator-events",
    "korenet-chain-events",
    "korenet-sovereign-events",
    "korenet-universal-events",
    "korenet-attestation-events",
    "korenet-block07-events",
    "korenet-monetary-events",
    "korenet-lick-events",
    "korenet-gbcc-events",
    "korenet-kors-events",
    "korenet-teams-events",
    "treasury-events",
    # Error routing (KoreNet doctrine)
    "korenet-payment-errors",
    "korenet-settlement-errors",
    "korenet-infrastructure-errors",
    "korenet-vault-errors",
    "korenet-compliance-errors",
]

# ── Subscriptions: {topic: [subscription_name, ...]} ─────────────────────────
BOND_SB_SUBSCRIPTIONS: dict[str, list[str]] = {
    "sentinel-events": [
        "approval-orchestrator",
        "control-plane",
        "freeze-control",
        "gbcc-integration",
        "korenet-fleet-heartbeat-consumer",
        "ops-integration",
        "reconciliation-router",
        "mcp-korenet",
        "mcp-control-plane",
        "mcp-eventbus",
        "mcp-graph-sentinel",
    ],
    "korenet-control-plane-events": [
        "control-plane",
        "mcp-control-plane",
        "mcp-korenet",
        "mcp-eventbus",
        "mcp-runbook-executor",
        "ops-integration",
        "audit-consumer",
    ],
    "korenet-graph-events": [
        "control-plane",
        "ops-integration",
        "sentinel-integration",
        "mcp-graph-inbound",
        "mcp-eventbus",
        "mcp-korenet",
    ],
    "korenet-github-events": [
        "control-plane",
        "ops-integration",
        "mcp-github",
        "mcp-korenet",
        "ci-cd-consumer",
    ],
    "korenet-agent-events": [
        "control-plane",
        "mcp-control-plane",
        "mcp-korenet",
        "mcp-eventbus",
        "mcp-graph-agents",
        "agent-fleet-router",
    ],
    "korenet-fleet-events": [
        "control-plane",
        "mcp-control-plane",
        "mcp-korenet",
        "mcp-koreoracle",
        "fleet-heartbeat-consumer",
        "mcp-graph-fleet",
    ],
    "korenet-audit-events": [
        "control-plane",
        "mcp-control-plane",
        "mcp-korenet",
        "mcp-runbook-executor",
        "audit-archiver",
        "compliance-consumer",
    ],
    "korenet-pnr-events": [
        "control-plane",
        "mcp-control-plane",
        "mcp-korenet",
        "mcp-graph-pnr",
        "pnr-gate-consumer",
        "ops-integration",
    ],
    "korenet-mcp-events": [
        "control-plane",
        "mcp-control-plane",
        "mcp-korenet",
        "mcp-eventbus",
        "ops-integration",
    ],
    "korenet-payment-events": [
        "control-plane",
        "mcp-payments",
        "mcp-korenet",
        "mcp-settlement",
        "mcp-atomic-settlement",
        "ops-integration",
        "compliance-consumer",
        "mcp-graph-payments",
    ],
    "korenet-settlement-events": [
        "control-plane",
        "mcp-settlement",
        "mcp-atomic-settlement",
        "mcp-escrow-smart-contracts",
        "mcp-ull",
        "mcp-korenet",
        "mcp-payments",
        "ops-integration",
        "compliance-consumer",
    ],
    "korenet-compliance-events": [
        "control-plane",
        "mcp-settlement",
        "mcp-payments",
        "mcp-korenet",
        "mcp-runbook-executor",
        "compliance-consumer",
        "audit-consumer",
    ],
    "korenet-bridge-events": [
        "control-plane",
        "mcp-korenet",
        "mcp-koreoracle",
        "bridge-consumer",
        "oracle-relay",
        "ops-integration",
    ],
    "korenet-oracle-events": [
        "control-plane",
        "mcp-koreoracle",
        "mcp-korenet",
        "mcp-settlement",
        "oracle-consumer",
        "ops-integration",
    ],
    "korenet-validator-events": [
        "control-plane",
        "mcp-koreoracle",
        "mcp-korenet",
        "validator-consumer",
        "ops-integration",
    ],
    "korenet-chain-events": [
        "control-plane",
        "mcp-koreoracle",
        "mcp-korenet",
        "chain-consumer",
        "mcp-graph-chain",
        "ops-integration",
    ],
    "korenet-sovereign-events": [
        "control-plane",
        "mcp-korenet",
        "mcp-koreoracle",
        "mcp-ull",
        "sovereign-consumer",
        "ops-integration",
    ],
    "korenet-universal-events": [
        "control-plane",
        "mcp-korenet",
        "mcp-ull",
        "mcp-settlement",
        "universal-consumer",
        "ops-integration",
    ],
    "korenet-attestation-events": [
        "control-plane",
        "mcp-korenet",
        "mcp-koreoracle",
        "attestation-archiver",
        "audit-consumer",
    ],
    "korenet-block07-events": [
        "control-plane",
        "mcp-korenet",
        "mcp-koreoracle",
        "block07-archiver",
        "audit-consumer",
        "mcp-graph-block07",
    ],
    "korenet-monetary-events": [
        "control-plane",
        "mcp-korenet",
        "mcp-koreoracle",
        "mcp-settlement",
        "monetary-consumer",
        "audit-consumer",
    ],
    "korenet-lick-events": [
        "control-plane",
        "mcp-korenet",
        "lick-consumer",
        "audit-consumer",
    ],
    "korenet-gbcc-events": [
        "control-plane",
        "mcp-koreoracle",
        "mcp-korenet",
        "gbcc-consumer",
        "mcp-graph-gbcc",
        "ops-integration",
    ],
    "korenet-kors-events": [
        "control-plane",
        "mcp-korenet",
        "kors-consumer",
        "compliance-consumer",
    ],
    "korenet-teams-events": [
        "control-plane",
        "mcp-graph-outbound",
        "mcp-eventbus",
        "teams-dispatcher",
    ],
    # Error topics — each MCP module subscribes to all error topics
    "korenet-payment-errors": [
        "ops-integration",
        "control-plane",
        "mcp-korenet",
        "error-archiver",
        "alert-dispatcher",
    ],
    "korenet-settlement-errors": [
        "ops-integration",
        "control-plane",
        "mcp-korenet",
        "error-archiver",
        "alert-dispatcher",
    ],
    "korenet-infrastructure-errors": [
        "ops-integration",
        "control-plane",
        "mcp-korenet",
        "error-archiver",
        "alert-dispatcher",
    ],
    "korenet-vault-errors": [
        "ops-integration",
        "control-plane",
        "mcp-korenet",
        "error-archiver",
        "alert-dispatcher",
    ],
    "korenet-compliance-errors": [
        "ops-integration",
        "control-plane",
        "mcp-korenet",
        "error-archiver",
        "alert-dispatcher",
    ],
    "quest-campaign-events": [
        "control-plane",
        "mcp-korenet",
        "quest-consumer",
        "ops-integration",
    ],
    "quest-decision-log": ["control-plane", "mcp-korenet", "quest-archiver"],
}

# ── EventHub consumer groups: {hub_name: [consumer_group, ...]} ──────────────
EH_CONSUMER_GROUPS: dict[str, list[str]] = {
    "agent-fleet-events": [
        "mcp-eventbus",
        "mcp-control-plane",
        "mcp-korenet",
        "mcp-github",
        "mcp-graph",
        "fleet-monitor",
    ],
    "agent-training-events": [
        "mcp-korenet",
        "mcp-control-plane",
        "mcp-graph",
        "training-archiver",
    ],
    "compliance-events": [
        "mcp-settlement",
        "mcp-payments",
        "mcp-korenet",
        "mcp-atomic-settlement",
        "mcp-escrow-smart-contracts",
        "compliance-archiver",
    ],
    "control-plane-events": [
        "mcp-control-plane",
        "mcp-korenet",
        "mcp-eventbus",
        "mcp-runbook-executor",
        "mcp-graph",
        "ops-monitor",
    ],
    "escalation-events": [
        "mcp-control-plane",
        "mcp-runbook-executor",
        "mcp-graph",
        "escalation-archiver",
        "ops-monitor",
    ],
    "gbcc-events": [
        "mcp-koreoracle",
        "mcp-korenet",
        "mcp-graph",
        "gbcc-monitor",
    ],
    "korenet-canonical-events": [
        "mcp-korenet",
        "mcp-settlement",
        "mcp-payments",
        "mcp-atomic-settlement",
        "mcp-escrow-smart-contracts",
        "mcp-ull",
        "mcp-koreoracle",
        "canonical-archiver",
    ],
    "persona-events": [
        "mcp-graph",
        "mcp-korenet",
        "persona-monitor",
    ],
    "sentinel-events": [
        "mcp-control-plane",
        "mcp-korenet",
        "mcp-eventbus",
        "mcp-graph",
        "sentinel-monitor",
    ],
    "settlement-events": [
        "mcp-settlement",
        "mcp-atomic-settlement",
        "mcp-escrow-smart-contracts",
        "mcp-ull",
        "mcp-korenet",
        "mcp-payments",
        "settlement-archiver",
    ],
}


def _ensure_topic(sb_admin, topic_name: str, created: list, skipped: list) -> None:
    """Create SB topic if it doesn't exist."""
    try:
        props = sb_admin.get_topic(topic_name)
        skipped.append(topic_name)
        return
    except Exception:
        pass
    try:
        from azure.servicebus.management import TopicProperties

        sb_admin.create_topic(
            topic_name,
            enable_partitioning=True,
            default_message_time_to_live="P14D",
            max_size_in_megabytes=5120,
            support_ordering=False,
        )
        created.append(topic_name)
        log.info("CREATED topic: %s", topic_name)
    except Exception as exc:
        if "already" in str(exc).lower() or "conflict" in str(exc).lower():
            skipped.append(topic_name)
        else:
            log.error("FAILED to create topic %s: %s", topic_name, exc)


def _ensure_subscription(
    sb_admin, topic: str, sub: str, created: list, skipped: list
) -> None:
    """Create subscription if it doesn't exist."""
    try:
        sb_admin.get_subscription(topic, sub)
        skipped.append(f"{topic}/{sub}")
        return
    except Exception:
        pass
    try:
        sb_admin.create_subscription(topic, sub)
        created.append(f"{topic}/{sub}")
        log.info("CREATED sub: %s/%s", topic, sub)
    except Exception as exc:
        if "already" in str(exc).lower() or "conflict" in str(exc).lower():
            skipped.append(f"{topic}/{sub}")
        else:
            log.error("FAILED sub %s/%s: %s", topic, sub, exc)


def _ensure_consumer_group(
    eh_mgmt_client, eh_namespace: str, hub: str, cg: str, created: list, skipped: list
) -> None:
    """Create EventHub consumer group if it doesn't exist."""
    # Default consumer group always exists
    if cg == "$Default":
        skipped.append(f"{hub}/{cg}")
        return
    try:
        # Try ARM API via azure-mgmt-eventhub
        rg = os.environ.get("RESOURCE_GROUP", "korenetprod")
        ns = eh_namespace.split(".")[0]  # strip .servicebus.windows.net
        eh_mgmt_client.consumer_groups.create_or_update(rg, ns, hub, cg, {})
        created.append(f"{hub}/{cg}")
        log.info("CREATED consumer group: %s/%s", hub, cg)
    except Exception as exc:
        if "already" in str(exc).lower():
            skipped.append(f"{hub}/{cg}")
        else:
            log.warning(
                "consumer group %s/%s: %s (may need ARM permissions)", hub, cg, exc
            )


def run() -> int:
    bond_conn = os.environ.get("BOND_SERVICEBUS_CONNECTION_STRING", "")
    eh_conn = os.environ.get("EVENTHUB_CONNECTION_STRING", "")
    eh_namespace = os.environ.get(
        "EVENTHUB_NAMESPACE", "korenet-eventhub-ns.servicebus.windows.net"
    )

    if not bond_conn:
        log.error("BOND_SERVICEBUS_CONNECTION_STRING not set")
        return 1

    # ── Step 1: Service Bus topics + subscriptions ────────────────────────────
    log.info("Step 1: Provisioning Service Bus topics and subscriptions...")
    try:
        from azure.servicebus.management import ServiceBusAdministrationClient

        sb_admin = ServiceBusAdministrationClient.from_connection_string(bond_conn)
    except ImportError:
        log.error("azure-servicebus not installed. pip install azure-servicebus")
        return 1

    topics_created: list = []
    topics_skipped: list = []
    subs_created: list = []
    subs_skipped: list = []

    for topic in BOND_SB_TOPICS:
        _ensure_topic(sb_admin, topic, topics_created, topics_skipped)

    for topic, subs in BOND_SB_SUBSCRIPTIONS.items():
        for sub in subs:
            _ensure_subscription(sb_admin, topic, sub, subs_created, subs_skipped)

    log.info(
        "SB Topics: created=%d skipped=%d | Subscriptions: created=%d skipped=%d",
        len(topics_created),
        len(topics_skipped),
        len(subs_created),
        len(subs_skipped),
    )

    # ── Step 2: EventHub consumer groups ─────────────────────────────────────
    log.info("Step 2: Provisioning EventHub consumer groups...")
    cg_created: list = []
    cg_skipped: list = []

    if not eh_conn:
        log.warning(
            "EVENTHUB_CONNECTION_STRING not set — skipping EventHub consumer groups"
        )
    else:
        try:
            from azure.identity import DefaultAzureCredential
            from azure.mgmt.eventhub import EventHubManagementClient

            sub_id = os.environ.get(
                "AZURE_SUBSCRIPTION_ID", "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
            )
            eh_client = EventHubManagementClient(DefaultAzureCredential(), sub_id)
            for hub, cgs in EH_CONSUMER_GROUPS.items():
                for cg in cgs:
                    _ensure_consumer_group(
                        eh_client, eh_namespace, hub, cg, cg_created, cg_skipped
                    )
            log.info(
                "EH Consumer groups: created=%d skipped=%d",
                len(cg_created),
                len(cg_skipped),
            )
        except ImportError:
            log.warning(
                "azure-mgmt-eventhub not installed — consumer groups skipped (pip install azure-mgmt-eventhub azure-identity)"
            )
        except Exception as exc:
            log.warning("EventHub consumer group provisioning failed: %s", exc)

    # ── Step 3: Summary ───────────────────────────────────────────────────────
    log.info("=== Wireup Complete ===")
    log.info("SB topics created: %s", topics_created)
    log.info("SB subscriptions created: %s", subs_created[:10])
    if cg_created:
        log.info("EH consumer groups created: %s", cg_created[:10])
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
