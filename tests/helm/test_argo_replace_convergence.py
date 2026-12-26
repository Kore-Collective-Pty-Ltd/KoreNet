import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
UMBRELLA = ROOT / "Infrastructure" / "helm" / "korenet-umbrella"
REPLACE_ANNOTATION = "argocd.argoproj.io/sync-options: Replace=true"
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
# korecard is deliberately disabled in the prod regional-scope values
# (values-prod.yaml: korecard.enabled=false), so it cannot appear in the
# live render; its source-level contracts are still pinned below.
APPLY_BLOCKER_DEPLOYMENTS = (
    "bank-onboarding",
    "bank-onboarding-enhanced",
    "frontend-server",
)
STRATEGIC_REPLACE_SERVICE_TEMPLATES = (
    "charts/accounts-orchestrator/templates/service.yaml",
    "charts/azureaifoundry/templates/service.yaml",
    "charts/bankserv-sa/templates/service.yaml",
    "charts/cardportal/templates/service.yaml",
    "charts/cases/templates/service.yaml",
    "charts/channel-sa/templates/service.yaml",
    "charts/clearing-sa/templates/service.yaml",
    "charts/compliance-sa/templates/service.yaml",
    "charts/glcontrol-sa/templates/service.yaml",
    "charts/korecardorchestrator/templates/service.yaml",
    "charts/one-dashboard/templates/service.yaml",
    "charts/one-korenet/templates/service.yaml",
    "charts/treasury-sa/templates/service.yaml",
    "charts/visibility-engine-sa/templates/service.yaml",
    "charts/watchdog/templates/service.yaml",
)
EXPECTED_SECRET_ENV = {
    "bank-onboarding": {
        "MicrosoftGraph__ClientSecret": "MicrosoftGraph__ClientSecret",
        "AUTH_SESSION_SECRET": "jwt-secret",
        "ConnectionStrings__ServiceBus": "SERVICEBUS_CONNECTION_STRING",
    },
    "bank-onboarding-enhanced": {
        "MicrosoftGraph__ClientSecret": "MicrosoftGraph__ClientSecret",
        "AUTH_SESSION_SECRET": "jwt-secret",
        "ConnectionStrings__ServiceBus": "SERVICEBUS_CONNECTION_STRING",
    },
    "korecard": {
        "AZURE_TENANT_ID": "azure-tenant-id",
        "AZURE_CLIENT_ID": "azure-client-id",
    },
}
BLOCKED_TEMPLATES = (
    "charts/acquisition-bond/templates/deployment.yaml",
    "charts/approvals/templates/deployment.yaml",
    "charts/bank-onboarding-enhanced/templates/deployment.yaml",
    "charts/bank-onboarding/templates/deployment.yaml",
    "charts/benjii-dashboard/templates/deployment.yaml",
    "charts/compliance-dashboard/templates/deployment.yaml",
    "charts/controlcenter/templates/deployment.yaml",
    "charts/dex-dashboard/templates/deployment.yaml",
    "charts/frontend-server/templates/deployment.yaml",
    "charts/gbcc/templates/deployment.yaml",
    "charts/genesis-reconcile/templates/deployment.yaml",
    "charts/grandmaster/templates/deployment.yaml",
    "charts/jpm-primeval-source/templates/deployment.yaml",
    "charts/jpm/templates/deployment.yaml",
    "charts/kma/templates/deployment.yaml",
    "charts/korenet-msteams/templates/deployment.yaml",
    "charts/kore-jpm-callback-unifier/templates/deployment.yaml",
    "charts/kore-jpm-gateway-v2/templates/deployment.yaml",
    "charts/kore-jpm-ledger-oracle/templates/deployment.yaml",
    "charts/kore-jpm-liquidity-turbine/templates/deployment.yaml",
    "charts/kore-jpm-regulator-hologram/templates/deployment.yaml",
    "charts/kore-jpm-simulator-multiverse/templates/deployment.yaml",
    "charts/kore-jpm-visibility-godmode/templates/deployment.yaml",
    "charts/korecard/templates/deployment.yaml",
    "charts/korecardorchestrator/templates/deployment.yaml",
    "charts/kors-golive/templates/deployment.yaml",
    "charts/ledger-dashboard/templates/deployment.yaml",
    "charts/licksovereign/templates/deployment.yaml",
    "charts/liquiditycard/templates/deployment.yaml",
    "charts/omegaomega-korenet-portal/templates/deployment.yaml",
    "charts/omniview/templates/deployment.yaml",
    "charts/one-dashboard/templates/deployment.yaml",
    "charts/one-dashboard/templates/service.yaml",
    "charts/orchestration/templates/deployment.yaml",
    "charts/regulatory-gateway/templates/deployment.yaml",
    "charts/sentinel-dashboard/templates/deployment.yaml",
    "charts/sentinel-krpt-api/templates/deployment.yaml",
    "charts/sentinel-live-monitor/templates/deployment.yaml",
    "charts/sentinel-omniview/templates/deployment.yaml",
    "charts/settlements-dashboard/templates/deployment.yaml",
)


