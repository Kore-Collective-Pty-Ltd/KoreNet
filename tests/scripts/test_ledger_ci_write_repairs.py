import importlib.util
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from Scripts import provision_fnb_agent_pg_role as roles


def verification_connection(monkeypatch):
    connection = MagicMock()
    rows = [(roles.ROLE, 0)] + [(0,)] * 7 + [(1,)] * 6 + [(0,)] * 8
    monkeypatch.setattr(roles, "_sql_connect", lambda *_: connection)
    return connection, rows


@pytest.mark.parametrize(
    "identity",
    [
        None,
        (),
        (roles.ROLE,),
        ("other_role", False),
        (roles.ROLE, 1),
        (roles.ROLE, None),
        (roles.ROLE, "x"),
        (roles.ROLE, 0, 0),
    ],
    ids=[
        "missing",
        "empty",
        "short",
        "wrong-role",
        "superuser",
        "null",
        "nonnumeric",
        "wide",
    ],
)
def test_verifier_rejects_untrusted_identity(monkeypatch, identity):
    connection, _ = verification_connection(monkeypatch)
    connection.cursor.return_value.fetchone.return_value = identity
    with pytest.raises(RuntimeError, match="Unexpected or privileged"):
        roles.verify_denials("test-only")
    assert connection.cursor.return_value.execute.call_count == 1
    connection.rollback.assert_called_once()
    connection.close.assert_called_once()
    connection.commit.assert_not_called()


@pytest.mark.parametrize(
    "position",
    [1, 2, 4, 20, 21],
    ids=["table", "column", "insert", "schema", "ownership"],
)
@pytest.mark.parametrize(
    "row",
    [None, (), (None,), ("0",), (0, 1)],
    ids=["missing", "empty", "null", "noninteger", "wide"],
)
def test_verifier_rejects_unavailable_privilege(monkeypatch, position, row):
    connection, rows = verification_connection(monkeypatch)
    rows[position] = row
    connection.cursor.return_value.fetchone.side_effect = rows
    with pytest.raises(RuntimeError, match="Effective privilege result unavailable"):
        roles.verify_denials("test-only")
    connection.rollback.assert_called_once()
    connection.close.assert_called_once()
    connection.commit.assert_not_called()


@pytest.mark.parametrize(
    "position,name",
    [
        (1, "deleteShadowLedger"),
        (2, "updateShadowAmount"),
        (4, "insertVault"),
        (20, "createTable"),
        (21, "dropTrigger"),
    ],
)
def test_verifier_reports_excessive_privilege(monkeypatch, position, name):
    connection, rows = verification_connection(monkeypatch)
    rows[position] = (1,)
    connection.cursor.return_value.fetchone.side_effect = rows
    results, passed = roles.verify_denials("test-only")
    assert not passed
    assert results[name] == "ALLOWED - PRIVILEGE TOO BROAD"
    commands = connection.cursor.return_value.execute.call_args_list
    assert all(call.args[0].startswith("SELECT") for call in commands)
    assert all(isinstance(call.args[1], tuple) for call in commands[1:])
    connection.commit.assert_not_called()


def test_verifier_closes_connection_if_rollback_fails(monkeypatch):
    connection, rows = verification_connection(monkeypatch)
    connection.cursor.return_value.fetchone.side_effect = rows
    connection.rollback.side_effect = RuntimeError("rollback failed")
    with pytest.raises(RuntimeError, match="rollback failed"):
        roles.verify_denials("test-only")
    connection.close.assert_called_once()
    connection.commit.assert_not_called()


def test_privilege_verifier_performs_no_write_probes(monkeypatch):
    connection = MagicMock()
    cursor = connection.cursor.return_value
    cursor.fetchone.side_effect = (
        [(roles.ROLE, 0)] + [(0,)] * 7 + [(1,)] * 6 + [(0,)] * 8
    )
    monkeypatch.setattr(roles, "_sql_connect", lambda *_: connection)
    results, passed = roles.verify_denials("test-only")
    assert passed
    assert len(results) == 21
    commands = [call.args[0] for call in cursor.execute.call_args_list]
    assert commands[0] == "SELECT USER_NAME(), IS_SRVROLEMEMBER('sysadmin')"
    assert all(command.startswith("SELECT") for command in commands)
    connection.rollback.assert_called_once()
    connection.close.assert_called_once()


def test_privilege_lookup_error_is_not_misreported_as_denial(monkeypatch):
    connection = MagicMock()
    connection.cursor.return_value.fetchone.side_effect = [
        (roles.ROLE, 0),
        RuntimeError("lookup failed"),
    ]
    monkeypatch.setattr(roles, "_sql_connect", lambda *_: connection)
    with pytest.raises(RuntimeError, match="lookup failed"):
        roles.verify_denials("test-only")
    connection.rollback.assert_called_once()


def test_retired_vault_backfill_fails_closed_on_import():
    tool = (
        Path(__file__).resolve().parents[2]
        / "retired"
        / "pg-scripts"
        / "rb_restore_vault_array_notnull.py"
    )
    spec = importlib.util.spec_from_file_location(
        "rb_restore_vault_array_notnull", tool
    )
    module = importlib.util.module_from_spec(spec)
    with pytest.raises(RuntimeError, match="RETIRED: PostgreSQL-era tool"):
        spec.loader.exec_module(module)


def test_canonical_reconciliation_grants_are_select_only():
    canonical_grants = [
        statement
        for statement in roles.GRANTS
        if "[dbo].[LedgerEntries]" in statement
        or "[dbo].[linked_bank_accounts]" in statement
    ]
    assert canonical_grants == [
        "GRANT SELECT ON OBJECT::[dbo].[LedgerEntries] TO [fnb_agent_node]",
        "GRANT SELECT ON OBJECT::[dbo].[linked_bank_accounts] TO [fnb_agent_node]",
    ]


@pytest.mark.parametrize(
    "check_name", ["readCanonicalLedger", "readLinkedBankAccounts"]
)
def test_missing_canonical_select_is_reported(monkeypatch, check_name):
    connection = MagicMock()
    cursor = connection.cursor.return_value

    def result():
        statement, *rest = cursor.execute.call_args.args
        parameters = rest[0] if rest else ()
        if "USER_NAME()" in statement:
            return (roles.ROLE, 0)
        if not parameters:
            return (0,)
        relation, privilege = parameters[0], parameters[1]
        denied_relation = (
            "dbo.LedgerEntries"
            if check_name == "readCanonicalLedger"
            else "dbo.linked_bank_accounts"
        )
        if privilege == "SELECT":
            return (int(relation != denied_relation),)
        return (int(privilege == "UPDATE" and "ledger_state" in parameters),)

    cursor.fetchone.side_effect = result
    monkeypatch.setattr(roles, "_sql_connect", lambda *_: connection)
    results, passed = roles.verify_denials("test-only")
    assert not passed
    assert results[check_name] == "DENIED - TOO RESTRICTIVE"
