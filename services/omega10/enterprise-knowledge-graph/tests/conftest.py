"""Shared fixtures for EKG tests."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("EKG_LICK_ALLOW_DEV_KEY", "true")
os.environ.setdefault("EKG_AUTH_ENFORCE", "false")

from ekg.models import Edge, EdgeType, GraphSnapshot, Node, NodeType  # noqa: E402


@pytest.fixture
def snapshot() -> GraphSnapshot:
    nodes = [
        Node(
            id="service:payment-api",
            type=NodeType.SERVICE,
            name="payment-api",
            labels=["layer4"],
            properties={"service": "payment-api"},
        ),
        Node(
            id="service:ledger-db",
            type=NodeType.SERVICE,
            name="ledger-db",
            properties={"service": "ledger-db"},
        ),
        Node(
            id="corridor:ZA-US",
            type=NodeType.CORRIDOR,
            name="ZA-US",
            properties={"corridor": "ZA-US"},
        ),
        Node(
            id="currency:USD",
            type=NodeType.CURRENCY,
            name="USD",
            properties={"iso": "USD"},
        ),
        Node(
            id="agent:sovereign-cloud",
            type=NodeType.AGENT,
            name="Sovereign Cloud",
            properties={"agentId": "sovereign-cloud"},
        ),
        Node(
            id="incident:INC-1",
            type=NodeType.INCIDENT,
            name="Settlement delay ZA-US",
            properties={"severity": "SEV2"},
        ),
        Node(
            id="topic:settlement-events", type=NodeType.TOPIC, name="settlement-events"
        ),
        Node(id="node:aks-node-1", type=NodeType.NODE, name="aks-node-1"),
        # Duplicate bank nodes (same BIC) for entity-resolution test.
        Node(
            id="bank:bony-mellon",
            type=NodeType.BANK,
            name="BNY Mellon",
            properties={"bic": "IRVTUS3N"},
        ),
        Node(
            id="bank:irvtus3n",
            type=NodeType.BANK,
            name="Bank of New York Mellon",
            properties={"bic": "IRVTUS3N"},
        ),
    ]
    edges = [
        Edge(
            id="DEPENDS_ON:service:payment-api->service:ledger-db",
            type=EdgeType.DEPENDS_ON,
            sourceId="service:payment-api",
            targetId="service:ledger-db",
        ),
        Edge(
            id="ROUTES_THROUGH:service:payment-api->corridor:ZA-US",
            type=EdgeType.ROUTES_THROUGH,
            sourceId="service:payment-api",
            targetId="corridor:ZA-US",
        ),
        Edge(
            id="DENOMINATED_IN:corridor:ZA-US->currency:USD",
            type=EdgeType.DENOMINATED_IN,
            sourceId="corridor:ZA-US",
            targetId="currency:USD",
        ),
        Edge(
            id="OPERATED_BY:service:payment-api->agent:sovereign-cloud",
            type=EdgeType.OPERATED_BY,
            sourceId="service:payment-api",
            targetId="agent:sovereign-cloud",
        ),
        Edge(
            id="AFFECTED_BY:corridor:ZA-US->incident:INC-1",
            type=EdgeType.AFFECTED_BY,
            sourceId="corridor:ZA-US",
            targetId="incident:INC-1",
        ),
        Edge(
            id="RUNS_ON:service:payment-api->node:aks-node-1",
            type=EdgeType.RUNS_ON,
            sourceId="service:payment-api",
            targetId="node:aks-node-1",
        ),
        Edge(
            id="SETTLES_IN:bank:bony-mellon->currency:USD",
            type=EdgeType.SETTLES_IN,
            sourceId="bank:bony-mellon",
            targetId="currency:USD",
        ),
    ]
    return GraphSnapshot(nodes=nodes, edges=edges)
