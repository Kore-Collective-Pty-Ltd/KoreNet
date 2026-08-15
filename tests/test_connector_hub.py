"""Tests for the KoreNet Connector Hub registry.

Emphasis is on the fail-closed paths: a rejected hot swap, a blocked
deregistration, and a cyclic dependency graph must all leave the registry
usable and unchanged rather than half-applied.
"""

from __future__ import annotations

import threading

import pytest

from korenet_infrastructure.connector_hub import (
    EVENT_HOT_SWAPPED,
    EVENT_REGISTERED,
    EVENT_SWAP_REJECTED,
    AuthType,
    Capability,
    ConnectorHub,
    ConnectorNotFound,
    ConnectorSpec,
    DependencyError,
    DiscoveryQuery,
    EventContract,
    HealthState,
    HotSwapRejected,
    InvalidConnectorSpec,
    Ownership,
    SecurityScope,
    VersionConflict,
)
from korenet_infrastructure.connector_hub.models import Direction


def spec(
    key: str,
    version: str = "1.0.0",
    *,
    caps: tuple[Capability, ...] = (),
    deps: tuple[str, ...] = (),
    topics: tuple[str, ...] = (),
    kind: str = "generic",
    tier: str = "standard",
) -> ConnectorSpec:
    return ConnectorSpec(
        key=key,
        version=version,
        kind=kind,
        capabilities=caps or (Capability(name="read", operations=("get",)),),
        dependencies=deps,
        event_contracts=tuple(
            EventContract(topic=t, direction=Direction.OUTBOUND) for t in topics
        ),
        ownership=Ownership(team="platform", tier=tier),
    )


@pytest.fixture()
def events() -> list[dict]:
    return []


@pytest.fixture()
def hub(events: list[dict]) -> ConnectorHub:
    return ConnectorHub(audit_sink=events.append)


# ----------------------------------------------------------------------
# Registration and versioning
# ----------------------------------------------------------------------


def test_register_makes_first_version_active(hub: ConnectorHub) -> None:
    hub.register(spec("graph"))
    assert hub.resolve("graph").version == "1.0.0"
    assert "graph" in hub
    assert len(hub) == 1


def test_register_is_idempotent_for_identical_spec(hub: ConnectorHub) -> None:
    first = hub.register(spec("graph"))
    second = hub.register(spec("graph"))
    assert first is second
    assert hub.versions("graph") == ["1.0.0"]


def test_reregistering_same_version_with_different_content_conflicts(
    hub: ConnectorHub,
) -> None:
    hub.register(spec("graph"))
    with pytest.raises(VersionConflict):
        hub.register(
            spec("graph", caps=(Capability(name="write", operations=("put",)),))
        )


def test_additional_version_does_not_auto_activate(hub: ConnectorHub) -> None:
    hub.register(spec("graph", "1.0.0"))
    hub.register(spec("graph", "2.0.0"))
    assert hub.resolve("graph").version == "1.0.0"
    assert hub.versions("graph") == ["1.0.0", "2.0.0"]


def test_activate_switches_resolution(hub: ConnectorHub) -> None:
    hub.register(spec("graph", "1.0.0"))
    hub.register(spec("graph", "2.0.0"))
    hub.activate("graph", "2.0.0")
    assert hub.resolve("graph").version == "2.0.0"


def test_versions_sort_semantically_not_lexically(hub: ConnectorHub) -> None:
    for v in ("1.0.0", "10.0.0", "2.0.0"):
        hub.register(spec("graph", v))
    assert hub.versions("graph") == ["1.0.0", "2.0.0", "10.0.0"]


def test_resolve_unknown_connector_raises(hub: ConnectorHub) -> None:
    with pytest.raises(ConnectorNotFound):
        hub.resolve("nope")


def test_register_rejects_non_spec(hub: ConnectorHub) -> None:
    with pytest.raises(InvalidConnectorSpec):
        hub.register({"key": "graph"})  # type: ignore[arg-type]


# ----------------------------------------------------------------------
# Security invariants inherited from the models
# ----------------------------------------------------------------------


def test_inline_credential_in_secret_ref_is_rejected() -> None:
    with pytest.raises(InvalidConnectorSpec):
        SecurityScope(secret_refs=("AccountKey=abc123",))


