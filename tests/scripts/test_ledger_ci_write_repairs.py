from unittest.mock import MagicMock
import sys

import pytest

from Scripts import provision_fnb_agent_pg_role as roles
from Scripts import rb_restore_vault_array_notnull as backfill


def test_privilege_verifier_performs_no_write_probes(monkeypatch):
    connection = MagicMock()
    cursor = connection.cursor.return_value
    cursor.fetchone.side_effect = [(roles.ROLE, False)] + [(False,)] * 7 + [(True,)] * 4 + [(False,), (False,)]
    monkeypatch.setattr(roles.psycopg2, "connect", lambda *_: connection)
    results, passed = roles.verify_denials("test-only")
    assert passed
    assert len(results) == 13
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