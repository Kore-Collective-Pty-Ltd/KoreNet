from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_admin_ingress_duplicate_cleanup_001.py"


def load_module():
    spec = importlib.util.spec_from_file_location("admin_ingress_cleanup", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ingress(namespace: str, protocol: str = "HTTP") -> dict:
    module = load_module()
    tracking = (
        module.STALE_TRACKING_ID
        if namespace == module.STALE_NAMESPACE
        else module.REPLACEMENT_TRACKING_ID
    )
    return {
        "metadata": {
            "annotations": {
                "argocd.argoproj.io/tracking-id": tracking,
                "nginx.ingress.kubernetes.io/backend-protocol": protocol,
            }
        },
        "spec": {"rules": [{"host": module.HOST}]},
    }


def test_preflight_accepts_exact_healthy_replacement(monkeypatch) -> None:
    module = load_module()
    resources = {
        ("ingress", module.STALE_NAMESPACE): ingress(module.STALE_NAMESPACE, "GRPC"),
        ("ingress", module.REPLACEMENT_NAMESPACE): ingress(
            module.REPLACEMENT_NAMESPACE
        ),
        ("service", module.REPLACEMENT_NAMESPACE): {"spec": {"ports": [{"port": 80}]}},
    }
    monkeypatch.setattr(
        module,
        "get_resource",
        lambda kind, namespace, name: resources.get((kind, namespace)),
    )
    monkeypatch.setattr(module, "public_status", lambda: 200)

    stale, evidence = module.preflight()

    assert stale is not None
    assert evidence == {"host": module.HOST, "httpStatus": 200, "servicePort": 80}


def test_preflight_rejects_non_http_replacement(monkeypatch) -> None:
    module = load_module()
    resources = {
        ("ingress", module.STALE_NAMESPACE): ingress(module.STALE_NAMESPACE, "GRPC"),
        ("ingress", module.REPLACEMENT_NAMESPACE): ingress(
            module.REPLACEMENT_NAMESPACE, "GRPC"
        ),
        ("service", module.REPLACEMENT_NAMESPACE): {"spec": {"ports": [{"port": 80}]}},
    }
    monkeypatch.setattr(
        module,
        "get_resource",
        lambda kind, namespace, name: resources.get((kind, namespace)),
    )
    monkeypatch.setattr(module, "public_status", lambda: 200)

    try:
        module.preflight()
    except module.RunbookError as error:
        assert "HTTP backend" in str(error)
    else:
        raise AssertionError("GRPC replacement ingress was accepted")
