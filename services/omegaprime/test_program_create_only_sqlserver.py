"""Opt-in integration tests for the existing SQL store on disposable localhost.

The runner must create an empty local database named OmegaPrimeFactoryTest
and apply db/azure-sql/110_omegaprime_mission_registry.sql beforehand.
No production or cloud connection strings are accepted. No DDL or cleanup
is performed by this suite. Discard the entire disposable DB after testing.
"""
import os
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from store import DuplicateProgramError, MssqlStore, ProgramCreateOutcomeUnknown

ENABLED = os.getenv("OMEGAPRIME_LOCAL_SQL_INTEGRATION") == "1"
DATABASE = "OmegaPrimeFactoryTest"


def odbc_value(value):
    return "{" + value.replace("}", "}}") + "}"


@unittest.skipUnless(ENABLED, "requires disposable local SQL Server database")
class SqlServerCreateOnlyIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import pyodbc

        cls.pyodbc = pyodbc
        port = int(os.getenv("OMEGAPRIME_LOCAL_SQL_PORT", "1433"))
        if not 1 <= port <= 65535:
            raise ValueError("invalid local SQL port")
        user = os.environ["OMEGAPRIME_LOCAL_SQL_USER"]
        password = os.environ["OMEGAPRIME_LOCAL_SQL_PASSWORD"]
        cls.connection_string = (
            "Driver={ODBC Driver 18 for SQL Server};"
            f"Server=tcp:127.0.0.1,{port};"
            f"Database={DATABASE};UID={odbc_value(user)};"
            f"PWD={odbc_value(password)};"
            "Encrypt=yes;TrustServerCertificate=yes;Connection Timeout=10;"
        )
        # Test-only, fixed loopback target and exact database name.
        conn = cls.connect()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT DB_NAME()")
            if cursor.fetchone()[0] != DATABASE:
                raise RuntimeError("not the required disposable test database")
            cursor.execute(
                "SELECT OBJECT_ID('missions.Programs'), OBJECT_ID('prime.AuditEvents')"
            )
            if any(value is None for value in cursor.fetchone()):
                raise RuntimeError("apply the existing OmegaPrime schema first")
        finally:
            conn.close()

    @classmethod
    def connect(cls):
        conn = cls.pyodbc.connect(cls.connection_string, autocommit=True)
        conn.execute("SET ANSI_WARNINGS ON")
        return conn

    def setUp(self):
        self.program_id = "FACTORY-TEST-" + uuid4().hex
        self.correlation_id = str(uuid4())

    def create(self, name, correlation, actor="test-actor"):
        conn = self.connect()
        try:
            MssqlStore(conn).create_program_only(
                self.program_id, name, "local fixture", "test-owner", actor, correlation
            )
        finally:
            conn.close()

    def observe(self, correlations):
        conn = self.connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT ProgramName, AccountableOwner FROM missions.Programs"
                " WHERE ProgramId=?",
                self.program_id,
            )
            programs = [tuple(row) for row in cur.fetchall()]
            placeholders = ",".join("?" for _ in correlations)
            cur.execute(
                "SELECT CorrelationId, EventType FROM prime.AuditEvents"
                f" WHERE CorrelationId IN ({placeholders})",
                *correlations,
            )
            audit = [tuple(row) for row in cur.fetchall()]
            return programs, audit
        finally:
            conn.close()

    def test_create_and_duplicate_preserve_one_audit(self):
        self.create("initial", self.correlation_id)
        duplicate = str(uuid4())
        with self.assertRaises(DuplicateProgramError):
            self.create("overwrite-attempt", duplicate)
        programs, audit = self.observe([self.correlation_id, duplicate])
        self.assertEqual(programs, [("initial", "test-owner")])
        self.assertEqual(audit, [(self.correlation_id, "omegaprime.program.created")])

    def test_concurrent_independent_connections_one_winner(self):
        correlations = [str(uuid4()) for _ in range(4)]
        barrier = threading.Barrier(len(correlations))

        def attempt(index):
            barrier.wait(timeout=15)
            try:
                self.create(f"contender-{index}", correlations[index])
                return index
            except DuplicateProgramError:
                return None

        with ThreadPoolExecutor(max_workers=len(correlations)) as pool:
            results = list(pool.map(attempt, range(len(correlations))))
        winners = [index for index in results if index is not None]
        self.assertEqual(len(winners), 1, results)
        winner = winners[0]
        programs, audit = self.observe(correlations)
        self.assertEqual(programs, [(f"contender-{winner}", "test-owner")])
        self.assertEqual(audit, [(correlations[winner], "omegaprime.program.created")])

    def test_audit_insert_failure_rolls_back_program(self):
        # Exercise the real store's transaction rollback, not the registry's
        # earlier input validator. Actor is NVARCHAR(256) in the actual schema.
        with self.assertRaises(ProgramCreateOutcomeUnknown):
            self.create("must-roll-back", self.correlation_id, actor="x" * 257)
        self.assertEqual(self.observe([self.correlation_id]), ([], []))


if __name__ == "__main__":
    unittest.main()
