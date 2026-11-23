"""Continental Bridge OMEGAFINAL: connector SDK, policy routing, liveness, events, API."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from korenet_infrastructure.bridges.continental_bridge.canonical import (  # noqa: E402
    BridgeHealth, BridgeInstruction, BridgeRail, BridgeRoute, EvidenceOrigin, InstitutionClass, RouteLiveness,
    SettlementMechanism, _iso, route_liveness,
)
from korenet_infrastructure.bridges.continental_bridge.connector_sdk import (  # noqa: E402
    BridgeConnectorAdapter, CapabilityNotSupported, CircuitBreaker, ConnectorDegraded, ConnectorResult,
    NotConfiguredConnector, TEMPLATES, TransientConnectorError, UnsafeRetryRefused, template_conformance,
)
from korenet_infrastructure.bridges.continental_bridge.events import BridgeOutbox  # noqa: E402
from korenet_infrastructure.bridges.continental_bridge.live import ConnectorHealthMonitor, HeartbeatRegistry  # noqa: E402
from korenet_infrastructure.bridges.continental_bridge.models import HealthState  # noqa: E402
from korenet_infrastructure.bridges.continental_bridge.policy_engine import (  # noqa: E402
    PolicyPack, RouteRequest, RoutingPolicyEngine, load_policy_packs,
)


class FakeBank(BridgeConnectorAdapter):
    template = "COMMERCIAL_BANK"

    def __init__(self, *a, fail_reads=0, **kw):
        super().__init__(*a, sleep=lambda s: None, credential_resolver=lambda ref: "present", config={"credentialRef": "kv-secret"}, **kw)
        self.fail_reads = fail_reads
        self.submits = 0

    def _connect(self):
        return ConnectorResult("connect", EvidenceOrigin.KORENET_GENERATED, {})

    def _authenticate(self):
        return ConnectorResult("authenticate", EvidenceOrigin.KORENET_GENERATED, {})

    def _healthCheck(self):
        return ConnectorResult("healthCheck", EvidenceOrigin.EXTERNALLY_AUTHORITATIVE, {"ok": True, "_institutionResponse": True})

    def _queryBalance(self, account):
        if self.fail_reads:
            self.fail_reads -= 1
            raise TransientConnectorError("timeout")
        return ConnectorResult("queryBalance", EvidenceOrigin.EXTERNALLY_AUTHORITATIVE, {"booked": "10", "_institutionResponse": True})

    def _queryTransaction(self, ref):
        return ConnectorResult("queryTransaction", EvidenceOrigin.EXTERNALLY_AUTHORITATIVE, {"status": "BOOK"})  # not marked

    def _receiveEvent(self, e):
        return ConnectorResult("receiveEvent", EvidenceOrigin.EXTERNALLY_AUTHORITATIVE, {"_institutionResponse": True, **e})

    def _normalizeEvent(self, e):
        return ConnectorResult("normalizeEvent", EvidenceOrigin.INFERRED, e)

    def _produceEvidence(self, e):
        return ConnectorResult("produceEvidence", EvidenceOrigin.INFERRED, e)

    def _submitInstruction(self, ins):
        self.submits += 1
        return ConnectorResult("submitInstruction", EvidenceOrigin.EXTERNALLY_AUTHORITATIVE, {"accepted": True, "_institutionResponse": True})


def _ins(key="idem-1", amount="100"):
    return BridgeInstruction("i1", key, "c1", None, None, Decimal(amount), "ZAR", "SBZAZAJJ", "acct-ref", "dbt-ref")


# ---------------------------------------------------------------- connector SDK


def test_unsupported_verb_raises_never_synthesises():
    with pytest.raises(CapabilityNotSupported):
        NotConfiguredConnector("x", "X").call("queryBalance", "a")
    assert NotConfiguredConnector("x", "X").supported_verbs() == []


def test_read_verbs_retry_with_backoff():
    b = FakeBank("fb", "SBZAZAJJ", fail_reads=2)
    r = b.call("queryBalance", "acct")
    assert r.attempts == 3 and r.origin is EvidenceOrigin.EXTERNALLY_AUTHORITATIVE


def test_unmarked_external_claim_is_downgraded():
    assert FakeBank("fb", "SBZAZAJJ").call("queryTransaction", "r").origin is EvidenceOrigin.INFERRED


def test_financial_verb_is_never_blindly_retried():
    b = FakeBank("fb", "SBZAZAJJ")
    b.call("submitInstruction", _ins())
    with pytest.raises(UnsafeRetryRefused):
        b.call("submitInstruction", _ins())  # same key, rail does not dedupe → query instead
    with pytest.raises(UnsafeRetryRefused):
        b.call("submitInstruction", _ins(amount="999"))  # key reused with different content
    with pytest.raises(UnsafeRetryRefused):
        b.call("submitInstruction", _ins(key=""))
    assert b.submits == 1


def test_idempotent_rail_permits_same_content_resubmit():
    class Idem(FakeBank):
        rail_idempotent_verbs = frozenset({"submitInstruction"})

    b = Idem("fb", "SBZAZAJJ")
    b.call("submitInstruction", _ins())
    b.call("submitInstruction", _ins())
    assert b.submits == 2 and b.retry_class("submitInstruction").value == "IDEMPOTENT_RETRY"


def test_circuit_breaker_opens_and_degrades():
    b = FakeBank("fb", "SBZAZAJJ", fail_reads=100, breaker=CircuitBreaker(failure_threshold=2, reset_after_s=999))
    with pytest.raises(ConnectorDegraded):
        b.call("queryBalance", "a")
    with pytest.raises(ConnectorDegraded):
        b.call("queryBalance", "a")
    assert b.breaker.state == "OPEN" and b.health.state == HealthState.DEGRADED


def test_template_conformance():
    rep = template_conformance(FakeBank("fb", "SBZAZAJJ"), "COMMERCIAL_BANK")
    assert rep["conformant"] and rep["retryClasses"]["submitInstruction"] == "NO_RETRY"
    assert len(TEMPLATES) == 12
    assert not template_conformance(NotConfiguredConnector("x", "X"), "RTGS")["conformant"]


# ---------------------------------------------------------------- liveness


def _route(**kw):
    rail = BridgeRail("SAMOS", InstitutionClass.RTGS, SettlementMechanism.RTGS, currencies=["ZAR"], countries=["ZA"],
                      operating_days=list(range(7)), settlement_certainty=Decimal("0.95"),
                      confirmation_capability=["PACS002_STATUS", "CAMT054_NOTIFICATION"])
    base = dict(route_id="R-SAMOS", source="KORENET", destination="SBZAZAJJ", rail=rail, connector_id="fb",
                currencies=["ZAR"], countries=["ZA"], beneficiary_institutions=["SBZAZAJJ"], configured_status="ACTIVE",
                cost_bps=Decimal("1"), risk_score=Decimal("0.1"), sla_seconds=60)
    base.update(kw)
    return BridgeRoute(**base)


def test_route_is_live_only_with_fresh_health_and_credentials():
    b = FakeBank("fb", "SBZAZAJJ")
    assert route_liveness(_route(), b.descriptor()) is RouteLiveness.CONFIGURED_NOT_LIVE  # never probed
    b.probe()
    assert route_liveness(_route(), b.descriptor()) is RouteLiveness.LIVE
    d = b.descriptor()
    d.health = BridgeHealth(HealthState.HEALTHY, observed_at=(datetime.now(timezone.utc) - timedelta(hours=1)).isoformat())
    assert route_liveness(_route(), d) is RouteLiveness.CONFIGURED_NOT_LIVE  # stale
    assert route_liveness(_route(), NotConfiguredConnector("x", "X").descriptor()) is RouteLiveness.CONFIGURED_NOT_LIVE
    assert route_liveness(_route(configured_status="INACTIVE"), d) is RouteLiveness.NOT_CONFIGURED


def test_heartbeat_freshness():
    hb = HeartbeatRegistry(healthy_within_s=60, offline_after_s=300)
    hb.beat("edge-fnb", "EDGE_NODE")
    hb.beat("old", "BANK_AGENT", at=(datetime.now(timezone.utc) - timedelta(seconds=120)).isoformat())
    hb.beat("dead", "BANK_NODE", at=(datetime.now(timezone.utc) - timedelta(hours=1)).isoformat())
    assert hb.state("edge-fnb") is HealthState.HEALTHY and hb.state("old") is HealthState.DEGRADED
    assert hb.state("dead") is HealthState.OFFLINE and hb.state("never") is HealthState.UNKNOWN


def test_connector_transition_events():
    m = ConnectorHealthMonitor()
    assert m.observe("c", BridgeHealth(HealthState.HEALTHY, observed_at=_iso())) is None
    assert m.observe("c", BridgeHealth(HealthState.OFFLINE, observed_at=_iso())).event_type == "bridge.connector.degraded"
    assert m.observe("c", BridgeHealth(HealthState.OFFLINE, observed_at=_iso())) is None
    assert m.observe("c", BridgeHealth(HealthState.HEALTHY, observed_at=_iso())).event_type == "bridge.connector.restored"


# ---------------------------------------------------------------- policy engine


def _live():
    b = FakeBank("fb", "SBZAZAJJ")
    b.probe()
    return {"fb": b.descriptor()}


def _req(**kw):
    base = dict(correlationId="c1", currency="ZAR", amount="1000", beneficiaryInstitution="SBZAZAJJ", destinationCountry="ZA",
                sourceCountry="ZA", complianceState="CLEARED", entitlements=["R-SAMOS", "R-ALT"])
    base.update(kw)
    r = RouteRequest.from_mapping(base)
    r.now = datetime(2026, 10, 5, 10, 0, tzinfo=timezone.utc)
    return r


def test_policy_selects_best_and_records_eliminations():
    eng = RoutingPolicyEngine(policy_packs=[])
    alt = _route(route_id="R-ALT", cost_bps=Decimal("50"), risk_score=Decimal("0.6"))
    d = eng.decide(_req(), [_route(), alt, _route(route_id="R-USD", currencies=["USD"])], _live())
    assert d["verdict"] == "ROUTE_SELECTED" and d["decisionOnly"] is True
    assert d["selected"]["routeId"] == "R-SAMOS" and d["alternatives"][0]["routeId"] == "R-ALT"
    assert {"routeId": "R-USD", "reason": "CURRENCY_NOT_SUPPORTED"} in d["eliminated"]
    assert d["event"]["event_type"] == "bridge.route.selected"


@pytest.mark.parametrize("override,reason", [
    ({"complianceState": "PENDING"}, "BLOCKED_COMPLIANCE"),
    ({"entitlements": None}, "NO_ROUTE_AVAILABLE"),
])
def test_policy_fails_closed(override, reason):
    d = RoutingPolicyEngine(policy_packs=[]).decide(_req(**override), [_route()], _live())
    assert d["verdict"] == reason and d["selected"] is None


def test_unprobed_connector_means_no_route():
    d = RoutingPolicyEngine(policy_packs=[]).decide(_req(), [_route()], {"fb": FakeBank("fb", "SBZAZAJJ").descriptor()})
    assert d["verdict"] == "NO_ROUTE_AVAILABLE" and d["eliminated"][0]["reason"] == "ROUTE_CONFIGURED_NOT_LIVE"


def test_cutoff_window_liquidity_confirmation():
    eng = RoutingPolicyEngine(policy_packs=[])
    late = _route(rail=BridgeRail("SAMOS", InstitutionClass.RTGS, SettlementMechanism.RTGS, operating_days=list(range(7)), cutoff_utc="09:00"))
    assert eng.decide(_req(), [late], _live())["eliminated"][0]["reason"] == "PAST_CUTOFF"
    assert eng.decide(_req(), [_route()], _live(), {"R-SAMOS:ZAR": Decimal("10")})["eliminated"][0]["reason"] == "INSUFFICIENT_LIQUIDITY"
    assert eng.decide(_req(requiredConfirmation="DESTINATION_CREDIT"), [_route()], _live())["eliminated"][0]["reason"] == "CONFIRMATION_CAPABILITY_INSUFFICIENT"


def test_policy_packs_layer_by_jurisdiction():
    packs = [PolicyPack("za", scope={"country": ["ZA"]}, blocked_rails={"SAMOS"}, requires_reporting=["BOP"]),
             PolicyPack("us", scope={"country": ["US"]}, blocked_countries={"ZA"})]
    d = RoutingPolicyEngine(policy_packs=packs).decide(_req(), [_route()], _live())
    assert d["policyPacks"] == ["za"] and d["reportingObligations"] == ["BOP"]
    assert d["eliminated"][0]["reason"].startswith("RAIL_BLOCKED_BY_POLICY")


def test_shipped_policy_packs_load():
    ids = [p.pack_id for p in load_policy_packs()]
    assert "global-default" in ids and "country-za" in ids


def test_bridge_outbox_idempotent():
    o = BridgeOutbox()
    from korenet_infrastructure.bridges.continental_bridge.canonical import BridgeEvent

    e = BridgeEvent("bridge.route.failed", "c", {}, idempotency_key="k")
    assert o.enqueue(e) and not o.enqueue(BridgeEvent("bridge.route.failed", "c", {}, idempotency_key="k"))
    with pytest.raises(ValueError):
        o.enqueue(BridgeEvent("bridge.made.up", "c", {}))


# ---------------------------------------------------------------- API (router, without the app-level auth dependency)


@pytest.fixture(scope="module")
def client():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from korenet_infrastructure.bridges.continental_bridge.router import router

    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_api_estate_is_honestly_not_live(client):
    st = client.get("/api/v1/bridge/status").json()
    assert st["connectors"]["credentialed"] == 0 and st["connectors"]["healthy"] == 0
    assert "LIVE" not in st["routes"]  # no catalogued route has a credentialed, probed connector
    d = client.post("/api/v1/bridge/routes/decide", json={"correlationId": "c", "currency": "ZAR", "amount": "1",
                                                        "beneficiaryInstitution": "FNB", "complianceState": "CLEARED",
                                                        "entitlements": ["ROUTE-NOSTRO-FNB-ZAR-001"]}).json()
    assert d["verdict"] == "NO_ROUTE_AVAILABLE"
    assert client.get("/api/v1/bridge/events").json()["records"] >= 1


def test_api_sdk_map_discovery_heartbeat(client):
    assert len(client.get("/api/v1/bridge/connectors/sdk").json()["verbs"]) == 15
    m = client.get("/api/v1/bridge/map").json()
    assert all(i["connectivity"] == "NOT_LIVE" for i in m["institutions"])
    r = client.post("/api/v1/bridge/heartbeats", json={"componentId": "edge-fnb-southafricanorth", "kind": "EDGE_NODE"})
    assert r.json()["health"] == "HEALTHY"
    disc = client.get("/api/v1/bridge/discovery").json()
    assert disc["counts"]["EDGE_NODE"]["HEALTHY"] >= 1
    assert client.post("/api/v1/bridge/routes/X/activate").status_code == 423
