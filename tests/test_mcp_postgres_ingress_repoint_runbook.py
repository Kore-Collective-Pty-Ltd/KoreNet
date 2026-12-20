from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_mcp_postgres_ingress_repoint_001.py"
UID = "01166d80-7502-432c-aaba-99d0469dcb43"
RV = "1562280662"
CORRELATION_ID = "5d0c6f0e-7a51-4c0b-9f4e-3c7c2a0f8d11"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "mcp_postgres_ingress_repoint", SCRIPT
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ingress(backend: str = "mcp-postgres", rv: str = RV) -> dict[str, Any]:
    return {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "Ingress",
        "metadata": {
            "name": "mcp-postgres",
            "namespace": "korenet-copilot",
            "uid": UID,
            "resourceVersion": rv,
            "generation": 2,
            "labels": {"app.kubernetes.io/name": "mcp-postgres"},
            "annotations": {
                "nginx.ingress.kubernetes.io/auth-tls-verify-client": "on",
                "nginx.ingress.kubernetes.io/auth-tls-secret": "korenet-copilot/korenet-client-mtls",
                "nginx.ingress.kubernetes.io/backend-protocol": "HTTP",
            },
        },
        "spec": {
            "ingressClassName": "nginx",
            "rules": [
                {
                    "host": "mcp-postgres.korenet.cloud",
                    "http": {
                        "paths": [
                            {
                                "backend": {
                                    "service": {
                                        "name": backend,
                                        "port": {"number": 8080},
                                    }
                                },
                                "path": "/",
                                "pathType": "Prefix",
                            }
                        ]
                    },
                }
            ],
            "tls": [
                {
                    "hosts": ["mcp-postgres.korenet.cloud"],
                    "secretName": "wildcardcloudcert-fullchain",
                }
            ],
        },
        "status": {"loadBalancer": {}},
    }


SERVICE = {
    "metadata": {"name": "mcp-sql", "namespace": "korenet-copilot"},
    "spec": {"ports": [{"name": "health", "port": 8080, "targetPort": "health"}]},
}


def slices(ready: bool = True, port: int = 8080) -> dict[str, Any]:
    return {
        "items": [
            {
                "ports": [{"name": "health", "port": port, "protocol": "TCP"}],
                "endpoints": [
                    {"addresses": ["10.224.4.174"], "conditions": {"ready": ready}},
                ],
            }
        ]
    }


