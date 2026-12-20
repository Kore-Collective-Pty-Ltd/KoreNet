"""Unit tests for LIFE ladder Phase 0 probe (L/I/F/E)."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from korenet_infrastructure.sovereign.life_ladder_probe import (
    REQUIRED_CONFIRMATION,
    probe_single_rung,
    run_life_ladder_probe,
    validate_confirmation_phrase,
)


@pytest.fixture
def green_env(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    manifest_root = repo / "MSTeamsNotification.Module" / "TeamsAgentManifests"
    for i in range(25):
        d = manifest_root / f"agent-{i}"
        d.mkdir(parents=True)
        (d / "manifest.json").write_text("{}", encoding="utf-8")

    payroll = tmp_path / "last-run.json"
    payroll.write_text(
        json.dumps(
            {
                "4_employee_payment_summary": [{"status": "SETTLED"}],
                "5_korechain_anchor": "anchor-abc",
                "6_runbook_id": "EPR-RB-TEST",
            }
        ),
        encoding="utf-8",
    )

    env = {
        "REPO_ROOT": str(repo),
        "LICK_HMAC_KEY": "0x" + ("ab" * 32),
        "STD_BANK_LEDGER_BALANCE_ZAR": "1000000",
        "KIP_SKIP_LIVE_HANDSHAKE": "1",
        "LIFE_SKIP_KUBECTL": "1",
        "LIFE_SKIP_PAYROLL_FINALITY": "0",
        "LIFE_LAST_PAYROLL_SUMMARY": str(payroll),
        "LIFE_MIN_COPILOT_MANIFESTS": "20",
        "LIFE_MIN_RECENT_SETTLED": "1",
        "GENESIS_BLOCK_07_HASH": "genesis-test-hash",
        "KORENET_SOVEREIGN_EVIDENCE_DIR": str(tmp_path / "evidence"),
    }
    return env


def test_validate_confirmation_phrase_exact():
    assert validate_confirmation_phrase(REQUIRED_CONFIRMATION) is True
    assert validate_confirmation_phrase("CONFIRM RUNBOOK EXECUTION: wrong-id") is False


@patch("korenet_infrastructure.sovereign.life_ladder_probe._kubectl_text")
@patch("korenet_infrastructure.sovereign.life_ladder_probe._http_json")
@patch("korenet_infrastructure.sovereign.life_ladder_probe.StandardBankKipOnboarding")
@pytest.mark.parametrize(
    "bridge_code,bridge_body,expected_green",
    [
        (200, {"status": "ok"}, True),
        (200, {"status": "unhealthy"}, False),
        (200, {}, False),
        (503, {"status": "ok"}, False),
    ],
)
def test_life_ladder_all_green(
    mock_kip_cls,
    mock_http,
    mock_kubectl_text,
    green_env,
    bridge_code,
    bridge_body,
    expected_green,
):
    kip = MagicMock()
    kip.run.return_value = MagicMock(
        success=True,
        account_attestation_present=True,
        ledger_drift_detected=False,
        halted_reason=None,
        kip_session_id="KIP-TEST",
    )
    mock_kip_cls.return_value = kip

    governance_response = (
        200,
        {
            "success": True,
            "health": {"overallStatus": "HEALTHY"},
            "agentSummary": [{"status": "active"}],
            "liveness": {
                "registeredAgentCount": 1,
                "freshAgentSelfReports": 1,
                "agentSelfReportRatio": 1.0,
                "minimumSelfReportRatio": 0.8,
                "selfReportRatioHealthy": True,
                "rosterSweptCount": 0,
                "unverifiedCount": 0,
                "missingHeartbeatCount": 0,
            },
        },
        "",
    )

    requested = []

    def http_response(url, **kwargs):
        requested.append(url)
        if url.endswith("/api/v1/LifeBridge/health"):
            assert kwargs.get("method", "GET") == "GET"
            return bridge_code, bridge_body, ""
        assert url.endswith("/api/v1/fleet/governance/status-check/dry-run")
        assert kwargs["method"] == "POST"
        return governance_response

    mock_http.side_effect = http_response

    def kubectl_side_effect(args, env):
        joined = " ".join(args)
        if "get deploy" in joined and "jsonpath" in joined:
            return "true"
        if (
            "get secret" in joined
            and "azure-servicebus-bond-connection-string" in joined
        ):
            return "Zm9v"  # base64-ish placeholder
        if "get sa" in joined and "workload\\.identity/use" in joined:
            return "true"
        return ""

    mock_kubectl_text.side_effect = kubectl_side_effect

    result = run_life_ladder_probe(
        correlation_id="LIFE-UNIT-TEST",
        env=green_env,
        seal_evidence=False,
    )

    assert any(url.endswith("/api/v1/LifeBridge/health") for url in requested)
    assert result.all_green is expected_green
    assert result.armed_for_cutover is expected_green
    if not expected_green:
        assert any(
            "LifeBridge health" in finding for finding in result.blocking_findings
        )
        assert next(rung for rung in result.rungs if rung.rung == "F").status == "RED"
        return
    assert not result.blocking_findings
    assert {r.rung: r.status for r in result.rungs} == {
        "L": "GREEN",
        "I": "GREEN",
        "F": "GREEN",
        "E": "GREEN",
    }


@patch("korenet_infrastructure.sovereign.life_ladder_probe._kubectl_text")
@patch("korenet_infrastructure.sovereign.life_ladder_probe._http_json")
@patch("korenet_infrastructure.sovereign.life_ladder_probe.StandardBankKipOnboarding")
def test_life_ladder_blocks_on_red_liquidity(
    mock_kip_cls, mock_http, mock_kubectl_text, green_env
):
    kip = MagicMock()
    kip.run.return_value = MagicMock(
        success=False,
        account_attestation_present=False,
        ledger_drift_detected=False,
        halted_reason="No account attestation",
        kip_session_id="KIP-FAIL",
    )
    mock_kip_cls.return_value = kip
    mock_http.return_value = (
        200,
        {
            "success": True,
            "health": {"overallStatus": "HEALTHY"},
            "agentSummary": [],
            "liveness": {
                "registeredAgentCount": 1,
                "freshAgentSelfReports": 1,
                "agentSelfReportRatio": 1.0,
                "minimumSelfReportRatio": 0.8,
                "selfReportRatioHealthy": True,
            },
        },
        "",
    )
    mock_kubectl_text.return_value = "true"

    result = run_life_ladder_probe(
        correlation_id="LIFE-RED-L", env=green_env, seal_evidence=False
    )

    assert result.all_green is False
    assert result.armed_for_cutover is False
    assert any("L (" in b for b in result.blocking_findings)


@patch("korenet_infrastructure.sovereign.life_ladder_probe._probe_liquidity")
def test_probe_single_rung_l(mock_l, green_env):
    from korenet_infrastructure.sovereign.life_ladder_probe import LifeRungResult

    mock_l.return_value = LifeRungResult("L", "Liquidity", "GREEN", True)

    result = probe_single_rung("L", env=green_env)
    assert result.rung == "L"
    assert result.status == "GREEN"


@patch("korenet_infrastructure.sovereign.sovereign_cutover_v1.run_life_ladder_probe")
def test_cutover_blocked_when_life_not_green(mock_life, green_env):
    from korenet_infrastructure.sovereign.life_ladder_probe import (
        LifeLadderProbeResult,
        LifeRungResult,
    )
    from korenet_infrastructure.sovereign.sovereign_cutover_v1 import (
        execute_sovereign_cutover_v1,
    )

    mock_life.return_value = LifeLadderProbeResult(
        correlation_id="x",
        timestamp_utc="2026-05-20T00:00:00Z",
        all_green=False,
        armed_for_cutover=False,
        rungs=[
            LifeRungResult("L", "Liquidity", "RED", False, ["fail"]),
        ],
        blocking_findings=["L (Liquidity): fail"],
    )

    result = execute_sovereign_cutover_v1(
        confirmation_phrase=REQUIRED_CONFIRMATION,
        env=green_env,
        ceo_approval=True,
        cfo_approval=True,
    )
    assert result.execution_status == "BLOCKED"
    assert "LIFE ladder" in (result.blocked_reason or "")
