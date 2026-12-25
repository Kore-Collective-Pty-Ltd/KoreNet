"""Tests for the OMEGA111 Sentinel Supreme verification profile."""

from __future__ import annotations

import hashlib
import hmac
import json

import pytest

from korenet_infrastructure.orchestration.omega111_sentinel_supreme import (
    FAIL,
    NOT_RUN,
    PASS,
    PROFILE_PARALLEL_WIDTH,
    Omega111SentinelSupremeConfig,
    Omega111SentinelSupremeOrchestrator,
)
from korenet_infrastructure.sovereign._evidence import canonical_json, canonical_sha256


def _config(tmp_path, **overrides):
    values = {
        "parallel": PROFILE_PARALLEL_WIDTH,
        "repeat": 1,
        "live_probes": False,
        "behavioral_verification": False,
        "evidence_dir": tmp_path,
        "correlation_id": "test-omega111-001",
    }
    values.update(overrides)
    return Omega111SentinelSupremeConfig(**values)


def test_parallel_width_is_capped_at_five(tmp_path) -> None:
    assert _config(tmp_path, parallel=5).parallel == 5
    with pytest.raises(ValueError, match="parallel width"):
        _config(tmp_path, parallel=6)
    with pytest.raises(ValueError, match="parallel width"):
        _config(tmp_path, parallel=0)


