from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_verify_ingress_duplicate_cleanup_001.py"


def load_module():
    spec = importlib.util.spec_from_file_location("verify_ingress_cleanup", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ingress(name: str) -> dict:
    module = load_module()
    return {
        "metadata": {"name": name, "namespace": module.NAMESPACE},
        "spec": {
            "rules": [
                {
                    "host": module.HOST,
                    "http": {
                        "paths": [
                            {
                                "path": "/",
                                "backend": {
                                    "service": {
                                        "name": module.SERVICE,
                                        "port": {"number": module.SERVICE_PORT},
                                    }
                                },
                            }
                        ]
                    },
                }
            ]
        },
    }


def application(*, tracks_stale: bool = False) -> dict:
    module = load_module()
    resources = []
    if tracks_stale:
        resources.append(
            {
                "kind": "Ingress",
                "namespace": module.NAMESPACE,
                "name": module.STALE_INGRESS,
            }
        )
    revision = "a" * 40
    return {
        "spec": {"source": {"targetRevision": revision}},
        "status": {"sync": {"revision": revision}, "resources": resources},
    }


def resources(module, *, tracks_stale: bool = False) -> dict:
    return {
        ("ingress", module.NAMESPACE, module.STALE_INGRESS): ingress(
            module.STALE_INGRESS
        ),
        ("ingress", module.NAMESPACE, module.CANONICAL_INGRESS): ingress(
            module.CANONICAL_INGRESS
        ),
        (
            "application.argoproj.io",
            module.ARGO_NAMESPACE,
            module.ARGO_APPLICATION,
        ): application(tracks_stale=tracks_stale),
    }


def test_ready_pod_count_uses_fixed_selector(monkeypatch) -> None:
    module = load_module()
    commands = []

    def fake_run(args, **_kwargs):
        commands.append(args)
        return module.subprocess.CompletedProcess(
            args,
            0,
            '{"items":[{"status":{"phase":"Running","conditions":'
            '[{"type":"Ready","status":"True"}]}},{"status":{"phase":'
            '"Pending","conditions":[{"type":"Ready","status":"False"}]}}]}',
            "",
        )

    monkeypatch.setattr(module, "run", fake_run)

    assert module.ready_pod_count() == 1
    assert commands == [
        [
            "get",
            "pod",
            "-n",
            module.NAMESPACE,
            "-l",
            module.POD_SELECTOR,
            "-o",
            "json",
        ]
    ]


def test_preflight_accepts_exact_healthy_owner_set(monkeypatch) -> None:
    module = load_module()
    documents = resources(module)
    monkeypatch.setattr(
        module,
        "get_resource",
        lambda kind, namespace, name: documents.get((kind, namespace, name)),
    )
    monkeypatch.setattr(module, "ready_pod_count", lambda: 1)
    monkeypatch.setattr(module, "public_status", lambda: 200)
    monkeypatch.setattr(
        module,
        "root_owners",
        lambda: [
            f"{module.NAMESPACE}/{module.CANONICAL_INGRESS}",
            f"{module.NAMESPACE}/{module.STALE_INGRESS}",
        ],
    )

    stale, evidence = module.preflight()

    assert stale is not None
    assert evidence["readyPods"] == 1
    assert evidence["argoRevision"] == "a" * 40


def test_preflight_rejects_when_argo_still_tracks_obsolete(monkeypatch) -> None:
    module = load_module()
    documents = resources(module, tracks_stale=True)
    monkeypatch.setattr(
        module,
        "get_resource",
        lambda kind, namespace, name: documents.get((kind, namespace, name)),
    )
    monkeypatch.setattr(module, "ready_pod_count", lambda: 1)
    monkeypatch.setattr(module, "public_status", lambda: 200)
    monkeypatch.setattr(
        module,
        "root_owners",
        lambda: [
            f"{module.NAMESPACE}/{module.CANONICAL_INGRESS}",
            f"{module.NAMESPACE}/{module.STALE_INGRESS}",
        ],
    )

    with pytest.raises(module.RunbookError, match="Argo tracked resources"):
        module.preflight()


def test_preflight_rejects_unexpected_root_owner(monkeypatch) -> None:
    module = load_module()
    documents = resources(module)
    monkeypatch.setattr(
        module,
        "get_resource",
        lambda kind, namespace, name: documents.get((kind, namespace, name)),
    )
    monkeypatch.setattr(module, "ready_pod_count", lambda: 1)
    monkeypatch.setattr(module, "public_status", lambda: 200)
    monkeypatch.setattr(
        module,
        "root_owners",
        lambda: [
            f"{module.NAMESPACE}/{module.CANONICAL_INGRESS}",
            f"{module.NAMESPACE}/{module.STALE_INGRESS}",
            "default/unreviewed-owner",
        ],
    )

    with pytest.raises(module.RunbookError, match="Unexpected verify root owner set"):
        module.preflight()


def test_execute_deletes_only_fixed_ingress(monkeypatch, tmp_path) -> None:
    module = load_module()
    commands = []

    def fake_run(args, **_kwargs):
        commands.append(args)
        return module.subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(module, "run", fake_run)
    monkeypatch.setattr(module, "get_resource", lambda *_args: None)
    monkeypatch.setattr(
        module,
        "root_owners",
        lambda: [f"{module.NAMESPACE}/{module.CANONICAL_INGRESS}"],
    )
    monkeypatch.setattr(module, "ready_pod_count", lambda: 1)
    monkeypatch.setattr(module, "public_status", lambda: 200)

    module.execute(ingress(module.STALE_INGRESS), tmp_path / "snapshot.json")

    delete_commands = [command for command in commands if command[0] == "delete"]
    assert delete_commands == [
        [
            "delete",
            "ingress",
            module.STALE_INGRESS,
            "-n",
            module.NAMESPACE,
            "--dry-run=server",
            "-o",
            "name",
        ],
        [
            "delete",
            "ingress",
            module.STALE_INGRESS,
            "-n",
            module.NAMESPACE,
            "--wait=true",
        ],
    ]


def test_restore_applies_only_captured_snapshot(monkeypatch, tmp_path) -> None:
    module = load_module()
    snapshot = tmp_path / "verify-module-verify.json"
    snapshot.write_text(
        '{"metadata":{"name":"verify-module-verify","uid":"server-managed",'
        '"resourceVersion":"123"},"spec":{"rules":[]},"status":{"loadBalancer":{}}}',
        encoding="utf-8",
    )
    commands = []
    payloads = []

    def fake_run(args, *, input_text=None, **_kwargs):
        commands.append(args)
        payloads.append(input_text)
        return module.subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(module, "run", fake_run)

    module.restore(snapshot)

    assert commands == [["apply", "-f", "-"]]
    restored = module.json.loads(payloads[0])
    assert restored["metadata"] == {"name": "verify-module-verify"}
    assert "status" not in restored
