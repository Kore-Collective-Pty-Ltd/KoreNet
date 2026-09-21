"""Guards the Entra workload-identity AUDITOR path on the serving FastAPI gateway.

`_entra_config()` returns None unless ALL THREE variables are set, and it does so
silently — that is how MCP servers holding only a workload identity were left with
no usable auth method and got an opaque 401.
"""

from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

REPO_ROOT = Path(__file__).resolve().parents[1]
FASTAPI_MANIFEST = (
    REPO_ROOT / "Infrastructure/k8s/korenet-infrastructure-fastapi-default.yaml"
)
KOREVAULTS_MANIFEST = REPO_ROOT / "deploy/k8s/mcp-korevaults/deployment.yaml"

REQUIRED_ENTRA_VARS = (
    "KORENET_ENTRA_TENANT_ID",
    "KORENET_ENTRA_AUDIENCE",
    "KORENET_ENTRA_AUDITOR_CLIENT_IDS",
)
KOREVAULTS_CLIENT_ID = "ec1afaf7-4fd5-4fb3-95e4-4d1fada2ab72"


def _deployment_env(path: Path, deployment_name: str) -> dict[str, str]:
    for doc in yaml.safe_load_all(path.read_text(encoding="utf-8")):
        if not isinstance(doc, dict) or doc.get("kind") != "Deployment":
            continue
        if doc["metadata"]["name"] != deployment_name:
            continue
        container = doc["spec"]["template"]["spec"]["containers"][0]
        return {
            entry["name"]: entry.get("value", "")
            for entry in container.get("env", [])
        }
    raise AssertionError(f"Deployment {deployment_name} not found in {path}")


@pytest.fixture(scope="module")
def fastapi_env() -> dict[str, str]:
    return _deployment_env(FASTAPI_MANIFEST, "korenet-infrastructure-fastapi")


def test_gateway_pythonpath_does_not_shadow_installed_fastapi(fastapi_env) -> None:
    paths = fastapi_env["PYTHONPATH"].split(":")
    assert "/app/api" not in paths
    assert "/app/api/fastapi" in paths
    assert "/app" in paths


@pytest.mark.parametrize("name", REQUIRED_ENTRA_VARS)
def test_entra_federation_variable_is_present(fastapi_env, name) -> None:
    assert fastapi_env.get(name), (
        f"{name} is unset; _entra_config() then returns None and the federated "
        "AUDITOR path is skipped without any error"
    )


def test_korevaults_identity_is_allowlisted(fastapi_env) -> None:
    allowed = {
        value.strip()
        for value in fastapi_env["KORENET_ENTRA_AUDITOR_CLIENT_IDS"].split(",")
        if value.strip()
    }
    assert KOREVAULTS_CLIENT_ID in allowed


def test_korevaults_requests_an_audience_the_api_accepts() -> None:
    scope = _deployment_env(KOREVAULTS_MANIFEST, "mcp-korevaults")["KORENET_API_SCOPE"]
    assert scope.endswith("/.default")

    accepted = {
        value.strip()
        for value in _deployment_env(
            FASTAPI_MANIFEST, "korenet-infrastructure-fastapi"
        )["KORENET_ENTRA_AUDIENCE"].split(",")
        if value.strip()
    }
    assert scope[: -len("/.default")] in accepted
