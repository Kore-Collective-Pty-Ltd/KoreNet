import sys
from unittest.mock import MagicMock

import pytest

from Scripts import provision_fnb_agent_pg_role as roles
from Scripts import rb_restore_vault_array_notnull as backfill


def verification_connection(monkeypatch):
    connection = MagicMock()
    rows = [(roles.ROLE, False)] + [(False,)] * 7 + [(True,)] * 6 + [(False,)] * 8
    monkeypatch.setattr(roles.psycopg2, "connect", lambda *_: connection)
    return connection, rows


@pytest.mark.parametrize(
    "identity",
    [
        None,
        (),
        (roles.ROLE,),
        ("other_role", False),
        (roles.ROLE, True),
        (roles.ROLE, None),
        (roles.ROLE, 0),
        (roles.ROLE, False, False),
    ],
    ids=[
        "missing",
        "empty",
        "short",
        "wrong-role",
        "superuser",
        "null",
        "integer",
        "wide",
    ],
)
def test_verifier_rejects_untrusted_identity(monkeypatch, identity):
    connection, _ = verification_connection(monkeypatch)
    connection.cursor.return_value.fetchone.return_value = identity
    with pytest.raises(RuntimeError, match="Unexpected or privileged"):
        roles.verify_denials("test-only")
    assert connection.cursor.return_value.execute.call_count == 2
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
    [None, (), (None,), (0,), (False, True)],
    ids=["missing", "empty", "null", "nonboolean", "wide"],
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
    rows[position] = (True,)
    connection.cursor.return_value.fetchone.side_effect = rows
    results, passed = roles.verify_denials("test-only")
    assert not passed
    assert results[name] == "ALLOWED - PRIVILEGE TOO BROAD"
    commands = connection.cursor.return_value.execute.call_args_list
    assert all(
        call.args[0].startswith(("SELECT", "SET TRANSACTION")) for call in commands
    )
    assert all(isinstance(call.args[1], tuple) for call in commands[2:])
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
        [(roles.ROLE, False)] + [(False,)] * 7 + [(True,)] * 6 + [(False,)] * 8
    )
    monkeypatch.setattr(roles.psycopg2, "connect", lambda *_: connection)
    results, passed = roles.verify_denials("test-only")
    assert passed
    assert len(results) == 21
    commands = [call.args[0] for call in cursor.execute.call_args_list]
    assert commands[0] == "SET TRANSACTION READ ONLY"
    assert all(
        command.startswith(("SELECT", "SET TRANSACTION")) for command in commands
    )
    connection.rollback.assert_called_once()
    connection.close.assert_called_once()


def test_privilege_lookup_error_is_not_misreported_as_denial(monkeypatch):
    connection = MagicMock()
    connection.cursor.return_value.fetchone.side_effect = [
        (roles.ROLE, False),
        RuntimeError("lookup failed"),
    ]
    monkeypatch.setattr(roles.psycopg2, "connect", lambda *_: connection)
    with pytest.raises(RuntimeError, match="lookup failed"):
        roles.verify_denials("test-only")
    connection.rollback.assert_called_once()


def test_vault_backfill_halted_before_writes(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["backfill", "--execute"])
    monkeypatch.setenv("FABRIC_DB_CONN", "test-only")
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    monkeypatch.setattr(backfill.psycopg2, "connect", lambda *_, **__: connection)
    monkeypatch.setattr(backfill, "_already_applied", lambda *_: False)
    monkeypatch.setattr(backfill, "_null_counts", lambda *_: {})
    monkeypatch.setattr(backfill, "_nullability", lambda *_: {})

    def halt(actual_cursor, action):
        assert actual_cursor is cursor
        assert action == "fabric_vault_array_notnull_repair"
        raise PermissionError("halted")

    monkeypatch.setattr(backfill, "require_autonomy", halt)
    with pytest.raises(PermissionError, match="halted"):
        backfill.main()
    assert all(
        call.args[0].startswith("SELECT") for call in cursor.execute.call_args_list
    )
    connection.commit.assert_not_called()
    connection.close.assert_called_once()


def test_canonical_reconciliation_grants_are_select_only():
    canonical_grants = [
        statement
        for statement in roles.GRANTS
        if 'public."LedgerEntries"' in statement
        or "public.linked_bank_accounts" in statement
    ]
    assert canonical_grants == [
        'GRANT SELECT ON public."LedgerEntries" TO fnb_agent_node',
        "GRANT SELECT ON public.linked_bank_accounts TO fnb_agent_node",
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
        if "rolsuper" in statement:
            return (roles.ROLE, False)
        if "has_schema_privilege" in statement or "pg_has_role" in statement:
            return (False,)
        relation = parameters[0]
        privilege = parameters[-1]
        denied_relation = (
            'public."LedgerEntries"'
            if check_name == "readCanonicalLedger"
            else "public.linked_bank_accounts"
        )
        if privilege == "SELECT":
            return (relation != denied_relation,)
        return (privilege == "UPDATE" and "ledger_state" in parameters,)

    cursor.fetchone.side_effect = result
    monkeypatch.setattr(roles.psycopg2, "connect", lambda *_: connection)
    results, passed = roles.verify_denials("test-only")
    assert not passed
    assert results[check_name] == "DENIED - TOO RESTRICTIVE"
