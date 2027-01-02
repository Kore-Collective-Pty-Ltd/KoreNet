from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "config" / "fleet" / "apim-api-catalog.v1.json"
FANOUT = ROOT / "config" / "fleet" / "ecosystem-fanout.v1.yaml"
LOGIC_APPS = ROOT / "config" / "fleet" / "logic-app-inventory.v1.json"
INVENTORY = ROOT / "config" / "fleet" / "service-inventory.option3.yaml"


def _module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_apim_catalog_is_deterministic_and_covers_every_public_service() -> None:
    generator = _module(
        ROOT / "Scripts" / "generate_apim_ecosystem_catalog.py", "apim_generator"
    )
    generated = generator.generate()
    committed = json.loads(CATALOG.read_text(encoding="utf-8"))
    inventory = yaml.safe_load(INVENTORY.read_text(encoding="utf-8"))

    assert generated == committed
    assert {
        "korenet-unified-v1",
        "korenet-fastapi",
        "korenet-open-banking",
        "korenet-v13",
        "kcm1",
        "kcm2",
    }.issubset({api["id"] for api in committed["apis"]})

    public_services = {
        service["key"] for service in inventory["services"] if service.get("host")
    }
    catalog_services = {
        api["serviceKey"] for api in committed["apis"] if api.get("serviceKey")
    }
    assert public_services == catalog_services
    # Six platform core APIs sit alongside one catalog entry per public fleet
    # service. A core API whose id is itself a public fleet service (kcm1) is
    # one service represented once — its core entry carries the serviceKey —
    # so it is not counted twice.
    core_overlap = len({"kcm1", "kcm2"} & public_services)
    assert len(committed["apis"]) == len(public_services) + 6 - core_overlap
    assert len(committed["ecosystemApis"]) == len(public_services) + 4 - core_overlap
    assert all(api["backendUrl"].startswith("https://") for api in committed["apis"])


def test_five_passes_cover_logic_apps_trunks_profiles_and_shadow_boundary() -> None:
    verifier = _module(
        ROOT / "Scripts" / "verify_ecosystem_wiring.py", "ecosystem_verifier"
    )
    fanout = yaml.safe_load(FANOUT.read_text(encoding="utf-8"))
    logic_apps = json.loads(LOGIC_APPS.read_text(encoding="utf-8"))
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))

    results = [verifier.verify_once(index) for index in range(1, 6)]
    assert [result["status"] for result in results] == ["PASS"] * 5
    assert all(result["apiCount"] == len(catalog["apis"]) for result in results)
    assert all(result["trunkCount"] == 18 for result in results)
    assert all(result["profileCount"] == 23 for result in results)
    assert set(fanout["sovereignProfiles"]) == verifier.REQUIRED_PROFILES | {
        "omegaprime"
    }
    assert fanout["mode"] == "SHADOW"
    assert fanout["financialAuthority"] is False
    assert fanout["autonomousArming"] is False
    assert fanout["validation"]["repeatPasses"] == 5

    trunk = next(item for item in fanout["trunks"] if item["id"] == "logic-apps")
    expected = {
        f"{item['resourceGroup']}/{item['name']}" for item in logic_apps["workflows"]
    }
    assert set(trunk["targets"]) == expected
    assert logic_apps["autonomousTriggering"] is False


def test_apim_bicep_consumes_catalog_and_applies_governed_policy() -> None:
    template = (
        ROOT / "Infrastructure" / "apim" / "korenet-api-gateway" / "main.bicep"
    ).read_text(encoding="utf-8")

    assert (
        "loadJsonContent('../../../config/fleet/apim-api-catalog.v1.json')" in template
    )
    assert (
        "resource catalogApis 'Microsoft.ApiManagement/service/apis@2024-05-01'"
        in template
    )
    assert (
        "resource catalogOperations 'Microsoft.ApiManagement/service/apis/operations@2024-05-01'"
        in template
    )
    assert (
        "resource catalogPolicies 'Microsoft.ApiManagement/service/apis/policies@2024-05-01'"
        in template
    )
    assert (
        "resource catalogDiagnostics 'Microsoft.ApiManagement/service/apis/diagnostics@2024-05-01'"
        in template
    )
    assert "value: ecosystemApiPolicyXml" in template
    assert 'require-signed-tokens="true"' in template
    assert 'require-expiration-time="true"' in template
    assert "korenet-infrastructure-errors" in FANOUT.read_text(encoding="utf-8")


def test_api_ecosystem_urls_match_service_ingress_hosts() -> None:
    settings = json.loads(
        (ROOT / "KoreNet.API" / "appsettings.json").read_text(encoding="utf-8")
    )
    for module, chart in (("KoreRouter", "korerouter"), ("KorePulse", "korepulse")):
        values = yaml.safe_load(
            (
                ROOT
                / "Infrastructure"
                / "helm"
                / "korenet-umbrella"
                / "charts"
                / chart
                / "values.yaml"
            ).read_text(encoding="utf-8")
        )
        host = values["ingress"]["hosts"][0]["host"]
        assert settings["EcosystemServices"][module]["Url"] == f"https://{host}"


def test_api_ecosystem_registry_uses_existing_canonical_services() -> None:
    registry = json.loads(
        (ROOT / "KoreNet.API" / "Ecosystem" / "ecosystem-registry.json").read_text(
            encoding="utf-8"
        )
    )
    modules = {module["id"]: module for module in registry["modules"]}
    for module, service in (
        ("KoreValues", "korevalues"),
        ("KoreExchange", "koreexchange"),
    ):
        assert modules[module]["clusterHost"] == f"{service}.default.svc"
        assert modules[module]["port"] == 80
        assert modules[module]["healthPath"] == "/health"
