"""Isolated SQL durability policy regressions; no driver or database is contacted."""

import ast
import logging
import os
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "src" / "korenet_infrastructure"
PRODUCTION = (
    {"ASPNETCORE_ENVIRONMENT": "Production"},
    {"ENVIRONMENT": " prod "},
    {"KORENET_PRODUCTION": "YES"},
    {"ASPNETCORE_ENVIRONMENT": "Development", "ENVIRONMENT": "production"},
)
STORES = (
    ("store_sql", "ledger", "LedgerBackendUnavailable", "LedgerStore", "SqlLedgerStore"),
    ("queue_store", "queue", "QueueBackendUnavailable", "InMemoryQueueStore", "SqlQueueStore"),
    (
        "instruction_store",
        "instruction",
        "InstructionBackendUnavailable",
        "InMemoryInstructionStore",
        "SqlInstructionStore",
    ),
)


def selected_functions(path, names, env):
    """Execute the exact policy functions with stubbed side-effect dependencies."""
    tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
    selected = [node for node in tree.body if getattr(node, "name", None) in names]
    if len(selected) != len(names):
        raise AssertionError(f"Missing functions in {path}")
    code = ast.Module(body=selected, type_ignores=[])
    exec(compile(code, str(path), "exec"), env)
    return env


class DurableSqlPolicyTests(unittest.TestCase):
    def test_any_production_marker_wins(self):
        sources = [
            "persistence/sql_database.py",
            "services/scaffold_persistence.py",
            *(f"treasury_clearing/{name}.py" for name, *_ in STORES),
        ]
        for source in sources:
            env = selected_functions(source, {"_is_production"}, {"os": os})
            for marker in PRODUCTION:
                with self.subTest(source=source, marker=marker):
                    with patch.dict(os.environ, marker, clear=True):
                        self.assertTrue(env["_is_production"]())
            with patch.dict(os.environ, {"ENVIRONMENT": "development"}, clear=True):
                self.assertFalse(env["_is_production"]())

    def test_generic_sql_dev_override_never_wins(self):
        env = selected_functions(
            "persistence/sql_database.py",
            {"_is_production", "_volatile_store_allowed"},
            {"os": os, "SQL_CONNECTION_STRING": ""},
        )
        for marker in PRODUCTION:
            with patch.dict(os.environ, {**marker, "KORENET_DEV_VOLATILE": "1"}, clear=True):
                self.assertFalse(env["_volatile_store_allowed"]())
        with patch.dict(os.environ, {"KORENET_DEV_VOLATILE": "1"}, clear=True):
            self.assertTrue(env["_volatile_store_allowed"]())

    def test_treasury_factories_fail_closed(self):
        for name, key, error_name, memory_name, sql_name in STORES:
            failure = type(error_name, (RuntimeError,), {})
            override_key = f"KORENET_TREASURY_{key.upper()}_BACKEND"
            factory_name = f"build_{key}_store"
            memory = object()
            sql = object()

            def unavailable(_):
                raise RuntimeError("simulated SQL initialization failure")

            env = selected_functions(
                f"treasury_clearing/{name}.py",
                {"_is_production", factory_name},
                {
                    "os": os,
                    "logger": logging.getLogger(__name__),
                    error_name: failure,
                    memory_name: lambda: memory,
                    sql_name: unavailable,
                    "_sql_connection_string": lambda: "",
                    "_pyodbc_available": lambda: False,
                },
            )
            factory = env[factory_name]
            for marker in PRODUCTION:
                for override in ("memory", "", "sqlserver", "postgres"):
                    with self.subTest(store=key, marker=marker, override=override):
                        with patch.dict(
                            os.environ,
                            {**marker, "KORENET_DEV_VOLATILE": "1", override_key: override},
                            clear=True,
                        ):
                            with self.assertRaises(failure):
                                factory()
            with patch.dict(os.environ, {override_key: "memory"}, clear=True):
                self.assertIs(factory(), memory)
            with patch.dict(os.environ, {override_key: "postgres"}, clear=True):
                with self.assertRaises(failure):
                    factory()

            env[sql_name] = lambda _: sql
            env["_sql_connection_string"] = lambda: "synthetic"
            env["_pyodbc_available"] = lambda: True
            with patch.dict(os.environ, {"ENVIRONMENT": "production"}, clear=True):
                self.assertIs(factory(), sql)


if __name__ == "__main__":
    unittest.main()
