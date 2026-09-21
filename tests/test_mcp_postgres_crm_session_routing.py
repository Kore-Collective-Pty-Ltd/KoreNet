from pathlib import Path

import yaml


ROOT = Path(__file__).parents[1]


def test_postgres_crm_retains_availability_with_bounded_session_affinity():
    deployment = yaml.safe_load(
        (ROOT / "deploy/k8s/mcp-postgres-crm/deployment.yaml").read_text(
            encoding="utf-8"
        )
    )
    service = yaml.safe_load(
        (ROOT / "deploy/k8s/mcp-postgres-crm/service.yaml").read_text(
            encoding="utf-8"
        )
    )

    assert deployment["spec"]["replicas"] == 2
    assert service["spec"]["sessionAffinity"] == "ClientIP"
    assert (
        service["spec"]["sessionAffinityConfig"]["clientIP"]["timeoutSeconds"]
        == 10800
    )