from __future__ import annotations

import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
HOST = "korebank.korenet.cloud"
OLD_HOST = "banking.korenet.cloud"
CHART = ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "banking"


def test_canonical_banking_portal_ingress_uses_korebank():
    documents = list(
        yaml.safe_load_all(
            (ROOT / "services" / "banking-portal" / "k8s.yaml").read_text(
                encoding="utf-8"
            )
        )
    )
    ingress = next(
        document
        for document in documents
        if document and document.get("kind") == "Ingress"
    )

    assert [rule["host"] for rule in ingress["spec"]["rules"]] == [HOST]
    assert ingress["spec"]["tls"][0]["hosts"] == [HOST]


def test_only_canonical_release_renders_banking_ingress():
    canonical = subprocess.run(
        ["helm", "template", "banking-portal", str(CHART), "-n", "default"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    legacy = subprocess.run(
        ["helm", "template", "banking", str(CHART), "-n", "default"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    argocd = subprocess.run(
        ["helm", "template", "korenet-akskoreneet", str(CHART), "-n", "korenet"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout

    assert HOST in canonical
    assert OLD_HOST not in canonical
    assert "kind: Ingress" not in legacy
    assert "kind: Ingress" not in argocd


def test_active_portal_sources_do_not_reference_old_host():
    paths = [
        ROOT / "services" / "banking-portal" / "app.py",
        ROOT / "services" / "banking-portal" / "ticketing.py",
        ROOT
        / "Infrastructure"
        / "helm"
        / "korenet-umbrella"
        / "charts"
        / "banking"
        / "values.yaml",
        ROOT / "config" / "fleet" / "portal-ecosystem-registry.yaml",
        ROOT / "config" / "fleet" / "service-inventory.option3.yaml",
    ]

    for path in paths:
        content = path.read_text(encoding="utf-8")
        assert HOST in content
        assert OLD_HOST not in content
