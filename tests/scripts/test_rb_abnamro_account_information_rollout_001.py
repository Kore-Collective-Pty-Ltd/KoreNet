from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "rb_abnamro_account_information_rollout_001.py"
SPEC = importlib.util.spec_from_file_location(
    "rb_abnamro_account_information_rollout_001", SCRIPT
)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)

IMAGE = "korenetsacr.azurecr.io/korenet-api@sha256:" + "a" * 64
SOURCE_COMMIT = "b" * 40
CORRELATION_ID = "11111111-1111-4111-8111-111111111111"


@pytest.fixture(autouse=True)
def block_external_calls(monkeypatch):
    def unexpected_call(*args, **kwargs):
        pytest.fail("ABN rollout tests must not invoke external systems")

    monkeypatch.setattr(MODULE, "run", unexpected_call)
    monkeypatch.setattr(MODULE, "verify_direct_service", unexpected_call)
    monkeypatch.setattr(MODULE, "verify_public", unexpected_call)


def completed(args: list[str], stdout: str = "", returncode: int = 0):
    return subprocess.CompletedProcess(args, returncode, stdout, "")


def deployment(name: str, container: str, image: str) -> dict:
    return {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {
            "name": name,
            "namespace": "korenet",
            "resourceVersion": "123",
            "uid": "test-uid",
        },
        "spec": {
            "selector": {"matchLabels": {"app": name}},
            "template": {
                "metadata": {"labels": {"app": name}},
                "spec": {"containers": [{"name": container, "image": image}]},
            },
        },
        "status": {"readyReplicas": 1},
    }


def resource(kind: str, name: str) -> dict:
    return {
        "apiVersion": (
            "v1" if kind in {"ConfigMap", "Service"} else "networking.k8s.io/v1"
        ),
        "kind": kind,
        "metadata": {
            "name": name,
            "namespace": "korenet",
            "resourceVersion": "123",
            "uid": "test-uid",
        },
        "spec": {},
        "data": {} if kind == "ConfigMap" else None,
    }


@pytest.fixture
def manifest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "abnamro-credentials-page.yaml"
    path.write_text("apiVersion: v1\nkind: List\nitems: []\n", encoding="utf-8")
    monkeypatch.setattr(MODULE, "MANIFEST_PATH", path)
    ingress_path = tmp_path / "abnamro-ingress.yaml"
    ingress_path.write_text(
        "apiVersion: networking.k8s.io/v1\nkind: Ingress\n", encoding="utf-8"
    )
    monkeypatch.setattr(MODULE, "INGRESS_MANIFEST_PATH", ingress_path)
    return path


def set_environment(
    monkeypatch: pytest.MonkeyPatch,
    manifest: Path,
    *,
    execute: bool = False,
    image: str = IMAGE,
    manifest_hash: str | None = None,
) -> None:
    parameters = {
        "image": image,
        "sourceCommit": SOURCE_COMMIT,
        "manifestSha256": manifest_hash or MODULE.sha256(manifest),
        "ingressManifestSha256": MODULE.sha256(MODULE.INGRESS_MANIFEST_PATH),
        "executionIntentObject": {
            "runbookId": MODULE.RUNBOOK_ID,
            "requestedAction": MODULE.REQUESTED_ACTION,
        },
        "execute": execute,
    }
    monkeypatch.setenv("REPO_ROOT", str(ROOT))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", MODULE.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", MODULE.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", CORRELATION_ID)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))


def fake_kubernetes_run(calls: list[list[str]]):
    objects = {
        ("deployment", MODULE.API_DEPLOYMENT): deployment(
            MODULE.API_DEPLOYMENT,
            MODULE.API_CONTAINER,
            "korenetsacr.azurecr.io/korenet-api:old",
        ),
        ("configmap", MODULE.PAGE_CONFIGMAP): resource(
            "ConfigMap", MODULE.PAGE_CONFIGMAP
        ),
        ("deployment", MODULE.PAGE_DEPLOYMENT): deployment(
            MODULE.PAGE_DEPLOYMENT, "nginx", "nginx:1.27-alpine"
        ),
        ("service", MODULE.PAGE_SERVICE): resource("Service", MODULE.PAGE_SERVICE),
        ("ingress", MODULE.INGRESS): {
            "apiVersion": "networking.k8s.io/v1",
            "kind": "Ingress",
            "metadata": {
                "name": MODULE.INGRESS,
                "namespace": "korenet",
                "resourceVersion": "123",
                "uid": "test-uid",
            },
            "spec": {"rules": []},
        },
    }

    def invoke(args: list[str], timeout: int = 600):
        del timeout
        calls.append(args)
        if args[:2] == ["kubectl", "get"]:
            return completed(args, json.dumps(objects[(args[2], args[3])]))
        return completed(args, "configured")

    return invoke


