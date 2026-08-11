from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "Tools" / "runbook-executor" / "src" / "index.ts"
DOCKERFILE = ROOT / "Tools" / "runbook-executor" / "Dockerfile"


def test_executor_registers_and_dispatches_abnamro_route_repair():
    text = INDEX.read_text(encoding="utf-8")
    runbook_id = "RB-ABNAMRO-ROUTE-REPAIR-001"
    assert text.count(runbook_id) >= 3
    assert "RUNBOOK_DISABLE_ABNAMRO_ROUTE_REPAIR" in text
    assert "Scripts/rb_abnamro_route_repair_001.py" in text
    assert "ingressManifestSha256" in text
    assert "pnrPreflightRequired: true" in text
    assert "approvalEnvelopeRequired: true" in text
    assert "setsCustomerVisible: true" in text


def test_executor_image_contains_abnamro_route_repair_artifacts():
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert "COPY Scripts/rb_abnamro_route_repair_001.py" in text
    assert "COPY Infrastructure/k8s/abnamro-ingress.yaml" in text
