from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
RUNBOOK_ID = "RB-TIER-ONE-TRADING-IMAGE-BUILD-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
SCRIPT = ROOT / "Scripts/rb_tier_one_trading_image_build_001.py"
SPEC = ROOT / "config/runbooks/RB-TIER-ONE-TRADING-IMAGE-BUILD-001.yaml"
WORKFLOW = ROOT / ".github/workflows/tier-one-trading-image-build.yml"
REQUIREMENTS = ROOT / "services/tier-one-trading/requirements.txt"


def invoke(parameters: dict, phrase: str = PHRASE):
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=ROOT,
        env={
            **os.environ,
            "KORENET_RUNBOOK_ID": RUNBOOK_ID,
            "KORENET_CONFIRMATION_PHRASE": phrase,
            "KORENET_CORRELATION_ID": "00000000-0000-4000-8000-000000000001",
            "KORENET_RUNBOOK_PARAMETERS": json.dumps(parameters),
        },
        capture_output=True,
        text=True,
        timeout=30,
    )


def valid_parameters(**overrides):
    parameters = {
        "sourceSha": "a" * 40,
        "executionIntentObject": {
            "runbookId": RUNBOOK_ID,
            "requestedAction": "BUILD_TIER_ONE_TRADING_IMAGE",
            "movesMoney": False,
        },
        "execute": False,
    }
    parameters.update(overrides)
    return parameters


def test_build_runbook_dry_run_is_build_only():
    result = invoke(valid_parameters())

    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["mode"] == "DRY_RUN"
    assert payload["movesMoney"] is False
    assert payload["deploymentPerformed"] is False
    assert payload["plan"]["workflow"] == "tier-one-trading-image-build.yml"
    assert payload["plan"]["deploysResources"] is False


def test_build_runbook_rejects_wrong_confirmation():
    result = invoke(valid_parameters(), phrase="wrong")

    assert result.returncode == 3


def test_build_runbook_rejects_unbound_or_financial_intent():
    unbound = invoke(
        valid_parameters(
            executionIntentObject={"runbookId": "wrong", "movesMoney": False}
        )
    )
    financial = invoke(
        valid_parameters(
            executionIntentObject={"runbookId": RUNBOOK_ID, "movesMoney": True}
        )
    )

    assert unbound.returncode == 6
    assert financial.returncode == 6


def test_build_workflow_and_spec_are_immutable_build_only():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    spec = yaml.safe_load(SPEC.read_text(encoding="utf-8"))

    assert "az acr build" in workflow
    assert "az acr repository show" in workflow
    assert "tier-one-trading-image-build-receipt" in workflow
    assert 'python -m venv "${TEST_VENV}"' in workflow
    assert 'source "${TEST_VENV}/bin/activate"' in workflow
    assert (
        "cp services/shared/korenet_auth.py "
        "services/tier-one-trading/korenet_auth.py" in workflow
    )
    assert "rm -f services/tier-one-trading/korenet_auth.py" in workflow
    assert "pushd services/tier-one-trading" in workflow
    assert (
        'AUTH_SESSION_SECRET="tier-one-ci-test-session-key" python -m pytest -q'
        in workflow
    )
    assert "AUTH_SESSION_SECRET_ALLOW_EPHEMERAL" not in workflow
    assert "PYTHONPATH=" not in workflow
    assert "python -m pytest services/tier-one-trading -q" not in workflow
    assert "--break-system-packages" not in workflow
    assert "kubectl apply" not in workflow
    assert "kubectl set image" not in workflow
    assert spec["contract"]["deploysResources"] is False
    assert spec["contract"]["immutableDigestOutputRequired"] is True
    assert spec["contract"]["pnrPreflightRequired"] is True


def test_runtime_dependencies_have_unique_fleet_standard_pins():
    requirements = [
        line.strip()
        for line in REQUIREMENTS.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    package_names = [
        line.split("[", 1)[0].split("=", 1)[0].split(">", 1)[0].lower()
        for line in requirements
    ]

    assert len(package_names) == len(set(package_names))
    assert "azure-identity==1.19.0" in requirements
    assert "azure-servicebus==7.12.3" in requirements
    assert "pyodbc==5.3.0" in requirements
    assert not any(name.startswith("psycopg") for name in package_names)


def test_sql_driver_packaging_and_approved_environment_refs():
    service = REQUIREMENTS.parent
    dockerfile = (service / "Dockerfile").read_text(encoding="utf-8")
    config = yaml.safe_load((service / "sql-persistence.env.yaml").read_text(encoding="utf-8"))
    env = {item["name"]: item for item in config["env"]}
    assert "python:3.11-slim-bookworm" in dockerfile
    assert "msodbcsql18 unixodbc" in dockerfile
    assert "ACCEPT_EULA=Y" in dockerfile
    assert env["KORENET_SQL_CONNECTION_STRING"]["valueFrom"]["secretKeyRef"] == {
        "name": "korenet-secrets", "key": "KORENET_SQL_CONNECTION_STRING",
    }
    assert env["TIER_ONE_REQUIRE_PERSISTENCE"]["value"] == "true"
    assert env["TIER_ONE_TENANT_ID"]["value"] == "c44685be-fd01-4433-a3b6-c46d3e11b82c"
    assert "KORENET_PG_CONNECTION_STRING" not in env
