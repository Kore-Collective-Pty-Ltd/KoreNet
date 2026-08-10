from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "Tools" / "runbook-executor" / "src" / "index.ts"
DOCKERFILE = ROOT / "Tools" / "runbook-executor" / "Dockerfile"


def test_executor_registers_and_dispatches_approvals_auth_repair():
    text = INDEX.read_text(encoding="utf-8")
    runbook_id = "RB-APPROVALS-PORTAL-AUTH-REPAIR-001"
    assert text.count(runbook_id) >= 2
    assert "RUNBOOK_DISABLE_APPROVALS_PORTAL_AUTH_REPAIR" in text
    assert "Scripts/rb_approvals_portal_auth_repair_001.py" in text
    assert "pnrPreflightRequired: true" in text
    assert "approvalEnvelopeRequired: true" in text
    assert "setsCustomerVisible: true" in text


def test_executor_image_contains_portal_auth_repair_scripts():
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert "COPY Scripts/rb_portal_aad_callbacks_001.py" in text
    assert "COPY Scripts/rb_approvals_portal_auth_repair_001.py" in text
