from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]
MANIFEST_DIR = ROOT / "deploy/k8s/mcp-korevaults"


def load_documents(name: str):
    return list(yaml.safe_load_all((MANIFEST_DIR / name).read_text(encoding="utf-8")))


def test_korevaults_deployment_is_immutable_available_and_fail_closed():
    deployment, pdb = load_documents("deployment.yaml")
    container = deployment["spec"]["template"]["spec"]["containers"][0]
    env = {item["name"]: item for item in container["env"]}

    assert deployment["spec"]["replicas"] == 2
    assert deployment["spec"]["strategy"]["rollingUpdate"]["maxUnavailable"] == 0
    assert "@sha256:" in container["image"]
    assert "REPLACE_" not in (MANIFEST_DIR / "deployment.yaml").read_text()
    assert (
        env["KORE_LICK_HMAC_KEY"]["valueFrom"]["secretKeyRef"]["name"]
        == "kore-lick-hmac"
    )
    assert env["KORENET_API_URL"]["value"] == "https://api.korenet.cloud"
    assert (
        env["SERVICE_BUS_NAMESPACE_FQDN"]["value"]
        == "korenet-sbus-alias.servicebus.windows.net"
    )
    assert env["KORENET_CLIENT_CERT_FILE"]["value"].endswith("/tls.crt")
    assert env["KORENET_CA_FILE"]["value"] == ""
    assert (
        deployment["spec"]["template"]["spec"]["serviceAccountName"]
        == "mcp-readonly-sa"
    )
    assert pdb["spec"]["minAvailable"] == 1


def test_korevaults_service_and_ingress_preserve_mcp_sessions_and_require_mtls():
    service = load_documents("service.yaml")[0]
    ingress = load_documents("ingress.yaml")[0]
    annotations = ingress["metadata"]["annotations"]

    assert service["spec"]["sessionAffinity"] == "ClientIP"
    assert annotations["nginx.ingress.kubernetes.io/affinity"] == "cookie"
    assert annotations["nginx.ingress.kubernetes.io/auth-tls-verify-client"] == "on"
    assert ingress["spec"]["rules"][0]["host"] == "mcp-korevaults.korenet.cloud"


def test_korevaults_client_certificate_rotates_and_supports_client_auth():
    certificate = load_documents("certificate.yaml")[0]

    assert certificate["spec"]["privateKey"]["rotationPolicy"] == "Always"
    assert "client auth" in certificate["spec"]["usages"]
    assert certificate["spec"]["issuerRef"]["kind"] == "ClusterIssuer"
