"""Offline regression tests for the two SQL connection helper copies."""

import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
HELPERS = (
    ROOT / "Scripts/_sql_env.py",
    ROOT / "nostro-operations/nostro-services/common/_sql_env.py",
)


def load_helper(path):
    spec = importlib.util.spec_from_file_location("sql_retirement_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SqlRetirementTests(unittest.TestCase):
    def test_rejects_retired_formats_before_loading_driver(self):
        retired = (
            "postgresql://user:fake-secret@retired.invalid/db",
            "host=retired.invalid dbname=db user=u password=fake-secret",
            "Server=retired.invalid,5432;Database=db;Password=fake-secret",
            "Driver={PostgreSQL Unicode};Server=retired.invalid;Database=db",
            "Driver={ODBC Driver 18 for SQL Server};Server=retired.invalid,5432;Database=db",
        )
        for path in HELPERS:
            helper = load_helper(path)
            for raw in retired:
                with self.subTest(path=path, raw=raw):
                    with self.assertRaisesRegex(RuntimeError, "FAIL-CLOSED") as error:
                        helper.to_pyodbc(raw)
                    self.assertNotIn("fake-secret", str(error.exception))

    def test_valid_sql_ado_and_odbc_remain_supported(self):
        for path in HELPERS:
            helper = load_helper(path)
            with self.subTest(path=path):
                kwargs = {"create": True, "return_value": "ODBC Driver 18 for SQL Server"}
                with patch.object(helper, "_pick_sql_driver", **kwargs):
                    result = helper.to_pyodbc(
                        "Server=tcp:example.database.windows.net,1433;Database=KoreNetProd;"
                        "Authentication=Active Directory Default;Encrypt=True"
                    )
                self.assertIn("SERVER=example.database.windows.net,1433", result)
                self.assertIn("DATABASE=KoreNetProd", result)
                self.assertIn("TrustServerCertificate=no", result)
                raw = (
                    "Driver={ODBC Driver 18 for SQL Server};"
                    "Server=example.database.windows.net,1433;Database=KoreNetProd"
                )
                self.assertEqual(raw, helper.to_pyodbc(raw))


if __name__ == "__main__":
    unittest.main()
