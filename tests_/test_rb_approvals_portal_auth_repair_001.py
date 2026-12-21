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

VALID_IMAGE = "korenetsacr.azurecr.io/admin-portal@sha256:" + "a" * 64


def _parameters(*, execute: bool = False):
    return {
        "adminPortalImage": VALID_IMAGE,
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": "REPAIR_APPROVALS_M365_LOOP",
            "verificationOnly": False,
        },
        "execute": execute,
    }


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
    runbook.validate_parameters(_parameters())
    with pytest.raises(runbook.RunbookError, match="immutable"):
        runbook.validate_parameters({**_parameters(), "adminPortalImage": "latest"})
    with pytest.raises(runbook.RunbookError, match="executionIntentObject"):
        runbook.validate_parameters(
            {"adminPortalImage": VALID_IMAGE, "executionIntentObject": {}}
        )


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


def _duplicate_ingress(namespace, name):
    return {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "Ingress",
        "metadata": {"namespace": namespace, "name": name},
        "spec": {
            "rules": [{"host": runbook.HOST}, {"host": "admin.korenet.cloud"}],
            "tls": [{"hosts": [runbook.HOST, "admin.korenet.cloud"]}],
        },
    }


def _mock_new_surfaces(monkeypatch):
    snapshots = {
        (namespace, name): _duplicate_ingress(namespace, name)
        for namespace, name in runbook.DUPLICATE_INGRESSES
    }
    image_changes = []
    monkeypatch.setattr(runbook, "current_image", lambda: "admin-portal:old")
    monkeypatch.setattr(runbook, "set_image", image_changes.append)
    monkeypatch.setattr(
        runbook,
        "kube_json",
        lambda namespace, _kind, name: snapshots[(namespace, name)],
    )
    monkeypatch.setattr(runbook, "replace_ingress", lambda _snapshot: None)
    return image_changes


def test_duplicate_ingress_removal_preserves_other_hosts():
    snapshot = _duplicate_ingress("korenet", "admin-portal")
    desired = runbook.without_approvals_host(snapshot)

    assert [rule["host"] for rule in desired["spec"]["rules"]] == [
        "admin.korenet.cloud"
    ]
    assert desired["spec"]["tls"][0]["hosts"] == ["admin.korenet.cloud"]
    assert snapshot["spec"]["rules"][0]["host"] == runbook.HOST


def test_partial_duplicate_failure_restores_completed_change(monkeypatch):
    graph_state = _application([runbook.CALLBACK])
    backend_state = [runbook.TARGET_BACKEND]
    snapshots = {
        (namespace, name): _duplicate_ingress(namespace, name)
        for namespace, name in runbook.DUPLICATE_INGRESSES
    }
    replacements = []

    monkeypatch.setattr(runbook, "graph_token", lambda: "token")
    monkeypatch.setattr(runbook, "get_application", lambda _token: graph_state)
    monkeypatch.setattr(runbook, "get_ingress", lambda: _ingress(backend_state[0]))
    monkeypatch.setattr(runbook, "current_image", lambda: "admin-portal:old")
    monkeypatch.setattr(runbook, "set_image", lambda _image: None)
    monkeypatch.setattr(
        runbook, "verify_target_endpoints", lambda: {"readyAddressCount": 2}
    )
    monkeypatch.setattr(
        runbook,
        "kube_json",
        lambda namespace, _kind, name: snapshots[(namespace, name)],
    )

    def replace(snapshot):
        replacements.append(snapshot)
        if len(replacements) == 2:
            raise runbook.RunbookError("second duplicate failed")

    monkeypatch.setattr(runbook, "replace_ingress", replace)

    with pytest.raises(runbook.RunbookError, match=r"rollback errors=\[\]"):
        runbook.repair(_parameters(execute=True))

    assert replacements[0]["spec"]["rules"] == [{"host": "admin.korenet.cloud"}]
    assert replacements[-1] == snapshots[runbook.DUPLICATE_INGRESSES[0]]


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
    image_changes = _mock_new_surfaces(monkeypatch)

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
        runbook.repair(_parameters(execute=True))
    assert graph_writes == [[runbook.CALLBACK], []]
    assert graph_state["web"]["redirectUris"] == []
    assert image_changes == [VALID_IMAGE, "admin-portal:old"]


def test_public_failure_after_both_writes_restores_ingress_and_graph(monkeypatch):
    graph_state = _application()
    backend_state = [runbook.PREVIOUS_BACKEND]
    monkeypatch.setattr(runbook, "graph_token", lambda: "token")
    monkeypatch.setattr(runbook, "get_application", lambda _token: graph_state)
    monkeypatch.setattr(runbook, "get_ingress", lambda: _ingress(backend_state[0]))
    monkeypatch.setattr(
        runbook, "verify_target_endpoints", lambda: {"readyAddressCount": 2}
    )
    image_changes = _mock_new_surfaces(monkeypatch)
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
        runbook.repair(_parameters(execute=True))
    assert backend_state[0] == runbook.PREVIOUS_BACKEND
    assert graph_state["web"]["redirectUris"] == []
    assert image_changes == [VALID_IMAGE, "admin-portal:old"]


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
    image_changes = _mock_new_surfaces(monkeypatch)
    monkeypatch.setattr(runbook, "patch_web", lambda *_args: None)
    monkeypatch.setattr(
        runbook,
        "patch_ingress",
        lambda _current, target: backend_state.__setitem__(0, target),
    )
    monkeypatch.setattr(runbook, "verify_public", lambda: public_called.append(True))

    with pytest.raises(runbook.RunbookError, match=r"rollback errors=\[\]"):
        runbook.repair(_parameters(execute=True))
    assert backend_state[0] == runbook.PREVIOUS_BACKEND
    assert public_called == []
    assert image_changes == [VALID_IMAGE, "admin-portal:old"]
