from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "Tools" / "runbook-executor" / "src" / "index.ts"
DOCKERFILE = ROOT / "Tools" / "runbook-executor" / "Dockerfile"


def test_executor_registers_and_dispatches_crm_rollout():
    text = INDEX.read_text(encoding="utf-8")
    runbook_id = "RB-CRM-BENJII-SEARCH-ROLLOUT-001"
    assert text.count(runbook_id) >= 3
    assert "RUNBOOK_DISABLE_CRM_BENJII_SEARCH_ROLLOUT" in text
    assert "Scripts/rb_crm_benjii_search_rollout_001.py" in text
    assert "pnrPreflightRequired: true" in text
    assert "approvalEnvelopeRequired: true" in text


def test_executor_image_contains_crm_rollout_inputs():
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert "COPY Scripts/rb_crm_benjii_search_rollout_001.py" in text
    assert "COPY config/runbooks/RB-CRM-BENJII-SEARCH-ROLLOUT-001.yaml" in text
