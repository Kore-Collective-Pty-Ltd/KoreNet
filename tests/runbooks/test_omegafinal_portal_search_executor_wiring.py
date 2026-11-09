from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "Tools" / "runbook-executor" / "src" / "index.ts"
DOCKERFILE = ROOT / "Tools" / "runbook-executor" / "Dockerfile"
PAYLOAD_MANIFEST = ROOT / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt"


def test_executor_registers_and_dispatches_bulk_rollout():
    text = INDEX.read_text(encoding="utf-8")
    runbook_id = "RB-OMEGAFINAL-PORTAL-SEARCH-BULK-ROLLOUT-001"
    assert text.count(runbook_id) >= 3
    assert "RUNBOOK_DISABLE_OMEGAFINAL_PORTAL_SEARCH_BULK_ROLLOUT" in text
    assert "Scripts/rb_omegafinal_portal_search_bulk_rollout_001.py" in text
    assert "pnrPreflightRequired: true" in text
    assert "approvalEnvelopeRequired: true" in text


def test_executor_image_contains_bulk_rollout_inputs():
    # The executor image stages runbook inputs through the payload manifest.
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    payload = PAYLOAD_MANIFEST.read_text(encoding="utf-8").splitlines()
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    for asset in (
        "Scripts/rb_omegafinal_portal_search_bulk_rollout_001.py",
        "services/benjii-prime/ingress.yaml",
        "Scripts/rb_approvals_portal_auth_repair_001.py",
    ):
        assert f"{asset}|{asset}" in payload
