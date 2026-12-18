"""The monitoring verdict must agree with the measured Service Bus verdict.

A report that says "events routable to Sentinel" while the same report has
serviceBus FAIL is two checks disagreeing about one fact, with the optimistic
one shown to the operator.
"""

from __future__ import annotations

import os
import sys

for _name in (
    "app",
    "config",
    "eventbus",
    "peer",
    "probe",
    "readiness",
    "schemas",
    "shadow_ledger",
    "states",
    "handshake",
    "sync_worker",
):
    sys.modules.pop(_name, None)

SERVICE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
while SERVICE_DIR in sys.path:
    sys.path.remove(SERVICE_DIR)
sys.path.insert(0, SERVICE_DIR)

import probe  # noqa: E402
import readiness  # noqa: E402
import states  # noqa: E402
from states import Check, Verdict  # noqa: E402

import config as config_module  # noqa: E402


class _Pub:
    def __init__(self, reachable=True):
        self._reachable = reachable

    @staticmethod
    def sdk_available():
        return True

    def enabled(self):
        return True

    def verify(self):
        if self._reachable:
            return True, "AMQP link established"
        return False, "Service Bus unreachable: ClientAuthenticationError"


class _Store:
    def configured(self):
        return True

    def verify_primary(self):
        return True, "primary"

    def verify_shadow(self):
        return True, "shadow"

    def verify_sync_pipeline(self):
        return True, "sync"

    def verify_reconciliation(self):
        return True, "recon"

    def verify_vault(self, vault_id):
        return True, f"resolved {vault_id}"

    def metrics(self):
        return {}


def _config():
    saved = {
        k: os.environ.get(k) for k in ("FNB_ENVIRONMENT", "SERVICE_BUS_NAMESPACE_FQDN")
    }
    os.environ["FNB_ENVIRONMENT"] = "production"
    os.environ["SERVICE_BUS_NAMESPACE_FQDN"] = (
        "korenet-servicebus-premium.servicebus.windows.net"
    )
    try:
        return config_module.load_config()
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _verdicts(reachable: bool):
    report = readiness.evaluate_readiness(
        _config(), publisher=_Pub(reachable), store=_Store(), include_network=False
    )
    return {c["check"]: c for c in report["checks"]}


def test_monitoring_fails_when_the_bus_is_unreachable():
    checks = _verdicts(reachable=False)
    assert checks[states.SERVICE_BUS]["verdict"] == Verdict.FAIL.value
    assert checks[states.MONITORING]["verdict"] == Verdict.PENDING.value
    assert "cannot reach Sentinel" in checks[states.MONITORING]["detail"]


def test_monitoring_passes_only_when_the_bus_is_reachable():
    checks = _verdicts(reachable=True)
    assert checks[states.SERVICE_BUS]["verdict"] == Verdict.PASS.value
    assert checks[states.MONITORING]["verdict"] == Verdict.PASS.value


def test_monitoring_and_service_bus_never_disagree():
    for reachable in (True, False):
        checks = _verdicts(reachable)
        bus_ok = checks[states.SERVICE_BUS]["verdict"] == Verdict.PASS.value
        mon_ok = checks[states.MONITORING]["verdict"] == Verdict.PASS.value
        assert bus_ok == mon_ok


def test_monitoring_detail_names_the_underlying_bus_failure():
    checks = _verdicts(reachable=False)
    assert "ClientAuthenticationError" in checks[states.MONITORING]["detail"]


def test_observability_without_a_bus_verdict_falls_back_to_configuration():
    monitoring, _ = probe.probe_observability(
        _config(), publisher=_Pub(), store=_Store(), service_bus=None
    )
    assert monitoring.verdict is Verdict.PASS


def test_audit_is_independent_of_the_bus():
    """Audit persistence depends on the datastore, not on event routing."""
    _, audit = probe.probe_observability(
        _config(),
        publisher=_Pub(False),
        store=_Store(),
        service_bus=Check(states.SERVICE_BUS, Verdict.FAIL, "down"),
    )
    assert audit.verdict is Verdict.PASS
