from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
ADMIN_TEMPLATE = (
    ROOT
    / "Infrastructure/helm/korenet-umbrella/charts/admin-portal/templates/ingress.yaml"
)
ADMIN_VALUES = (
    ROOT / "Infrastructure/helm/korenet-umbrella/charts/admin-portal/values.yaml"
)
CONTROL_TEMPLATE = (
    ROOT
    / "Infrastructure/helm/korenet-umbrella/charts/controlcenter/templates/ingress.yaml"
)
CONTROL_VALUES = (
    ROOT / "Infrastructure/helm/korenet-umbrella/charts/controlcenter/values.yaml"
)
SUPERADMIN_VALUES = (
    ROOT
    / "Infrastructure/helm/korenet-umbrella/charts/superadmin-dashboard/values.yaml"
)
FLEET_INGRESS = ROOT / "Infrastructure/k8s/ingress/fleet-portals-canonical.yaml"
CRM_TEMPLATE = ROOT / "services/crm-portal/templates/index.html"
VERIFY_ALTERNATE_MANIFESTS = (
    ROOT / "_manifests/verify-module.yaml",
    ROOT / "services/verification-portal/deployment-prod.yaml",
    ROOT / "services/verification-portal/deployment.yaml",
    ROOT / "services/verification-portal/k8s.yaml",
)


def _root_owners(path: Path, host: str) -> list[str]:
    owners = []
    for document in yaml.safe_load_all(path.read_text(encoding="utf-8")):
        if not document or document.get("kind") != "Ingress":
            continue
        for rule in document.get("spec", {}).get("rules", []):
            if rule.get("host") != host:
                continue
            if any(
                route.get("path") == "/"
                for route in rule.get("http", {}).get("paths", [])
            ):
                owners.append(document["metadata"]["name"])
    return owners


def test_verify_host_has_one_canonical_root_owner() -> None:
    assert _root_owners(FLEET_INGRESS, "verify.korenet.cloud") == [
        "fleet-portals-canonical"
    ]
    for manifest in VERIFY_ALTERNATE_MANIFESTS:
        assert _root_owners(manifest, "verify.korenet.cloud") == []


def test_admin_and_approvals_hosts_have_distinct_canonical_owners() -> None:
    fleet = yaml.safe_load(FLEET_INGRESS.read_text(encoding="utf-8"))
    fleet_rules = {rule["host"]: rule for rule in fleet["spec"]["rules"]}
    for host, api_service in [("admin.korenet.cloud", "admin-portal"), ("superadmin.korenet.cloud", "superadmin-dashboard"), ("unify.korenet.cloud", "command-dashboard")]:
        paths = {entry["path"]: entry["backend"]["service"] for entry in fleet_rules[host]["http"]["paths"]}
        assert paths["/"] == {"name": "korenet-admin-portal", "port": {"number": 80}}
        assert paths["/auth"] == {"name": "admin-portal", "port": {"number": 8080}}
        assert paths["/api"] == {"name": api_service, "port": {"number": 8080}}
    assert "approvals.korenet.cloud" not in fleet_rules

    values = yaml.safe_load(ADMIN_VALUES.read_text(encoding="utf-8"))
    assert values["ingress"]["approvalsBackend"] == {
        "serviceName": "admin-portal",
        "servicePort": 8080,
    }
    template = ADMIN_TEMPLATE.read_text(encoding="utf-8")
    assert "if and .Values.ingress.enabled $allowApprovalsHost" in template
    assert 'list "admin.korenet.cloud" "adminportal.korenet.cloud"' in template
    assert 'eq .Release.Name "korenet"' in template
    assert 'eq .Release.Namespace "default"' in template
    assert "$.Values.ingress.approvalsBackend.serviceName" in template


def test_control_centre_uses_british_hostname_and_one_release_owner() -> None:
    values = yaml.safe_load(CONTROL_VALUES.read_text(encoding="utf-8"))
    hosts = [entry["host"] for entry in values["ingress"]["hosts"]]
    tls_hosts = values["ingress"]["tls"][0]["hosts"]
    assert "controlcentre.korenet.cloud" in hosts
    assert "controlcentre.korenet.cloud" in tls_hosts
    assert "controlcenter.korenet.cloud" not in hosts
    assert "controlcenter.korenet.cloud" not in tls_hosts

    template = CONTROL_TEMPLATE.read_text(encoding="utf-8")
    assert 'eq .Release.Name "controlcenter"' in template
    assert 'eq .Release.Namespace "korenet"' in template
    assert 'ne .host "controlcentre.korenet.cloud"' in template


def test_superadmin_does_not_claim_admin_hostname() -> None:
    values = yaml.safe_load(SUPERADMIN_VALUES.read_text(encoding="utf-8"))
    hosts = [entry["host"] for entry in values["ingress"]["hosts"]]
    tls_hosts = values["ingress"]["tls"][0]["hosts"]
    assert hosts == ["superadmin.korenet.cloud"]
    assert tls_hosts == ["superadmin.korenet.cloud"]


def test_crm_crypto_workflow_is_fully_wired() -> None:
    template = CRM_TEMPLATE.read_text(encoding="utf-8")
    assert 'data-page="crypto"' in template
    assert "case 'crypto': await renderCrypto(); break;" in template
    assert "async function renderCrypto()" in template
    assert "api('/crypto/transactions?limit=200')" in template
    assert "if(page === 'crypto')" not in template
    assert "Crypto operations are forbidden by policy." not in template
    assert "function newCryptoTx() {\n  openModal('New Crypto Transaction'" in template
    assert "api('/crypto/transactions', {method:'POST'" in template
    assert "async function reconcileCryptoTransactions()" in template
    assert "api('/crypto/transactions/reconcile', {method:'POST'})" in template
