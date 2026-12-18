from pathlib import Path

import yaml


ROOT = Path(__file__).parents[1]
TENANTS = {
    "revolut-netherlands": {
        "requested_location": "Netherlands",
        "canonical_location": "Europe/London",
        "pack": "revolut-netherlands",
    },
    "charles-schwab-new-york": {
        "requested_location": "New York, USA",
        "canonical_location": "Westlake, USA",
        "pack": "charles-schwab-new-york",
    },
}


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_requested_location_tenants_are_evidence_safe() -> None:
    for tenant_id, expected in TENANTS.items():
        tenant = load_yaml(ROOT / "config" / "tenants" / f"{tenant_id}.yaml")
        assert tenant["tenantId"] == tenant_id
        assert tenant["status"] == "DECLARED_UNPROVISIONED"
        assert tenant["requestedOperatingLocation"]["location"] == expected["requested_location"]
        assert tenant["requestedOperatingLocation"]["verification"] == "REQUESTED_UNVERIFIED"
        assert expected["canonical_location"] in str(tenant["canonicalIdentity"])
        assert tenant["trustedTopology"]["activationEnabled"] is False
        assert tenant["ledgerPipelines"]["postingEnabled"] is False
        assert tenant["ledgerPipelines"]["settlementFinalityEnabled"] is False
        assert all(rail["enabled"] is False for rail in tenant["rails"])
        assert tenant["sandbox"] == {
            "enabled": True,
            "settling": False,
            "syntheticDataOnly": True,
            "mayAssertCreditOrFinality": False,
        }
        assert all(vault["bookedBalance"] is None for vault in tenant["vaults"])


def test_both_welcome_packs_are_complete_and_non_executable() -> None:
    for tenant_id, expected in TENANTS.items():
        pack = ROOT / "welcome-packs" / expected["pack"]
        assert (pack / "README.md").is_file()
        assert (pack / "INTRODUCTION.md").is_file()
        config = load_yaml(pack / "config" / "bank-config.yaml")
        assert config["integration"]["tenantId"] == tenant_id
        assert config["integration"]["status"] == "DECLARED_UNPROVISIONED"
        assert config["integration"]["sandboxSettling"] is False
        assert config["integration"]["trustedTopologyActive"] is False
        assert config["integration"]["ledgerPostingEnabled"] is False
        assert config["integration"]["railsActive"] is False
        assert config["requestedLocation"]["verification"] == "REQUESTED_UNVERIFIED"
