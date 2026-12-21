from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
KCM1 = ROOT / "deploy/k8s/kcm1-frontend/deployment.yaml"
CRM = ROOT / "deploy/k8s/crm-portal/workload-identity-patch.yaml"


def _deployment(path: Path) -> dict:
    return next(
        document
        for document in yaml.safe_load_all(path.read_text(encoding="utf-8"))
        if document and document.get("kind") == "Deployment"
    )


def test_panel_workloads_use_federated_korenet_deploy_identity() -> None:
    for manifest in (_deployment(KCM1), _deployment(CRM)):
        template = manifest["spec"]["template"]
        assert template["metadata"]["labels"]["azure.workload.identity/use"] == "true"
        assert template["spec"]["serviceAccountName"] == "korenet-deploy"