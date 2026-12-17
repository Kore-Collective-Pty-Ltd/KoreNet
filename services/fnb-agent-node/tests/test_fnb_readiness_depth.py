"""Shallow-vs-deep readiness evaluation tests.

The kubelet readiness probe must never perform dependency I/O: pod readiness
would become a function of third-party latency, and a slow dependency would roll
every replica out of service.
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
from states import Verdict  # noqa: E402

import config as config_module  # noqa: E402


class _CountingPublisher:
    """Records whether the expensive connectivity check was invoked."""

    def __init__(self):
        self.verify_calls = 0

    @staticmethod
    def sdk_available():
        return True

    def enabled(self):
        return True

    def verify(self):
        self.verify_calls += 1
        return True, "AMQP link established"


class _CountingStore:
    def __init__(self):
        self.io_calls = 0

    def configured(self):
        return True

    def _io(self, label):
        self.io_calls += 1
        return True, label

    def verify_primary(self):
        return self._io("primary")

    def verify_shadow(self):
        return self._io("shadow")

    def verify_sync_pipeline(self):
        return self._io("sync")

    def verify_reconciliation(self):
        return self._io("recon")

    def verify_vault(self, vault_id):
        self.io_calls += 1
        return True, f"resolved {vault_id}"

    def metrics(self):
        return {}


def _config():
    saved = {
        k: os.environ.get(k)
        for k in (
            "FNB_ENVIRONMENT",
            "KORENET_REGION",
            "FNB_VAULT_REFERENCE",
            "SERVICE_BUS_NAMESPACE_FQDN",
        )
    }
    os.environ["FNB_ENVIRONMENT"] = "production"
    os.environ["KORENET_REGION"] = "southafricanorth"
    os.environ["FNB_VAULT_REFERENCE"] = "FNB-ZAR-VAULT-TREASURY-627921"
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


def test_shallow_evaluation_performs_no_dependency_io():
    publisher, store = _CountingPublisher(), _CountingStore()
    readiness.evaluate_readiness(
        _config(), publisher=publisher, store=store, include_network=False, deep=False
    )
    assert publisher.verify_calls == 0
    assert store.io_calls == 0


def test_deep_evaluation_does_perform_dependency_io():
    publisher, store = _CountingPublisher(), _CountingStore()
    readiness.evaluate_readiness(
        _config(), publisher=publisher, store=store, include_network=False, deep=True
    )
    assert publisher.verify_calls == 1
    assert store.io_calls > 0


def test_shallow_mode_is_labelled_so_it_cannot_be_mistaken_for_verified():
    report = readiness.evaluate_readiness(
        _config(),
        publisher=_CountingPublisher(),
        store=_CountingStore(),
        include_network=False,
        deep=False,
    )
    assert report["mode"] == "READINESS_ONLY_SHALLOW"
    vault = next(c for c in report["checks"] if c["check"] == states.VAULT)
    assert "shallow mode" in vault["detail"]


def test_deep_mode_retains_the_plain_label():
    report = readiness.evaluate_readiness(
        _config(),
        publisher=_CountingPublisher(),
        store=_CountingStore(),
        include_network=False,
        deep=True,
    )
    assert report["mode"] == "READINESS_ONLY"


def test_shallow_service_bus_does_not_call_verify():
    publisher = _CountingPublisher()
    check = probe.probe_service_bus(_config(), publisher=publisher, deep=False)
    assert publisher.verify_calls == 0
    assert check.verdict is Verdict.PASS
    assert "not verified" in check.detail


def test_shallow_mode_still_reports_genuinely_absent_configuration():
    """Shallow must not paper over a missing dependency — only skip verifying a
    present one."""

    class _Unconfigured(_CountingStore):
        def configured(self):
            return False

    report = readiness.evaluate_readiness(
        _config(),
        publisher=_CountingPublisher(),
        store=_Unconfigured(),
        include_network=False,
        deep=False,
    )
    ledger = next(c for c in report["checks"] if c["check"] == states.PRIMARY_LEDGER)
    assert ledger["verdict"] == Verdict.PENDING.value


def test_shallow_mode_cannot_reach_production_ready():
    """A shallow pass is 'configured', not 'verified'. Production readiness must
    require the deep evaluation."""
    saved = os.environ.get("FNB_PRODUCTION_ENABLED")
    os.environ["FNB_PRODUCTION_ENABLED"] = "true"
    try:
        report = readiness.evaluate_readiness(
            _config(),
            publisher=_CountingPublisher(),
            store=_CountingStore(),
            include_network=False,
            deep=False,
        )
    finally:
        if saved is None:
            os.environ.pop("FNB_PRODUCTION_ENABLED", None)
        else:
            os.environ["FNB_PRODUCTION_ENABLED"] = saved
    # Network checks are skipped, so the bank-agent rung is unmet regardless.
    assert report["productionReady"] is False
