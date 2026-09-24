from pathlib import Path
import json


ROOT = Path(__file__).resolve().parents[1]
TIER_ONE = ROOT / "services" / "tier-one-trading" / "contracts.py"
KCM1 = ROOT / "frontend" / "src" / "components" / "Kcm1OperationsDashboard.tsx"
KCM2_CATALOG = (
    ROOT
    / "CardManagementPortal.Module"
    / "Services"
    / "KcmProjectInventoryCatalog.cs"
)
KCM2_CONTROL = (
    ROOT / "CardManagementPortal.Module" / "wwwroot" / "control-center.html"
)
MANIFEST = ROOT / "config" / "fleet" / "kcm-upstream-sources.v1.json"


def test_tier_one_and_kcm2_share_the_complete_upstream_key_set() -> None:
    tier_one = TIER_ONE.read_text(encoding="utf-8")
    kcm2 = KCM2_CATALOG.read_text(encoding="utf-8")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    keys = {source["key"] for source in manifest["sources"]}

    assert len(keys) == 74
    assert len(keys) == len(manifest["sources"])
    assert "_load_source_panels()" in tier_one
    assert "LoadDataSources(configuration, environment)" in kcm2
    assert 'Source("' not in kcm2
    assert "(\"kore-card\", \"KoreCard\")" not in tier_one
    assert {
        "compliance",
        "watchlists",
        "treasury",
        "crm",
        "ncd",
        "korebank",
        "swift-dashboard",
        "kma",
        "uma",
        "uma-me",
        "vaults",
        "payments",
        "crypto",
        "koreone",
        "admin",
        "superadmin",
        "academy",
        "suite",
        "one",
        "cards",
        "cardpairing",
        "omniview",
        "settlements",
        "exchange",
        "trading",
        "dex",
        "elite-bank",
        "morrisonbank",
        "omega777",
    } <= keys


def test_manifest_has_complete_safe_source_and_signal_contracts() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    assert manifest["version"] == 1
    assert manifest["contract"] == "korenet.kcm.upstream-sources.v1"
    assert manifest["evidencePolicy"] == "configuration-is-not-availability"
    assert len({source["clientName"] for source in manifest["sources"]}) == 74
    assert sum(len(source["signals"]) for source in manifest["sources"]) == 80
    for source in manifest["sources"]:
        assert source["defaultUrl"].startswith(("http://", "https://"))
        assert source["screenUrl"].startswith(("http://", "https://"))
        assert source["signals"]
        assert all(signal["type"] for signal in source["signals"])
        assert all(
            signal["url"].startswith(("http://", "https://"))
            for signal in source["signals"]
        )

    sources = {source["key"]: source for source in manifest["sources"]}
    assert sources["swift-dashboard"]["signals"][0]["url"] == (
        "https://swift-dashboard.korenet.cloud/health"
    )
    assert sources["watchlists"]["signals"][0]["url"] == (
        "https://watchlists.korenet.cloud/health"
    )
    assert sources["uma-me"]["signals"][0]["type"] == "reachability"


def test_kcm1_and_kcm2_render_the_inventory_contract() -> None:
    kcm1 = KCM1.read_text(encoding="utf-8")
    kcm2 = KCM2_CONTROL.read_text(encoding="utf-8")

    assert "/api/kcm2/api/ecosystem-control/project-inventory" in kcm1
    assert "inventorySources.map" in kcm1
    assert "`source-${source.key}`" in kcm1
    assert "inventoryData.dataSources.map" in kcm2
    assert "inventoryData.panels.map" in kcm2
    assert "configuration is not availability" in kcm2
    assert "source.screenUrl" in kcm1
    assert "item.signals" in kcm2
    assert "safeExternalUrl" in kcm1
    assert "safeUrl" in kcm2
