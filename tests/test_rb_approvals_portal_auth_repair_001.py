from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "Scripts" / "rb_approvals_portal_auth_repair_001.py"
SPEC = importlib.util.spec_from_file_location("rb_approvals_portal_auth_repair_001", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def test_updated_web_is_additive_and_idempotent():
    before = {
        "id": "object-id",
        "appId": runbook.APP_ID,
        "web": {"homePageUrl": "https://auth.korenet.cloud", "redirectUris": ["https://crm.korenet.cloud/auth/callback"]},
    }
    updated = runbook.updated_web(before)
    assert updated["homePageUrl"] == before["web"]["homePageUrl"]
    assert updated["redirectUris"] == ["https://crm.korenet.cloud/auth/callback", runbook.CALLBACK]
    assert runbook.updated_web({**before, "web": updated}) == updated


def test_ingress_backend_finds_only_fixed_host_root():
    document = {
        "spec": {
            "rules": [
                {"host": "other.korenet.cloud", "http": {"paths": []}},
                {"host": runbook.HOST, "http": {"paths": [{"path": "/", "backend": {"service": {"name": "korenet-admin-portal", "port": {"number": 80}}}}]}},
            ]
        }
    }
    assert runbook.ingress_backend(document) == ("korenet-admin-portal", 80, 1, 0)


def test_validate_parameters_requires_execution_intent():
    runbook.validate_parameters({"executionIntentObject": {"action": "repair-approvals-auth"}})
    with pytest.raises(runbook.RunbookError, match="executionIntentObject"):
        runbook.validate_parameters({})


def test_direct_invocation_is_rejected(monkeypatch):
    monkeypatch.delenv("KORENET_RUNBOOK_ID", raising=False)
    monkeypatch.delenv("KORENET_CONFIRMATION_PHRASE", raising=False)
    with pytest.raises(runbook.RunbookError, match="KORENET_RUNBOOK_ID"):
        runbook.main()