class FakeKubectl:
    """Stateful kubectl double; mutating verbs are recorded, never executed."""

    def __init__(
        self,
        live: dict[str, Any] | None,
        *,
        fail_patch: bool = False,
        drift_on_patch: bool = False,
        ready: bool = True,
        service: dict[str, Any] | None = SERVICE,
    ) -> None:
        self.live = copy.deepcopy(live)
        self.fail_patch = fail_patch
        self.drift_on_patch = drift_on_patch
        self.ready = ready
        self.service = service
        self.calls: list[list[str]] = []

    def __call__(self, argv, capture_output, text, timeout):  # noqa: ANN001
        assert argv[0] == "kubectl"
        args = argv[1:]
        self.calls.append(args)
        if args[0] == "get" and args[1] == "ingress":
            return self._ok(self.live)
        if args[0] == "get" and args[1] == "service":
            return self._ok(self.service)
        if args[0] == "get" and args[1].startswith("endpointslices"):
            return self._ok(slices(self.ready))
        if args[0] == "patch":
            return self._patch(args)
        raise AssertionError(f"unexpected kubectl verb {args}")

    @staticmethod
    def _ok(obj: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            [], 0, json.dumps(obj) if obj is not None else "", ""
        )

    def _patch(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        assert args[1:4] == ["ingress", "mcp-postgres", "-n"]
        assert "--type=json" in args
        ops = json.loads(args[args.index("-p") + 1])
        dry = "--dry-run=server" in args
        if self.fail_patch and not dry:
            return subprocess.CompletedProcess(
                [], 1, "", "the server rejected the patch"
            )
        candidate = copy.deepcopy(self.live)
        for op in ops:
            pointer = op["path"].lstrip("/").split("/")
            parent = candidate
            for part in pointer[:-1]:
                parent = parent[int(part)] if isinstance(parent, list) else parent[part]
            leaf = pointer[-1]
            if op["op"] == "test":
                if parent[leaf] != op["value"]:
                    return subprocess.CompletedProcess(
                        [], 1, "", "testing value failed"
                    )
            elif op["op"] == "replace":
                parent[leaf] = copy.deepcopy(op["value"])
        if not dry:
            candidate["metadata"]["resourceVersion"] = str(
                int(candidate["metadata"]["resourceVersion"]) + 1
            )
            if self.drift_on_patch and op["value"] == "mcp-sql":
                candidate["metadata"]["labels"]["unexpected"] = "drift"
            self.live = candidate
        return self._ok(candidate)

    def writes(self) -> list[list[str]]:
        return [
            c for c in self.calls if c[0] == "patch" and "--dry-run=server" not in c
        ]


def run_main(
    monkeypatch,
    module,
    fake: FakeKubectl,
    parameters: dict[str, Any],
    phrase: str | None = None,
) -> tuple[int, dict[str, Any]]:
    monkeypatch.setattr(module.subprocess, "run", fake)
    monkeypatch.setenv("KORENET_RUNBOOK_ID", module.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CORRELATION_ID", CORRELATION_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", phrase or module.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    return module.main(), {}


def intent(module) -> dict[str, Any]:
    return {
        "runbookId": module.RUNBOOK_ID,
        "requestedAction": "REPOINT_MCP_POSTGRES_INGRESS_TO_MCP_SQL",
        "movesMoney": False,
    }


def last_event(capsys) -> dict[str, Any]:
    out = capsys.readouterr().out
    return json.loads(out[out.index("{") :])


def test_dry_run_by_default_makes_no_writes(monkeypatch, capsys) -> None:
    module = load_module()
    fake = FakeKubectl(ingress())
    code, _ = run_main(
        monkeypatch, module, fake, {"executionIntentObject": intent(module)}
    )
    event = last_event(capsys)
    assert code == 0
    assert event["mode"] == "DRY_RUN"
    assert event["correlationId"] == CORRELATION_ID
    assert [c for c in fake.calls if c[0] != "get"] == []
    patch = event["plan"]["patch"]
    assert {"op": "test", "path": "/metadata/uid", "value": UID} in patch
    assert {"op": "test", "path": "/metadata/resourceVersion", "value": RV} in patch
    assert {
        "op": "test",
        "path": module.BACKEND_NAME_POINTER,
        "value": "mcp-postgres",
    } in patch
    assert patch[-1] == {
        "op": "replace",
        "path": module.BACKEND_NAME_POINTER,
        "value": "mcp-sql",
    }


def test_execute_repoints_only_backend_name(monkeypatch, capsys) -> None:
    module = load_module()
    fake = FakeKubectl(ingress())
    code, _ = run_main(
        monkeypatch,
        module,
        fake,
        {
            "executionIntentObject": intent(module),
            "execute": True,
            "expectedIngressUid": UID,
        },
    )
    event = last_event(capsys)
    assert code == 0, event
    assert event["mode"] == "EXECUTE"
    assert len(fake.writes()) == 1
    assert fake.live["spec"]["rules"][0]["http"]["paths"][0]["backend"] == {
        "service": {"name": "mcp-sql", "port": {"number": 8080}}
    }
    expected = ingress("mcp-sql")
    for obj in (expected, fake.live):
        obj["metadata"].pop("resourceVersion")
    assert fake.live == expected


def test_already_repointed_is_success_noop(monkeypatch, capsys) -> None:
    module = load_module()
    fake = FakeKubectl(ingress("mcp-sql"))
    code, _ = run_main(
        monkeypatch,
        module,
        fake,
        {"executionIntentObject": intent(module), "execute": True},
    )
    event = last_event(capsys)
    assert code == 0
    assert event["mode"] == "NO_OP"
    assert event["plan"]["alreadyRepointed"] is True
    assert [c for c in fake.calls if c[0] == "patch"] == []


@pytest.mark.parametrize(
    "mutate",
    [
        lambda i: i["spec"]["rules"][0].__setitem__("host", "evil.korenet.cloud"),
        lambda i: i["spec"].__setitem__("ingressClassName", "other"),
        lambda i: i["spec"]["rules"][0]["http"]["paths"][0]["backend"][
            "service"
        ].__setitem__("name", "other"),
        lambda i: i["spec"]["rules"][0]["http"]["paths"][0]["backend"][
            "service"
        ].__setitem__("port", {"number": 80}),
        lambda i: i["spec"]["rules"][0]["http"]["paths"].append(
            copy.deepcopy(i["spec"]["rules"][0]["http"]["paths"][0])
        ),
        lambda i: i["spec"].__setitem__(
            "tls", [{"hosts": ["mcp-postgres.korenet.cloud"], "secretName": "other"}]
        ),
        lambda i: i["metadata"]["annotations"].pop(
            "nginx.ingress.kubernetes.io/auth-tls-verify-client"
        ),
    ],
)
def test_unexpected_ingress_shape_fails_closed(monkeypatch, capsys, mutate) -> None:
    module = load_module()
    live = ingress()
    mutate(live)
    fake = FakeKubectl(live)
    code, _ = run_main(
        monkeypatch,
        module,
        fake,
        {"executionIntentObject": intent(module), "execute": True},
    )
    assert code == 10
    assert last_event(capsys)["status"] == "FAILED"
    assert [c for c in fake.calls if c[0] == "patch"] == []


def test_uid_mismatch_fails_closed(monkeypatch, capsys) -> None:
    module = load_module()
    fake = FakeKubectl(ingress())
    code, _ = run_main(
        monkeypatch,
        module,
        fake,
        {
            "executionIntentObject": intent(module),
            "execute": True,
            "expectedIngressUid": "00000000-0000-4000-8000-000000000000",
        },
    )
    assert code == 10
    assert last_event(capsys)["errorCode"] == "INGRESS_IDENTITY"
    assert [c for c in fake.calls if c[0] == "patch"] == []


def test_missing_ingress_fails_closed(monkeypatch, capsys) -> None:
    module = load_module()
    fake = FakeKubectl(None)
    code, _ = run_main(
        monkeypatch, module, fake, {"executionIntentObject": intent(module)}
    )
    assert code == 10
    assert last_event(capsys)["errorCode"] == "INGRESS_ABSENT"


@pytest.mark.parametrize("ready,service", [(False, SERVICE), (True, None)])
def test_target_service_not_ready_fails_closed(
    monkeypatch, capsys, ready, service
) -> None:
    module = load_module()
    fake = FakeKubectl(ingress(), ready=ready, service=service)
    code, _ = run_main(
        monkeypatch,
        module,
        fake,
        {"executionIntentObject": intent(module), "execute": True},
    )
    assert code == 10
    assert last_event(capsys)["status"] == "FAILED"
    assert [c for c in fake.calls if c[0] == "patch"] == []


@pytest.mark.parametrize(
    "parameters,phrase",
    [
        ({}, None),
        (
            {
                "executionIntentObject": {
                    "runbookId": "RB-MCP-POSTGRES-INGRESS-REPOINT-001",
                    "requestedAction": "OTHER",
                    "movesMoney": False,
                }
            },
            None,
        ),
        (
            {
                "executionIntentObject": {
                    "runbookId": "RB-MCP-POSTGRES-INGRESS-REPOINT-001",
                    "requestedAction": "REPOINT_MCP_POSTGRES_INGRESS_TO_MCP_SQL",
                    "movesMoney": True,
                }
            },
            None,
        ),
        (None, "CONFIRM RUNBOOK EXECUTION: RB-OTHER-001"),
    ],
)
def test_gates_refuse_before_any_kubectl_call(
    monkeypatch, capsys, parameters, phrase
) -> None:
    module = load_module()
    fake = FakeKubectl(ingress())
    params = (
        parameters
        if parameters is not None
        else {"executionIntentObject": intent(module)}
    )
    code, _ = run_main(monkeypatch, module, fake, params, phrase)
    assert code == 10
    assert fake.calls == []


def test_patch_failure_reports_without_change(monkeypatch, capsys) -> None:
    module = load_module()
    fake = FakeKubectl(ingress(), fail_patch=True)
    code, _ = run_main(
        monkeypatch,
        module,
        fake,
        {"executionIntentObject": intent(module), "execute": True},
    )
    event = last_event(capsys)
    assert code == 10
    assert event["patchIssued"] is True
    assert event["rollbackSucceeded"] is True  # read-back proves backend never moved
    assert (
        fake.live["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"]["name"]
        == "mcp-postgres"
    )


def test_drift_after_patch_rolls_back_captured_backend(monkeypatch, capsys) -> None:
    module = load_module()
    fake = FakeKubectl(ingress(), drift_on_patch=True)
    code, _ = run_main(
        monkeypatch,
        module,
        fake,
        {"executionIntentObject": intent(module), "execute": True},
    )
    event = last_event(capsys)
    assert code == 10
    assert event["errorCode"] == "UNEXPECTED_DRIFT"
    assert event["rollbackSucceeded"] is True
    assert fake.live["spec"]["rules"][0]["http"]["paths"][0]["backend"] == {
        "service": {"name": "mcp-postgres", "port": {"number": 8080}}
    }
    rollback_ops = json.loads(fake.writes()[-1][fake.writes()[-1].index("-p") + 1])
    assert {
        "op": "test",
        "path": module.BACKEND_NAME_POINTER,
        "value": "mcp-sql",
    } in rollback_ops


def test_stale_resource_version_is_rejected_by_test_op(monkeypatch, capsys) -> None:
    module = load_module()
    fake = FakeKubectl(ingress())
    original_patch = fake._patch

    def racing_patch(args):  # concurrent writer bumps resourceVersion before our patch
        fake.live["metadata"]["resourceVersion"] = "9999999999"
        return original_patch(args)

    fake._patch = racing_patch  # type: ignore[method-assign]
    code, _ = run_main(
        monkeypatch,
        module,
        fake,
        {"executionIntentObject": intent(module), "execute": True},
    )
    assert code == 10
    assert (
        fake.live["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"]["name"]
        == "mcp-postgres"
    )
