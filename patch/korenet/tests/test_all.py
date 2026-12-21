"""Self-contained test suite for the KoreNet ops controller.

Runs with a plain ``python korenet/tests/test_all.py`` invocation (no pytest
dependency required). Exits non-zero on the first failure so it can gate the
launcher.
"""

from __future__ import annotations

import os
import sys
import time

# Make the package importable when run as a bare script from the repo root.
_HERE = os.path.dirname(os.path.abspath(__file__))
_PKG_PARENT = os.path.abspath(os.path.join(_HERE, "..", ".."))
if _PKG_PARENT not in sys.path:
    sys.path.insert(0, _PKG_PARENT)

from korenet.ops import controller as ctrl  # noqa: E402


# --------------------------------------------------------------------------- #
# Minimal test harness
# --------------------------------------------------------------------------- #
_PASSED = 0
_FAILED = 0


def check(condition: bool, label: str) -> None:
    global _PASSED, _FAILED
    if condition:
        _PASSED += 1
    else:
        _FAILED += 1
        print(f"FAIL: {label}")


def _pod(
    name: str,
    phase: str = "Running",
    statuses: list[dict] | None = None,
    deletion: object | None = None,
) -> dict:
    return {
        "name": name,
        "phase": phase,
        "deletion_timestamp": deletion,
        "container_statuses": statuses or [],
        "owner_references": [],
    }


def _cs(reason=None, restarts=0, ready=True, exit_code=None) -> dict:
    return {
        "name": "c",
        "ready": ready,
        "restart_count": restarts,
        "waiting_reason": reason,
        "terminated_exit_code": exit_code,
    }


# --------------------------------------------------------------------------- #
# evaluate_pod
# --------------------------------------------------------------------------- #
def test_healthy_running_pod() -> None:
    h = ctrl.evaluate_pod(_pod("p", statuses=[_cs(ready=True)]), 3)
    check(h.healthy and not h.actionable, "healthy running pod is healthy")


def test_crashloop_below_threshold_not_actionable() -> None:
    h = ctrl.evaluate_pod(
        _pod("p", statuses=[_cs("CrashLoopBackOff", restarts=1, ready=False)]), 3
    )
    check(not h.healthy, "crashloop pod is unhealthy")
    check(not h.actionable, "crashloop below threshold is not actionable")


def test_crashloop_at_threshold_actionable() -> None:
    h = ctrl.evaluate_pod(
        _pod("p", statuses=[_cs("CrashLoopBackOff", restarts=3, ready=False)]), 3
    )
    check(h.actionable, "crashloop at threshold is actionable")
    check(h.restart_count == 3, "restart count reported")


def test_imagepull_immediately_actionable() -> None:
    h = ctrl.evaluate_pod(
        _pod("p", phase="Pending", statuses=[_cs("ImagePullBackOff", ready=False)]), 3
    )
    check(not h.healthy and h.actionable, "ImagePullBackOff is immediately actionable")


def test_config_error_actionable() -> None:
    h = ctrl.evaluate_pod(
        _pod("p", statuses=[_cs("CreateContainerConfigError", ready=False)]), 3
    )
    check(h.actionable, "CreateContainerConfigError is actionable")


def test_failed_phase_actionable() -> None:
    h = ctrl.evaluate_pod(_pod("p", phase="Failed", statuses=[_cs(ready=False)]), 3)
    check(not h.healthy and h.actionable, "Failed phase is actionable")


def test_terminating_pod_ignored() -> None:
    h = ctrl.evaluate_pod(
        _pod("p", statuses=[_cs("CrashLoopBackOff", restarts=9, ready=False)],
             deletion="2026-01-01T00:00:00Z"),
        3,
    )
    check(h.healthy and not h.actionable, "terminating pod is ignored")


def test_succeeded_pod_ignored() -> None:
    h = ctrl.evaluate_pod(_pod("job", phase="Succeeded"), 3)
    check(h.healthy and not h.actionable, "succeeded pod is ignored")


# --------------------------------------------------------------------------- #
# HealDecisionEngine
# --------------------------------------------------------------------------- #
def _config(**overrides) -> ctrl.Config:
    base = dict(
        namespace="default",
        pod_label_selector="",
        self_heal_enabled=True,
        dry_run=False,
        poll_interval_s=1,
        cooldown_s=300,
        max_heals_per_window=2,
        heal_window_s=3600,
        min_crashloop_restarts=3,
        exclude_deployments=frozenset({"protected"}),
        own_deployment="korenet-ops",
        health_port=8080,
        servicebus_connection=None,
        servicebus_topic="korenet-infrastructure-errors",
    )
    base.update(overrides)
    return ctrl.Config(**base)


