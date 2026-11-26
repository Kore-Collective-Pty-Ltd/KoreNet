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


def test_banking_chart_never_claims_the_korebank_host():
    """charts/banking serves banking.korenet.cloud - a service distinct from KoreBank.

    KoreBank's ingress comes from services/banking-portal/k8s.yaml via kubectl, not
    Helm, so this chart must never render korebank.korenet.cloud under any release
    name or it would collide with the real owner.
    """
    for release, namespace in (
        ("banking-portal", "default"),
        ("banking", "default"),
        ("korenet-akskoreneet", "korenet"),
    ):
        rendered = subprocess.run(
            ["helm", "template", release, str(CHART), "-n", namespace],
            check=True,
            capture_output=True,
            text=True,
        ).stdout

        assert HOST not in rendered, f"release {release} claims the KoreBank host"
        assert OLD_HOST in rendered, f"release {release} lost its own host"


def test_korebank_sources_use_the_canonical_host():
    """KoreBank's own app + registry sources must point at korebank.korenet.cloud."""
    paths = [
        ROOT / "services" / "banking-portal" / "app.py",
        ROOT / "services" / "banking-portal" / "ticketing.py",
        ROOT / "config" / "fleet" / "portal-ecosystem-registry.yaml",
        ROOT / "config" / "fleet" / "service-inventory.option3.yaml",
    ]

    for path in paths:
        content = path.read_text(encoding="utf-8")
        assert HOST in content, f"{path.name} lost the canonical KoreBank host"


def test_korebank_app_code_does_not_reference_the_banking_service_host():
    """The two hosts back different services; KoreBank app code must not cross over."""
    for name in ("app.py", "ticketing.py"):
        content = (ROOT / "services" / "banking-portal" / name).read_text(
            encoding="utf-8"
        )
        assert OLD_HOST not in content, f"{name} references the banking service host"
