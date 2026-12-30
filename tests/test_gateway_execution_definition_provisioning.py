import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[1] / "Scripts" / "provision_gateway_execution_definitions.py"
SPEC = importlib.util.spec_from_file_location("execution_provisioning", PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def fixture():
    return {
        "id": "11111111-1111-4111-8111-111111111111",
        "appId": MODULE.APP,
        "signInAudience": "AzureADMyOrg",
        "api": {"oauth2PermissionScopes": [
            {"id": "read", "value": "KoreNet.Read", "isEnabled": True},
            {"id": "write", "value": "KoreNet.Write", "isEnabled": True},
        ], "requestedAccessTokenVersion": 2, "preAuthorizedApplications": []},
        "appRoles": [],
    }


def test_plan_preserves_existing_and_creates_no_grants():
    app = fixture()
    result = MODULE.plan(app)
    assert result["grantAttempted"] is False
    assert result["patch"]["api"]["oauth2PermissionScopes"][:2] == app["api"]["oauth2PermissionScopes"]
    assert result["patch"]["api"]["oauth2PermissionScopes"][-1]["type"] == "Admin"
    assert result["patch"]["appRoles"][0]["allowedMemberTypes"] == ["Application"]
    assert MODULE.plan({**app, **result["patch"]})["patch"] == {}


def test_plan_rejects_wrong_app_and_drift():
    app = fixture()
    with pytest.raises(ValueError):
        MODULE.plan({**app, "appId": "other"})
    changed = MODULE.plan(app)["patch"]
    changed["api"]["oauth2PermissionScopes"][-1]["isEnabled"] = False
    with pytest.raises(ValueError):
        MODULE.plan({**app, **changed})
