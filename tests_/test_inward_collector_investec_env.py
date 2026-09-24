from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "deploy" / "inward-collector" / "k8s.yaml"


def _deployment_container() -> dict:
    documents = list(yaml.safe_load_all(MANIFEST.read_text(encoding="utf-8")))
    deployment = next(
        document for document in documents if document.get("kind") == "Deployment"
    )
    return deployment["spec"]["template"]["spec"]["containers"][0]


def test_investec_environment_uses_governed_secret_keys_without_envfrom() -> None:
    container = _deployment_container()
    environment = {item["name"]: item for item in container["env"]}
    expected = {
        "INVESTEC_CLIENT_ID": "investec-client-id",
        "INVESTEC_CLIENT_SECRET": "investec-client-secret",
        "INVESTEC_API_KEY": "investec-api-key",
        "ICI_WEBHOOK_SECRET": "ICI_WEBHOOK_SECRET",
    }

    for variable, key in expected.items():
        secret_name = (
            "inward-confirmation-ingestor-secrets"
            if variable == "ICI_WEBHOOK_SECRET"
            else "investec-pb-secrets"
        )
        assert environment[variable] == {
            "name": variable,
            "valueFrom": {
                "secretKeyRef": {
                    "name": secret_name,
                    "key": key,
                }
            },
        }

    env_from_secret_names = {
        item["secretRef"]["name"]
        for item in container.get("envFrom", [])
        if "secretRef" in item
    }
    assert "investec-pb-secrets" not in env_from_secret_names
    assert "inward-confirmation-ingestor-secrets" not in env_from_secret_names
