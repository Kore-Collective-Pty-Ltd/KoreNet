import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

MODULE_PATH = (
    Path(__file__).parents[2] / "Scripts" / "rb_sa_bank_edge_postgres_bootstrap_001.py"
)
SPEC = importlib.util.spec_from_file_location("sa_bank_postgres_bootstrap", MODULE_PATH)
RUNBOOK = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(RUNBOOK)


def valid_parameters():
    identities = {}
    for index, (bank, (database, role_name)) in enumerate(
        RUNBOOK.BANKS.items(), start=1
    ):
        identities[bank] = {
            "database": database,
            "roleName": role_name,
            "objectId": f"00000000-0000-4000-8000-{index:012d}",
        }
    return {
        "postgresHost": "korenet-edge-sa.postgres.database.azure.com",
        "postgresAdminUsername": "approved-postgres-admin",
        "identities": identities,
        "execute": False,
    }


def test_accepts_exact_seven_bank_passwordless_plan():
    host, admin, identities, execute = RUNBOOK.validate_parameters(valid_parameters())

    assert host.endswith(".postgres.database.azure.com")
    assert admin == "approved-postgres-admin"
    assert set(identities) == set(RUNBOOK.BANKS)
    assert execute is False


def test_connect_uses_system_ca_with_hostname_verification(monkeypatch):
    captured = {}

    def connect(**kwargs):
        captured.update(kwargs)
        return object()

    monkeypatch.setitem(sys.modules, "psycopg2", types.SimpleNamespace(connect=connect))

    RUNBOOK._connect("server.postgres.database.azure.com", "postgres", "admin", "token")

    assert captured["sslmode"] == "verify-full"
    # sslrootcert must pin a real CA bundle: the libpq "system" store, or the
    # certifi bundle the runbook prefers when it is installed (32c9477bcd —
    # the system store is not resolvable on every runner/container).
    sslrootcert = captured["sslrootcert"]
    assert sslrootcert == "system" or (
        sslrootcert.endswith("cacert.pem") and "certifi" in sslrootcert
    )


def test_principal_lookup_uses_azure_postgres_rolname_column():
    source = MODULE_PATH.read_text(encoding="utf-8")

    assert "SELECT rolname, objectid" in source
    assert "WHERE rolname = %s" in source
    assert "rolename" not in source


def test_rejects_missing_bank_identity():
    parameters = valid_parameters()
    parameters["identities"].pop("absa")

    with pytest.raises(RUNBOOK.ValidationError, match="exactly the seven"):
        RUNBOOK.validate_parameters(parameters)


@pytest.mark.parametrize(
    "mutate,match",
    [
        (lambda p: p.update(postgresHost="legacy.database.windows.net"), "PostgreSQL"),
        (lambda p: p.update(postgresAdminUsername="THISISATESTVALUE"), "verified"),
        (
            lambda p: p["identities"]["fnb"].update(database="wrong_database"),
            "approved mapping",
        ),
        (
            lambda p: p["identities"]["fnb"].update(roleName="wrong-role"),
            "approved mapping",
        ),
        (
            lambda p: p["identities"]["fnb"].update(objectId="not-a-guid"),
            "not a GUID",
        ),
    ],
)
def test_rejects_unapproved_bindings(mutate, match):
    parameters = valid_parameters()
    mutate(parameters)

    with pytest.raises(RUNBOOK.ValidationError, match=match):
        RUNBOOK.validate_parameters(parameters)


def test_main_dry_run_emits_seven_bank_non_value_plan(monkeypatch, capsys):
    monkeypatch.setenv("KORENET_RUNBOOK_ID", RUNBOOK.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", RUNBOOK.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "test-correlation")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(valid_parameters()))

    assert RUNBOOK.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "COMPLETED"
    assert result["mode"] == "DRY_RUN"
    assert result["movesMoney"] is False
    assert result["bankInstructionSent"] is False
    assert result["passwordAuthenticationUsed"] is False
    assert len(result["plan"]) == 7
