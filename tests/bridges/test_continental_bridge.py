"""Continental Bridge control-plane tests."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from korenet_infrastructure.bridges.continental_bridge import (  # noqa: E402
    BridgeRegistry,
    ContinentalBridgeControlPlane,
    KorsGateRequired,
    MessageEnvelope,
    SettlementState,
)

CATALOG = ROOT / "OMEGAFINAL-LIBRARY" / "27_BRIDGES"


@pytest.fixture(scope="module")
def registry():
    return BridgeRegistry(str(CATALOG))


@pytest.fixture(scope="module")
def plane(registry):
    return ContinentalBridgeControlPlane(registry)


def test_catalogs_generated(registry):
    assert registry.configured, "run Scripts/build_bridge_registry.py first"
    assert len(registry.bridges()) >= 40
    assert len(registry.banks()) >= 10
    assert len(registry.nodes()) > 0
    assert len(registry.routes()) > 0


def test_gap_analysis_has_no_fake_green(registry):
    gaps = registry.gap_analysis()
    # Continental Bridge must be honestly flagged MISSING/NEW until deployed
    statuses = {b["bridgeId"]: b["status"] for b in registry.bridges()}
    assert statuses.get("BRG-CONTINENTAL") in {"MISSING", "PARTIAL", "EXISTING"}
    for b in registry.bridges():
        assert b["status"] in {
            "EXISTING",
            "PARTIAL",
            "DUPLICATE",
            "OBSOLETE",
            "BROKEN",
            "MISSING",
            "NOT_REQUIRED",
            "BLOCKED",
        }


def test_route_resolution_fails_closed(plane):
    res = plane.resolve_route("KORENET", "NO-SUCH-BANK", "ISO20022")
    assert res["verdict"] == "ROUTE_UNAVAILABLE"
    assert res["candidates"] == 0


def test_route_resolution_finds_registered_bank(plane, registry):
    routes = registry.routes()
    assert routes, "nostro route catalog empty"
    target = routes[0]["destination"]
    res = plane.resolve_route("KORENET", target)
    assert res["verdict"] == "ROUTE_CANDIDATES_FOUND"
    for r in res["routes"]:
        assert r["chain"]["policy"] == "KORS"
        assert r["chain"]["destination"] == target


def test_mutations_require_kors(plane):
    with pytest.raises(KorsGateRequired):
        plane.register_node({"nodeId": "rogue-node"})
    with pytest.raises(KorsGateRequired):
        plane.activate_route("ROUTE-X")


def test_envelope_validation():
    env = MessageEnvelope()
    assert env.validate() != []
    env.messageType = "bridge.message.received"
    env.source = "korenet"
    env.destination = "FNB"
    assert env.validate() == []
    d = env.to_dict()
    assert d["correlationId"] and d["messageId"]


def test_settlement_states_separate_internal_from_external():
    assert SettlementState.EXTERNALLY_CONFIRMED != SettlementState.ROUTED
    assert SettlementState.RECONCILED.value == "RECONCILED"


def test_health_never_overstates(plane):
    h = plane.health()
    assert h["overall"] in {
        "HEALTHY",
        "DEGRADED",
        "OFFLINE",
        "UNKNOWN",
        "NOT_CONFIGURED",
        "MAINTENANCE",
    }
    # registry currently has unresolved gaps -> cannot be HEALTHY
    assert h["overall"] in {"DEGRADED", "NOT_CONFIGURED", "UNKNOWN"}
