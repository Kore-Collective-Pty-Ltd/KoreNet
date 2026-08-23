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
