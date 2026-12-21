"""
Unit tests for the per-phase ``GENESIS_MODE_OVERRIDE_<PHASE>`` mechanism on
``MasterGenesisOrchestrator.execute``.

These tests pin the SAFETY-MONOTONIC contract for overrides:

Safety ordering (lowest to highest):
    FULL  <  EXECUTE_WITH_HUMAN_GATE  <  RECONCILE

1. A SAFETY-INCREASING override is applied, and ``self.mode`` is restored to
   the master mode after the phase runs. Specifically:
     * master FULL                    → phase EXECUTE_WITH_HUMAN_GATE   (ALLOWED)
     * master FULL                    → phase RECONCILE                 (ALLOWED)
     * master EXECUTE_WITH_HUMAN_GATE → phase RECONCILE                 (ALLOWED)
2. A SAFETY-DECREASING override is REFUSED — the phase sees the master mode
   and the human gate / live-execution guarantee is not reduced. Specifically:
     * master EXECUTE_WITH_HUMAN_GATE → phase FULL                      (REFUSED)
     * master RECONCILE               → phase FULL                      (REFUSED)
     * master RECONCILE               → phase EXECUTE_WITH_HUMAN_GATE   (REFUSED)
   (The last is refused because RECONCILE master skips
   ``check_preconditions()``, so any live-exec candidate — even human-gated —
   would run without verified preconditions.)
3. Unparseable override values are ignored with a warning and the master
   mode is preserved.
4. The override is scoped to a single phase: the master mode is unchanged
   when a phase exits, including on exception.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Tuple

import pytest

from korenet_infrastructure.genesis.master_genesis_orchestrator import (
    GenesisMode,
    GenesisPreconditions,
    MasterGenesisOrchestrator,
    PhaseResult,
    PhaseStatus,
)

_PHASE_METHOD_MAP = {
    "swift_banking": "run_phase_swift_banking",
    "sovereign_treasury": "run_phase_sovereign_treasury",
    "korebtc_genesis": "run_phase_korebtc_genesis",
    "evm_chain": "run_phase_evm_chain",
    "monetary_layer": "run_phase_monetary_layer",
    "ecosystem_modules": "run_phase_ecosystem_modules",
    "ecosystem_mainnet_deploys": "run_phase_ecosystem_mainnet_deploys",
    "korebridge_readiness": "run_phase_korebridge_readiness",
    "korebridge_lockmint": "run_phase_korebridge_lockmint",
    "korebridge_consensus": "run_phase_korebridge_consensus",
    "broadcast_reconciliation": "run_phase_broadcast_reconciliation",
    "global_ledger_sync": "run_phase_global_ledger_sync",
    "post_verification": "run_phase_post_verification",
    "block07_sovereign_genesis": "run_phase_block07_sovereign_genesis",
    "celestial_transcendental_genesis": "run_phase_celestial_transcendental_genesis",
    "banks_regulators_genesis": "run_phase_banks_regulators_genesis",
    "accounts_genesis": "run_phase_accounts_genesis",
    "korenation_kors_gbcc_sentinel_genesis": "run_phase_korenation_kors_gbcc_sentinel_genesis",
}


@pytest.fixture
def hmac_key() -> bytes:
    return b"0" * 32


@pytest.fixture
def make_orchestrator(tmp_path: Path, hmac_key: bytes):
    """Build a MasterGenesisOrchestrator whose phases are all no-op OK stubs
    that simply record ``self.mode`` at the moment of execution, so a test
    can assert what mode each phase actually saw."""

    def _factory(master_mode: GenesisMode) -> Tuple[MasterGenesisOrchestrator, dict]:
        orch = MasterGenesisOrchestrator(
            mode=master_mode,
            output_dir=tmp_path,
            hmac_key=hmac_key,
        )
        observed: dict = {}

        def _make_stub(pname: str):
            # Closure over ``orch`` and ``observed`` rather than default-arg
            # capture — robust against any future change to how execute()
            # invokes the registered phase functions.
            def _stub() -> PhaseResult:
                observed[pname] = orch.mode
                ts = datetime.now(timezone.utc).isoformat()
                return PhaseResult(
                    name=pname,
                    status=PhaseStatus.COMPLETED,
                    tier="C",
                    started_at=ts,
                    finished_at=ts,
                    evidence={"mode_at_run": orch.mode.value},
                )

            return _stub

        for pname, mname in _PHASE_METHOD_MAP.items():
            setattr(orch, mname, _make_stub(pname))

        # Neutralise preconditions so execute() doesn't abort in FULL /
        # EXECUTE_WITH_HUMAN_GATE modes. Returns a real, JSON-serialisable
        # GenesisPreconditions instance with all flags set.
        orch.check_preconditions = lambda: GenesisPreconditions(
            sentinel_armed=True,
            krpt_listening_only=True,
            lick_validation_only=True,
            hydration_complete=True,
        )
        return orch, observed

    return _factory


def _clear_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in list(os.environ.keys()):
        if key.startswith("GENESIS_MODE_OVERRIDE_"):
            monkeypatch.delenv(key, raising=False)


# ── safety-increasing overrides are applied ─────────────────────────────────


@pytest.mark.parametrize(
    "master_mode",
    [GenesisMode.FULL, GenesisMode.EXECUTE_WITH_HUMAN_GATE],
)
def test_override_to_reconcile_is_applied(make_orchestrator, monkeypatch, master_mode):
    """FULL → RECONCILE and EXECUTE_WITH_HUMAN_GATE → RECONCILE are accepted."""
    _clear_overrides(monkeypatch)
    monkeypatch.setenv("GENESIS_MODE_OVERRIDE_KOREBRIDGE_LOCKMINT", "RECONCILE")
    monkeypatch.setenv("GENESIS_MODE_OVERRIDE_KOREBRIDGE_CONSENSUS", "RECONCILE")

    orch, observed = make_orchestrator(master_mode)
    orch.execute()

    assert observed["korebridge_lockmint"] == GenesisMode.RECONCILE
    assert observed["korebridge_consensus"] == GenesisMode.RECONCILE
    # Other phases still see the master mode.
    assert observed["swift_banking"] == master_mode
    assert observed["post_verification"] == master_mode
    # Master mode restored after execute().
    assert orch.mode == master_mode


def test_override_full_to_human_gate_is_applied(make_orchestrator, monkeypatch):
    """FULL → EXECUTE_WITH_HUMAN_GATE is accepted: adding a human gate is
    safety-increasing, and master-level preconditions are already verified."""
    _clear_overrides(monkeypatch)
    monkeypatch.setenv(
        "GENESIS_MODE_OVERRIDE_KOREBRIDGE_LOCKMINT", "EXECUTE_WITH_HUMAN_GATE"
    )

    orch, observed = make_orchestrator(GenesisMode.FULL)
    orch.execute()

    assert observed["korebridge_lockmint"] == GenesisMode.EXECUTE_WITH_HUMAN_GATE
    # Other phases unaffected.
    assert observed["swift_banking"] == GenesisMode.FULL
    # Master restored.
    assert orch.mode == GenesisMode.FULL


# ── safety-decreasing overrides are refused ────────────────────────────────


@pytest.mark.parametrize(
    "master_mode,bad_target",
    [
        # Drops the human gate.
        (GenesisMode.EXECUTE_WITH_HUMAN_GATE, "FULL"),
        # RECONCILE master skipped preconditions → any live-exec candidate,
        # even human-gated, is refused.
        (GenesisMode.RECONCILE, "FULL"),
        (GenesisMode.RECONCILE, "EXECUTE_WITH_HUMAN_GATE"),
    ],
)
def test_override_safety_decrease_is_refused(
    make_orchestrator, monkeypatch, master_mode, bad_target
):
    _clear_overrides(monkeypatch)
    monkeypatch.setenv("GENESIS_MODE_OVERRIDE_SWIFT_BANKING", bad_target)

    orch, observed = make_orchestrator(master_mode)
    orch.execute()

    # Safety-decrease refused — phase sees master mode, not the less-safe override.
    assert observed["swift_banking"] == master_mode
    assert orch.mode == master_mode


# ── invalid / noop overrides ───────────────────────────────────────────────


def test_override_invalid_value_is_ignored(make_orchestrator, monkeypatch):
    _clear_overrides(monkeypatch)
    monkeypatch.setenv("GENESIS_MODE_OVERRIDE_SWIFT_BANKING", "ENTIRELY_BOGUS")

    orch, observed = make_orchestrator(GenesisMode.FULL)
    orch.execute()

    assert observed["swift_banking"] == GenesisMode.FULL
    assert orch.mode == GenesisMode.FULL


def test_override_equal_to_master_is_noop(make_orchestrator, monkeypatch):
    _clear_overrides(monkeypatch)
    monkeypatch.setenv("GENESIS_MODE_OVERRIDE_SWIFT_BANKING", "FULL")

    orch, observed = make_orchestrator(GenesisMode.FULL)
    orch.execute()

    assert observed["swift_banking"] == GenesisMode.FULL
    assert orch.mode == GenesisMode.FULL


# ── mode restoration ───────────────────────────────────────────────────────


def test_mode_restored_even_when_phase_raises(make_orchestrator, monkeypatch):
    _clear_overrides(monkeypatch)
    monkeypatch.setenv("GENESIS_MODE_OVERRIDE_SWIFT_BANKING", "RECONCILE")

    orch, _ = make_orchestrator(GenesisMode.FULL)

    def _boom() -> PhaseResult:
        raise RuntimeError("simulated phase crash")

    orch.run_phase_swift_banking = _boom  # type: ignore[method-assign]

    with pytest.raises(RuntimeError, match="simulated phase crash"):
        orch.execute()

    # Master mode restored even though the phase crashed mid-override.
    assert orch.mode == GenesisMode.FULL
