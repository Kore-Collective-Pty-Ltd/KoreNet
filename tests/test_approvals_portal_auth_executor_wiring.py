from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "Tools" / "runbook-executor" / "src" / "index.ts"
DOCKERFILE = ROOT / "Tools" / "runbook-executor" / "Dockerfile"
MANIFEST = ROOT / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt"


def test_executor_registers_and_dispatches_approvals_auth_repair():
    text = INDEX.read_text(encoding="utf-8")
    runbook_id = "RB-APPROVALS-PORTAL-AUTH-REPAIR-001"
    assert text.count(runbook_id) >= 2
    assert "RUNBOOK_DISABLE_APPROVALS_PORTAL_AUTH_REPAIR" in text
    assert "Scripts/rb_approvals_portal_auth_repair_001.py" in text
    assert "pnrPreflightRequired: true" in text
    assert "approvalEnvelopeRequired: true" in text
    assert "setsCustomerVisible: true" in text
    assert "requiredParams: ['adminPortalImage', 'executionIntentObject']" in text

    rbac = (
        ROOT
        / "deploy"
        / "k8s"
        / "mcp-runbook-executor"
        / "rbac-approvals-portal-auth.yaml"
    ).read_text(encoding="utf-8")
    assert 'resourceNames: ["admin-portal"]' in rbac
    assert 'resourceNames: ["korenet-admin-portal"]' in rbac
    assert 'resourceNames: ["admin-portal", "korenet-akskoreneet-admin-portal"]' in rbac
    assert 'verbs: ["get", "update", "patch", "watch"]' in rbac
    assert 'verbs: ["get", "update", "patch"]' in rbac
    assert 'verbs: ["create"' not in rbac
    assert 'verbs: ["delete"' not in rbac


def test_executor_image_contains_portal_auth_repair_scripts():
    # The executor image assembles its runtime payload from
    # runtime-payload-manifest.txt in one layer rather than per-file COPYs.
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in text
    assert "COPY --from=payload-assembler /payload/ ./" in text
    manifest = MANIFEST.read_text(encoding="utf-8").splitlines()
    for script in (
        "Scripts/rb_portal_aad_callbacks_001.py",
        "Scripts/rb_approvals_portal_auth_repair_001.py",
    ):
        assert f"{script}|{script}" in manifest
        assert (ROOT / script).is_file()
