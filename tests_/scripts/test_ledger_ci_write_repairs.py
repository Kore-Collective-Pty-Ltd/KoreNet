from unittest.mock import MagicMock
import sys

import pytest

from Scripts import provision_fnb_agent_pg_role as roles
from Scripts import rb_restore_vault_array_notnull as backfill


def test_privilege_verifier_performs_no_write_probes(monkeypatch):
    connection = MagicMock()
    cursor = connection.cursor.return_value
    cursor.fetchone.side_effect = [(roles.ROLE, False)] + [(False,)] * 7 + [(True,)] * 6 + [(False,)] * 8
    monkeypatch.setattr(roles.psycopg2, "connect", lambda *_: connection)
    results, passed = roles.verify_denials("test-only")
    assert passed
    assert len(results) == 21
    commands = [call.args[0] for call in cursor.execute.call_args_list]
    assert commands[0] == "SET TRANSACTION READ ONLY"
    assert all(command.startswith(("SELECT", "SET TRANSACTION")) for command in commands)
    connection.rollback.assert_called_once()
    connection.close.assert_called_once()


def test_privilege_lookup_error_is_not_misreported_as_denial(monkeypatch):
    connection = MagicMock()
    connection.cursor.return_value.fetchone.side_effect = [(roles.ROLE, False), RuntimeError("lookup failed")]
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
        assert action == "restore_vault_array_notnull"
        raise PermissionError("halted")
    monkeypatch.setattr(backfill, "require_autonomy", halt)
    with pytest.raises(PermissionError, match="halted"):
        backfill.main()
    assert all(call.args[0].startswith("SELECT") for call in cursor.execute.call_args_list)
    connection.commit.assert_not_called()
    connection.close.assert_called_once()


def test_canonical_reconciliation_grants_are_select_only():
    canonical_grants = [statement for statement in roles.GRANTS
                        if 'public."LedgerEntries"' in statement or "public.linked_bank_accounts" in statement]
    assert canonical_grants == [
        'GRANT SELECT ON public."LedgerEntries" TO fnb_agent_node',
        'GRANT SELECT ON public.linked_bank_accounts TO fnb_agent_node',
    ]


@pytest.mark.parametrize("check_name", ["readCanonicalLedger", "readLinkedBankAccounts"])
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
        denied_relation = ('public."LedgerEntries"' if check_name == "readCanonicalLedger"
                           else "public.linked_bank_accounts")
        if privilege == "SELECT":
            return (relation != denied_relation,)
        return (privilege == "UPDATE" and "ledger_state" in parameters,)
    cursor.fetchone.side_effect = result
    monkeypatch.setattr(roles.psycopg2, "connect", lambda *_: connection)
    results, passed = roles.verify_denials("test-only")
    assert not passed
    assert results[check_name] == "DENIED - TOO RESTRICTIVE"