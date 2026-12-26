from __future__ import annotations

import importlib.util
import io
import json
import shutil
import subprocess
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
        "spec": {
            "rules": [{"host": RUNBOOK.HOST}],
            "tls": [{"hosts": [RUNBOOK.HOST], "secretName": "wildcardcloudcert"}],
        },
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
    monkeypatch.setattr(
        RUNBOOK, "capture_ingress", lambda: (json.dumps(changed), changed)
    )
    monkeypatch.setattr(
        RUNBOOK,
        "apply_patch",
        lambda *args: pytest.fail("must not overwrite concurrent changes"),
    )
    with pytest.raises(RuntimeError, match="Concurrent"):
        RUNBOOK.restore_ingress(json.dumps(original))


@pytest.mark.parametrize(
    "status, expected",
    [(405, True), (401, False), (404, False), (500, False), (503, False)],
)
def test_callback_probe_requires_method_not_allowed_on_both_hosts(
    monkeypatch, status, expected
):
    urls = []

    def urlopen(request, timeout):
        urls.append(request.full_url)
        code = status if request.get_method() == "GET" else 400
        raise urllib.error.HTTPError(
            request.full_url,
            code,
            "test",
            {"Content-Type": "text/html"},
            io.BytesIO(b"nginx"),
        )

    class Opener:
        open = staticmethod(urlopen)

    monkeypatch.setattr(RUNBOOK.urllib.request, "build_opener", lambda *args: Opener())
    reached, code, _ = RUNBOOK.callback_reaches_application()
    assert reached is expected
    assert code == (400 if expected else status)
    assert len(urls) == (4 if expected else 1)
    if expected:
        assert urls[-1] == "https://msteams.korenet.cloud/api/messages"


@pytest.mark.parametrize(
    "post_status,expected",
    [
        (400, True),
        (401, True),
        (403, True),
        (200, False),
        (404, False),
        (500, False),
        (503, False),
    ],
)
def test_post_probe_requires_invalid_activity_rejection_not_success(
    monkeypatch, post_status, expected
):
    def open_request(request, timeout):
        if request.get_method() == "POST":
            assert request.data == b"{}"
            code = post_status
        else:
            code = 405
        raise urllib.error.HTTPError(
            request.full_url,
            code,
            "fixture",
            {"Content-Type": "application/json"},
            io.BytesIO(b""),
        )

    class Opener:
        open = staticmethod(open_request)

    monkeypatch.setattr(RUNBOOK.urllib.request, "build_opener", lambda *args: Opener())
    assert RUNBOOK.callback_reaches_application()[0] is expected


def test_callback_redirect_is_not_accepted_as_the_target_route():
    with pytest.raises(RuntimeError, match="redirected"):
        RUNBOOK.RejectCallbackRedirect().redirect_request(
            None, None, 302, "redirect", {}, "https://different.example/api/messages"
        )


def test_bridge_patches_only_bind_existing_non_secret_application_settings():
    patches = list(
        yaml.safe_load_all(
            (REPO / "k8s" / "production-teams-approval-bridge.patches.yaml").read_text()
        )
    )
    assert [(p["metadata"]["namespace"], p["metadata"]["name"]) for p in patches] == [
        ("default", "korenet-korenet-msteams"),
        ("korenet", "korenet-akskoreneet-teams-teams-integration"),
    ]
    settings = []
    for patch in patches:
        assert set(patch["spec"]) == {"template"}
        assert set(patch["spec"]["template"]) == {"spec"}
        assert set(patch["spec"]["template"]["spec"]) == {"containers"}
        containers = patch["spec"]["template"]["spec"]["containers"]
        assert len(containers) == 1
        assert set(containers[0]) == {"name", "env"}
        assert all(set(entry) == {"name", "value"} for entry in containers[0]["env"])
        settings.append(
            {entry["name"]: entry["value"] for entry in containers[0]["env"]}
        )
    assert settings == [
        {
            "Teams__ApprovalBridge__TenantId": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
            "Teams__ApprovalBridge__OAuthConnectionName": "TeamsApprovalBridge",
            "Teams__ApprovalBridge__Endpoint": "https://teams.korenet.cloud/api/teams/approval-bridge/invoke",
            "Teams__Release777__TenantId": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
            "Teams__Release777__OAuthConnectionName": "TeamsApprovalBridge",
            "Teams__Release777__Endpoint": "https://api.korenet.cloud/api/korenet/orchestrator/release777/invoke",
        },
        {
            "Teams__ApprovalBridge__TenantId": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
            "Teams__ApprovalBridge__Audience": "ec240c51-f030-4c33-8691-55d7a9dffb0b",
            "Teams__ApprovalBridge__Scope": "ApprovalDecision.Execute",
            "KORENET_ENTRA_AUDIENCE": (
                "f6a77858-9d43-4d13-9978-722eefd7558f,"
                "ec240c51-f030-4c33-8691-55d7a9dffb0b"
            ),
            "Teams__ApprovalBridge__ApexDecisionEndpoint": (
                "http://apex-elite-console.default.svc.cluster.local:8080"
                "/api/apex-elite/teams-cards/respond"
            ),
            "Teams__ApprovalBridge__GroupObjectIds__"
            "5b6d99f2-64a9-42d9-9497-000c4323a331": "Treasury Exec Approvers",
            "Teams__ApprovalBridge__GroupObjectIds__"
            "2d629736-92ef-44af-be61-aaa9749f28f3": "Compliance Exec Approvers",
        },
    ]
    assert not any("REPLACE_WITH" in name for s in settings for name in s)


