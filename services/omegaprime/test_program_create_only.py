"""Regression tests for OmegaPrime's internal create-only program primitive."""
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock, patch

from registry import MissionRegistry, RegistryError
from store import (
    DuplicateProgramError,
    MemoryStore,
    MssqlStore,
    ProgramCreateOutcomeUnknown,
    StoreError,
)


class MemoryCreateOnlyTests(unittest.TestCase):
    def setUp(self):
        self.store = MemoryStore()
        self.publisher = Mock()
        self.registry = MissionRegistry(self.store, self.publisher)

    def create(self, name="Factory", correlation="corr-1"):
        return self.registry.create_program_only(
            "FACTORY", name, "description", "owner", "actor", correlation
        )

    def test_created_and_audited(self):
        self.assertEqual(
            self.create(), {"programId": "FACTORY", "correlationId": "corr-1"}
        )
        self.assertEqual(self.store.list_programs()[0]["status"], "ACTIVE")
        audit = self.store.list_audit(correlation_id="corr-1")
        self.assertEqual(len(audit), 1)
        self.assertEqual(audit[0]["eventType"], "omegaprime.program.created")
        self.publisher.emit.assert_called_once()

    def test_duplicate_never_overwrites_or_reaudits(self):
        self.create()
        original = self.store.list_programs()
        with self.assertRaises(DuplicateProgramError):
            self.create("Other", "corr-2")
        self.assertEqual(original, self.store.list_programs())
        self.assertEqual(len(self.store.list_audit()), 1)
        self.publisher.emit.assert_called_once()

    def test_parallel_creates_only_one_winner(self):
        barrier = threading.Barrier(8)

        def attempt(index):
            barrier.wait(timeout=5)
            try:
                self.create(f"Factory-{index}", f"corr-{index}")
                return True
            except DuplicateProgramError:
                return False

        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(attempt, range(8))), 1)
        self.assertEqual(len(self.store.list_programs()), 1)
        self.assertEqual(len(self.store.list_audit()), 1)
        self.publisher.emit.assert_called_once()

    def test_audit_failure_leaves_no_program(self):
        with patch.object(self.store, "append_audit", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.create()
        self.assertEqual(self.store.list_programs(), [])
        self.publisher.emit.assert_not_called()

    def test_invalid_correlation_rejected_before_write(self):
        with self.assertRaises(RegistryError):
            self.create(correlation="")
        self.assertEqual(self.store.list_programs(), [])


class SqlContractTests(unittest.TestCase):
    """Exercise actual adapter with a controlled cursor; not a live SQL test."""

    def setUp(self):
        self.conn = Mock(autocommit=True)
        self.cur = self.conn.cursor.return_value
        self.cur.description = [("Created",)]
        self.cur.fetchall.return_value = [(1,)]
        self.cur.nextset.return_value = False
        self.store = MssqlStore(self.conn)

    def create(self):
        self.store.create_program_only(
            "FACTORY", "name", None, "owner", "actor", "correlation"
        )

    def test_single_transaction_insert_and_audit(self):
        self.create()
        self.cur.execute.assert_called_once()
        statement, params = self.cur.execute.call_args.args
        self.assertIn("WITH (UPDLOCK, HOLDLOCK)", statement)
        self.assertIn("WHERE NOT EXISTS", statement)
        self.assertIn("INSERT INTO prime.AuditEvents", statement)
        self.assertIn("ROLLBACK TRANSACTION", statement)
        self.assertLess(
            statement.index("INSERT INTO prime.AuditEvents"),
            statement.index("COMMIT TRANSACTION"),
        )
        self.assertNotIn("MERGE", statement)
        self.assertEqual(
            params[:7],
            ("FACTORY", "name", None, "owner", "FACTORY", "correlation", "actor"),
        )
        self.cur.close.assert_called_once()

    def test_existing_program_is_rejected(self):
        self.cur.fetchall.return_value = [(0,)]
        with self.assertRaises(DuplicateProgramError):
            self.create()
        self.cur.execute.assert_called_once()

    def test_connection_loss_is_unknown_never_replayed(self):
        self.cur.execute.side_effect = OSError("connection dropped")
        with patch("store.dbmod.reset_connection") as reset:
            with self.assertRaises(ProgramCreateOutcomeUnknown):
                self.create()
        reset.assert_called_once()
        self.cur.execute.assert_called_once()

    def test_no_ack_is_unknown_never_replayed(self):
        self.cur.fetchall.return_value = []
        with patch("store.dbmod.reset_connection"):
            with self.assertRaises(ProgramCreateOutcomeUnknown):
                self.create()
        self.cur.execute.assert_called_once()

    def test_non_autocommit_rejected(self):
        self.conn.autocommit = False
        with self.assertRaises(StoreError):
            self.create()
        self.conn.cursor.assert_not_called()


if __name__ == "__main__":
    unittest.main()
