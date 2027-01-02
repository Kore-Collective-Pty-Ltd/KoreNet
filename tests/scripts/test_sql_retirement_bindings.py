"""Offline SQL binding contracts; never authenticate or execute a database query."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[2]


def load_manager():
    spec = importlib.util.spec_from_file_location(
        "sql_arm_contract", ROOT / "korenet_infrastructure/services/azure_infrastructure.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class SqlBindingContracts(unittest.TestCase):
    def test_staging_binding_refuses_production_before_any_cloud_command(self):
        with tempfile.TemporaryDirectory() as directory:
            binaries = Path(directory)
            (binaries / "python").symlink_to(sys.executable)
            for name in ("az", "kubectl"):
                stub = binaries / name
                stub.write_text("#!/bin/sh\necho 'unexpected cloud invocation' >&2\nexit 98\n")
                stub.chmod(0o755)
            cases = (
                ("korenet-sql-san-prod.database.windows.net", "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;Database=KoreNetProd"),
                ("sql-korenet-staging-eus2.database.windows.net", "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;Database=KoreNetProd;Password=sql-korenet-staging-eus2.database.windows.net"),
            )
            for server, connection in cases:
                with self.subTest(server=server):
                    result = subprocess.run(
                        ["/bin/bash", str(ROOT / "deploy/staging/provision-backing-and-secrets.sh")],
                        cwd=ROOT,
                        env={"PATH": f"{directory}:{os.defpath}", "STAGING_SQL_SERVER": server, "STAGING_SQL_CONNECTION_STRING": connection},
                        capture_output=True, text=True, timeout=15,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("FAIL-CLOSED", result.stderr)
                    self.assertNotIn("unexpected cloud invocation", result.stderr)

    def test_arm_apps_resolve_sql_secrets_without_creating_database_resources(self):
        module = load_manager()
        for environment in ("dev", "staging", "production"):
            with self.subTest(environment=environment), patch.dict(os.environ, {}, clear=True):
                template = module.AzureInfrastructureManager(environment).generate_arm_template()
                payload = template.to_arm_json()
                self.assertEqual(payload["parameters"]["sqlConnectionString"]["type"], "securestring")
                self.assertNotIn("postgresAdminPassword", payload["parameters"])
                allowed_types = {
                    "Microsoft.KeyVault/vaults", "Microsoft.App/managedEnvironments",
                    "Microsoft.App/containerApps", "Microsoft.Cache/Redis",
                    "Microsoft.OperationalInsights/workspaces",
                }
                self.assertLessEqual({r["type"] for r in payload["resources"]}, allowed_types)
                apps = [r for r in payload["resources"] if r["type"] == "Microsoft.App/containerApps"]
                self.assertEqual(len(apps), 2)
                for app in apps:
                    properties = app["properties"]
                    secrets = {s["name"]: s for s in properties["configuration"]["secrets"]}
                    self.assertEqual(secrets["sql-connection-string"]["value"], "[parameters('sqlConnectionString')]")
                    for container in properties["template"]["containers"]:
                        for entry in container["env"]:
                            if "secretRef" in entry:
                                self.assertIn(entry["secretRef"], secrets)

    def test_configured_connection_does_not_prove_sql_health(self):
        module = load_manager()
        with patch.dict(os.environ, {"KORENET_SQL_CONNECTION_STRING": "fixture-only"}, clear=True):
            manager = module.AzureInfrastructureManager()
            result = manager.check_health()
        sql_checks = [r for r in result["results"] if r["type"] == "Microsoft.Sql/servers"]
        self.assertEqual(len(sql_checks), 1)
        self.assertEqual(sql_checks[0]["status"], "UNKNOWN")
        self.assertIn("unverified", sql_checks[0]["detail"])

    def test_local_compose_dependencies_and_storage_resolve(self):
        compose = yaml.safe_load((ROOT / "deploy/korenet-api/docker-compose.yml").read_text())
        services = compose["services"]
        for name, service in services.items():
            for dependency in service.get("depends_on", {}):
                with self.subTest(service=name, dependency=dependency):
                    self.assertIn(dependency, services)
        self.assertEqual(services["korenet-api"]["depends_on"]["mssql-init"]["condition"], "service_completed_successfully")
        self.assertIn("mssql_data:/var/opt/mssql", services["mssql"]["volumes"])
        health_command = services["mssql"]["healthcheck"]["test"][1]
        self.assertIn('-P "$$MSSQL_SA_PASSWORD"', health_command)
        self.assertNotIn('\\"', health_command)

    def test_arm_file_uses_existing_sql_secret_binding(self):
        arm = json.loads((ROOT / "deploy/korenet-api/azure-deploy.json").read_text())
        self.assertEqual(arm["parameters"]["sqlConnectionString"]["type"], "securestring")
        app = next(r for r in arm["resources"] if r["type"] == "Microsoft.App/containerApps")
        secrets = {s["name"]: s for s in app["properties"]["configuration"]["secrets"]}
        self.assertEqual(secrets["sql-connection-string"]["value"], "[parameters('sqlConnectionString')]")
        for container in app["properties"]["template"]["containers"]:
            for entry in container["env"]:
                if entry.get("name") == "KORENET_SQL_CONNECTION_STRING":
                    self.assertIn(entry["secretRef"], secrets)


if __name__ == "__main__":
    unittest.main()
