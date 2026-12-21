from pathlib import Path

import pytest

from korenet_infrastructure.korebank_pipeline_contract import (
    KoreBankPipelineContractError,
    load_korebank_pipeline_status,
)

ROOT = Path(__file__).resolve().parents[2]


def test_korebank_integration_exposes_pipeline_project_release() -> None:
    payload = load_korebank_pipeline_status(
        ROOT / "config" / "pipeline-project-domain-map.yaml",
        ROOT / "config" / "releases" / "korebank-uma-kma-korechain-payroll.v1.yaml",
    )

    assert payload["deploymentStatus"] == "NOT_DEPLOYED"
    assert set(payload["owningDomains"]) == {
        "CRM",
        "KCM1",
        "KCM2",
        "Trading",
        "NCD",
    }


def test_korebank_integration_fails_closed_without_release(tmp_path) -> None:
    with pytest.raises(KoreBankPipelineContractError):
        load_korebank_pipeline_status(
            ROOT / "config" / "pipeline-project-domain-map.yaml",
            tmp_path / "missing.yaml",
        )
