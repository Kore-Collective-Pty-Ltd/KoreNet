from __future__ import annotations

import importlib.util
import json
import io
import urllib.error
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "Scripts" / "rb_teams_bot_callback_ingress_repair_001.py"
SPEC = importlib.util.spec_from_file_location("teams_callback_repair", SCRIPT)
assert SPEC and SPEC.loader
RUNBOOK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNBOOK)


def ingress() -> dict:
    return {
        "metadata": {
            "name": RUNBOOK.INGRESS,
            "namespace": RUNBOOK.NAMESPACE,
            "uid": "test-ingress-uid",
            "resourceVersion": "1",
            "annotations": {
                "nginx.ingress.kubernetes.io/auth-url": "http://zero-trust/validate",
                "nginx.ingress.kubernetes.io/auth-snippet": "gate",
                "nginx.ingress.kubernetes.io/auth-response-headers": "X-Correlation-Id",
                "nginx.ingress.kubernetes.io/limit-rps": "50",
                "nginx.ingress.kubernetes.io/ssl-redirect": "true",
            },
        },
        "spec": {"rules": [{"host": RUNBOOK.HOST}], "tls": [{"hosts": [RUNBOOK.HOST], "secretName": "wildcardcloudcert"}]},
    }


def test_patch_removes_only_external_auth_annotations() -> None:
    operations = RUNBOOK.repair_patch(ingress())
    assert [item["op"] for item in operations[:3]] == ["test", "test", "test"]
    paths = {item["path"] for item in operations if item["op"] == "remove"}
    assert len(paths) == 3
    assert not any("limit-rps" in path or "ssl-redirect" in path for path in paths)
    assert all("~1" in path for path in paths)


def test_parameter_contract_is_exact_and_non_financial() -> None:
    parameters = {
        "execute": False,
        "executionIntentObject": {
            "runbookId": RUNBOOK.RUNBOOK_ID,
            "requestedAction": RUNBOOK.EXPECTED_ACTION,
            "movesMoney": False,
            "setsCustomerVisible": True,
        },
    }
    assert RUNBOOK.validate_parameters(parameters) is None
    assert "Only execute" in RUNBOOK.validate_parameters({**parameters, "extra": True})


def test_failed_postcondition_restores_exact_ingress(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = ingress()
    restores = []
    repaired = json.loads(json.dumps(original))
    repaired["spec"] = RUNBOOK.desired_spec(original)
    for key in RUNBOOK.FORBIDDEN_ANNOTATIONS:
        repaired["metadata"]["annotations"].pop(key)
    captures = iter(
        [
            (json.dumps(original), original),
            (json.dumps(repaired), repaired),
        ]
    )
    monkeypatch.setattr(RUNBOOK, "capture_ingress", lambda: next(captures))
    monkeypatch.setattr(RUNBOOK, "apply_patch", lambda operations: None)
    monkeypatch.setattr(
        RUNBOOK, "callback_reaches_application", lambda: (False, 401, "text/html")
    )
    monkeypatch.setattr(
        RUNBOOK,
        "restore_ingress",
        lambda raw: restores.append(json.loads(raw)),
    )

    assert RUNBOOK.execute_repair("2ca2a190-9059-4b75-9494-746579322789", True) == 10
    assert restores == [original]


def test_alias_plan_is_idempotent_and_does_not_expose_other_paths():
    original = ingress()
    desired = RUNBOOK.desired_spec(original)
    assert desired["rules"][-1] == RUNBOOK.REGISTERED_RULE
    assert RUNBOOK.desired_spec({**original, "spec": desired}) == desired


def test_restore_refuses_concurrent_changes(monkeypatch):
    original = ingress()
    changed = json.loads(json.dumps(original))
    changed["spec"] = RUNBOOK.desired_spec(original)
    changed["spec"]["ingressClassName"] = "changed-controller"
    monkeypatch.setattr(RUNBOOK, "capture_ingress", lambda: (json.dumps(changed), changed))
    monkeypatch.setattr(RUNBOOK, "apply_patch", lambda *args: pytest.fail("must not overwrite concurrent changes"))
    with pytest.raises(RuntimeError, match="Concurrent"):
        RUNBOOK.restore_ingress(json.dumps(original))


@pytest.mark.parametrize("status, expected", [(405, True), (401, False), (404, False), (500, False), (503, False)])
def test_callback_probe_requires_method_not_allowed_on_both_hosts(monkeypatch, status, expected):
    urls = []

    def urlopen(request, timeout):
        urls.append(request.full_url)
        assert request.get_method() == "GET"
        raise urllib.error.HTTPError(request.full_url, status, "test", {"Content-Type": "text/html"}, io.BytesIO(b"nginx"))

    monkeypatch.setattr(RUNBOOK.urllib.request, "urlopen", urlopen)
    reached, code, _ = RUNBOOK.callback_reaches_application()
    assert reached is expected
    assert code == status
    assert len(urls) == (2 if expected else 1)
    if expected:
        assert urls[-1] == "https://msteams.korenet.cloud/api/messages"


def test_successful_restore_uses_cas_and_verifies_original_spec(monkeypatch):
    original = ingress()
    repaired = json.loads(json.dumps(original))
    repaired["spec"] = RUNBOOK.desired_spec(original)
    repaired["metadata"]["resourceVersion"] = "2"
    for key in RUNBOOK.FORBIDDEN_ANNOTATIONS:
        repaired["metadata"]["annotations"].pop(key)
    captures = iter([(json.dumps(repaired), repaired), (json.dumps(original), original)])
    monkeypatch.setattr(RUNBOOK, "capture_ingress", lambda: next(captures))
    patches = []
    monkeypatch.setattr(RUNBOOK, "apply_patch", patches.append)
    RUNBOOK.restore_ingress(json.dumps(original))
    assert patches[0][1] == {"op": "test", "path": "/metadata/resourceVersion", "value": "2"}
    assert patches[0][-1]["value"] == original["spec"]


def test_executor_packaging_contract() -> None:
    index = (REPO / "Tools/runbook-executor/src/index.ts").read_text(encoding="utf-8")
    dockerfile = (REPO / "Tools/runbook-executor/Dockerfile").read_text(
        encoding="utf-8"
    )
    config = (REPO / f"config/runbooks/{RUNBOOK.RUNBOOK_ID}.yaml").read_text(
        encoding="utf-8"
    )
    assert RUNBOOK.RUNBOOK_ID in index
    assert SCRIPT.name in index
    assert SCRIPT.name in dockerfile
    assert RUNBOOK.EXPECTED_PHRASE in config


def test_registered_bot_host_has_exact_callback_route_without_fleet_auth():
    documents = yaml.safe_load_all((REPO / "k8s/production-comms-routing.yaml").read_text(encoding="utf-8"))
    callback = next(item for item in documents if item and item.get("kind") == "Ingress" and item["metadata"]["name"] == RUNBOOK.INGRESS)
    assert not RUNBOOK.FORBIDDEN_ANNOTATIONS.intersection(callback["metadata"].get("annotations", {}))
    rule = next(item for item in callback["spec"]["rules"] if item["host"] == "msteams.korenet.cloud")
    assert rule["http"]["paths"] == [{"path": "/api/messages", "pathType": "Exact", "backend": {"service": {"name": "korenet-korenet-msteams", "port": {"number": 8080}}}}]
    assert "msteams.korenet.cloud" in callback["spec"]["tls"][0]["hosts"]
