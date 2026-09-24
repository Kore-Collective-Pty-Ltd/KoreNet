from __future__ import annotations

import base64
import importlib.util
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_microsoft_fabric_e2e_001.py"


def load_module():
    spec = importlib.util.spec_from_file_location("fabric_runbook", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_runbook_is_bound_to_verified_fabric_resources() -> None:
    module = load_module()
    assert module.WORKSPACE_ID == "f57e12c3-9665-42da-8de8-e3b19bf3dd35"
    assert module.CAPACITY_ID == "b580ed50-b31f-4401-8ab6-a14510f65b4c"
    assert module.LAKEHOUSE_ID == "751692aa-538d-4d4d-83da-84c00e47f016"
    assert module.SQL_ENDPOINT_ID == "a7bccf30-9293-4fd4-a21f-346dbf1a1d97"
    assert module.LEDGER_POSTGRES_HOST == "korenetprog.postgres.database.azure.com"
    assert module.LEDGER_POSTGRES_DATABASE == "korenet_fabric"


def test_runbook_accepts_only_immutable_image_and_exact_hash(monkeypatch) -> None:
    module = load_module()
    parameters = {
        "image": "korenetsacr.azurecr.io/microsoftfabric-integration@sha256:"
        + "a" * 64,
        "manifestSha256": module.manifest_hash(ROOT),
        "execute": False,
        "executionIntentObject": {"runbookId": module.RUNBOOK_ID, "movesMoney": False},
    }
    monkeypatch.setenv("KORENET_RUNBOOK_ID", module.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", module.CONFIRMATION)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    monkeypatch.setenv("KORENET_CORRELATION_ID", "test")
    assert module.main() == 0


def test_runbook_uses_viewer_role_what_if_and_rollbacks() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    assert '"role": "Viewer"' in text
    assert "arm_deploy(root, what_if=True)" in text
    assert "preflight_authority()" in text
    assert "Managed Identity Contributor" in text
    assert "workspace Admin" in text


def test_runbook_verifies_ledger_after_rollout() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    assert "def verify_ledger()" in text
    assert "/health/ledger" in text
    assert "ledger_evidence = verify_ledger()" in text
    assert "ledgerEvidence=ledger_evidence" in text
    assert "DefaultAzureCredential" in text
    assert '"az", "deployment"' not in text
    assert "assignment_added" in text
    assert '"--dry-run=server"' in text
    assert "verify_application()" in text


def test_postgres_ledger_preflight_accepts_approved_secret(monkeypatch) -> None:
    module = load_module()
    connection = (
        "Host=korenetprog.postgres.database.azure.com;Database=korenet_fabric;"
        "Username=test;Password=test;SSL Mode=Require"
    )
    secret = {
        "data": {
            "LEDGER_DB_CONNECTION_STRING": base64.b64encode(
                connection.encode()
            ).decode()
        }
    }
    monkeypatch.setattr(
        module,
        "run",
        lambda *args: subprocess.CompletedProcess(args, 0, json.dumps(secret), ""),
    )

    evidence = module.verify_postgres_ledger_secret()

    assert evidence["provider"] == "AzurePostgreSQL"
    assert evidence["database"] == "korenet_fabric"
    assert "Password" not in json.dumps(evidence)


def test_postgres_ledger_preflight_rejects_azure_sql(monkeypatch) -> None:
    module = load_module()
    connection = "Server=koresql0001.database.windows.net;Database=KoreNetFabricLedger"
    secret = {
        "data": {
            "LEDGER_DB_CONNECTION_STRING": base64.b64encode(
                connection.encode()
            ).decode()
        }
    }
    monkeypatch.setattr(
        module,
        "run",
        lambda *args: subprocess.CompletedProcess(args, 0, json.dumps(secret), ""),
    )

    try:
        module.verify_postgres_ledger_secret()
    except module.RunbookError as error:
        assert "approved Azure PostgreSQL" in str(error)
    else:
        raise AssertionError("Azure SQL ledger secret was accepted")