def test_unqualified_secret_ref_is_rejected() -> None:
    with pytest.raises(InvalidConnectorSpec):
        SecurityScope(secret_refs=("my-secret",))


def test_qualified_secret_ref_is_accepted() -> None:
    scope = SecurityScope(secret_refs=("keyvault:graph-client-secret",))
    assert scope.secret_refs == ("keyvault:graph-client-secret",)


def test_auth_without_secret_reference_is_rejected() -> None:
    with pytest.raises(InvalidConnectorSpec):
        ConnectorSpec(key="graph", version="1.0.0", auth_type=AuthType.API_KEY)


def test_workload_identity_needs_no_secret_reference() -> None:
    built = ConnectorSpec(
        key="graph", version="1.0.0", auth_type=AuthType.WORKLOAD_IDENTITY
    )
    assert built.auth_type is AuthType.WORKLOAD_IDENTITY


# ----------------------------------------------------------------------
# Discovery
# ----------------------------------------------------------------------


def test_discover_filters_by_capability_and_operation(hub: ConnectorHub) -> None:
    hub.register(spec("a", caps=(Capability(name="settle", operations=("post",)),)))
    hub.register(spec("b", caps=(Capability(name="read", operations=("get",)),)))
    found = hub.find_by_capability("settle", "post")
    assert [r.key for r in found] == ["a"]
    assert hub.find_by_capability("settle", "delete") == []


def test_discover_filters_by_topic_kind_and_tier(hub: ConnectorHub) -> None:
    hub.register(
        spec("a", topics=("korenet-payment-errors",), kind="bus", tier="critical")
    )
    hub.register(spec("b", kind="generic"))
    assert [
        r.key for r in hub.discover(DiscoveryQuery(topic="korenet-payment-errors"))
    ] == ["a"]
    assert [r.key for r in hub.discover(DiscoveryQuery(kind="bus"))] == ["a"]
    assert [r.key for r in hub.discover(DiscoveryQuery(tier="critical"))] == ["a"]


def test_discover_healthy_only_excludes_unknown_health(hub: ConnectorHub) -> None:
    hub.register(spec("a"))
    assert hub.discover(DiscoveryQuery(healthy_only=True)) == []
    hub.set_health("a", HealthState.HEALTHY)
    assert [r.key for r in hub.discover(DiscoveryQuery(healthy_only=True))] == ["a"]


def test_discover_returns_only_active_versions_by_default(hub: ConnectorHub) -> None:
    hub.register(spec("a", "1.0.0"))
    hub.register(spec("a", "2.0.0"))
    assert len(hub.discover()) == 1
    assert len(hub.discover(include_inactive=True)) == 2


# ----------------------------------------------------------------------
# Health
# ----------------------------------------------------------------------


def test_set_health_records_state_and_detail(hub: ConnectorHub) -> None:
    hub.register(spec("a"))
    updated = hub.set_health("a", "degraded", detail="p99 breach")
    assert updated.health is HealthState.DEGRADED
    assert updated.health_detail == "p99 breach"
    assert updated.health_checked_at is not None


def test_health_change_emits_event_only_on_transition(
    hub: ConnectorHub, events: list[dict]
) -> None:
    hub.register(spec("a"))
    hub.set_health("a", HealthState.HEALTHY)
    hub.set_health("a", HealthState.HEALTHY)
    changes = [e for e in events if e["eventType"] == "connector.health_changed"]
    assert len(changes) == 1


def test_unhealthy_lists_degraded_and_unhealthy(hub: ConnectorHub) -> None:
    hub.register(spec("a"))
    hub.register(spec("b"))
    hub.register(spec("c"))
    hub.set_health("a", HealthState.DEGRADED)
    hub.set_health("b", HealthState.UNHEALTHY)
    hub.set_health("c", HealthState.HEALTHY)
    assert sorted(r.key for r in hub.unhealthy()) == ["a", "b"]


def test_unparseable_health_state_falls_back_to_unknown(hub: ConnectorHub) -> None:
    hub.register(spec("a"))
    assert hub.set_health("a", "banana").health is HealthState.UNKNOWN


# ----------------------------------------------------------------------
# Hot swap - fail closed
# ----------------------------------------------------------------------


