"""Tests for the MEGA PAC preflight readiness evaluator (observe-only, fail-closed).

Covers korenet_infrastructure/api/mega_pac_preflight.py: manifest loading, the
fail-closed default (no probe => not ready), probe-error handling, and the
GO/NO-GO verdict combining preflight readiness with the PNR-armed state. The
evaluator never executes anything — these tests assert it only *reports*.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from korenet_infrastructure.api.mega_pac_preflight import (  # noqa: E402
    MegaPacError,
    MegaPacPreflight,
    ReadinessVerdict,
    default_manifest_path,
    load_manifest,
)

CID = "MEGAPAC-TEST-0001"


def _manifest():
    return load_manifest(default_manifest_path())


def _all_true_probes(checks):
    return {c: (lambda: True) for c in checks}


# ---- manifest loading -----------------------------------------------------


def test_manifest_loads_with_preflight_checks():
    m = _manifest()
    assert m["name"] == "KoreNet MEGA PAC"
    checks = m["install"]["preflightChecks"]
    assert "atomic_settlement_ready" in checks
    assert "compliance_ready" in checks


def test_invalid_manifest_rejected():
    with pytest.raises(MegaPacError):
        MegaPacPreflight({"install": {}})  # no preflightChecks


# ---- fail-closed default --------------------------------------------------


def test_no_probes_is_not_ready_failclosed():
    pf = MegaPacPreflight(_manifest())  # no probes wired
    verdict = pf.go_live_readiness(
        correlation_id=CID, pnr_armed=True, kill_switch_armed=False
    )
    assert isinstance(verdict, ReadinessVerdict)
    assert verdict.decision == "NO_GO"
    assert verdict.preflight_ready is False
    # every required check is blocking because none has a probe
    assert set(verdict.blocking) >= set(pf.required_checks)
    # onFailure advice surfaced (never executed)
    assert "block_new_transactions" in verdict.on_failure


def test_probe_error_counts_as_not_ready():
    m = _manifest()
    checks = m["install"]["preflightChecks"]
    probes = _all_true_probes(checks)

    def boom():
        raise RuntimeError("probe blew up")

    probes["compliance_ready"] = boom
    pf = MegaPacPreflight(m, probes=probes)
    verdict = pf.go_live_readiness(
        correlation_id=CID, pnr_armed=True, kill_switch_armed=False
    )
    assert verdict.decision == "NO_GO"
    assert "compliance_ready" in verdict.blocking


# ---- GO / NO-GO combination with PNR --------------------------------------


def test_all_ready_and_pnr_armed_is_go():
    m = _manifest()
    pf = MegaPacPreflight(m, probes=_all_true_probes(m["install"]["preflightChecks"]))
    verdict = pf.go_live_readiness(
        correlation_id=CID, pnr_armed=True, kill_switch_armed=False
    )
    assert verdict.decision == "GO"
    assert verdict.ready is True
    assert verdict.blocking == []
    assert verdict.on_failure == ()  # no failure advice on GO


def test_preflight_ready_but_pnr_not_armed_is_no_go():
    m = _manifest()
    pf = MegaPacPreflight(m, probes=_all_true_probes(m["install"]["preflightChecks"]))
    verdict = pf.go_live_readiness(
        correlation_id=CID, pnr_armed=False, kill_switch_armed=False
    )
    assert verdict.decision == "NO_GO"
    assert verdict.preflight_ready is True  # platform ready...
    assert "pnr_not_armed" in verdict.blocking  # ...but not armed


def test_kill_switch_armed_forces_no_go():
    m = _manifest()
    pf = MegaPacPreflight(m, probes=_all_true_probes(m["install"]["preflightChecks"]))
    verdict = pf.go_live_readiness(
        correlation_id=CID, pnr_armed=True, kill_switch_armed=True
    )
    assert verdict.decision == "NO_GO"
    assert "kill_switch_armed" in verdict.blocking


def test_partial_readiness_lists_only_missing_as_blocking():
    m = _manifest()
    checks = m["install"]["preflightChecks"]
    probes = _all_true_probes(checks)
    probes["ledger_ready"] = lambda: False  # one subsystem not ready
    pf = MegaPacPreflight(m, probes=probes)
    verdict = pf.go_live_readiness(
        correlation_id=CID, pnr_armed=True, kill_switch_armed=False
    )
    assert verdict.decision == "NO_GO"
    assert verdict.blocking == ["ledger_ready"]


def test_verdict_serializes_observe_only_note():
    m = _manifest()
    pf = MegaPacPreflight(m, probes=_all_true_probes(m["install"]["preflightChecks"]))
    d = pf.go_live_readiness(
        correlation_id=CID, pnr_armed=True, kill_switch_armed=False
    ).as_dict()
    assert d["decision"] == "GO"
    assert d["correlationId"] == CID
    assert "observe-only" in d["note"]
