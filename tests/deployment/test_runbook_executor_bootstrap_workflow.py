"""Governance checks for the runbook-executor bootstrap workflow."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/runbook-executor-bootstrap-rollout.yml"


def test_bootstrap_is_idempotent_and_restores_exact_prior_revision():
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert 'PREVIOUS_REVISION="$(kubectl' in workflow
    assert "ROLLOUT_STARTED=false" in workflow
    assert 'if [ "${ROLLOUT_STARTED}" = "true" ]; then' in workflow
    assert "rollout undo \\" in workflow
    assert '--to-revision="${PREVIOUS_REVISION}"' in workflow
    assert "for name in AZURE_CONFIG_DIR" not in workflow
    assert '"name": "AZURE_CONFIG_DIR", "value": "/tmp/.azure"' in workflow


def test_bootstrap_verifies_globalpipelines_registration_contract():
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "RB-GLOBALPIPELINES-ROLLOUT-001" in workflow
    assert "GlobalPipelines rollout runbook is not registered" in workflow
    assert "globalPipelines.executable !== true" in workflow
    assert "globalPipelines.movesMoney !== false" in workflow
