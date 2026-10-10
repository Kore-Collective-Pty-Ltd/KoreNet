import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

MODULE_PATH = (
    Path(__file__).parents[2] / "Scripts" / "rb_sa_bank_edge_mssql_bootstrap_001.py"
)
SPEC = importlib.util.spec_from_file_location("sa_bank_mssql_bootstrap", MODULE_PATH)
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
        "sqlServer": "korenet-edge-sa.database.windows.net",
        "identities": identities,
        "execute": False,
    }


def test_accepts_exact_seven_bank_passwordless_plan():
    host, identities, execute = RUNBOOK.validate_parameters(valid_parameters())

    assert host.endswith(".database.windows.net")
    assert set(identities) == set(RUNBOOK.BANKS)
    assert execute is False


def test_connect_uses_aad_token_with_verified_tls(monkeypatch):
    captured = {}

    def connect(conn_str, **kwargs):
        captured["conn_str"] = conn_str
        captured.update(kwargs)
        return object()

    monkeypatch.setitem(sys.modules, "pyodbc", types.SimpleNamespace(connect=connect))

    credential = types.SimpleNamespace(
        get_token=lambda scope: types.SimpleNamespace(token="a" * 32)
    )
    RUNBOOK._connect("server.database.windows.net", "edge_ledger_fnb", credential)

    assert "Encrypt=yes" in captured["conn_str"]
    assert "TrustServerCertificate=no" in captured["conn_str"]
    # Passwordless only: the connection carries an AAD access token, never a
    # UID/PWD pair, and the token scope is the Azure SQL audience.
    assert "PWD" not in captured["conn_str"]
    assert RUNBOOK._SQL_COPT_SS_ACCESS_TOKEN in captured["attrs_before"]
    assert RUNBOOK.TOKEN_SCOPE == "https://database.windows.net/.default"


def test_principal_lookup_binds_sid_not_name():
    source = MODULE_PATH.read_text(encoding="utf-8")

    assert "sys.database_principals" in source
    assert "mapped to a different Entra object" in source
    assert "TYPE = E" in source


def test_observer_schema_is_append_only():
    source = MODULE_PATH.read_text(encoding="utf-8")

    assert "DENY UPDATE, DELETE" in source
    assert "GRANT SELECT, INSERT" in source


def test_rejects_missing_bank_identity():
    parameters = valid_parameters()
    parameters["identities"].pop("absa")

    with pytest.raises(RUNBOOK.ValidationError, match="exactly the seven"):
        RUNBOOK.validate_parameters(parameters)


@pytest.mark.parametrize(
    "mutate,match",
    [
        (lambda p: p.update(sqlServer="legacy.postgres.database.azure.com"), "FQDN"),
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
