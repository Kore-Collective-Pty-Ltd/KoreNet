import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
UMBRELLA = ROOT / "Infrastructure" / "helm" / "korenet-umbrella"
REPLACE_ANNOTATION = "argocd.argoproj.io/sync-options"
TARGET_DEPLOYMENTS = {
    "regulatory-gateway",
    "sentinel-dashboard",
    "sentinel-krpt-api",
    "sentinel-live-monitor",
    "sentinel-omniview",
    "settlements-dashboard",
}
TARGET_CHARTS = {
    "regulatory-gateway",
    "sentinel-dashboard",
    "sentinel-krpt-api",
    "sentinel-live-monitor",
    "sentinel-omniview",
    "settlements-dashboard",
}


def _render_live_argo_inputs() -> list[dict]:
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
        "--set",
        "kore-aegis.image.tag=77.7.39",
        "--set",
        "kore-praetor.image.tag=77.7.39",
        "--set",
        "kore-veritas.image.tag=77.7.39",
        "--set",
        "kore-diplomat.image.tag=77.7.39",
        "--set",
        "sentinel-enforce.service.http.targetPort=80",
        "--set",
        "microsoftfabric-integration.serviceAccount.workloadIdentityClientId=153559a8-cfd1-4b80-b370-44b03a2ba721",
        "--values",
        str(UMBRELLA / "values.yaml"),
        "--values",
        str(UMBRELLA / "values-prod.yaml"),
        "--values",
        str(UMBRELLA / "values-prod-tls.yaml"),
        "--values",
        str(UMBRELLA / "values-prod-endpoints.yaml"),
        "--values",
        str(UMBRELLA / "values-eastus.yaml"),
        "--include-crds",
    ]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return [
        document
        for document in yaml.safe_load_all(result.stdout)
        if isinstance(document, dict)
    ]


def test_exact_selector_drift_deployments_render_with_replace() -> None:
    documents = _render_live_argo_inputs()
    deployments = {
        document["metadata"]["name"]: document
        for document in documents
        if document.get("apiVersion") == "apps/v1"
        and document.get("kind") == "Deployment"
        and document.get("metadata", {}).get("name") in TARGET_DEPLOYMENTS
    }

    assert set(deployments) == TARGET_DEPLOYMENTS
    for deployment in deployments.values():
        # #9403: destructive Replace=true sync options must not return.
        assert (
            deployment["metadata"].get("annotations", {}).get(REPLACE_ANNOTATION)
            is None
        )


def test_target_charts_do_not_replace_non_deployment_resources() -> None:
    for chart in TARGET_CHARTS:
        templates = UMBRELLA / "charts" / chart / "templates"
        annotated_templates = {
            template.name
            for template in templates.glob("*.yaml")
            if "argocd.argoproj.io/sync-options: Replace=true"
            in template.read_text(encoding="utf-8")
        }

        # #9403: no template in the estate may carry destructive sync options.
        assert annotated_templates == set()
