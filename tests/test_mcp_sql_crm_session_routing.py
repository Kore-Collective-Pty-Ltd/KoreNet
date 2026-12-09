"""CRM MCP session routing contract (epic #7978: replace PostgreSQL with Azure SQL).

mcp-postgres-crm was retired in favour of mcp-sql-crm (commit c092527a8c).
CRM MCP sessions now route mcp-sql-crm Service -> mcp-sql-crm Deployment
(korenet-copilot) -> Azure SQL. These tests pin that chain so a regression to
the retired PostgreSQL path, a broken Service selector, or a re-introduced
session-affinity requirement fails in CI.
"""

from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]
NAMESPACE = "korenet-copilot"
SQL_CRM_DIR = ROOT / "deploy/k8s/mcp-sql-crm"
RETIRED_PG_CRM_DIR = ROOT / "deploy/k8s/mcp-postgres-crm"
POSTGRES_ENV_MARKERS = ("PG", "POSTGRES", "DATABASE_URL", "NPGSQL")


def _load(relative: str) -> dict:
    return yaml.safe_load((ROOT / relative).read_text(encoding="utf-8"))


def _container(deployment: dict) -> dict:
    containers = deployment["spec"]["template"]["spec"]["containers"]
    assert len(containers) == 1
    return containers[0]


def test_crm_sessions_route_through_sql_crm_service_to_sql_crm_pods():
    deployment = _load("deploy/k8s/mcp-sql-crm/deployment.yaml")
    service = _load("deploy/k8s/mcp-sql-crm/service.yaml")

    assert deployment["kind"] == "Deployment"
    assert service["kind"] == "Service"
    assert deployment["metadata"]["name"] == "mcp-sql-crm"
    assert service["metadata"]["name"] == "mcp-sql-crm"
    assert deployment["metadata"]["namespace"] == NAMESPACE
    assert service["metadata"]["namespace"] == NAMESPACE

    selector = service["spec"]["selector"]
    pod_labels = deployment["spec"]["template"]["metadata"]["labels"]
    assert selector == {"app": "mcp-sql-crm"}
    assert selector.items() <= pod_labels.items()
    assert deployment["spec"]["selector"]["matchLabels"].items() <= pod_labels.items()

    port_names = {p["name"] for p in _container(deployment)["ports"]}
    for port in service["spec"]["ports"]:
        assert port["targetPort"] in port_names


def test_sql_crm_backend_is_azure_sql_not_postgres():
    deployment = _load("deploy/k8s/mcp-sql-crm/deployment.yaml")
    sibling = _load("deploy/k8s/mcp-sql/deployment.yaml")
    container = _container(deployment)

    assert "/mcp/sql@sha256:" in container["image"]
    env = {e["name"]: e for e in container.get("env", [])}
    assert env["SQL_CONNECTION_STRING"]["valueFrom"]["secretKeyRef"] == {
        "name": "korenet-sql-connection",
        "key": "KORENET_SQL_CONNECTION_STRING",
    }
    assert env["SQL_CONNECTION_STRING"] == next(
        e for e in _container(sibling)["env"] if e["name"] == "SQL_CONNECTION_STRING"
    )
    assert not [
        name
        for name in env
        if any(name.upper().startswith(m) for m in POSTGRES_ENV_MARKERS)
    ]
    assert "postgres" not in yaml.safe_dump(deployment).lower()


def test_retired_postgres_crm_manifests_are_not_reintroduced():
    assert not RETIRED_PG_CRM_DIR.exists()
    assert SQL_CRM_DIR.is_dir()


# The sql-mcp family is deliberately stateless: two replicas, no session
# affinity. This replaces the old mcp-postgres-crm ClientIP/10800s affinity
# contract (#6897) so re-introduced affinity or replica drift fails.
def test_sql_crm_mirrors_stateless_sql_mcp_posture():
    deployment = _load("deploy/k8s/mcp-sql-crm/deployment.yaml")
    service = _load("deploy/k8s/mcp-sql-crm/service.yaml")
    sibling = _load("deploy/k8s/mcp-sql/deployment.yaml")

    assert deployment["spec"]["replicas"] == 2
    assert deployment["spec"]["replicas"] == sibling["spec"]["replicas"]
    assert "sessionAffinityConfig" not in service["spec"]
    assert "sessionAffinity" not in service["spec"]
    assert (
        deployment["spec"]["template"]["spec"]["containers"][0]["image"]
        == sibling["spec"]["template"]["spec"]["containers"][0]["image"]
    )
