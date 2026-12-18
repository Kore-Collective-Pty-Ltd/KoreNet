"""Unit tests for the full-chain master orchestrator (PR-15)."""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

import pytest

from korenet_infrastructure.arming.full_chain_master_orchestrator import (
    CHAIN_PHASE_ARMING,
    CHAIN_PHASE_AUTONOMY_VERIFY,
    CHAIN_PHASE_GENESIS,
    CHAIN_PHASE_SOVEREIGN_DEPLOY,
    CHAIN_STATUS_FAILED,
    CHAIN_STATUS_OK,
    CHAIN_STATUS_SKIPPED,
    FullChainMasterOrchestrator,
    FullChainMasterOrchestratorError,
)
from korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator import (
    SentinelGbccArmingOrchestrator,
)


def _base_env() -> Dict[str, str]:
    return {
        "SENTINEL_ARM_ENDPOINT": "https://sentinel.korenet.cloud/arm",
        "SENTINEL_STATE_ENDPOINT": "https://sentinel.korenet.cloud/state",
        "GBCC_ARM_ENDPOINT": "https://gbcc.korenet.cloud/arm",
        "GBCC_STATE_ENDPOINT": "https://gbcc.korenet.cloud/state",
        "GOVERNANCE_STATE_ENDPOINT": "https://kors.korenet.cloud/governance",
        "ARMING_BEARER_TOKEN": "tkn-" + "b" * 32,
        "LICK_HMAC_KEY": "0x" + "22" * 32,
        "ARMING_HTTP_TIMEOUT_SECONDS": "10",
    }


class _ScriptedArming(SentinelGbccArmingOrchestrator):
    """Subclass that stubs ``run()`` while keeping the real config loader
    so the full-chain orchestrator sees a real arming instance."""

    def __init__(self, *, env: Dict[str, str], scripted_result: Any) -> None:
        super().__init__(
            env=env,
            http_caller=lambda *a, **kw: {
                "status_code": 200,
                "headers": {},
                "body": b"{}",
            },
            clock=lambda: datetime(2026, 4, 21, 20, 27, 0, tzinfo=timezone.utc),
        )
        self._scripted_result = scripted_result
        self.run_called = 0

    def run(self):  # type: ignore[override]
        self.run_called += 1
        if isinstance(self._scripted_result, Exception):
            raise self._scripted_result
        return self._scripted_result


def _make_result(*, overall_status: str, autonomy_active: bool):
    from korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator import (
        ArmingResult,
        GlobalAutonomyVerdict,
    )

    if autonomy_active:
        verdict = GlobalAutonomyVerdict(
            sentinel_state="ACTIVE",
            gbcc_state="ACTIVE",
            kors_state="ACTIVE",
            global_autonomy_state="ACTIVE",
        )
    else:
        verdict = GlobalAutonomyVerdict(
            sentinel_state="ACTIVE",
            gbcc_state="STANDBY",
            kors_state="ACTIVE",
            global_autonomy_state="DEGRADED",
        )
    return ArmingResult(
        run_id="00000000-0000-4000-8000-000000000001",
        started_at="2026-04-21T20:27:00+00:00",
        finished_at="2026-04-21T20:27:05+00:00",
        phase_results=[],
        summary={
            "overall_status": overall_status,
            "phase_counts": {"OK": 3, "FAILED": 0, "SKIPPED": 0},
        },
        autonomy=verdict,
        evidence_sha256="a" * 64,
        evidence_signature="b" * 64,
        evidence_path=None,
    )


def _clock() -> datetime:
    return datetime(2026, 4, 21, 20, 27, 0, tzinfo=timezone.utc)


def _happy_sovereign() -> Dict[str, Any]:
    return {"overall_status": "OK", "summary": {"phase_counts": {"OK": 5}}}


def _happy_genesis() -> Dict[str, Any]:
    return {
        "overall_status": "OK",
        "summary": {"phases": ["swift", "treasury", "ecosystem", "bridges"]},
    }


def _happy_rereader() -> Mapping[str, Any]:
    return {
        "sentinel": "ACTIVE",
        "gbcc": "ACTIVE",
        "kors": "ACTIVE",
        "global_autonomy_state": "ACTIVE",
    }


