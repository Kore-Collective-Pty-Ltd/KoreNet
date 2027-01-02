"""Offline regression tests for the two SQL connection helper copies."""

import importlib.util
import unittest
from pathlib import Path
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
                kwargs = {
                    "create": True,
                    "return_value": "ODBC Driver 18 for SQL Server",
                }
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


class SqlWorkloadIdentityTests(unittest.TestCase):
    def test_explicit_token_takes_precedence_over_managed_identity(self):
        helper = load_helper(HELPERS[0])
        with (
            patch.dict(
                "os.environ",
                {
                    "KORENET_SQL_ACCESS_TOKEN": "fixture-token",
                    "AZURE_FEDERATED_TOKEN_FILE": "/invalid/fixture",
                },
                clear=True,
            ),
            patch.object(helper.shutil, "which") as cli,
        ):
            self.assertEqual(helper._aad_access_token(), "fixture-token")
            cli.assert_not_called()

    def test_configured_identity_never_falls_back_to_cli(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import Mock

        helper = load_helper(HELPERS[0])
        credential = Mock()
        credential.get_token.return_value = SimpleNamespace(token="identity-fixture")
        factory = Mock(return_value=credential)
        module = SimpleNamespace(DefaultAzureCredential=factory)
        with (
            patch.dict(
                "os.environ",
                {
                    "AZURE_FEDERATED_TOKEN_FILE": "/invalid/fixture",
                },
                clear=True,
            ),
            patch.dict(
                sys.modules,
                {
                    "azure": SimpleNamespace(identity=module),
                    "azure.identity": module,
                },
            ),
            patch.object(helper.shutil, "which") as cli,
        ):
            self.assertEqual(helper._aad_access_token(), "identity-fixture")
            credential.get_token.assert_called_once_with(
                "https://database.windows.net/.default"
            )
            self.assertTrue(factory.call_args.kwargs["exclude_cli_credential"])
            credential.get_token.side_effect = RuntimeError("fixture denial")
            self.assertEqual(helper._aad_access_token(), "")
            cli.assert_not_called()


if __name__ == "__main__":
    unittest.main()
