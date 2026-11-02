from __future__ import annotations

import hashlib
import importlib.util
import json
import zipfile
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "Scripts" / "rb_copilot_prime_catalog_deploy_001.py"
CONFIG = REPO / "config" / "runbooks" / "RB-COPILOT-PRIME-CATALOG-DEPLOY-001.yaml"
BOB_SCRIPT = REPO / "Scripts" / "rb_bob_mcp_agent_catalog_deploy_001.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RUNBOOK = _load(SCRIPT, "copilot_prime_catalog_runbook")


def _zip_path() -> Path:
    return (
        REPO
        / "MSTeamsNotification.Module"
        / "TeamsAgentManifests"
        / "production_zips"
        / f"{RUNBOOK.EXPECTED_SLUG}-copilot-manifest-v{RUNBOOK.EXPECTED_VERSION}.zip"
    )


def test_registered_digest_matches_committed_package() -> None:
    actual = hashlib.sha256(_zip_path().read_bytes()).hexdigest()
    assert RUNBOOK.EXPECTED_ZIP_SHA256 == actual


def test_package_manifest_identity_matches_registered_target() -> None:
    with zipfile.ZipFile(_zip_path()) as package:
        manifest = json.loads(package.read("manifest.json").decode("utf-8-sig"))
    assert manifest["id"] == RUNBOOK.EXPECTED_EXTERNAL_ID
    assert manifest["version"] == RUNBOOK.EXPECTED_VERSION


def test_runbook_config_pins_the_same_target_as_the_dispatcher() -> None:
    target = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["runbook"][
        "fixedTarget"
    ]
    assert target == {
        "slug": RUNBOOK.EXPECTED_SLUG,
        "version": RUNBOOK.EXPECTED_VERSION,
        "externalId": RUNBOOK.EXPECTED_EXTERNAL_ID,
        "teamsAppId": RUNBOOK.EXPECTED_TEAMS_APP_ID,
        "zipSha256": RUNBOOK.EXPECTED_ZIP_SHA256,
        "teamName": RUNBOOK.EXPECTED_TEAM_NAME,
    }


def test_digest_agrees_with_bob_catalog_runbook() -> None:
    bob = _load(BOB_SCRIPT, "bob_mcp_catalog_runbook_for_copilot")
    pinned = {p["slug"]: p["sha256"] for p in bob.EXPECTED_PACKAGES}
    assert pinned[RUNBOOK.EXPECTED_SLUG] == RUNBOOK.EXPECTED_ZIP_SHA256


def test_mismatched_digest_parameter_fails_closed() -> None:
    error = RUNBOOK.validate_parameters(
        {
            "slug": RUNBOOK.EXPECTED_SLUG,
            "version": RUNBOOK.EXPECTED_VERSION,
            "externalId": RUNBOOK.EXPECTED_EXTERNAL_ID,
            "teamsAppId": RUNBOOK.EXPECTED_TEAMS_APP_ID,
            "zipSha256": "0" * 64,
            "teamName": RUNBOOK.EXPECTED_TEAM_NAME,
            "install": True,
            "execute": True,
            "executionFlag": True,
        }
    )
    assert error and "zipSha256" in error
