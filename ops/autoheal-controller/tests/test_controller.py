"""Unit tests for the KoreNet AutoHeal Remediation Controller.

These tests mock the Kubernetes client entirely (fake apps_api) and inject a
fixed/controllable clock, so no real cluster is required.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import controller as ctrl  # noqa: E402


# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------

def make_deployment(name: str, namespace: str, desired: int, ready) -> SimpleNamespace:
    return SimpleNamespace(
        metadata=SimpleNamespace(name=name, namespace=namespace),
        spec=SimpleNamespace(replicas=desired),
        status=SimpleNamespace(ready_replicas=ready),
    )


class FakeAppsApi:
    def __init__(self, deployments_by_ns: dict[str, list] | None = None) -> None:
        self._by_ns = deployments_by_ns or {}
        self.patch_calls: list[dict] = []

    def list_namespaced_deployment(self, namespace):
        return SimpleNamespace(items=self._by_ns.get(namespace, []))

    def patch_namespaced_deployment(self, name, namespace, body):
        self.patch_calls.append({"name": name, "namespace": namespace, "body": body})
        return SimpleNamespace()


class Clock:
    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: int) -> None:
        self.now = self.now + timedelta(seconds=seconds)


@pytest.fixture
def base_config() -> ctrl.Config:
    return ctrl.Config(
        interval_seconds=1,
        dry_run=True,
        namespaces=["default"],
        allow_prefixes=["omega20-", "mcp-"],
        deny_substrings=["payment", "ledger", "postgres"],
        unhealthy_consecutive_checks=3,
        cooldown_seconds=1800,
        max_restarts_per_day=3,
    )


def build_controller(apps_api, config, clock):
    return ctrl.RemediationController(
        apps_api=apps_api,
        config=config,
        clock=clock,
        alert=lambda _t, _c: None,
        publish=lambda _e: None,
        metrics=ctrl.Metrics(),  # no-op metrics
    )


# ---------------------------------------------------------------------------
# Scoping: allow / deny / self-exclusion
# ---------------------------------------------------------------------------

def test_allow_prefix_in_scope(base_config):
    assert ctrl.is_in_scope("omega20-widget", "default", base_config) is True
    assert ctrl.is_in_scope("mcp-router", "default", base_config) is True


def test_no_allow_prefix_out_of_scope(base_config):
    assert ctrl.is_in_scope("random-service", "default", base_config) is False


def test_deny_beats_allow_on_name(base_config):
    # Allowed prefix but contains a denied substring -> denied.
    assert ctrl.is_in_scope("omega20-payment-router", "default", base_config) is False
    assert ctrl.is_in_scope("mcp-postgres-proxy", "default", base_config) is False


def test_deny_beats_allow_on_namespace(base_config):
    assert ctrl.is_in_scope("omega20-widget", "ledger-core", base_config) is False


def test_own_deployment_and_namespace_excluded(base_config):
    assert ctrl.is_in_scope(ctrl.OWN_DEPLOYMENT_NAME, "default", base_config) is False
    assert ctrl.is_in_scope("omega20-widget", ctrl.OWN_NAMESPACE, base_config) is False


def test_scope_is_case_insensitive(base_config):
    assert ctrl.is_in_scope("OMEGA20-Widget", "Default", base_config) is True
    assert ctrl.is_in_scope("OMEGA20-Payment", "Default", base_config) is False


# ---------------------------------------------------------------------------
# Unhealthy detection
# ---------------------------------------------------------------------------

def test_is_unhealthy_true_when_ready_below_desired():
    assert ctrl.is_unhealthy(make_deployment("d", "default", 3, 1)) is True


def test_is_unhealthy_false_when_all_ready():
    assert ctrl.is_unhealthy(make_deployment("d", "default", 3, 3)) is False


def test_is_unhealthy_false_when_zero_desired():
    assert ctrl.is_unhealthy(make_deployment("d", "default", 0, 0)) is False


def test_is_unhealthy_treats_none_ready_as_zero():
    assert ctrl.is_unhealthy(make_deployment("d", "default", 2, None)) is True


# ---------------------------------------------------------------------------
# Consecutive-check requirement
# ---------------------------------------------------------------------------

def test_requires_n_consecutive_unhealthy_checks(base_config):
    clock = Clock(datetime(2026, 1, 1, tzinfo=timezone.utc))
    api = FakeAppsApi()
    c = build_controller(api, base_config, clock)
    dep = make_deployment("omega20-widget", "default", 3, 1)

    assert c.process_deployment(dep) is None  # 1st
    assert c.process_deployment(dep) is None  # 2nd
    # 3rd reaches the threshold -> acts (dry-run by default).
    assert c.process_deployment(dep) == "dryrun_would_restart"


def test_consecutive_counter_resets_when_healthy(base_config):
    clock = Clock(datetime(2026, 1, 1, tzinfo=timezone.utc))
    api = FakeAppsApi()
    c = build_controller(api, base_config, clock)
    unhealthy = make_deployment("omega20-widget", "default", 3, 1)
    healthy = make_deployment("omega20-widget", "default", 3, 3)

    c.process_deployment(unhealthy)
    c.process_deployment(unhealthy)
    c.process_deployment(healthy)  # resets
    assert c.process_deployment(unhealthy) is None  # back to 1
    assert c.process_deployment(unhealthy) is None  # 2
    assert c.process_deployment(unhealthy) == "dryrun_would_restart"  # 3


# ---------------------------------------------------------------------------
# DRY_RUN behaviour
# ---------------------------------------------------------------------------

def _drive_to_threshold(c, dep, checks):
    result = None
    for _ in range(checks):
        result = c.process_deployment(dep)
    return result


def test_dry_run_does_not_patch(base_config):
    clock = Clock(datetime(2026, 1, 1, tzinfo=timezone.utc))
    api = FakeAppsApi()
    c = build_controller(api, base_config, clock)
    dep = make_deployment("omega20-widget", "default", 3, 1)

    result = _drive_to_threshold(c, dep, base_config.unhealthy_consecutive_checks)

    assert result == "dryrun_would_restart"
    assert api.patch_calls == []  # nothing mutated


def test_dry_run_increments_would_restart_metric(base_config):
    clock = Clock(datetime(2026, 1, 1, tzinfo=timezone.utc))
    api = FakeAppsApi()

    class CountingMetric:
        def __init__(self):
            self.count = 0

        def inc(self, *_a, **_k):
            self.count += 1

        def set(self, *_a, **_k):
            pass

    metrics = ctrl.Metrics(
        restarts_total=CountingMetric(),
        dryrun_would_restart_total=CountingMetric(),
        budget_exhausted_total=CountingMetric(),
        unhealthy_deployments=CountingMetric(),
    )
    c = ctrl.RemediationController(api, base_config, clock, metrics=metrics)
    dep = make_deployment("omega20-widget", "default", 3, 1)

    _drive_to_threshold(c, dep, base_config.unhealthy_consecutive_checks)

    assert metrics.dryrun_would_restart_total.count == 1
    assert metrics.restarts_total.count == 0


# ---------------------------------------------------------------------------
# Live remediation (DRY_RUN=false)
# ---------------------------------------------------------------------------

def test_live_mode_patches_restart_annotation(base_config):
    base_config.dry_run = False
    clock = Clock(datetime(2026, 1, 1, tzinfo=timezone.utc))
    api = FakeAppsApi()
    c = build_controller(api, base_config, clock)
    dep = make_deployment("omega20-widget", "default", 3, 1)

    result = _drive_to_threshold(c, dep, base_config.unhealthy_consecutive_checks)

    assert result == "restarted"
    assert len(api.patch_calls) == 1
    call = api.patch_calls[0]
    assert call["name"] == "omega20-widget"
    assert call["namespace"] == "default"
    annotations = call["body"]["spec"]["template"]["metadata"]["annotations"]
    assert ctrl.RESTART_ANNOTATION in annotations
    assert annotations[ctrl.RESTART_ANNOTATION].endswith("Z")


# ---------------------------------------------------------------------------
# Cooldown
# ---------------------------------------------------------------------------

def test_cooldown_prevents_second_restart(base_config):
    base_config.dry_run = False
    clock = Clock(datetime(2026, 1, 1, tzinfo=timezone.utc))
    api = FakeAppsApi()
    c = build_controller(api, base_config, clock)
    dep = make_deployment("omega20-widget", "default", 3, 1)

    # First restart at threshold.
    assert _drive_to_threshold(c, dep, base_config.unhealthy_consecutive_checks) == "restarted"
    assert len(api.patch_calls) == 1

    # Still within cooldown window -> the next threshold hit is suppressed.
    clock.advance(base_config.cooldown_seconds - 10)
    _drive_to_threshold(c, dep, base_config.unhealthy_consecutive_checks)
    assert len(api.patch_calls) == 1  # no new patch

    # After the cooldown elapses, it restarts again.
    clock.advance(60)
    _drive_to_threshold(c, dep, base_config.unhealthy_consecutive_checks)
    assert len(api.patch_calls) == 2


# ---------------------------------------------------------------------------
# Daily budget (fail-closed)
# ---------------------------------------------------------------------------

def test_daily_budget_stops_restarts(base_config):
    base_config.dry_run = False
    base_config.cooldown_seconds = 60  # small so we can exceed the budget
    base_config.max_restarts_per_day = 2
    clock = Clock(datetime(2026, 1, 1, tzinfo=timezone.utc))
    api = FakeAppsApi()
    c = build_controller(api, base_config, clock)
    dep = make_deployment("omega20-widget", "default", 3, 1)

    # Restart #1
    assert _drive_to_threshold(c, dep, base_config.unhealthy_consecutive_checks) == "restarted"
    clock.advance(base_config.cooldown_seconds + 1)

    # Restart #2 (hits budget of 2)
    assert _drive_to_threshold(c, dep, base_config.unhealthy_consecutive_checks) == "restarted"
    clock.advance(base_config.cooldown_seconds + 1)

    # Third attempt -> budget exhausted, fail-closed.
    result = _drive_to_threshold(c, dep, base_config.unhealthy_consecutive_checks)
    assert result == "budget_exhausted"
    assert len(api.patch_calls) == 2  # only two mutations ever


def test_budget_window_rolls_after_24h(base_config):
    base_config.dry_run = False
    base_config.cooldown_seconds = 60
    base_config.max_restarts_per_day = 1
    clock = Clock(datetime(2026, 1, 1, tzinfo=timezone.utc))
    api = FakeAppsApi()
    c = build_controller(api, base_config, clock)
    dep = make_deployment("omega20-widget", "default", 3, 1)

    assert _drive_to_threshold(c, dep, base_config.unhealthy_consecutive_checks) == "restarted"
    clock.advance(base_config.cooldown_seconds + 1)
    assert _drive_to_threshold(c, dep, base_config.unhealthy_consecutive_checks) == "budget_exhausted"

    # Roll past 24h -> the old restart falls out of the window. The consecutive
    # counter is still hot from the exhausted drive, so the next single check
    # remediates immediately once the budget frees up.
    clock.advance(24 * 3600 + 1)
    assert c.process_deployment(dep) == "restarted"
    assert len(api.patch_calls) == 2


# ---------------------------------------------------------------------------
# Out-of-scope deployments are never touched
# ---------------------------------------------------------------------------

def test_out_of_scope_deployment_never_patched(base_config):
    base_config.dry_run = False
    clock = Clock(datetime(2026, 1, 1, tzinfo=timezone.utc))
    api = FakeAppsApi()
    c = build_controller(api, base_config, clock)
    denied = make_deployment("omega20-payment-router", "default", 3, 0)

    for _ in range(10):
        assert c.process_deployment(denied) is None
    assert api.patch_calls == []


# ---------------------------------------------------------------------------
# run_once end-to-end with the fake api
# ---------------------------------------------------------------------------

def test_run_once_counts_in_scope_unhealthy(base_config):
    clock = Clock(datetime(2026, 1, 1, tzinfo=timezone.utc))
    deployments = {
        "default": [
            make_deployment("omega20-a", "default", 3, 1),          # in scope, unhealthy
            make_deployment("omega20-b", "default", 2, 2),          # in scope, healthy
            make_deployment("omega20-payment", "default", 2, 0),    # denied
            make_deployment("random-c", "default", 2, 0),           # not allowed
        ]
    }
    api = FakeAppsApi(deployments)
    c = build_controller(api, base_config, clock)

    assert c.run_once() == 1  # only omega20-a is in-scope AND unhealthy


# ---------------------------------------------------------------------------
# Config.from_env
# ---------------------------------------------------------------------------

def test_config_from_env_defaults_dry_run_true(monkeypatch):
    for var in (
        "DRY_RUN", "INTERVAL_SECONDS", "NAMESPACES", "ALLOW_PREFIXES",
        "DENY_SUBSTRINGS", "COOLDOWN_SECONDS", "MAX_RESTARTS_PER_DAY",
    ):
        monkeypatch.delenv(var, raising=False)
    cfg = ctrl.Config.from_env()
    assert cfg.dry_run is True
    assert cfg.namespaces == ["default"]
    assert "payment" in cfg.deny_substrings


def test_config_from_env_overrides(monkeypatch):
    monkeypatch.setenv("DRY_RUN", "false")
    monkeypatch.setenv("NAMESPACES", "ns1, ns2")
    monkeypatch.setenv("MAX_RESTARTS_PER_DAY", "7")
    cfg = ctrl.Config.from_env()
    assert cfg.dry_run is False
    assert cfg.namespaces == ["ns1", "ns2"]
    assert cfg.max_restarts_per_day == 7
