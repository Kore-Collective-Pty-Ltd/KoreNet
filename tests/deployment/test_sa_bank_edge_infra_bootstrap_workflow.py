"""Governance checks for the first SA bank infrastructure bootstrap."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/sa-bank-edge-infra-bootstrap.yml"


def test_bootstrap_is_manual_oidc_confirmed_and_pnr_gated():
    text = WORKFLOW.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)
    trigger = workflow[True]

    assert "workflow_dispatch" in trigger
    assert "push" not in trigger
    assert "pull_request" not in trigger
    assert workflow["permissions"] == {"contents": "read", "id-token": "write"}
    assert (
        "CONFIRM RUNBOOK EXECUTION: RB-SA-BANK-EDGE-POSTGRES-INFRA-001"
        in text
    )
    assert "check_pnr_preflight" in text
    assert "PNR_PREFLIGHT_DISABLED: 'false'" in text


def test_bootstrap_applies_only_the_reviewed_validated_plan():
    text = WORKFLOW.read_text(encoding="utf-8")

    assert text.index("actions/setup-node@v4") < text.index(
        "hashicorp/setup-terraform@v3"
    )
    assert "node-version: '20'" in text
    assert "validate_parameters" in text
    assert "terraform -chdir=\"${TF_WORKING_DIR}\" fmt -check" in text
    assert "terraform -chdir=\"${TF_WORKING_DIR}\" validate" in text
    assert "-out=reviewed.tfplan" in text
    assert "validate_plan" in text
    assert "apply \\\n            -input=false -auto-approve reviewed.tfplan" in text
    assert "terraform destroy" not in text
    assert "kubectl apply" not in text


def test_bootstrap_requires_complete_non_secret_outputs_and_cleans_inputs():
    text = WORKFLOW.read_text(encoding="utf-8")

    for output in (
        "postgres_server",
        "observer_bindings",
        "postgres_bootstrap_parameters",
        "executor_aks_authorization",
    ):
        assert output in text
    assert "retention-days: 90" in text
    assert 'rm -f "${RUNNER_TEMP}/sa-bank-edge.auto.tfvars.json"' in text
    assert 'rm -f "${TF_WORKING_DIR}/runbook.auto.tfvars.json"' in text