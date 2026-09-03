from __future__ import annotations

import importlib.util
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
VERIFY_PATH = REPO_ROOT / "Scripts" / "verify_korebank_payroll_release.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "korebank_payroll_release", VERIFY_PATH
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


verifier = _load_module()


def test_release_contract_is_complete_and_current_snapshot_blocks_rollout() -> None:
    result = verifier.assess(
        REPO_ROOT,
        now=datetime(2026, 8, 22, tzinfo=timezone.utc),
    )

    assert result["deploymentStatus"] == "NOT_DEPLOYED"
    assert result["sourceBindings"] == 15
    assert result["runbookBindings"] == 2
    assert result["expectedIngressOwners"] == 7
    assert result["status"] == "BLOCKED"
    collision_hosts = {
        blocker["host"]
        for blocker in result["blockers"]
        if blocker["code"] == "INGRESS_OWNERSHIP_COLLISION"
    }
    assert collision_hosts == {
        "compliance.korenet.cloud",
        "kma.korenet.cloud",
        "settlements.korenet.cloud",
        "treasury.korenet.cloud",
        "uma.korenet.cloud",
    }
    expected_owners = verifier._read_mapping(
        REPO_ROOT / "config/releases/korebank-uma-kma-korechain-payroll.v1.yaml"
    )["ingressOwnership"]["expectedOwners"]
    assert expected_owners["kma.korenet.cloud"] == "korenet/kma"
    assert expected_owners["treasury.korenet.cloud"] == "default/treasury-dashboard"


def test_release_contract_rejects_missing_source_binding() -> None:
    release = verifier._read_mapping(
        REPO_ROOT / "config/releases/korebank-uma-kma-korechain-payroll.v1.yaml"
    )
    release["sourceBindings"]["payrollPlatform"].append("missing/payroll.py")

    with pytest.raises(ValueError, match="source binding does not exist"):
        verifier.assess(REPO_ROOT, release=release)


def test_release_contract_rejects_incomplete_integration_scope() -> None:
    release = verifier._read_mapping(
        REPO_ROOT / "config/releases/korebank-uma-kma-korechain-payroll.v1.yaml"
    )
    release["integrations"]["banking"].remove("ledger")

    with pytest.raises(ValueError, match="banking integration coverage"):
        verifier.assess(REPO_ROOT, release=release)


def test_release_contract_rejects_missing_runbook_binding() -> None:
    release = verifier._read_mapping(
        REPO_ROOT / "config/releases/korebank-uma-kma-korechain-payroll.v1.yaml"
    )
    del release["runbookBindings"]["releaseRollout"]

    with pytest.raises(ValueError, match="runbook binding coverage"):
        verifier.assess(REPO_ROOT, release=release)


def test_release_contract_rejects_stub_binding() -> None:
    release = verifier._read_mapping(
        REPO_ROOT / "config/releases/korebank-uma-kma-korechain-payroll.v1.yaml"
    )
    release["sourceBindings"]["payrollPlatform"] = [".stubs/payroll/platform.py"]

    with pytest.raises(ValueError, match="stub binding is forbidden"):
        verifier.assess(REPO_ROOT, release=release)


def test_release_contract_rejects_placeholder_source(tmp_path: Path) -> None:
    source = tmp_path / "payroll.py"
    source.write_text("raise NotImplementedError\n", encoding="utf-8")

    with pytest.raises(ValueError, match="placeholder markers"):
        verifier._validate_source_binding(source, "payroll.py")


def test_predeployment_pipeline_uses_fresh_aks_inventory() -> None:
    pipeline = verifier._read_mapping(
        REPO_ROOT / "pipelines/predeploy-korebank-payroll.yml"
    )
    steps = pipeline["stages"][0]["jobs"][0]["steps"]
    azure = next(step for step in steps if step.get("task") == "AzureCLI@2")
    assert azure["inputs"]["azureSubscription"] == "$(AZURE_SERVICE_CONNECTION)"
    assert "az aks get-credentials" in azure["inputs"]["inlineScript"]
    assert (
        "generate_omegafinal_software_inventory.py" in azure["inputs"]["inlineScript"]
    )
    template = next(step for step in steps if "template" in step)
    assert template["parameters"] == {
        "validateKoreBankPayrollRelease": True,
        "koreBankPayrollInventoryPath": "$(LIVE_INVENTORY)",
    }
