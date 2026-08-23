from pathlib import Path
import re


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


def test_tier_one_and_kcm2_share_the_complete_upstream_key_set() -> None:
    tier_one = TIER_ONE.read_text(encoding="utf-8")
    kcm2 = KCM2_CATALOG.read_text(encoding="utf-8")

    tier_one_keys = set(re.findall(r'\("([a-z0-9-]+)", "[^"]+"\)', tier_one))
    kcm2_keys = set(re.findall(r'Source\("([a-z0-9-]+)"', kcm2))

    assert len(kcm2_keys) == 73
    assert tier_one_keys == kcm2_keys
    assert {
        "compliance",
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
    } <= kcm2_keys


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