@pytest.fixture(scope="module")
def live_umbrella_deployments() -> dict[str, dict]:
    command = [
        "helm",
        "template",
        str(UMBRELLA),
        "--name-template",
        "korenet-akskoreneet",
        "--namespace",
        "korenet",
        "--kube-version",
        "1.32",
        "--include-crds",
    ]
    for value_file in LIVE_VALUE_FILES:
        command.extend(("--values", str(UMBRELLA / value_file)))
    for parameter in LIVE_PARAMETERS:
        command.extend(("--set", parameter))

    rendered = subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout
    documents = tuple(yaml.safe_load_all(rendered))
    deployments = {
        document["metadata"]["name"]: document
        for document in documents
        if document and document.get("kind") == "Deployment"
    }

    # The OMEGAFINAL REGIONAL SCOPE section added to values-prod.yaml on
    # 2026-10-06 deliberately disables ~118 charts outside the payment
    # lifecycle/assurance/mandated-portal scope, dropping the render from
    # ~1434 documents to ~1016. The floor still trips on accidental further
    # template loss.
    assert len(tuple(document for document in documents if document)) >= 1000
    assert set(APPLY_BLOCKER_DEPLOYMENTS).issubset(deployments)
    return deployments


@pytest.mark.parametrize("relative_path", BLOCKED_TEMPLATES)
def test_workload_templates_do_not_reintroduce_destructive_sync_options(
    relative_path: str,
) -> None:
    template = (UMBRELLA / relative_path).read_text(encoding="utf-8")

    for sync_option in ("Replace=true", "Force=true", "ServerSideApply=true"):
        assert sync_option not in template, (relative_path, sync_option)


@pytest.mark.parametrize("relative_path", STRATEGIC_REPLACE_SERVICE_TEMPLATES)
def test_service_ports_do_not_render_kustomize_patch_directives(
    relative_path: str,
) -> None:
    template = (UMBRELLA / relative_path).read_text(encoding="utf-8")

    assert "$patch" not in template


def test_application_set_does_not_enable_broad_replace() -> None:
    application_set = (
        ROOT / "deploy" / "korenet-prod" / "gitops" / "argocd-appset-multicluster.yaml"
    ).read_text(encoding="utf-8")

    assert REPLACE_ANNOTATION not in application_set


@pytest.mark.parametrize("deployment_name", APPLY_BLOCKER_DEPLOYMENTS)
def test_apply_blocker_env_entries_have_one_value_source(
    live_umbrella_deployments: dict[str, dict], deployment_name: str
) -> None:
    deployment = live_umbrella_deployments[deployment_name]

    for container in deployment["spec"]["template"]["spec"]["containers"]:
        env_entries = container.get("env", ())
        for env_entry in env_entries:
            assert ("value" in env_entry) != ("valueFrom" in env_entry), (
                deployment_name,
                container["name"],
                env_entry["name"],
            )

        expected_secrets = EXPECTED_SECRET_ENV.get(deployment_name, {})
        env_by_name = {env_entry["name"]: env_entry for env_entry in env_entries}
        for env_name, secret_key in expected_secrets.items():
            assert env_by_name[env_name]["valueFrom"] == {
                "secretKeyRef": {"name": "korenet-secrets", "key": secret_key}
            }


@pytest.mark.parametrize("deployment_name", APPLY_BLOCKER_DEPLOYMENTS)
def test_apply_blocker_container_port_names_are_unique(
    live_umbrella_deployments: dict[str, dict], deployment_name: str
) -> None:
    deployment = live_umbrella_deployments[deployment_name]

    for container in deployment["spec"]["template"]["spec"]["containers"]:
        port_names = [
            port["name"] for port in container.get("ports", ()) if port.get("name")
        ]
        assert len(port_names) == len(set(port_names)), (
            deployment_name,
            container["name"],
            port_names,
        )

    if deployment_name == "frontend-server":
        assert deployment["spec"]["template"]["spec"]["containers"][0]["ports"] == [
            {"containerPort": 80, "name": "http"}
        ]