def _build(
    *,
    sovereign=_happy_sovereign,
    genesis=_happy_genesis,
    rereader=_happy_rereader,
    arming_scripted=None,
    env=None,
    tmp_path: Optional[Path] = None,
) -> FullChainMasterOrchestrator:
    env = env or _base_env()
    if arming_scripted is None:
        arming_scripted = _make_result(overall_status="OK", autonomy_active=True)
    arming = _ScriptedArming(env=env, scripted_result=arming_scripted)
    return FullChainMasterOrchestrator(
        sovereign_deploy_runner=sovereign,
        genesis_runner=genesis,
        arming_orchestrator=arming,
        autonomy_rereader=rereader,
        env=env,
        clock=_clock,
        evidence_dir=tmp_path,
    )


# ---------------------------------------------------------------------------
# Constructor validation
# ---------------------------------------------------------------------------


class TestConstructor:
    def test_rejects_non_callable_sovereign(self) -> None:
        env = _base_env()
        arming = _ScriptedArming(
            env=env,
            scripted_result=_make_result(overall_status="OK", autonomy_active=True),
        )
        with pytest.raises(FullChainMasterOrchestratorError):
            FullChainMasterOrchestrator(
                sovereign_deploy_runner="not-callable",  # type: ignore[arg-type]
                genesis_runner=_happy_genesis,
                arming_orchestrator=arming,
                autonomy_rereader=_happy_rereader,
                env=env,
            )

    def test_rejects_non_callable_genesis(self) -> None:
        env = _base_env()
        arming = _ScriptedArming(
            env=env,
            scripted_result=_make_result(overall_status="OK", autonomy_active=True),
        )
        with pytest.raises(FullChainMasterOrchestratorError):
            FullChainMasterOrchestrator(
                sovereign_deploy_runner=_happy_sovereign,
                genesis_runner=42,  # type: ignore[arg-type]
                arming_orchestrator=arming,
                autonomy_rereader=_happy_rereader,
                env=env,
            )

    def test_rejects_non_arming_orchestrator(self) -> None:
        env = _base_env()
        with pytest.raises(FullChainMasterOrchestratorError):
            FullChainMasterOrchestrator(
                sovereign_deploy_runner=_happy_sovereign,
                genesis_runner=_happy_genesis,
                arming_orchestrator="nope",  # type: ignore[arg-type]
                autonomy_rereader=_happy_rereader,
                env=env,
            )

    def test_rejects_missing_hmac_env(self) -> None:
        env = _base_env()
        arming = _ScriptedArming(
            env=env,
            scripted_result=_make_result(overall_status="OK", autonomy_active=True),
        )
        env_no_hmac = {k: v for k, v in env.items() if k != "LICK_HMAC_KEY"}
        with pytest.raises(FullChainMasterOrchestratorError):
            FullChainMasterOrchestrator(
                sovereign_deploy_runner=_happy_sovereign,
                genesis_runner=_happy_genesis,
                arming_orchestrator=arming,
                autonomy_rereader=_happy_rereader,
                env=env_no_hmac,
            )

    def test_accepts_explicit_hmac_override(self) -> None:
        env = _base_env()
        env_no_hmac = {k: v for k, v in env.items() if k != "LICK_HMAC_KEY"}
        arming = _ScriptedArming(
            env=env,
            scripted_result=_make_result(overall_status="OK", autonomy_active=True),
        )
        orch = FullChainMasterOrchestrator(
            sovereign_deploy_runner=_happy_sovereign,
            genesis_runner=_happy_genesis,
            arming_orchestrator=arming,
            autonomy_rereader=_happy_rereader,
            env=env_no_hmac,
            hmac_key=b"\x33" * 32,
            clock=_clock,
        )
        assert orch is not None


# ---------------------------------------------------------------------------
# Happy-path end-to-end
# ---------------------------------------------------------------------------


