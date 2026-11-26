import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "CardManagementPortal.Module"
CATALOG = MODULE / "Services" / "KcmProjectInventoryCatalog.cs"
CONTROLLER = MODULE / "Controllers" / "EcosystemControlController.cs"
PROGRAM = MODULE / "Program.cs"
WWWROOT = MODULE / "wwwroot"
MANIFEST = ROOT / "config" / "fleet" / "kcm-upstream-sources.v1.json"


def test_inventory_catalog_covers_every_packaged_panel() -> None:
    panel_files = sorted(path.stem for path in WWWROOT.glob("*.html"))

    assert len(panel_files) == 47
    assert "inventory" in panel_files
    source = CATALOG.read_text(encoding="utf-8")
    assert 'EnumerateFiles(_environment.WebRootPath, "*.html"' in source
    assert '"IMPLEMENTED"' in source
    assert '"packaged-html"' in source


def test_datasources_are_unique_and_not_claimed_available() -> None:
    source = CATALOG.read_text(encoding="utf-8")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    client_names = [item["clientName"] for item in manifest["sources"]]

    assert len(client_names) == 75
    assert len(client_names) == len(set(client_names))
    assert manifest["contract"] == "korenet.kcm.upstream-sources.v1"
    assert manifest["evidencePolicy"] == "configuration-is-not-availability"
    assert "LoadDataSources(configuration, environment)" in source
    assert 'Source("' not in source
    assert '"CONFIGURED"' in source
    assert '"AddHttpClient registration; availability not inferred"' in source
    assert '"configuration-is-not-availability"' in CONTROLLER.read_text(
        encoding="utf-8"
    )
    assert '"AVAILABLE"' not in source
    assert "string? ScreenUrl" in source
    assert "IReadOnlyList<DataSourceSignal> Signals" in source
    assert 'new("health",' not in source
    assert all(item["signals"] for item in manifest["sources"])
    assert '"CONFIGURATION_INVALID"' in source


def test_equipment_requires_an_approved_source_record() -> None:
    source = CATALOG.read_text(encoding="utf-8")

    assert '"NO_APPROVED_EQUIPMENT_RECORDS"' in source
    assert "Equipment remains empty until an approved source record" in source
    assert re.search(r"software,\s*\[\],\s*new InventoryCounts", source)


def test_inventory_endpoint_and_page_are_wired_into_kcm2() -> None:
    controller = CONTROLLER.read_text(encoding="utf-8")
    program = PROGRAM.read_text(encoding="utf-8")
    inventory = (WWWROOT / "inventory.html").read_text(encoding="utf-8")
    overview = (WWWROOT / "index.html").read_text(encoding="utf-8")
    control_center = (WWWROOT / "control-center.html").read_text(encoding="utf-8")

    assert '[HttpGet("project-inventory")]' in controller
    assert "IKcmProjectInventoryCatalog" in controller
    assert (
        "AddSingleton<IKcmProjectInventoryCatalog, KcmProjectInventoryCatalog>()"
        in program
    )
    assert 'AddRewrite("^(inventory)/?$", "inventory.html"' in program
    assert "/api/ecosystem-control/project-inventory" in inventory
    assert "kcm-suite.css" in inventory
    assert 'href="/inventory"' in overview
    assert 'href="/inventory"' in control_center
    assert 'id="data-sources"' in control_center
    assert 'id="packaged-panels"' in control_center
    assert "inventoryData.dataSources.map" in control_center
    assert "inventoryData.panels.map" in control_center


def test_inventory_includes_requested_financial_and_operational_sources() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    keys = {item["key"] for item in manifest["sources"]}

    for key in (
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
    ):
        assert key in keys


def test_trading_relay_accepts_canonical_panel_keys_without_stale_allowlist() -> None:
    controller = CONTROLLER.read_text(encoding="utf-8")

    assert "private static readonly HashSet<string> TradingPanels" not in controller
    assert "panelKey.Length > 100" in controller
    assert "char.IsAsciiLetterOrDigit" in controller
    assert 'RelayTradingRead($"api/panels/{panelKey}"' in controller
