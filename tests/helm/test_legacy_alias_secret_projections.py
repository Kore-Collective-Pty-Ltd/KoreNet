import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
CHARTS = ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts"
LEGACY_ALIAS_CHARTS = (
    "acquisition-bond",
    "compliance-dashboard",
    "dex-dashboard",
    "gbcc",
    "genesis-reconcile",
    "grandmaster",
    "jpm-primeval-source",
    "kore-jpm-simulator-multiverse",
    "korecard",
    "tokenization",
    "ucc",
    "vip-portal",
)
SERVICE_BUS_ENV_NAMES = (
    "SERVICEBUS_CONNECTION_STRING",
    "AZURE_SERVICEBUS_CONNECTION_STRING",
    "AzureServiceBus__ConnectionString",
    "ConnectionStrings__ServiceBus",
)
GRAPH_SECRET_ENV_NAMES = (
    "AZURE_CLIENT_SECRET",
    "MicrosoftGraph__ClientSecret",
)


@pytest.mark.parametrize("chart_name", LEGACY_ALIAS_CHARTS)
def test_legacy_alias_chart_projects_verified_secret_keys(chart_name: str) -> None:
    rendered = subprocess.run(
        (
            "helm",
            "template",
            "test",
            str(CHARTS / chart_name),
            "--show-only",
            "templates/deployment.yaml",
            "--set",
            "enabled=true",
            "--set-json",
            "global={}",
        ),
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout
    deployment = yaml.safe_load(rendered)
    container = deployment["spec"]["template"]["spec"]["containers"][0]
    secret_keys = {
        entry["name"]: entry["valueFrom"]["secretKeyRef"]["key"]
        for entry in container["env"]
        if "valueFrom" in entry and "secretKeyRef" in entry["valueFrom"]
    }

    for env_name in SERVICE_BUS_ENV_NAMES:
        assert secret_keys[env_name] == "SERVICEBUS_CONNECTION_STRING"
    for env_name in GRAPH_SECRET_ENV_NAMES:
        assert secret_keys[env_name] == "MicrosoftGraph__ClientSecret"
