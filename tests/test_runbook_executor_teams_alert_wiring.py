from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]


def test_runbook_executor_teams_webhook_is_secret_backed():
    deployment = next(
        doc
        for doc in yaml.safe_load_all(
            (ROOT / "deploy/k8s/mcp-runbook-executor/deployment.yaml").read_text(
                encoding="utf-8"
            )
        )
        if doc and doc.get("kind") == "Deployment"
    )
    container = deployment["spec"]["template"]["spec"]["containers"][0]
    env = {item["name"]: item for item in container["env"]}
    webhook = env["TEAMS_WEBHOOK_URL"]["valueFrom"]["secretKeyRef"]
    assert webhook == {
        "name": "runbook-executor-teams",
        "key": "TEAMS_WEBHOOK_URL",
    }

    providers = list(
        yaml.safe_load_all(
            (
                ROOT / "deploy/k8s/mcp-runbook-executor/secretproviderclass.yaml"
            ).read_text(encoding="utf-8")
        )
    )
    governance = next(
        item
        for item in providers
        if item["metadata"]["name"] == "runbook-executor-governance"
    )
    assert (
        "objectName: TEAMS-WEBHOOK-URL" in governance["spec"]["parameters"]["objects"]
    )
    secret = next(
        item
        for item in governance["spec"]["secretObjects"]
        if item["secretName"] == "runbook-executor-teams"
    )
    assert secret["data"] == [
        {"objectName": "TEAMS-WEBHOOK-URL", "key": "TEAMS_WEBHOOK_URL"}
    ]
