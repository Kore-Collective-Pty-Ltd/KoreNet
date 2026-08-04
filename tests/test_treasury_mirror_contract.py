"""Deployment and no-execution policy for the treasury mirror."""

from __future__ import annotations

import ast
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TOS_DEPLOYMENT = ROOT / "deploy" / "omega10" / "treasury-os" / "k8s.yaml"
PUBLIC_INGRESS = (
    ROOT / "deploy" / "omega10" / "treasury-os" / "treasury-host-ingress.yaml"
)


def _documents(path: Path) -> list[dict]:
    return [
        document
        for document in yaml.safe_load_all(path.read_text(encoding="utf-8"))
        if isinstance(document, dict)
    ]


def test_tos_reads_cluster_local_mirror_with_production_auth_enforced():
    config = next(
        document
        for document in _documents(TOS_DEPLOYMENT)
        if document.get("kind") == "ConfigMap"
    )["data"]

    assert config["TOS_TREASURY_API_BASE_URL"] == (
        "http://koretreasury.default.svc.cluster.local"
    )
    assert config["TOS_TREASURY_SNAPSHOT_PATH"] == ("/api/v1/treasury-mirror/snapshot")
    assert config["TOS_AUTH_ENFORCE"] == "true"


def test_public_host_routes_only_authenticated_tos_api():
    ingress = _documents(PUBLIC_INGRESS)[0]
    rule = ingress["spec"]["rules"][0]
    paths = rule["http"]["paths"]

    assert rule["host"] == "treasury.korenet.cloud"
    assert [path["path"] for path in paths] == ["/api/v1/tos"]
    assert paths[0]["backend"]["service"]["name"] == "omega10-treasury-os"
    assert "treasury-mirror" not in PUBLIC_INGRESS.read_text(encoding="utf-8")


def test_treasury_services_have_no_runbook_execution_call():
    source_files = [
        ROOT / "services" / "koretreasury" / "app.py",
        ROOT / "services" / "koretreasury" / "mirror.py",
        ROOT / "services" / "omega10" / "treasury-os" / "tos" / "runbooks.py",
    ]
    called_names: set[str] = set()
    imported_names: set[str] = set()
    for source_file in source_files:
        tree = ast.parse(source_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    called_names.add(node.func.id)
                elif isinstance(node.func, ast.Attribute):
                    called_names.add(node.func.attr)
            elif isinstance(node, ast.ImportFrom):
                imported_names.update(alias.name for alias in node.names)
            elif isinstance(node, ast.Import):
                imported_names.update(alias.name for alias in node.names)

    assert "runbooks_execute" not in called_names
    assert "runbooks_execute" not in imported_names