@pytest.mark.skipif(shutil.which("helm") is None, reason="Helm CLI is not installed")
@pytest.mark.parametrize(
    "chart,index", [("korenet-msteams", 0), ("teams-integration", 1)]
)
def test_canonical_helm_bridge_matches_targeted_live_patch(chart, index):
    chart_path = (
        REPO / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / chart
    )
    result = subprocess.run(
        [
            "helm",
            "template",
            "approval-test",
            str(chart_path),
            "--show-only",
            "templates/deployment.yaml",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    deployment = yaml.safe_load(result.stdout)
    actual = {
        entry["name"]: entry["value"]
        for entry in deployment["spec"]["template"]["spec"]["containers"][0]["env"]
        if entry["name"].startswith("Teams__ApprovalBridge__") and "value" in entry
    }
    patches = list(
        yaml.safe_load_all(
            (REPO / "k8s" / "production-teams-approval-bridge.patches.yaml").read_text()
        )
    )
    expected = {
        entry["name"]: entry["value"]
        for entry in patches[index]["spec"]["template"]["spec"]["containers"][0]["env"]
        if entry["name"].startswith("Teams__ApprovalBridge__")
    }
    assert actual == expected

    invalid = subprocess.run(
        [
            "helm",
            "template",
            "approval-test",
            str(chart_path),
            "--show-only",
            "templates/deployment.yaml",
            "--set",
            "approvalBridge.tenantId=",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert invalid.returncode != 0
    assert "approvalBridge.tenantId is required" in invalid.stderr


def test_successful_restore_uses_cas_and_verifies_original_spec(monkeypatch):
    original = ingress()
    repaired = json.loads(json.dumps(original))
    repaired["spec"] = RUNBOOK.desired_spec(original)
    repaired["metadata"]["resourceVersion"] = "2"
    for key in RUNBOOK.FORBIDDEN_ANNOTATIONS:
        repaired["metadata"]["annotations"].pop(key)
    captures = iter(
        [(json.dumps(repaired), repaired), (json.dumps(original), original)]
    )
    monkeypatch.setattr(RUNBOOK, "capture_ingress", lambda: next(captures))
    patches = []
    monkeypatch.setattr(RUNBOOK, "apply_patch", patches.append)
    RUNBOOK.restore_ingress(json.dumps(original))
    assert patches[0][1] == {
        "op": "test",
        "path": "/metadata/resourceVersion",
        "value": "2",
    }
    assert patches[0][-1]["value"] == original["spec"]


def test_executor_packaging_contract() -> None:
    index = (REPO / "Tools/runbook-executor/src/index.ts").read_text(encoding="utf-8")
    payload_manifest = (
        REPO / "Tools/runbook-executor/runtime-payload-manifest.txt"
    ).read_text(encoding="utf-8")
    config = (REPO / f"config/runbooks/{RUNBOOK.RUNBOOK_ID}.yaml").read_text(
        encoding="utf-8"
    )
    assert RUNBOOK.RUNBOOK_ID in index
    assert SCRIPT.name in index
    payload_script = f"Scripts/{SCRIPT.name}"
    assert f"{payload_script}|{payload_script}" in payload_manifest.splitlines()
    assert RUNBOOK.EXPECTED_PHRASE in config


def test_registered_bot_host_has_exact_callback_route_without_fleet_auth():
    documents = yaml.safe_load_all(
        (REPO / "k8s/production-comms-routing.yaml").read_text(encoding="utf-8")
    )
    callback = next(
        item
        for item in documents
        if item
        and item.get("kind") == "Ingress"
        and item["metadata"]["name"] == RUNBOOK.INGRESS
    )
    assert not RUNBOOK.FORBIDDEN_ANNOTATIONS.intersection(
        callback["metadata"].get("annotations", {})
    )
    rule = next(
        item
        for item in callback["spec"]["rules"]
        if item["host"] == "msteams.korenet.cloud"
    )
    assert rule["http"]["paths"] == [
        {
            "path": "/api/messages",
            "pathType": "Exact",
            "backend": {
                "service": {"name": "korenet-korenet-msteams", "port": {"number": 8080}}
            },
        }
    ]
    assert "msteams.korenet.cloud" in callback["spec"]["tls"][0]["hosts"]
