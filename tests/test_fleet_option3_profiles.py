from __future__ import annotations

from pathlib import Path

import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
INVENTORY_PATH = REPO_ROOT / "config" / "fleet" / "service-inventory.option3.yaml"
PROFILES_PATH = REPO_ROOT / "config" / "fleet" / "service-adapter-profiles.option3.yaml"
CONTRACT_PATH = REPO_ROOT / "config" / "fleet" / "hybrid-shared-contract.option3.yaml"


def _read_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_inventory_resolved_for_exchange_dex_banks() -> None:
    inventory = _read_yaml(INVENTORY_PATH)
    services = {svc["key"]: svc for svc in inventory.get("services") or []}

    assert services["exchange"]["host"] == "exchange.korenet.cloud"
    assert services["exchange"]["expected"]["root"] == 302
    assert services["exchange"]["expected"]["health"] == 200

    assert services["dex"]["host"] == "dex.korenet.cloud"
    assert services["dex"]["expected"]["root"] == 302
    assert services["dex"]["expected"]["health"] == 200

    assert services["banks"]["host"] == "banks.korenet.cloud"
    assert services["banks"]["expected"]["root"] == 302
    assert services["banks"]["expected"]["health"] == 200


def test_inventory_has_no_unknown_runtime_expectations() -> None:
    inventory = _read_yaml(INVENTORY_PATH)

    for service in inventory.get("services") or []:
        expected = service.get("expected") or {}
        if expected.get("root") == "n/a":
            continue
        assert expected.get("root") != "unknown", service["key"]
        assert expected.get("health") != "unknown", service["key"]
        assert service.get("namespace") != "unresolved", service["key"]


def test_adapter_profile_registry_is_referenced_by_contract() -> None:
    contract = _read_yaml(CONTRACT_PATH)
    assert contract["references"]["adapterProfiles"] == "config/fleet/service-adapter-profiles.option3.yaml"


def test_auth_entrypoint_profile_includes_resolved_redirect_services() -> None:
    profiles = _read_yaml(PROFILES_PATH)
    auth_services = set(profiles["profiles"]["auth-entrypoint"]["services"])

    for service_key in ("banks", "dex", "exchange"):
        assert service_key in auth_services
