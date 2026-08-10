from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).parents[1] / "Scripts" / "rb_approvals_portal_auth_repair_001.py"
)
SPEC = importlib.util.spec_from_file_location(
    "rb_approvals_portal_auth_repair_001", SCRIPT
)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def test_updated_web_is_additive_and_idempotent():
    before = {
        "id": "object-id",
        "appId": runbook.APP_ID,
        "web": {
            "homePageUrl": "https://auth.korenet.cloud",
            "redirectUris": ["https://crm.korenet.cloud/auth/callback"],
        },
    }
    updated = runbook.updated_web(before)
    assert updated["homePageUrl"] == before["web"]["homePageUrl"]
    assert updated["redirectUris"] == [
        "https://crm.korenet.cloud/auth/callback",
        runbook.CALLBACK,
    ]
    assert runbook.updated_web({**before, "web": updated}) == updated


def test_ingress_backend_finds_only_fixed_host_root():
    document = {
        "spec": {
            "rules": [
                {"host": "other.korenet.cloud", "http": {"paths": []}},
                {
                    "host": runbook.HOST,
                    "http": {
                        "paths": [
                            {
                                "path": "/",
                                "backend": {
                                    "service": {
                                        "name": "korenet-admin-portal",
                                        "port": {"number": 80},
                                    }
                                },
                            }
                        ]
                    },
                },
            ]
        }
    }
    assert runbook.ingress_backend(document) == ("korenet-admin-portal", 80, 1, 0)


def test_validate_parameters_requires_execution_intent():
    runbook.validate_parameters(
        {"executionIntentObject": {"action": "repair-approvals-auth"}}
    )
    with pytest.raises(runbook.RunbookError, match="executionIntentObject"):
        runbook.validate_parameters({})


def test_direct_invocation_is_rejected(monkeypatch):
    monkeypatch.delenv("KORENET_RUNBOOK_ID", raising=False)
    monkeypatch.delenv("KORENET_CONFIRMATION_PHRASE", raising=False)
    with pytest.raises(runbook.RunbookError, match="KORENET_RUNBOOK_ID"):
        runbook.main()


def _application(redirect_uris=None):
    return {
        "id": "object-id",
        "appId": runbook.APP_ID,
        "web": {"redirectUris": list(redirect_uris or [])},
    }


def _ingress(backend):
    return {
        "spec": {
            "rules": [
                {
                    "host": runbook.HOST,
                    "http": {
                        "paths": [
                            {
                                "path": "/",
                                "backend": {
                                    "service": {
                                        "name": backend[0],
                                        "port": {"number": backend[1]},
                                    }
                                },
                            }
                        ]
                    },
                }
            ]
        }
    }


def test_ingress_failure_after_graph_write_restores_graph(monkeypatch):
    graph_state = _application()
    graph_writes = []
    monkeypatch.setattr(runbook, "graph_token", lambda: "token")
    monkeypatch.setattr(runbook, "get_application", lambda _token: graph_state)
    monkeypatch.setattr(
        runbook, "get_ingress", lambda: _ingress(runbook.PREVIOUS_BACKEND)
    )
    monkeypatch.setattr(
        runbook, "verify_target_endpoints", lambda: {"readyAddressCount": 2}
    )

    def patch_web(_object_id, web, _token):
        graph_state["web"] = web
        graph_writes.append(list(web["redirectUris"]))

    monkeypatch.setattr(runbook, "patch_web", patch_web)
    monkeypatch.setattr(
        runbook,
        "patch_ingress",
        lambda _current, _target: (_ for _ in ()).throw(
            runbook.RunbookError("ingress failed")
        ),
    )

    with pytest.raises(runbook.RunbookError, match=r"rollback errors=\[\]"):
        runbook.repair({"executionIntentObject": {"action": "repair"}, "execute": True})
    assert graph_writes == [[runbook.CALLBACK], []]
    assert graph_state["web"]["redirectUris"] == []


def test_public_failure_after_both_writes_restores_ingress_and_graph(monkeypatch):
    graph_state = _application()
    backend_state = [runbook.PREVIOUS_BACKEND]
    monkeypatch.setattr(runbook, "graph_token", lambda: "token")
    monkeypatch.setattr(runbook, "get_application", lambda _token: graph_state)
    monkeypatch.setattr(runbook, "get_ingress", lambda: _ingress(backend_state[0]))
    monkeypatch.setattr(
        runbook, "verify_target_endpoints", lambda: {"readyAddressCount": 2}
    )
    monkeypatch.setattr(
        runbook,
        "patch_web",
        lambda _object_id, web, _token: graph_state.update({"web": web}),
    )
    monkeypatch.setattr(
        runbook,
        "patch_ingress",
        lambda _current, target: backend_state.__setitem__(0, target),
    )
    monkeypatch.setattr(
        runbook,
        "verify_public",
        lambda: (_ for _ in ()).throw(runbook.RunbookError("public failed")),
    )

    with pytest.raises(runbook.RunbookError, match=r"rollback errors=\[\]"):
        runbook.repair({"executionIntentObject": {"action": "repair"}, "execute": True})
    assert backend_state[0] == runbook.PREVIOUS_BACKEND
    assert graph_state["web"]["redirectUris"] == []


def test_silent_graph_write_failure_is_detected_and_ingress_is_restored(monkeypatch):
    graph_state = _application()
    backend_state = [runbook.PREVIOUS_BACKEND]
    public_called = []
    monkeypatch.setattr(runbook, "graph_token", lambda: "token")
    monkeypatch.setattr(runbook, "get_application", lambda _token: graph_state)
    monkeypatch.setattr(runbook, "get_ingress", lambda: _ingress(backend_state[0]))
    monkeypatch.setattr(
        runbook, "verify_target_endpoints", lambda: {"readyAddressCount": 2}
    )
    monkeypatch.setattr(runbook, "patch_web", lambda *_args: None)
    monkeypatch.setattr(
        runbook,
        "patch_ingress",
        lambda _current, target: backend_state.__setitem__(0, target),
    )
    monkeypatch.setattr(runbook, "verify_public", lambda: public_called.append(True))

    with pytest.raises(runbook.RunbookError, match=r"rollback errors=\[\]"):
        runbook.repair({"executionIntentObject": {"action": "repair"}, "execute": True})
    assert backend_state[0] == runbook.PREVIOUS_BACKEND
    assert public_called == []
