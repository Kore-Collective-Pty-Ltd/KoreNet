from pathlib import Path

from app import main


def test_emirates_hosts_use_existing_portal():
    assert main.HOST_TO_TENANT["nbd.korenet.cloud"] == "emirates-nbd"
    assert main.HOST_TO_TENANT["eib.korenet.cloud"] == "emirates-islamic"
    assert main.HOST_TO_TENANT["eib-eu.korenet.cloud"] == "eib"


def test_emirates_tenants_are_fail_closed():
    for slug in ("emirates-nbd", "emirates-islamic"):
        tenant = main.TENANTS[slug]
        assert tenant.production_enabled is False
        assert tenant.activation_state == "PENDING_BANK_INPUT"
        assert tenant.client_id == ""
        assert tenant.client_secret == ""
        assert tenant.payment_rails
        assert all(rail["state"] == "PENDING_BANK_CREDENTIALS" for rail in tenant.payment_rails)


def test_emirates_document_routes_are_tenant_scoped(app_client):
    response = app_client.get("/documents", headers={"host": "nbd.korenet.cloud"})
    assert response.status_code == 200
    assert "Emirates NBD Bank PJSC" in response.text
    assert "complete welcome pack" in response.text.lower()

    traversal = app_client.get(
        "/documents/..%2Femirates-islamic%2Fpdf%2F01-welcome-executive-overview.pdf",
        headers={"host": "nbd.korenet.cloud"},
    )
    assert traversal.status_code == 404


def test_portal_deployment_uses_existing_pvc_and_key():
    root = Path(__file__).parents[2]
    deployment = (root / "Infrastructure/k8s/korenet-portal/deployment.yaml").read_text()
    assert "claimName: korenet-portal-data" in deployment
    assert "KORENET_TENANT_INTAKE_CREDENTIAL_KEY" in deployment
    assert "name: kore-security-secrets" in deployment