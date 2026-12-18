import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "Scripts" / "rb_admin_controlcentre_deploy_001.py"
SPEC = importlib.util.spec_from_file_location("rb_admin_controlcentre_deploy_001", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def parameters():
    return {
        "uiImage": "korenetsacr.azurecr.io/korenet/admin-controlcentre@sha256:" + "1" * 64,
        "authImage": "korenetsacr.azurecr.io/admin-portal@sha256:" + "2" * 64,
        "executionIntentObject": {"action": "portal-repair"},
    }


def test_parameters_require_fixed_immutable_repositories():
    runbook.validate_parameters(parameters())
    with pytest.raises(runbook.RunbookError, match="uiImage"):
        runbook.validate_parameters({**parameters(), "uiImage": "repo:latest"})
    with pytest.raises(runbook.RunbookError, match="authImage"):
        runbook.validate_parameters({**parameters(), "authImage": "repo:latest"})


def test_portal_rules_split_auth_and_ui_without_removing_other_hosts():
    existing = [
        {
            "host": "approvals.korenet.cloud",
            "http": {
                "paths": [
                    {
                        "path": "/",
                        "pathType": "Prefix",
                        "backend": {"service": {"name": "old", "port": {"number": 80}}},
                    }
                ]
            },
        },
        {"host": "adminportal.korenet.cloud", "http": {"paths": []}},
    ]
    result = runbook.desired_portal_rules(existing)
    assert next(item for item in result if item["host"] == "adminportal.korenet.cloud") == existing[1]
    for host in runbook.PORTAL_HOSTS:
        rule = next(item for item in result if item["host"] == host)
        paths = rule["http"]["paths"]
        assert paths[0]["path"] == "/auth"
        assert paths[0]["backend"]["service"] == {"name": "admin-portal", "port": {"number": 8080}}
        assert paths[1]["backend"]["service"] == {"name": "korenet-admin-portal", "port": {"number": 80}}


def test_superadmin_rule_targets_only_the_verified_bridge():
    rules = [
        {
            "host": "superadmin.korenet.cloud",
            "http": {
                "paths": [
                    {
                        "path": "/",
                        "backend": {"service": {"name": "old", "port": {"number": 8080}}},
                    }
                ]
            },
        }
    ]
    result = runbook.desired_superadmin_rules(rules)
    assert result[0]["http"]["paths"][0]["backend"]["service"] == {
        "name": "superadmin-dashboard-v77",
        "port": {"number": 80},
    }


def test_bridge_is_namespace_local_and_fixed():
    manifest = runbook.bridge_manifest()
    assert manifest["metadata"] == {
        "name": "superadmin-dashboard-v77",
        "namespace": "default",
        "labels": {
            "app.kubernetes.io/name": "superadmin-dashboard",
            "app.kubernetes.io/part-of": "korenet-fleet",
        },
    }
    assert manifest["spec"]["externalName"] == runbook.SUPERADMIN_EXTERNAL_NAME