def test_static_contract_verification_runs_five_sentinel_lanes(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("LICK_HMAC_KEY", "omega111-test-key")

    report = Omega111SentinelSupremeOrchestrator(_config(tmp_path)).run()

    assert report["success"] is True
    assert report["verification_level"] == "STATIC_CONTRACT_VERIFIED"
    assert report["parallel"] == PROFILE_PARALLEL_WIDTH
    assert report["cycles_completed"] == 1
    assert report["mutation_performed"] is False
    assert report["financial_execution_performed"] is False
    assert report["deployment_performed"] is False
    assert "runtime readiness is explicitly not claimed" in " ".join(
        report["limitations"]
    )

    cycle = report["cycles"][0]
    assert cycle["parallel_workers"] == PROFILE_PARALLEL_WIDTH
    assert [lane["lane"] for lane in cycle["lanes"]] == [
        "omega_supreme_totality",
        "sentinel_core_evidence",
        "sentinel_sla_escalation",
        "ledger_finality_truth",
        "deployment_runtime_evidence",
    ]
    assert all(lane["status"] == PASS for lane in cycle["lanes"])

    deployment_lane = cycle["lanes"][-1]
    live_checks = {
        check["check_id"]: check
        for check in deployment_lane["checks"]
        if check["check_id"].endswith("health_probe")
    }
    assert live_checks["sentinel_live_health_probe"]["status"] == NOT_RUN
    assert live_checks["ledger_finality_live_health_probe"]["status"] == NOT_RUN


def test_evidence_is_signed_and_persisted(tmp_path, monkeypatch) -> None:
    key = "omega111-test-key"
    monkeypatch.setenv("LICK_HMAC_KEY", key)

    report = Omega111SentinelSupremeOrchestrator(_config(tmp_path)).run()

    assert report["evidence_signature_algorithm"] == "LICK-HMAC-SHA256"
    assert len(report["evidence_sha256"]) == 64
    assert len(report["evidence_lick_signature"]) == 64

    unsigned = dict(report)
    unsigned.pop("evidence_sha256")
    unsigned.pop("evidence_lick_signature")
    unsigned.pop("evidence_signature_algorithm")
    unsigned.pop("evidence_pack_path")
    canonical_sha = canonical_sha256(unsigned)
    assert canonical_sha == report["evidence_sha256"]
    signature_envelope = canonical_json(
        {"canonical_sha256": canonical_sha, "payload": unsigned}
    ).encode("utf-8")
    assert (
        hmac.new(key.encode(), signature_envelope, hashlib.sha256).hexdigest()
        == report["evidence_lick_signature"]
    )

    evidence_files = list(tmp_path.glob("OMEGA111-SENTINEL-SUPREME-*.json"))
    assert len(evidence_files) == 1
    persisted = json.loads(evidence_files[0].read_text(encoding="utf-8"))
    assert persisted["canonical_sha256"] == report["evidence_sha256"]
    assert persisted["lick_signature_hex"] == report["evidence_lick_signature"]
    assert persisted["evidence"]["execution_id"] == report["execution_id"]
    assert persisted["evidence"]["success"] is True
    assert report["evidence_pack_path"] == str(evidence_files[0])


def test_missing_lick_key_fails_before_verification(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("LICK_HMAC_KEY", raising=False)
    monkeypatch.delenv("LICK_HMAC_SECRET", raising=False)
    monkeypatch.delenv("KORE_LICK_HMAC_KEY", raising=False)

    with pytest.raises(RuntimeError, match="LICK evidence key missing"):
        Omega111SentinelSupremeOrchestrator(_config(tmp_path)).run()

    assert list(tmp_path.glob("*.json")) == []


def test_lane_exception_fails_closed_and_records_error(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("LICK_HMAC_KEY", "omega111-test-key")
    orch = Omega111SentinelSupremeOrchestrator(_config(tmp_path, repeat=3))
    original_lane_functions = orch.lane_functions

    def lane_functions_with_failure():
        lanes = original_lane_functions()

        def broken_lane():
            raise RuntimeError("sentinel contract unavailable")

        lanes["sentinel_core_evidence"] = broken_lane
        return lanes

    monkeypatch.setattr(orch, "lane_functions", lane_functions_with_failure)
    report = orch.run()

    assert report["success"] is False
    assert report["verification_level"] == "FAILED"
    assert (
        report["cycles_completed"] == 1
    )  # fail-closed: later repeat cycles do not run
    sentinel_lane = next(
        lane
        for lane in report["cycles"][0]["lanes"]
        if lane["lane"] == "sentinel_core_evidence"
    )
    assert sentinel_lane["status"] == FAIL
    assert "sentinel contract unavailable" in sentinel_lane["error"]


def test_live_probe_failure_prevents_live_contract_claim(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("LICK_HMAC_KEY", "omega111-test-key")
    orch = Omega111SentinelSupremeOrchestrator(_config(tmp_path, live_probes=True))
    monkeypatch.setattr(
        orch,
        "_probe_url",
        lambda _url: {"ok": False, "status": 503, "error": "HTTP 503"},
    )

    report = orch.run()

    assert report["success"] is False
    assert report["verification_level"] == "FAILED"
    deployment_lane = next(
        lane
        for lane in report["cycles"][0]["lanes"]
        if lane["lane"] == "deployment_runtime_evidence"
    )
    assert deployment_lane["status"] == FAIL
    probe_checks = [
        check
        for check in deployment_lane["checks"]
        if check["check_id"].endswith("health_probe")
    ]
    assert len(probe_checks) == 2
    assert all(check["status"] == FAIL for check in probe_checks)
    assert report["verification_level"] != "LIVE_CONTRACT_VERIFIED"


def test_behavioral_verification_defaults_enabled(tmp_path) -> None:
    config = Omega111SentinelSupremeConfig(
        parallel=1,
        repeat=1,
        live_probes=False,
        evidence_dir=tmp_path,
        correlation_id="test-omega111-defaults",
    )

    assert config.behavioral_verification is True


def test_static_run_marks_behavioral_checks_not_run(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("LICK_HMAC_KEY", "omega111-test-key")

    report = Omega111SentinelSupremeOrchestrator(_config(tmp_path)).run()

    assert report["verification_level"] == "STATIC_CONTRACT_VERIFIED"
    behavioral_checks = [
        check
        for lane in report["cycles"][0]["lanes"]
        for check in lane["checks"]
        if check["check_id"]
        in {
            "omega_engine_compile_and_behavioral_tests",
            "sentinel_core_compile_and_behavioral_tests",
            "sentinel_escalation_compile_and_behavioral_tests",
            "ledger_finality_compile_and_behavioral_tests",
            "sentinel_umbrella_helm_lint",
            "sentinel_ledger_finality_helm_template",
        }
    ]
    assert len(behavioral_checks) == 6
    assert all(check["status"] == NOT_RUN for check in behavioral_checks)


def test_behavioral_report_level_when_compile_test_contracts_pass(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("LICK_HMAC_KEY", "omega111-test-key")
    orch = Omega111SentinelSupremeOrchestrator(
        _config(tmp_path, behavioral_verification=True)
    )
    monkeypatch.setattr(
        orch,
        "_run_command",
        lambda _command, _timeout: {
            "exit_code": 0,
            "output": "\n".join(
                [
                    "Passed!  - Failed: 0, Passed: 5, Skipped: 0, Total: 5",
                    "0 chart(s) failed",
                    "kind: Deployment",
                    'humanGateRequired":true',
                    "NO_STUBS",
                    "ledger-finality-events",
                ]
            ),
        },
    )

    report = orch.run()

    assert report["success"] is True
    assert report["verification_level"] == "BEHAVIORAL_CONTRACT_VERIFIED"
    behavioral_checks = [
        check
        for lane in report["cycles"][0]["lanes"]
        for check in lane["checks"]
        if "compile_and_behavioral_tests" in check["check_id"]
        or check["check_id"].startswith("sentinel_umbrella_helm")
        or check["check_id"] == "sentinel_ledger_finality_helm_template"
    ]
    assert len(behavioral_checks) == 6
    assert all(check["status"] == PASS for check in behavioral_checks)


def test_dotnet_test_check_rejects_exit_zero_without_xunit_summary(
    tmp_path, monkeypatch
) -> None:
    orch = Omega111SentinelSupremeOrchestrator(
        _config(tmp_path, behavioral_verification=True)
    )
    monkeypatch.setattr(
        orch,
        "_run_command",
        lambda _command, _timeout: {"exit_code": 0, "output": "Passed!"},
    )

    result = orch._dotnet_test_check(
        "test_compile_behavior",
        "test compile behavior",
        "Example.Tests/Example.Tests.csproj",
    )

    assert result.status == FAIL
    assert "xUnit summary" in result.detail


@pytest.mark.parametrize(
    "summary,expected_detail",
    [
        (
            "Passed! - Failed: 0, Passed: 0, Skipped: 0, Total: 0",
            "zero tests",
        ),
        (
            "Passed! - Failed: 0, Passed: 4, Skipped: 1, Total: 5",
            "skipped test",
        ),
    ],
)
def test_dotnet_test_check_rejects_hollow_or_incomplete_test_proof(
    tmp_path, monkeypatch, summary, expected_detail
) -> None:
    orch = Omega111SentinelSupremeOrchestrator(
        _config(tmp_path, behavioral_verification=True)
    )
    monkeypatch.setattr(
        orch,
        "_run_command",
        lambda _command, _timeout: {"exit_code": 0, "output": summary},
    )

    result = orch._dotnet_test_check(
        "test_compile_behavior",
        "test compile behavior",
        "Example.Tests/Example.Tests.csproj",
    )

    assert result.status == FAIL
    assert expected_detail in result.detail


def test_dotnet_test_check_accepts_nonzero_passing_suite(tmp_path, monkeypatch) -> None:
    orch = Omega111SentinelSupremeOrchestrator(
        _config(tmp_path, behavioral_verification=True)
    )
    commands = []

    def run_command(command, _timeout):
        commands.append(list(command))
        return {
            "exit_code": 0,
            "output": "Passed! - Failed: 0, Passed: 5, Skipped: 0, Total: 5",
        }

    monkeypatch.setattr(orch, "_run_command", run_command)

    result = orch._dotnet_test_check(
        "test_compile_behavior",
        "test compile behavior",
        "Example.Tests/Example.Tests.csproj",
    )

    assert result.status == PASS
    assert "passed 5/5 tests" in result.detail
    assert commands[0][:2] == ["dotnet", "restore"]
    assert "--locked-mode" in commands[0]
    assert commands[1][:2] == ["dotnet", "build"]
    assert "--no-restore" in commands[1]
    assert commands[2][:2] == ["dotnet", "test"]
    assert "--no-build" in commands[2]
    assert "--no-restore" in commands[2]


def test_dotnet_test_check_fails_closed_when_locked_restore_fails(
    tmp_path, monkeypatch
) -> None:
    orch = Omega111SentinelSupremeOrchestrator(
        _config(tmp_path, behavioral_verification=True)
    )

    def run_command(command, _timeout):
        if command[1] == "restore":
            return {"exit_code": 1, "output": "NU1101: locked restore failed"}
        return {
            "exit_code": 0,
            "output": "Passed! - Failed: 0, Passed: 5, Skipped: 0, Total: 5",
        }

    monkeypatch.setattr(orch, "_run_command", run_command)

    result = orch._dotnet_test_check(
        "test_compile_behavior",
        "test compile behavior",
        "Example.Tests/Example.Tests.csproj",
    )

    assert result.status == FAIL
    assert "command 1/3 exited 1" in result.detail
    assert "NU1101" in result.detail


def test_no_forbidden_markers_detects_hollow_source(tmp_path) -> None:
    source_dir = tmp_path / "Service"
    source_dir.mkdir()
    (source_dir / "Implementation.cs").write_text(
        "public class Implementation { public void Run() { throw new NotImplementedException(); } }",
        encoding="utf-8",
    )
    orch = Omega111SentinelSupremeOrchestrator(
        _config(tmp_path, repo_root=tmp_path, behavioral_verification=True)
    )

    result = orch._no_forbidden_markers(
        "test_no_hollow",
        "test no hollow implementation",
        ["Service"],
        ["NotImplementedException"],
    )

    assert result.status == FAIL
    assert "NotImplementedException" in result.detail
