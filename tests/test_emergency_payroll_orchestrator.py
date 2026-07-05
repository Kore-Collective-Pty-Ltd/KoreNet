# -*- coding: utf-8 -*-
"""Tests for emergency payroll sovereign orchestration."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import types

_infra = types.ModuleType("korenet_infrastructure")
_infra.__path__ = [str(REPO / "korenet_infrastructure")]
_sovereign = types.ModuleType("korenet_infrastructure.sovereign")
_sovereign.__path__ = [str(REPO / "korenet_infrastructure" / "sovereign")]
sys.modules.setdefault("korenet_infrastructure", _infra)
sys.modules["korenet_infrastructure.sovereign"] = _sovereign

from korenet_infrastructure.sovereign.emergency_payroll_config import load_emergency_payroll_config
from korenet_infrastructure.sovereign.emergency_payroll_orchestrator import (
    EmergencyPayrollOrchestrator,
    HumanApproval,
    REQUIRED_APPROVAL_STATEMENT,
    CEO_AUTHORITY,
    CFO_AUTHORITY,
)
from korenet_infrastructure.sovereign.emergency_payroll_waypoints import (
    EmergencyPayrollWaypointRunner,
)


def test_config_loads_waypoints_and_vaults():
    cfg = load_emergency_payroll_config(
        REPO / "config" / "vaults" / "emergency-payroll-sovereign-vault-pairing.yaml"
    )
    assert cfg.primary_vault().vault_id == "FNB_ZAR_NOMFC_PRIMARY"
    assert cfg.corridor_vault().vault_id == "STANDBANK_ZAR_CORRIDOR"
    assert len(cfg.waypoints) >= 10
    assert cfg.execution_mode == "AUTOMATED"
    assert cfg.operator_handover_required is False
    assert cfg.hub_to_corridor is not None
    assert cfg.hub_to_corridor.from_vault_id == "FNB_ZAR_NOMFC_PRIMARY"
    assert cfg.hub_to_corridor.to_vault_id == "STANDBANK_ZAR_CORRIDOR"
    corridor = cfg.corridor_vault()
    assert corridor.bank_provision is not None
    assert corridor.bank_provision.nostro_ref == "NOSTRO-STD-ZAR-001"
    assert corridor.bank_provision.bank_channel_ack_required is True
    assert any(s.get("require_bank_ack") for s in cfg.raw_pairing_steps)


def test_vault_pairing_connection_refused_not_success_with_fallback(tmp_path):
    cfg = load_emergency_payroll_config(
        REPO / "config" / "vaults" / "emergency-payroll-sovereign-vault-pairing.yaml"
    )
    env = {
        "PAYROLL_AUTO_COMPLETE": "1",
        "PAYROLL_ALLOW_SOVEREIGN_FALLBACK": "1",
    }
    runner = EmergencyPayrollWaypointRunner(
        cfg,
        bytes.fromhex("ab" * 32),
        tmp_path,
        env,
        "http://127.0.0.1:1",
    )

    def _refused(*_args, **_kwargs):
        return False, {}, "[WinError 10061] connection refused"

    runner._http_post = _refused  # type: ignore[method-assign]
    ok, data, detail = runner._api_vault_pairing_verify(
        {"runbook_id": "EPR-TEST", "corridor_vault_id": "STANDBANK_ZAR_CORRIDOR"},
        require_api=False,
    )
    assert not ok
    assert data.get("mode") != "SOVEREIGN_LOCAL"


def test_vault_pairing_resolved_local_passes_with_nginx_500(tmp_path):
    cfg = load_emergency_payroll_config(
        REPO / "config" / "vaults" / "emergency-payroll-sovereign-vault-pairing.yaml"
    )
    env = {"PAYROLL_VAULT_PAIRINGS_RESOLVED": "1"}
    runner = EmergencyPayrollWaypointRunner(
        cfg,
        bytes.fromhex("ab" * 32),
        tmp_path,
        env,
        "https://api.korenet.cloud",
    )

    def _nginx500(*_args, **_kwargs):
        return False, {}, "<html><title>500 Internal Server Error</title></html>"

    runner._http_post = _nginx500  # type: ignore[method-assign]
    ok, data, detail = runner._api_vault_pairing_verify(
        {
            "runbook_id": "EPR-TEST",
            "primary_vault_id": "FNB_ZAR_NOMFC_PRIMARY",
            "corridor_vault_id": "STANDBANK_ZAR_CORRIDOR",
        },
        require_api=True,
    )
    assert ok
    assert data.get("mode") == "SOVEREIGN_LOCAL_RESOLVED"


def test_samos_rtgs_connection_refused_not_success(tmp_path):
    cfg = load_emergency_payroll_config(
        REPO / "config" / "vaults" / "emergency-payroll-sovereign-vault-pairing.yaml"
    )
    env = {
        "PAYROLL_AUTO_COMPLETE": "1",
        "PAYROLL_ALLOW_SOVEREIGN_FALLBACK": "1",
    }
    runner = EmergencyPayrollWaypointRunner(
        cfg,
        bytes.fromhex("ab" * 32),
        tmp_path,
        env,
        "http://127.0.0.1:1",
    )

    def _refused(*_args, **_kwargs):
        return False, {}, "[WinError 10061] connection refused"

    runner._http_post = _refused  # type: ignore[method-assign]
    ok, data, detail = runner._api_samos_rtgs(
        {"batch_ref": "BATCH", "beneficiary_id": "EMP1", "rtgs_payload": {"amount": 1}},
        require_api=True,
    )
    assert not ok
    assert "bankAck" not in data
    assert "connection refused" in detail.lower() or "10061" in detail


def test_dispatch_payment_connection_refused_not_settled(tmp_path):
    os.environ["LICK_HMAC_KEY"] = "0x" + "ab" * 32
    os.environ["KORENET_SOVEREIGN_EVIDENCE_DIR"] = str(tmp_path)
    os.environ.pop("PAYROLL_AUTO_COMPLETE", None)
    os.environ.pop("PAYROLL_ALLOW_SOVEREIGN_FALLBACK", None)
    os.environ.pop("PAYROLL_DRY_RUN", None)
    orch = EmergencyPayrollOrchestrator()
    emp = {
        "beneficiaryId": "EMP-REFUSED",
        "amount": 100.0,
        "currency": "ZAR",
        "destinationAccountNumber": "123",
        "bic": "SBZAZAJJ",
    }
    from korenet_infrastructure.sovereign.emergency_payroll_orchestrator import (
        EmergencyPayrollOrchestrationResult,
    )

    result = EmergencyPayrollOrchestrationResult(
        runbook_id="EPR-TEST",
        audit_reference="AUDIT",
        execution_status="BLOCKED",
        blocked_reason=None,
        vault_pairing_chain=[],
        standard_bank_vault_status="",
        kip_session_id="",
        employee_payments=[],
        evidence_pack_dir=str(tmp_path),
        korechain_anchor="",
    )

    def _refused(*_args, **_kwargs):
        return False, {}, "[WinError 10061] connection refused"

    orch._waypoints._http_post = _refused  # type: ignore[method-assign]
    ok, ref, ack, detail, _data = orch._dispatch_payment(emp, "BATCH", result, "rtgs-samos")
    assert not ok
    assert ack == ""
    assert "connection refused" in detail.lower() or "10061" in detail or detail == "dispatch_failed"


def test_automated_run_reaches_ready(tmp_path, monkeypatch):
    def _stub_http(self, path, body, timeout=30):
        return True, {"mode": "TEST_STUB"}, "TEST_STUB"

    monkeypatch.setattr(EmergencyPayrollWaypointRunner, "_http_post", _stub_http)

    def _stub_paypack(pack_dir, roster, result, pay_by_id, **kwargs):
        root = pack_dir / "payments"
        root.mkdir(parents=True, exist_ok=True)
        bid = str((roster.get("employees") or [{}])[0].get("beneficiaryId", "EMP-ZA-001"))
        sub = root / f"Payroll_{bid}"
        sub.mkdir(exist_ok=True)
        (sub / "Kore_Collective_Payslip.pdf").write_bytes(b"%PDF-1.4\n")
        (sub / "manifest.json").write_text("{}", encoding="utf-8")
        index = {"payments": [bid]}
        (root / "PAYMENTS_INDEX.json").write_text(json.dumps(index), encoding="utf-8")
        return index

    import korenet_infrastructure.sovereign.emergency_payroll_orchestrator as epo  # noqa: WPS433

    monkeypatch.setattr(epo, "generate_per_payment_paypacks", _stub_paypack)

    os.environ["LICK_HMAC_KEY"] = "0x" + "ab" * 32
    os.environ["KORENET_SOVEREIGN_EVIDENCE_DIR"] = str(tmp_path)
    os.environ["KIP_SKIP_LIVE_HANDSHAKE"] = "1"
    os.environ["PAYROLL_OPERATOR_HANDOVER_REQUIRED"] = "0"
    os.environ["PAYROLL_DRY_RUN"] = "1"
    os.environ["PAYROLL_REQUIRE_CRM"] = "0"
    for _crm_key in (
        "CRM_API_KEY",
        "PAYROLL_CRM_API_KEY",
        "CRM_SERVICE_KEY",
        "KORENET_SERVICE_SECRET",
    ):
        os.environ.pop(_crm_key, None)
    os.environ["PAYROLL_CORRIDOR_BANK_ACK"] = "MT199-ACK-TEST-AUTOMATED"
    os.environ["PAYROLL_CORRIDOR_BANK_ACK_BY"] = "Test Harness"

    roster_path = tmp_path / "roster-proceed.json"
    roster_path.write_text(
        json.dumps(
            {
                "employees": [
                    {
                        "beneficiaryId": "EMP-ZA-001",
                        "amount": 1.0,
                        "currency": "ZAR",
                        "country": "ZA",
                        "ssiRef": "KORE-STD-SETTLEMENT-ZAR-001",
                        "bankBranch": "051001",
                        "destinationAccountNumber": "0000000000",
                        "destinationAccountHolder": "Payroll Beneficiary ZA",
                        "destinationBranchCode": "051001",
                        "destinationBankName": "Standard Bank",
                        "email": "payroll-za@korenet.cloud",
                        "rail": "eft",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    os.environ["PAYROLL_ROSTER_PATH"] = str(roster_path)

    orch = EmergencyPayrollOrchestrator()
    result = orch.execute(
        approvals=[
            HumanApproval(CEO_AUTHORITY, REQUIRED_APPROVAL_STATEMENT, "2026-05-19T00:00:00Z"),
            HumanApproval(CFO_AUTHORITY, REQUIRED_APPROVAL_STATEMENT, "2026-05-19T00:00:00Z"),
        ],
        payroll_funds_zar=1_000_000.0,
    )
    assert result.execution_status == "READY"
    assert result.human_bank_submission_required is False
    assert "BANK_CHANNEL_ACK" in result.phases_completed
    assert result.corridor_bank_channel_ack.startswith("MT199-ACK")
    assert "DISPATCH" in result.phases_completed
    assert "AUDIT" in result.phases_completed
    assert len(result.waypoints_completed) >= 1
    assert Path(result.evidence_pack_dir, "audit_certificate.txt").exists()
    assert result.parallel_tier == "PARALLEL_250"
    payments_root = Path(result.evidence_pack_dir) / "payments"
    assert payments_root.is_dir()
    assert (payments_root / "PAYMENTS_INDEX.json").is_file()
    sample_dirs = [p for p in payments_root.iterdir() if p.is_dir()]
    assert sample_dirs
    assert (sample_dirs[0] / "Kore_Collective_Payslip.pdf").is_file()
    assert (sample_dirs[0] / "manifest.json").is_file()