def test_hot_swap_upgrades_active_version(hub: ConnectorHub) -> None:
    hub.register(spec("graph", "1.0.0"))
    hub.hot_swap(spec("graph", "1.1.0"))
    assert hub.resolve("graph").version == "1.1.0"


def test_hot_swap_requires_existing_active_version(hub: ConnectorHub) -> None:
    with pytest.raises(ConnectorNotFound):
        hub.hot_swap(spec("graph", "1.0.0"))


def test_hot_swap_rejects_downgrade(hub: ConnectorHub) -> None:
    hub.register(spec("graph", "2.0.0"))
    with pytest.raises(HotSwapRejected) as excinfo:
        hub.hot_swap(spec("graph", "1.0.0"))
    assert any("downgrade" in r for r in excinfo.value.reasons)
    assert hub.resolve("graph").version == "2.0.0"


def test_hot_swap_allows_explicit_downgrade(hub: ConnectorHub) -> None:
    hub.register(spec("graph", "2.0.0"))
    hub.hot_swap(spec("graph", "1.0.0"), allow_downgrade=True)
    assert hub.resolve("graph").version == "1.0.0"


def test_hot_swap_rejects_dropping_capability_with_live_dependent(
    hub: ConnectorHub,
) -> None:
    hub.register(spec("graph", caps=(Capability(name="mail", operations=("send",)),)))
    hub.register(spec("notifier", deps=("graph",)))
    with pytest.raises(HotSwapRejected) as excinfo:
        hub.hot_swap(
            spec("graph", "2.0.0", caps=(Capability(name="other", operations=("x",)),))
        )
    assert any("drops capability" in r for r in excinfo.value.reasons)


def test_rejected_hot_swap_leaves_registry_unchanged(hub: ConnectorHub) -> None:
    hub.register(spec("graph", caps=(Capability(name="mail", operations=("send",)),)))
    hub.register(spec("notifier", deps=("graph",)))
    before = hub.catalogue()["connectors"]
    with pytest.raises(HotSwapRejected):
        hub.hot_swap(
            spec("graph", "2.0.0", caps=(Capability(name="other", operations=("x",)),))
        )
    assert hub.catalogue()["connectors"] == before
    assert hub.versions("graph") == ["1.0.0"]


def test_hot_swap_rejects_dropping_event_topic(hub: ConnectorHub) -> None:
    hub.register(spec("bus", topics=("korenet-payment-errors",)))
    with pytest.raises(HotSwapRejected) as excinfo:
        hub.hot_swap(spec("bus", "2.0.0"))
    assert any("event contract topics" in r for r in excinfo.value.reasons)


def test_hot_swap_rejects_unregistered_new_dependency(hub: ConnectorHub) -> None:
    hub.register(spec("graph"))
    with pytest.raises(HotSwapRejected) as excinfo:
        hub.hot_swap(spec("graph", "2.0.0", deps=("ghost",)))
    assert any("unregistered dependencies" in r for r in excinfo.value.reasons)


def test_allow_breaking_overrides_objections_and_is_audited(
    hub: ConnectorHub, events: list[dict]
) -> None:
    hub.register(spec("bus", topics=("korenet-payment-errors",)))
    hub.hot_swap(spec("bus", "2.0.0"), allow_breaking=True)
    swapped = [e for e in events if e["eventType"] == EVENT_HOT_SWAPPED]
    assert swapped[-1]["detail"]["overriddenObjections"]


def test_rejected_swap_emits_audit_event(hub: ConnectorHub, events: list[dict]) -> None:
    hub.register(spec("graph", "2.0.0"))
    with pytest.raises(HotSwapRejected):
        hub.hot_swap(spec("graph", "1.0.0"))
    assert [e for e in events if e["eventType"] == EVENT_SWAP_REJECTED]


# ----------------------------------------------------------------------
# Deregistration
# ----------------------------------------------------------------------


def test_deregister_blocked_while_dependents_exist(hub: ConnectorHub) -> None:
    hub.register(spec("graph"))
    hub.register(spec("notifier", deps=("graph",)))
    with pytest.raises(DependencyError):
        hub.deregister("graph")
    assert "graph" in hub


def test_deregister_force_overrides_dependency_block(hub: ConnectorHub) -> None:
    hub.register(spec("graph"))
    hub.register(spec("notifier", deps=("graph",)))
    assert hub.deregister("graph", force=True) == 1
    assert "graph" not in hub


