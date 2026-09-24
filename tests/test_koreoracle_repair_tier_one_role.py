from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_koreoracle_repair_001.py"


def load_module():
    spec = importlib.util.spec_from_file_location("koreoracle_repair", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def approved_role(module):
    return {
        "allowedMemberTypes": ["Application"],
        "id": module.ROLE_ID,
        "isEnabled": True,
        "value": module.ROLE_VALUE,
    }


def test_assigns_read_role_only_to_approved_managed_identities(monkeypatch):
    module = load_module()
    calls = []
    monkeypatch.setattr(
        module,
        "graph_json",
        lambda method, path, body=None: calls.append((method, path, body)),
    )
    assignments = {
        principal_id: [] for _, _, principal_id in module.ROLE_CONSUMERS
    }

    role_added, assignments_added = module.ensure_entra_role(
        [approved_role(module)], assignments
    )

    assert role_added is False
    assert assignments_added == [
        module.MCP_SP_OBJECT_ID,
        module.TIER_ONE_SP_OBJECT_ID,
    ]
    posts = [call for call in calls if call[0] == "POST"]
    assert [call[2]["principalId"] for call in posts] == assignments_added
    assert all(call[2]["resourceId"] == module.API_SP_OBJECT_ID for call in posts)
    assert all(call[2]["appRoleId"] == module.ROLE_ID for call in posts)


def test_rollback_removes_only_assignments_created_by_execution(monkeypatch):
    module = load_module()
    calls = []

    def graph_json(method, path, body=None):
        calls.append((method, path, body))
        if method == "GET":
            principal_id = path.split("/")[1]
            return {
                "value": [
                    {
                        "id": f"assignment-{principal_id}",
                        "resourceId": module.API_SP_OBJECT_ID,
                        "appRoleId": module.ROLE_ID,
                    }
                ]
            }
        return None

    monkeypatch.setattr(module, "graph_json", graph_json)
    created = [module.MCP_SP_OBJECT_ID, module.TIER_ONE_SP_OBJECT_ID]

    outcomes = module.rollback_entra([approved_role(module)], False, created)

    deletes = [call for call in calls if call[0] == "DELETE"]
    assert len(deletes) == 2
    assert outcomes == [f"assignment-removed:{item}" for item in created]
    assert not any(call[0] == "PATCH" for call in calls)