def test_excluded_and_self_blocked() -> None:
    eng = ctrl.HealDecisionEngine(_config())
    ok1, why1 = eng.should_heal("protected")
    ok2, why2 = eng.should_heal("korenet-ops")
    check(not ok1 and why1 == "excluded", "excluded deployment blocked")
    check(not ok2 and why2 == "self", "own deployment blocked")


def test_cooldown_blocks_repeat() -> None:
    clock = {"t": 1000.0}
    eng = ctrl.HealDecisionEngine(_config(), clock=lambda: clock["t"])
    ok, _ = eng.should_heal("api")
    check(ok, "first heal allowed")
    eng.record_heal("api")
    clock["t"] += 10  # inside cooldown
    ok2, why2 = eng.should_heal("api")
    check(not ok2 and why2.startswith("cooldown"), "cooldown blocks immediate repeat")
    clock["t"] += 400  # past cooldown
    ok3, _ = eng.should_heal("api")
    check(ok3, "heal allowed after cooldown elapses")


def test_rate_limit_window() -> None:
    clock = {"t": 0.0}
    eng = ctrl.HealDecisionEngine(
        _config(cooldown_s=0, max_heals_per_window=2), clock=lambda: clock["t"]
    )
    eng.record_heal("api")
    clock["t"] += 1
    eng.record_heal("api")
    clock["t"] += 1
    ok, why = eng.should_heal("api")
    check(not ok and why == "rate-limited", "rate limit enforced within window")


# --------------------------------------------------------------------------- #
# Controller loop with a fake adapter
# --------------------------------------------------------------------------- #
class _FakeAdapter:
    def __init__(self, pods: list[dict]) -> None:
        self._pods = pods
        self.restarts: list[str] = []

    def list_pods(self, namespace: str, label_selector: str) -> list[dict]:
        return self._pods

    def resolve_deployment(self, namespace: str, pod: dict):
        return pod.get("_deployment")

    def rollout_restart(self, namespace: str, deployment: str) -> None:
        self.restarts.append(deployment)


def test_controller_heals_actionable_pod() -> None:
    pod = _pod("api-x", statuses=[_cs("CrashLoopBackOff", restarts=5, ready=False)])
    pod["_deployment"] = "korenet-api"
    adapter = _FakeAdapter([pod])
    health = ctrl._HealthState()
    cfg = _config()
    c = ctrl.Controller(cfg, adapter, ctrl.HealDecisionEngine(cfg), health)
    c.run_once("test-corr")
    check(adapter.restarts == ["korenet-api"], "controller restarted unhealthy deployment")
    check(health.snapshot()["ready"], "health marked ready after loop")


def test_controller_respects_dry_run() -> None:
    pod = _pod("api-x", statuses=[_cs("CrashLoopBackOff", restarts=5, ready=False)])
    pod["_deployment"] = "korenet-api"
    adapter = _FakeAdapter([pod])
    cfg = _config(dry_run=True)
    c = ctrl.Controller(cfg, adapter, ctrl.HealDecisionEngine(cfg), ctrl._HealthState())
    c.run_once("test-corr")
    check(adapter.restarts == [], "dry-run performs no restarts")


def test_controller_ignores_healthy() -> None:
    pod = _pod("api-x", statuses=[_cs(ready=True)])
    pod["_deployment"] = "korenet-api"
    adapter = _FakeAdapter([pod])
    cfg = _config()
    c = ctrl.Controller(cfg, adapter, ctrl.HealDecisionEngine(cfg), ctrl._HealthState())
    c.run_once("test-corr")
    check(adapter.restarts == [], "healthy pod triggers no restart")


def test_health_server_roundtrip() -> None:
    import json
    import urllib.request

    state = ctrl._HealthState()
    server = ctrl.start_health_server(state, 0)
    port = server.server_address[1]
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=4) as r:
            body = json.loads(r.read())
        check(r.status == 200, "/healthz returns 200")
        check("loops" in body, "/healthz returns metrics body")
        # readyz is 503 until first loop
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/readyz", timeout=4)
            ready_code = 200
        except urllib.error.HTTPError as e:  # type: ignore[attr-defined]
            ready_code = e.code
        check(ready_code == 503, "/readyz is 503 before first loop")
    finally:
        server.shutdown()


def main() -> int:
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    start = time.time()
    for t in tests:
        try:
            t()
        except Exception as exc:  # noqa: BLE001
            global _FAILED
            _FAILED += 1
            print(f"ERROR in {t.__name__}: {exc}")
    elapsed = time.time() - start
    print(f"tests run={_PASSED + _FAILED} passed={_PASSED} failed={_FAILED} "
          f"in {elapsed:.2f}s")
    if _FAILED == 0:
        print("tests passed")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())