class TestRunAllGreen:
    def test_four_phases_ok_and_autonomy_active(self, tmp_path: Path) -> None:
        orch = _build(tmp_path=tmp_path)
        result = orch.run()
        assert [p.phase for p in result.phase_results] == [
            CHAIN_PHASE_SOVEREIGN_DEPLOY,
            CHAIN_PHASE_GENESIS,
            CHAIN_PHASE_ARMING,
            CHAIN_PHASE_AUTONOMY_VERIFY,
        ]
        assert all(p.status == CHAIN_STATUS_OK for p in result.phase_results)
        assert result.summary["overall_status"] == CHAIN_STATUS_OK
        assert result.autonomy is not None
        assert result.autonomy.is_fully_active
        assert result.summary["global_autonomy_is_fully_active"] is True
        assert result.summary["global_autonomy_state"] == "ACTIVE"

    def test_evidence_is_signed_with_hmac_sha256(self, tmp_path: Path) -> None:
        orch = _build(tmp_path=tmp_path)
        result = orch.run()
        assert result.evidence_path is not None
        payload = json.loads(Path(result.evidence_path).read_text())
        canonical = json.dumps(
            payload["envelope"], sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        assert hashlib.sha256(canonical).hexdigest() == result.evidence_sha256
        assert (
            hmac.new(b"\x22" * 32, canonical, hashlib.sha256).hexdigest()
            == result.evidence_signature
        )

    def test_run_id_is_lowercase_uuid(self) -> None:
        orch = _build()
        result = orch.run()
        assert result.run_id == result.run_id.lower()
        parts = result.run_id.split("-")
        assert [len(p) for p in parts] == [8, 4, 4, 4, 12]


# ---------------------------------------------------------------------------
# Short-circuit on sovereign deploy failure
# ---------------------------------------------------------------------------


class TestShortCircuits:
    def test_sovereign_deploy_failed_status_skips_rest(self) -> None:
        def failed_deploy() -> Dict[str, Any]:
            return {"overall_status": "FAILED", "summary": {"err": "x"}}

        arming_result = _make_result(overall_status="OK", autonomy_active=True)
        orch = _build(sovereign=failed_deploy, arming_scripted=arming_result)
        result = orch.run()
        assert result.phase_results[0].status == CHAIN_STATUS_FAILED
        assert result.phase_results[1].status == CHAIN_STATUS_SKIPPED
        assert result.phase_results[2].status == CHAIN_STATUS_SKIPPED
        assert result.phase_results[3].status == CHAIN_STATUS_SKIPPED
        # The arming orchestrator should NOT have been invoked.
        assert orch._arming.run_called == 0  # type: ignore[attr-defined]
        assert result.summary["overall_status"] == CHAIN_STATUS_FAILED

    def test_sovereign_runner_non_mapping_fails(self) -> None:
        def weird_deploy() -> Any:
            return ["not", "a", "mapping"]

        orch = _build(sovereign=weird_deploy)
        result = orch.run()
        assert result.phase_results[0].status == CHAIN_STATUS_FAILED
        assert result.summary["overall_status"] == CHAIN_STATUS_FAILED

    def test_genesis_failure_skips_arming_and_verify(self) -> None:
        def failed_genesis() -> Dict[str, Any]:
            return {"overall_status": "FAILED", "summary": {}}

        arming_result = _make_result(overall_status="OK", autonomy_active=True)
        orch = _build(genesis=failed_genesis, arming_scripted=arming_result)
        result = orch.run()
        assert result.phase_results[0].status == CHAIN_STATUS_OK
        assert result.phase_results[1].status == CHAIN_STATUS_FAILED
        assert result.phase_results[2].status == CHAIN_STATUS_SKIPPED
        assert result.phase_results[3].status == CHAIN_STATUS_SKIPPED
        assert orch._arming.run_called == 0  # type: ignore[attr-defined]

    def test_arming_failure_skips_verify(self) -> None:
        arming_result = _make_result(overall_status="FAILED", autonomy_active=False)
        orch = _build(arming_scripted=arming_result)
        result = orch.run()
        assert result.phase_results[2].status == CHAIN_STATUS_FAILED
        assert result.phase_results[3].status == CHAIN_STATUS_SKIPPED
        assert result.summary["overall_status"] == CHAIN_STATUS_FAILED

    def test_arming_raises_captured_as_failed_phase(self) -> None:
        from korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator import (
            SentinelGbccArmingError,
        )

        orch = _build(arming_scripted=SentinelGbccArmingError("boom"))
        result = orch.run()
        assert result.phase_results[2].status == CHAIN_STATUS_FAILED
        assert result.phase_results[2].error == "boom"
        assert result.phase_results[3].status == CHAIN_STATUS_SKIPPED

    def test_arming_unhandled_exception_captured(self) -> None:
        orch = _build(arming_scripted=RuntimeError("unexpected"))
        result = orch.run()
        assert result.phase_results[2].status == CHAIN_STATUS_FAILED
        assert "RuntimeError" in (result.phase_results[2].error or "")


# ---------------------------------------------------------------------------
# Post-arming autonomy verify phase
# ---------------------------------------------------------------------------


class TestVerifyPhase:
    def test_verify_failure_when_global_state_regresses(self) -> None:
        def rereader_regressed() -> Mapping[str, Any]:
            return {
                "sentinel": "ACTIVE",
                "gbcc": "ACTIVE",
                "kors": "ACTIVE",
                "global_autonomy_state": "DEGRADED",
            }

        orch = _build(rereader=rereader_regressed)
        result = orch.run()
        assert result.phase_results[2].status == CHAIN_STATUS_OK
        assert result.phase_results[3].status == CHAIN_STATUS_FAILED
        assert "not fully ACTIVE" in (result.phase_results[3].error or "")
        assert result.summary["overall_status"] == CHAIN_STATUS_FAILED

    def test_verify_failure_when_component_missing(self) -> None:
        def rereader_missing() -> Mapping[str, Any]:
            return {
                "sentinel": "ACTIVE",
                "gbcc": "ACTIVE",
                "global_autonomy_state": "ACTIVE",
            }

        orch = _build(rereader=rereader_missing)
        result = orch.run()
        assert result.phase_results[3].status == CHAIN_STATUS_FAILED
        assert "kors" in (result.phase_results[3].error or "")

    def test_verify_failure_when_rereader_raises(self) -> None:
        def rereader_raises() -> Mapping[str, Any]:
            raise RuntimeError("kors unreachable")

        orch = _build(rereader=rereader_raises)
        result = orch.run()
        assert result.phase_results[3].status == CHAIN_STATUS_FAILED
        assert "kors unreachable" in (result.phase_results[3].error or "")

    def test_verify_failure_when_rereader_returns_non_mapping(self) -> None:
        def rereader_bad() -> Any:
            return ["not", "a", "mapping"]

        orch = _build(rereader=rereader_bad)
        result = orch.run()
        assert result.phase_results[3].status == CHAIN_STATUS_FAILED
        assert "mapping" in (result.phase_results[3].error or "")

    def test_verify_uses_rereader_autonomy_not_arming(self) -> None:
        """Post-arming re-read supersedes arming's own verdict."""

        def rereader_regressed() -> Mapping[str, Any]:
            return {
                "sentinel": "ACTIVE",
                "gbcc": "ACTIVE",
                "kors": "ACTIVE",
                "global_autonomy_state": "DEGRADED",
            }

        orch = _build(rereader=rereader_regressed)
        result = orch.run()
        # arming reported ACTIVE, but post-arming re-read shows DEGRADED ⇒ fail
        assert result.summary["overall_status"] == CHAIN_STATUS_FAILED


# ---------------------------------------------------------------------------
# Evidence envelope
# ---------------------------------------------------------------------------


class TestEvidenceEnvelope:
    def test_envelope_atomic_write(self, tmp_path: Path) -> None:
        orch = _build(tmp_path=tmp_path)
        result = orch.run()
        assert Path(result.evidence_path).exists()
        assert list(tmp_path.glob("*.tmp")) == []

    def test_envelope_includes_arming_evidence_handles(self, tmp_path: Path) -> None:
        orch = _build(tmp_path=tmp_path)
        result = orch.run()
        payload = json.loads(Path(result.evidence_path).read_text())
        arming_ev = payload["envelope"]["arming_evidence"]
        assert arming_ev is not None
        assert arming_ev["sha256"] == "a" * 64
        assert arming_ev["signature"] == "b" * 64

    def test_envelope_phases_ordered(self, tmp_path: Path) -> None:
        orch = _build(tmp_path=tmp_path)
        result = orch.run()
        payload = json.loads(Path(result.evidence_path).read_text())
        phases = [p["phase"] for p in payload["envelope"]["phases"]]
        assert phases == [
            CHAIN_PHASE_SOVEREIGN_DEPLOY,
            CHAIN_PHASE_GENESIS,
            CHAIN_PHASE_ARMING,
            CHAIN_PHASE_AUTONOMY_VERIFY,
        ]
