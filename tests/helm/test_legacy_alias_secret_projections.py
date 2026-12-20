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
GRAPH_WAVE_TWO_CHARTS = (
    "corridor-management",
    "korenet-msteams",
    "omegaomega-korenet-portal",
    "one-dashboard",
    "sentinel-dashboard",
    "settlements-dashboard",
)
SERVICE_BUS_WAVE_THREE_CHARTS = (
    "corridor-management",
    "one-dashboard",
    "sentinel-dashboard",
    "settlements-dashboard",
)
SERVICE_BUS_WAVE_FOUR_CHARTS = (
    "cardportal",
    "topology",
    "transaction-gate",
)
CANONICAL_DEPENDENCY_WAVE_THREE_CHARTS = (
    "approvals",
    "bank-onboarding",
    "frontend-server",
    "kma",
    "omegaomega-korenet-portal",
    "regulatory-gateway",
    "sentinel-live-monitor",
    "smartcontracts",
)
SERVICE_BUS_ENV_NAMES = (
    "SERVICEBUS_CONNECTION_STRING",
    "AZURE_SERVICEBUS_CONNECTION_STRING",
    "AzureServiceBus__ConnectionString",
    "ConnectionStrings__ServiceBus",
)
GRAPH_SECRET_ENV_NAMES = ("MicrosoftGraph__ClientSecret",)
LEGACY_ALIAS_ENV_NAMES = ("AZURE_CLIENT_SECRET",)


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
    for env_name in LEGACY_ALIAS_ENV_NAMES:
        if env_name in secret_keys:
            assert secret_keys[env_name] == "MicrosoftGraph__ClientSecret"


@pytest.mark.parametrize("chart_name", GRAPH_WAVE_TWO_CHARTS)
def test_graph_wave_two_projects_canonical_client_secret(chart_name: str) -> None:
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

    assert secret_keys["MicrosoftGraph__ClientSecret"] == "MicrosoftGraph__ClientSecret"
    if chart_name == "korenet-msteams":
        assert secret_keys["REDIS_CONNECTION_STRING"] == "REDIS_CONNECTION_STRING"
        assert secret_keys["ConnectionStrings__Redis"] == "ConnectionStrings__Redis"


@pytest.mark.parametrize("chart_name", SERVICE_BUS_WAVE_THREE_CHARTS)
def test_service_bus_wave_three_projects_canonical_connection(chart_name: str) -> None:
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


@pytest.mark.parametrize("chart_name", SERVICE_BUS_WAVE_FOUR_CHARTS)
def test_service_bus_wave_four_projects_canonical_connection(chart_name: str) -> None:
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


@pytest.mark.parametrize("chart_name", CANONICAL_DEPENDENCY_WAVE_THREE_CHARTS)
def test_dependency_wave_three_projects_canonical_secrets(chart_name: str) -> None:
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
    deployment = next(
        document
        for document in yaml.safe_load_all(rendered)
        if document and document.get("kind") == "Deployment"
    )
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
    for env_name in LEGACY_ALIAS_ENV_NAMES:
        if env_name in secret_keys:
            assert secret_keys[env_name] == "MicrosoftGraph__ClientSecret"
    if chart_name == "approvals":
        assert secret_keys["REDIS_CONNECTION_STRING"] == "REDIS_CONNECTION_STRING"
        assert secret_keys["ConnectionStrings__Redis"] == "REDIS_CONNECTION_STRING"
    if chart_name == "frontend-server":
        assert (
            secret_keys["Azure__Storage__ConnectionString"]
            == "storage-connection-string"
        )
    if chart_name == "omegaomega-korenet-portal":
        assert (
            secret_keys["Azure__Storage__ConnectionString"]
            == "Azure__Storage__ConnectionString"
        )
