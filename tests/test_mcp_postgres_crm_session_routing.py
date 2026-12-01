from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]


# mcp-postgres-crm was retired in favour of mcp-sql-crm (commit c092527a8c).
# The sql-mcp family is deliberately stateless: two replicas, no session
# affinity. The bounded-session contract below now pins that successor
# posture so a re-introduced affinity requirement or replica drift fails.
def test_sql_crm_mirrors_stateless_sql_mcp_posture():
    deployment = yaml.safe_load(
        (ROOT / "deploy/k8s/mcp-sql-crm/deployment.yaml").read_text(encoding="utf-8")
    )
    service = yaml.safe_load(
        (ROOT / "deploy/k8s/mcp-sql-crm/service.yaml").read_text(encoding="utf-8")
    )
    sibling = yaml.safe_load(
        (ROOT / "deploy/k8s/mcp-sql/deployment.yaml").read_text(encoding="utf-8")
    )

    assert deployment["spec"]["replicas"] == sibling["spec"]["replicas"]
    assert "sessionAffinity" not in service["spec"]
    assert (
        deployment["spec"]["template"]["spec"]["containers"][0]["image"]
        == sibling["spec"]["template"]["spec"]["containers"][0]["image"]
    )
