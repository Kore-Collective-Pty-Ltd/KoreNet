import subprocess
import json
from pathlib import Path

import pytest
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


@pytest.mark.parametrize("name", [
    "REDIS_CONNECTION_STRING", "redis_connection_string", "ConnectionStrings__Redis",
    "CONNECTIONSTRINGS__REDIS", "ConnectionStrings:Redis", "Redis__ConnectionString",
    "REDIS:CONNECTIONSTRING",
])
def test_api_rejects_overrides_of_managed_redis_aliases(name):
    result = subprocess.run(
        ["helm", "template", "korenet", str(CHART.parent / "korenet-api"),
         "--set", "global.workloadIdentity.clientId=test-render-client-id",
         "--set-json", "env=" + json.dumps([{"name": name, "value": "test-only-conflict"}])],
        capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "Redis configuration aliases are managed by the korenet-api template" in result.stderr


def test_api_renders_one_reference_for_each_managed_redis_alias():
    result = subprocess.run(
        ["helm", "template", "korenet", str(CHART.parent / "korenet-api"),
         "--set", "global.workloadIdentity.clientId=test-render-client-id"],
        check=True, capture_output=True, text=True,
    )
    deployment = next(document for document in yaml.safe_load_all(result.stdout)
                      if document and document.get("kind") == "Deployment")
    environment = deployment["spec"]["template"]["spec"]["containers"][0]["env"]
    expected = {"redis_connection_string", "connectionstrings:redis", "redis:connectionstring"}
    aliases = [item for item in environment if item["name"].replace("__", ":").lower() in expected]
    assert len(aliases) == 3
    assert {item["name"].replace("__", ":").lower() for item in aliases} == expected
    assert all(item["valueFrom"]["secretKeyRef"]["name"] == "korenet-secrets" and
               item["valueFrom"]["secretKeyRef"]["key"] == "REDIS_CONNECTION_STRING" for item in aliases)