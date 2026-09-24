from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "Tools" / "runbook-executor" / "src" / "index.ts"
DOCKERFILE = ROOT / "Tools" / "runbook-executor" / "Dockerfile"


def test_executor_registers_and_dispatches_bulk_rollout():
    text = INDEX.read_text(encoding="utf-8")
    runbook_id = "RB-OMEGAFINAL-PORTAL-SEARCH-BULK-ROLLOUT-001"
    assert text.count(runbook_id) >= 3
    assert "RUNBOOK_DISABLE_OMEGAFINAL_PORTAL_SEARCH_BULK_ROLLOUT" in text
    assert "Scripts/rb_omegafinal_portal_search_bulk_rollout_001.py" in text
    assert "pnrPreflightRequired: true" in text
    assert "approvalEnvelopeRequired: true" in text


def test_executor_image_contains_bulk_rollout_inputs():
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert "COPY Scripts/rb_omegafinal_portal_search_bulk_rollout_001.py" in text
    assert "COPY services/benjii-prime/ingress.yaml" in text
    assert "COPY Scripts/rb_approvals_portal_auth_repair_001.py" in text