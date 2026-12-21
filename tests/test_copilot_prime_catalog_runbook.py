from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_copilot_prime_catalog_deploy_001.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("copilot_prime_catalog_runbook", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _valid_parameters(module):
    return {
        "slug": module.EXPECTED_SLUG,
        "version": module.EXPECTED_VERSION,
        "externalId": module.EXPECTED_EXTERNAL_ID,
        "teamsAppId": module.EXPECTED_TEAMS_APP_ID,
        "zipSha256": module.EXPECTED_ZIP_SHA256,
        "teamName": module.EXPECTED_TEAM_NAME,
        "install": True,
        "execute": True,
        "executionFlag": True,
        "executionIntentObject": {
            "runbookId": module.RUNBOOK_ID,
            "requestedAction": "PUBLISH_AND_INSTALL_COPILOT_PRIME_111_1_3",
            "zipSha256": module.EXPECTED_ZIP_SHA256,
        },
    }


def test_registered_parameters_are_accepted():
    module = _load_module()
    assert module.validate_parameters(_valid_parameters(module)) is None


def test_version_or_digest_drift_fails_closed():
    module = _load_module()
    parameters = _valid_parameters(module)
    parameters["version"] = "111.1.4"
    assert "version" in module.validate_parameters(parameters)

    parameters = _valid_parameters(module)
    parameters["executionIntentObject"]["zipSha256"] = "0" * 64
    assert "zipSha256" in module.validate_parameters(parameters)


def test_execution_intent_is_mandatory():
    module = _load_module()
    parameters = _valid_parameters(module)
    del parameters["executionIntentObject"]
    assert module.validate_parameters(parameters) == "executionIntentObject is required"