def test_deregister_single_version_repoints_active(hub: ConnectorHub) -> None:
    hub.register(spec("graph", "1.0.0"))
    hub.register(spec("graph", "2.0.0"))
    hub.activate("graph", "2.0.0")
    hub.deregister("graph", "2.0.0")
    assert hub.resolve("graph").version == "1.0.0"


def test_deregister_unknown_raises(hub: ConnectorHub) -> None:
    with pytest.raises(ConnectorNotFound):
        hub.deregister("nope")


# ----------------------------------------------------------------------
# Dependency mapping
# ----------------------------------------------------------------------


def test_startup_order_places_dependencies_first(hub: ConnectorHub) -> None:
    hub.register(spec("db"))
    hub.register(spec("api", deps=("db",)))
    hub.register(spec("ui", deps=("api",)))
    order = hub.startup_order()
    assert order.index("db") < order.index("api") < order.index("ui")


def test_startup_order_detects_cycle(hub: ConnectorHub) -> None:
    hub.register(spec("a", deps=("b",)))
    hub.register(spec("b", deps=("a",)))
    with pytest.raises(DependencyError, match="cycle"):
        hub.startup_order()


def test_startup_order_refuses_on_unresolved_dependency(hub: ConnectorHub) -> None:
    hub.register(spec("api", deps=("ghost",)))
    with pytest.raises(DependencyError, match="unresolved"):
        hub.startup_order()


def test_unresolved_dependencies_reports_missing_edges(hub: ConnectorHub) -> None:
    hub.register(spec("api", deps=("ghost",)))
    assert hub.unresolved_dependencies() == {"api": ["ghost"]}


def test_self_dependency_rejected_at_spec_level() -> None:
    with pytest.raises(InvalidConnectorSpec):
        spec("a", deps=("a",))


def test_dependents_lists_reverse_edges(hub: ConnectorHub) -> None:
    hub.register(spec("db"))
    hub.register(spec("api", deps=("db",)))
    hub.register(spec("worker", deps=("db",)))
    assert hub.dependents("db") == ["api", "worker"]


# ----------------------------------------------------------------------
# Catalogue and bulk load
# ----------------------------------------------------------------------


def test_catalogue_indexes_capabilities_and_topics(hub: ConnectorHub) -> None:
    hub.register(
        spec(
            "a", caps=(Capability(name="settle", operations=("post",)),), topics=("t1",)
        )
    )
    cat = hub.catalogue()
    assert cat["connectorCount"] == 1
    assert cat["capabilityIndex"]["settle"] == ["a"]
    assert cat["topicIndex"]["t1"] == ["a"]
    assert cat["activeVersions"] == {"a": "1.0.0"}


def test_catalogue_round_trips_through_from_dict(hub: ConnectorHub) -> None:
    original = spec("a", caps=(Capability(name="settle", operations=("post",)),))
    hub.register(original)
    rebuilt = ConnectorSpec.from_dict(hub.catalogue()["connectors"][0]["spec"])
    assert rebuilt.to_dict() == original.to_dict()


def test_load_accepts_raw_mappings(hub: ConnectorHub) -> None:
    hub.load([{"key": "a", "version": "1.0.0", "capabilities": [{"name": "read"}]}])
    assert hub.resolve("a").spec.supports("read")


def test_register_emits_audit_event_with_correlation_id(
    hub: ConnectorHub, events: list[dict]
) -> None:
    hub.register(spec("a"), correlation_id="corr-1")
    event = next(e for e in events if e["eventType"] == EVENT_REGISTERED)
    assert event["correlationId"] == "corr-1"
    assert event["connectorKey"] == "a"


def test_hub_without_audit_sink_still_operates() -> None:
    quiet = ConnectorHub()
    quiet.register(spec("a"))
    assert quiet.resolve("a").key == "a"


# ----------------------------------------------------------------------
# Concurrency
# ----------------------------------------------------------------------


def test_concurrent_registration_is_serialised(hub: ConnectorHub) -> None:
    errors: list[BaseException] = []

    def worker(index: int) -> None:
        try:
            hub.register(spec(f"c{index}"))
        except BaseException as exc:  # noqa: BLE001 - surfaced via assertion below
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(24)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    assert len(hub) == 24
