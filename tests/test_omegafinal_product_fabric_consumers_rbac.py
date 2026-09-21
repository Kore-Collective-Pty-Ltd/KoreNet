from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RBAC = (
    ROOT
    / "deploy"
    / "k8s"
    / "mcp-runbook-executor"
    / "rbac-omegafinal-product-fabric-consumers.yaml"
)


def test_consumer_wiring_rbac_is_exact_name_and_non_financial() -> None:
    documents = list(yaml.safe_load_all(RBAC.read_text(encoding="utf-8")))
    role = next(item for item in documents if item["kind"] == "Role")
    binding = next(item for item in documents if item["kind"] == "RoleBinding")
    rules = role["rules"]

    deployments = next(rule for rule in rules if rule["resources"] == ["deployments"])
    statefulsets = next(rule for rule in rules if rule["resources"] == ["statefulsets"])
    configmaps = next(rule for rule in rules if rule["resources"] == ["configmaps"])
    assert set(deployments["resourceNames"]) == {"crm-portal", "koretradex-platform"}
    assert statefulsets["resourceNames"] == ["ncd-portal"]
    assert configmaps["resourceNames"] == ["omegafinal-product-fabric-v1"]
    assert set(deployments["verbs"]) == {"get", "patch", "watch"}
    assert set(statefulsets["verbs"]) == {"get", "patch", "watch"}
    assert configmaps["verbs"] == ["get"]
    assert all(
        "secrets" not in rule["resources"] and "jobs" not in rule["resources"]
        for rule in rules
    )
    assert binding["subjects"] == [
        {
            "kind": "ServiceAccount",
            "name": "mcp-runbook-executor-sa",
            "namespace": "korenet-copilot",
        }
    ]
