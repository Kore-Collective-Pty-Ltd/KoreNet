from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
TENANT = ROOT / "config" / "tenants" / "global-bank-of-commerce-antigua.yaml"
TRADING = ROOT / "deploy" / "k8s" / "tier-one-trading" / "deployment.yaml"
KCM1_NGINX = ROOT / "frontend" / "nginx.kcm1.conf"
KCM2_CONTROLLER = (
    ROOT
    / "CardManagementPortal.Module"
    / "Controllers"
    / "OrchestrationBFFController.cs"
)


def test_gbc_antigua_vaults_are_complete_but_unfunded() -> None:
    tenant = yaml.safe_load(TENANT.read_text(encoding="utf-8"))

    assert tenant["bic"] == "GBCLAGAG"
    assert tenant["status"] == "DECLARED_UNPROVISIONED"
    assert tenant["posture"] == "OMEGA777_QUANTUM_SOVEREIGN"
    assert {vault["purpose"] for vault in tenant["vaults"]} == {
        "cards",
        "payroll",
        "institutional",
        "reserve",
        "insurance",
        "bonds",
        "perpetual-sovereign",
    }
    assert len(tenant["vaults"]) == 7
    for vault in tenant["vaults"]:
        assert vault["state"] == "PENDING_APPROVAL"
        assert vault["requestedOpeningBalances"] == {
            "USD": 500_000_000,
            "ZAR": 500_000_000,
            "EUR": 500_000_000,
            "GBP": 500_000_000,
        }
        assert vault["bookedBalances"] == {"USD": 0, "ZAR": 0, "EUR": 0, "GBP": 0}
        assert vault["fundingEvidence"] == "ABSENT"
        assert vault["paired"] is False
        assert vault["mirrored"] is False


def test_financial_activation_remains_fail_closed() -> None:
    tenant = yaml.safe_load(TENANT.read_text(encoding="utf-8"))

    assert all(rail["enabled"] is False for rail in tenant["rails"])
    assert all(corridor["enabled"] is False for corridor in tenant["corridors"])
    assert tenant["koreOneIssuing"]["sharedBin"] is None
    assert tenant["koreOneIssuing"]["cardsIssued"] == 0
    assert tenant["koreOneIssuing"]["activationEnabled"] is False
    assert tenant["minting"]["autonomousMintingEnabled"] is False
    assert tenant["minting"]["executionEnabled"] is False
    assert tenant["workloads"]["unifiedOrchestrator"]["autonomousFinancialExecution"] is False


def test_m0_m4_taxonomy_is_complete_and_requested_balances_are_excluded() -> None:
    tenant = yaml.safe_load(TENANT.read_text(encoding="utf-8"))
    reporting = tenant["monetaryReporting"]

    assert list(reporting["layers"]) == ["M0", "M1", "M2", "M3", "M4"]
    assert sum(len(components) for components in reporting["layers"].values()) == 14
    assert reporting["bookedBalancesFeedOnly"] is True
    assert reporting["requestedBalancesExcluded"] is True
    assert reporting["sourceObservationsRequired"] is True


def test_datasource_catalog_is_shared_by_trading_kcm1_and_kcm2() -> None:
    documents = [document for document in yaml.safe_load_all(TRADING.read_text()) if document]
    # The datasource catalog moved from a plaintext ConfigMap into the CSI
    # SecretProviderClass (tier-one-trading-panel-urls); allowed hosts remain
    # declared inline on the Deployment.
    spc = next(
        document
        for document in documents
        if document["kind"] == "SecretProviderClass"
        and document["metadata"]["name"] == "tier-one-trading-keyvault"
    )
    secret_names = {
        secret["secretName"]: secret for secret in spc["spec"]["secretObjects"]
    }
    panel = secret_names["tier-one-trading-panel-urls"]
    object_keys = {item["objectName"]: item["key"] for item in panel["data"]}
    assert object_keys["TIER-ONE-DATA-SOURCES-URL"] == "TIER_ONE_DATA_SOURCES_URL"

    deployment = next(document for document in documents if document["kind"] == "Deployment")
    env = {
        item["name"]: item.get("value")
        for item in deployment["spec"]["template"]["spec"]["containers"][0]["env"]
    }
    assert "cardportal.korenet.svc.cluster.local" in env["TIER_ONE_ALLOWED_UPSTREAM_HOSTS"]

    nginx = KCM1_NGINX.read_text(encoding="utf-8")
    assert "location = /api/kcm2/data-sources" in nginx
    assert "/api/bff/orchestration/data-sources" in nginx

    controller = KCM2_CONTROLLER.read_text(encoding="utf-8")
    assert '[HttpGet("data-sources")]' in controller
    assert "allRequiredActive" in controller
    assert "autonomousMintingEnabled = false" in controller
