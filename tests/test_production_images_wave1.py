import shutil
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_ledger_chart_supports_immutable_digest_and_minimal_secrets():
    values = yaml.safe_load(
        (
            ROOT
            / "Infrastructure/helm/korenet-umbrella/charts/ledger-dashboard/values.yaml"
        ).read_text()
    )
    deployment = (
        ROOT
        / "Infrastructure/helm/korenet-umbrella/charts/ledger-dashboard/templates/deployment.yaml"
    ).read_text()
    assert "digest" in values["image"]
    assert values["image"]["tag"] == "20261201-282d5a977e"
    assert values["image"]["digest"] == (
        "sha256:4121943f4e5febf6fe9d04fc22c32db6e242404a93638f81afa8204d9453bee7"
    )
    assert "@{{ .Values.image.digest }}" in deployment
    for forbidden in (
        "AZURE_CLIENT_SECRET",
        "DATABASE_CONNECTION_STRING",
        "POSTGRES_CONNECTION_STRING",
        "ENCRYPTION_KEY",
        "MicrosoftGraph__ClientSecret",
    ):
        assert forbidden not in deployment
    assert "AUTH_SESSION_SECRET" in deployment
    assert "KORENET_JWT_SECRET" in deployment

    helm = shutil.which("helm")
    assert helm is not None, "helm is required for chart policy tests"
    chart = ROOT / "Infrastructure/helm/korenet-umbrella/charts/ledger-dashboard"
    rendered = subprocess.run(
        [helm, "template", "ledger-ci", str(chart)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    workload = next(
        document
        for document in yaml.safe_load_all(rendered)
        if document and document.get("kind") == "Deployment"
    )
    container = next(
        item
        for item in workload["spec"]["template"]["spec"]["containers"]
        if item["name"] == "ledger-dashboard"
    )
    assert container["image"] == (
        f"{values['image']['repository']}@{values['image']['digest']}"
    )


def test_retired_umbrella_workloads_do_not_render_by_default():
    helm = shutil.which("helm")
    assert helm is not None, "helm is required for chart policy tests"
    chart = ROOT / "Infrastructure/helm/umbrella-controlplane"
    rendered = subprocess.run(
        [helm, "template", "umbrella", str(chart)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout

    for kind in (
        "Deployment",
        "Service",
        "CronJob",
        "Ingress",
        "HorizontalPodAutoscaler",
        "PodDisruptionBudget",
    ):
        assert f"kind: {kind}\n" not in rendered
    for workload in (
        "umbrella-api",
        "umbrella-dashboard",
        "umbrella-evidence-worker",
        "umbrella-pdf-renderer",
        "umbrella-snapshotter",
    ):
        assert workload not in rendered


def test_ledger_build_is_manual_oidc_build_only():
    path = ROOT / ".github/workflows/ledger-dashboard-image-build.yml"
    text = path.read_text()
    workflow = yaml.safe_load(text)
    assert set(workflow[True]) == {"workflow_dispatch"}
    assert workflow["permissions"] == {"contents": "read", "id-token": "write"}
    assert "client-secret" not in text
    assert "kubectl" not in text
    assert "helm " not in text
    assert '"deploymentPerformed": False' in text
    assert "ledger-dashboard:${SOURCE_SHA}" in text
    # `az acr build --file` is resolved against the working directory (the repo
    # root here), so the Dockerfile must be addressed by its repository path.
    assert (
        "-f services/ledger-dashboard/Dockerfile services/ledger-dashboard" in text
    )
    assert "-f Dockerfile " not in text


def test_forceclear_pipeline_is_blocking_oidc_and_build_only():
    path = ROOT / ".github/workflows/sentinel-forceclear-build-deploy.yml"
    text = path.read_text()
    workflow = yaml.safe_load(text)
    assert workflow["permissions"] == {"contents": "read", "id-token": "write"}
    assert {"pull_request", "push", "workflow_dispatch"} == set(workflow[True])
    assert "continue-on-error: true" not in text
    assert "clientSecret" not in text
    assert "${{ secrets.AZURE_CLIENT_SECRET }}" not in text
    assert "azure/login@v2" in text
    assert "kubectl" not in text
    assert "helm " not in text
    assert '"deploymentPerformed": False' in text
    assert "sentinel-forceclear-service:${SOURCE_SHA}" in text
    assert "sentinel-forceclear-engine:${SOURCE_SHA}" in text