def test_invalid_image_is_rejected_before_kubernetes(
    manifest: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []
    set_environment(
        monkeypatch, manifest, image="korenetsacr.azurecr.io/korenet-api:latest"
    )
    monkeypatch.setattr(MODULE, "run", fake_kubernetes_run(calls))

    assert MODULE.main() == 5
    assert calls == []


def test_manifest_hash_mismatch_is_rejected_before_kubernetes(
    manifest: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []
    set_environment(monkeypatch, manifest, manifest_hash="0" * 64)
    monkeypatch.setattr(MODULE, "run", fake_kubernetes_run(calls))

    assert MODULE.main() == 12
    assert calls == []


def test_dry_run_performs_server_validation_without_mutation(
    manifest: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []
    set_environment(monkeypatch, manifest)
    monkeypatch.setattr(MODULE, "run", fake_kubernetes_run(calls))

    assert MODULE.main() == 0
    apply_calls = [args for args in calls if args[:2] == ["kubectl", "apply"]]
    set_image_calls = [
        args for args in calls if args[:3] == ["kubectl", "set", "image"]
    ]
    assert len(apply_calls) == 1
    assert "--dry-run=server" in apply_calls[0]
    assert apply_calls[0][-4:] == [
        "-f",
        str(manifest),
        "-f",
        str(MODULE.INGRESS_MANIFEST_PATH),
    ]
    assert len(set_image_calls) == 1
    assert "--dry-run=server" in set_image_calls[0]
    assert not any(args[:3] == ["kubectl", "rollout", "status"] for args in calls)


@pytest.mark.parametrize(
    ("hash_value", "expected_code"),
    [(None, 7), ("invalid", 7), ("0" * 64, 12)],
)
def test_ingress_hash_rejected_before_kubernetes(
    manifest, monkeypatch, hash_value, expected_code
):
    set_environment(monkeypatch, manifest)
    parameters = json.loads(os.environ["KORENET_RUNBOOK_PARAMETERS"])
    if hash_value is None:
        parameters.pop("ingressManifestSha256")
    else:
        parameters["ingressManifestSha256"] = hash_value
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))

    assert MODULE.main() == expected_code


def test_missing_ingress_rejected_before_kubernetes(manifest, monkeypatch):
    set_environment(monkeypatch, manifest)
    MODULE.INGRESS_MANIFEST_PATH.unlink()

    assert MODULE.main() == 11


def test_failed_server_validation_never_mutates(manifest, monkeypatch):
    calls = []
    set_environment(monkeypatch, manifest, execute=True)
    delegate = fake_kubernetes_run(calls)

    def invoke(args, timeout=600):
        result = delegate(args, timeout)
        if args[:2] == ["kubectl", "apply"]:
            return completed(args, returncode=1)
        return result

    monkeypatch.setattr(MODULE, "run", invoke)

    assert MODULE.main() == 14
    assert all(
        "--dry-run=server" in args
        for args in calls
        if args[:2] == ["kubectl", "apply"] or args[:3] == ["kubectl", "set", "image"]
    )


def test_partial_manifest_apply_failure_restores_all_resources(manifest, monkeypatch):
    calls = []
    restored = []
    set_environment(monkeypatch, manifest, execute=True)
    delegate = fake_kubernetes_run(calls)

    def invoke(args, timeout=600):
        result = delegate(args, timeout)
        if args[:2] == ["kubectl", "apply"] and "--dry-run=server" not in args:
            if args[-1].endswith(".json"):
                restored.extend(json.loads(Path(args[-1]).read_text())["items"])
            else:
                return completed(args, returncode=1)
        return result

    monkeypatch.setattr(MODULE, "run", invoke)

    assert MODULE.main() == 15
    assert {(item["kind"], item["metadata"]["name"]) for item in restored} == {
        ("Deployment", MODULE.API_DEPLOYMENT),
        ("ConfigMap", MODULE.PAGE_CONFIGMAP),
        ("Deployment", MODULE.PAGE_DEPLOYMENT),
        ("Service", MODULE.PAGE_SERVICE),
        ("Ingress", MODULE.INGRESS),
    }
    assert all(
        "--dry-run=server" in args
        for args in calls
        if args[:3] == ["kubectl", "set", "image"]
    )
    assert sum(args[:3] == ["kubectl", "rollout", "status"] for args in calls) == 2


def test_executor_and_spec_require_both_manifest_hashes():
    import yaml

    spec = yaml.safe_load(
        (
            ROOT / "config/runbooks/RB-ABNAMRO-ACCOUNT-INFORMATION-ROLLOUT-001.yaml"
        ).read_text(encoding="utf-8")
    )
    source = (ROOT / "Tools/runbook-executor/src/index.ts").read_text(encoding="utf-8")
    registration = source.split(
        "runbookId: ABNAMRO_ACCOUNT_INFORMATION_ROLLOUT_RUNBOOK_ID,", 1
    )[1].split("\n  },", 1)[0]
    for parameter in ("manifestSha256", "ingressManifestSha256"):
        assert parameter in spec["requiredParameters"]
        assert (
            f"'{parameter}'"
            in registration.split("requiredParams:", 1)[1].split("]", 1)[0]
        )
    assert spec["contract"]["pnrPreflightRequired"] is True
    assert spec["contract"]["approvalEnvelopeRequired"] is True


@pytest.mark.parametrize(
    "missing_host", [None, "abn-amro.korenet.cloud", "abnamro.korenet.cloud"]
)
def test_ingress_verification_requires_both_hosts(monkeypatch, missing_host):
    paths = [
        "/api/v1/abnamro/iso20022",
        "/api/v1/abnamro/account-information",
        "/iso20022-credentials",
    ]
    document = {
        "spec": {
            "rules": [
                {
                    "host": host,
                    "http": {
                        "paths": [
                            {"path": path}
                            for path in paths
                            if host != missing_host
                            or path != "/api/v1/abnamro/account-information"
                        ]
                    },
                }
                for host in ("abn-amro.korenet.cloud", "abnamro.korenet.cloud")
            ]
        }
    }
    monkeypatch.setattr(MODULE, "require_resource", lambda *_args: document)
    if missing_host:
        with pytest.raises(RuntimeError, match=missing_host):
            MODULE.verify_ingress_paths()
    else:
        assert MODULE.verify_ingress_paths() == sorted(paths)


def test_public_verification_failure_restores_all_snapshots(
    manifest: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []
    set_environment(monkeypatch, manifest, execute=True)
    monkeypatch.setattr(MODULE, "run", fake_kubernetes_run(calls))
    monkeypatch.setattr(MODULE, "verify_ingress_paths", lambda: ["ok"])
    monkeypatch.setattr(MODULE, "verify_direct_service", lambda: {"health": 200})
    monkeypatch.setattr(
        MODULE,
        "verify_public",
        lambda: (_ for _ in ()).throw(RuntimeError("public marker missing")),
    )

    assert MODULE.main() == 15
    apply_calls = [args for args in calls if args[:2] == ["kubectl", "apply"]]
    assert len(apply_calls) == 3
    assert "--dry-run=server" in apply_calls[0]
    assert apply_calls[1][-4:] == [
        "-f",
        str(manifest),
        "-f",
        str(MODULE.INGRESS_MANIFEST_PATH),
    ]
    assert apply_calls[2][-1].endswith(".json")
    assert sum(args[:3] == ["kubectl", "rollout", "status"] for args in calls) == 4


def test_sanitize_resource_removes_server_fields() -> None:
    original = deployment("sample", "sample", "example.invalid/sample:1")
    sanitized = MODULE.sanitize_resource(original)

    assert "status" not in sanitized
    assert "resourceVersion" not in sanitized["metadata"]
    assert "uid" not in sanitized["metadata"]
    assert original["metadata"]["resourceVersion"] == "123"
