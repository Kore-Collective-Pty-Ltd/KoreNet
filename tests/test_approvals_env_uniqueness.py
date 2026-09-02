import subprocess
from pathlib import Path

import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
CHART = REPO_ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "approvals"


def test_rendered_approvals_environment_names_are_unique():
    result = subprocess.run(
        [
            "helm",
            "template",
            "korenet-akskoreneet",
            str(CHART),
            "--set",
            "global.workloadIdentity.clientId=test-render-client-id",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    deployment = next(
        document
        for document in yaml.safe_load_all(result.stdout)
        if document and document.get("kind") == "Deployment"
    )
    environment = deployment["spec"]["template"]["spec"]["containers"][0]["env"]
    names = [item["name"] for item in environment]

    assert len(names) == len(set(names))
    redis = {
        item["name"]: item["valueFrom"]["secretKeyRef"]["key"]
        for item in environment
        if item["name"] in {
            "REDIS_CONNECTION_STRING",
            "ConnectionStrings__Redis",
            "Redis__ConnectionString",
        }
    }
    assert redis == {
        "REDIS_CONNECTION_STRING": "REDIS_CONNECTION_STRING",
        "ConnectionStrings__Redis": "REDIS_CONNECTION_STRING",
        "Redis__ConnectionString": "REDIS_CONNECTION_STRING",
    }