import subprocess
from pathlib import Path

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[2]
UMBRELLA = ROOT / "Infrastructure" / "helm" / "korenet-umbrella"
CHARTS = UMBRELLA / "charts"
AFFECTED_CHARTS = (
    "accounts-orchestrator",
    "azureaifoundry",
    "bankserv-sa",
    "cardportal",
    "cases",
    "channel-sa",
    "clearing-sa",
    "compliance-sa",
    "glcontrol-sa",
    "korecardorchestrator",
    "one-dashboard",
    "one-korenet",
    "treasury-sa",
    "visibility-engine-sa",
    "watchdog",
)
SERVICE_PORT_FIELDS = {
    "name",
    "protocol",
    "appProtocol",
    "port",
    "targetPort",
    "nodePort",
}
DIRECT_CHART_PARAMETERS = (
    "global.workloadIdentity.clientId=test-client-id",
    "global.workloadIdentity.tenantId=test-tenant-id",
)
LIVE_VALUE_FILES = (
    "values.yaml",
    "values-prod.yaml",
    "values-prod-tls.yaml",
    "values-prod-endpoints.yaml",
    "values-eastus.yaml",
)
LIVE_PARAMETERS = (
    "kore-aegis.image.tag=77.7.39",
    "kore-praetor.image.tag=77.7.39",
    "kore-veritas.image.tag=77.7.39",
    "kore-diplomat.image.tag=77.7.39",
    "sentinel-enforce.service.http.targetPort=80",
    "microsoftfabric-integration.serviceAccount.workloadIdentityClientId="
    "153559a8-cfd1-4b80-b370-44b03a2ba721",
)


def render_chart(chart: Path, *arguments: str) -> str:
    command = ["helm", "template"]
    if "--name-template" not in arguments:
        command.append("service-patch-test")
    command.extend((str(chart), *arguments))

    return subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout


def assert_service_ports_are_valid(rendered: str) -> None:
    services = tuple(
        document
        for document in yaml.safe_load_all(rendered)
        if document and document.get("kind") == "Service"
    )

    assert services
    for service in services:
        for port in service["spec"]["ports"]:
            assert set(port) <= SERVICE_PORT_FIELDS
            assert "$patch" not in port


def test_root_service_templates_do_not_contain_rendered_patch_directives() -> None:
    service_templates = tuple(CHARTS.glob("*/templates/service.yaml"))

    assert service_templates
    for template in service_templates:
        assert "$patch" not in template.read_text(encoding="utf-8"), template


@pytest.mark.parametrize("chart_name", AFFECTED_CHARTS)
def test_affected_chart_service_ports_render_with_only_kubernetes_fields(
    chart_name: str,
) -> None:
    arguments = tuple(
        argument
        for parameter in DIRECT_CHART_PARAMETERS
        for argument in ("--set", parameter)
    )
    rendered = render_chart(CHARTS / chart_name, *arguments)

    assert "$patch" not in rendered
    assert_service_ports_are_valid(rendered)


def test_full_umbrella_render_does_not_contain_patch_directives() -> None:
    arguments = [
        "--name-template",
        "korenet-akskoreneet",
        "--namespace",
        "korenet",
        "--kube-version",
        "1.32",
        "--include-crds",
    ]
    for value_file in LIVE_VALUE_FILES:
        arguments.extend(("--values", str(UMBRELLA / value_file)))
    for parameter in LIVE_PARAMETERS:
        arguments.extend(("--set", parameter))

    rendered = render_chart(UMBRELLA, *arguments)

    assert "$patch" not in rendered
    tuple(yaml.safe_load_all(rendered))