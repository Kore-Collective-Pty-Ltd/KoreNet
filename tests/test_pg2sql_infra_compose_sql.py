"""pg2sql regression: local compose, .env.example and infra DB probes target Azure SQL.

Patterns are imported from the repo guard (Scripts/guards/check_no_postgres.py)
so this test never names the retired driver/host strings itself.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "Scripts" / "guards" / "check_no_postgres.py"


def _guard_patterns():
    spec = importlib.util.spec_from_file_location("check_no_postgres", GUARD)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module.PATTERNS


def _violations(rel_path: str, skip_markers: tuple[str, ...] = ()) -> list[str]:
    patterns = _guard_patterns()
    found = []
    text = (ROOT / rel_path).read_text(encoding="utf-8")
    for n, line in enumerate(text.splitlines(), 1):
        if any(marker in line for marker in skip_markers):
            continue
        for pattern, desc in patterns:
            if pattern.search(line):
                found.append(f"{rel_path}:{n}: [{desc}]")
    return found


@pytest.mark.parametrize(
    "rel_path",
    [
        ".env.example",
        "Infrastructure/docker-compose-minimal.yml",
        "Infrastructure/scripts/test-database-connection.sh",
        "Infrastructure/scripts/create-bitcoin-secrets.sh",
        "Infrastructure/terraform/modules/korenet-treasury/main.tf",
        "kip/deploy-and-test.sh",
        "kip/remediation/resolve-dependencies.sh",
    ],
)
def test_ported_files_have_no_postgres_references(rel_path: str) -> None:
    assert _violations(rel_path) == []


def test_full_compose_only_residual_is_bitcoin_service_database_url() -> None:
    # bitcoin-service (Sequelize) is ported by another package; its DATABASE_URL
    # is the single tolerated residual until that service speaks SQL.
    assert _violations("Infrastructure/docker-compose.yml", ("DATABASE_URL=",)) == []


@pytest.mark.parametrize(
    "rel_path",
    ["Infrastructure/docker-compose.yml", "Infrastructure/docker-compose-minimal.yml"],
)
def test_compose_uses_mssql_service_and_sql_env(rel_path: str) -> None:
    doc = yaml.safe_load((ROOT / rel_path).read_text(encoding="utf-8"))
    services = doc["services"]
    assert "postgresql" not in services
    mssql = services["mssql"]
    assert mssql["image"].startswith("mcr.microsoft.com/mssql/server:")
    assert "1433:1433" in mssql["ports"]
    assert "MSSQL_SA_PASSWORD=${MSSQL_SA_PASSWORD}" in mssql["environment"]
    for name, svc in services.items():
        for dep in svc.get("depends_on", []):
            assert dep in services, f"{name} depends on missing service {dep}"
        for env in svc.get("environment", []) or []:
            if env.startswith("KORENET_SQL_CONNECTION_STRING="):
                # value always comes from the environment, never inlined
                assert (
                    env
                    == "KORENET_SQL_CONNECTION_STRING=${KORENET_SQL_CONNECTION_STRING}"
                )
    assert "mssql_data" in doc["volumes"]


def test_env_example_declares_sql_placeholder_without_value() -> None:
    lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    assert "KORENET_SQL_CONNECTION_STRING=" in lines


def test_db_probe_scripts_have_no_default_credentials() -> None:
    probe = (ROOT / "Infrastructure/scripts/test-database-connection.sh").read_text(
        encoding="utf-8"
    )
    assert "SQL_PASSWORD=${SQL_PASSWORD:?" in probe
    assert "sqlcmd" in probe and "1433" in probe
    secrets = (ROOT / "Infrastructure/scripts/create-bitcoin-secrets.sh").read_text(
        encoding="utf-8"
    )
    assert ': "${DATABASE_URL:?' in secrets
    assert "openssl rand -base64 16" not in secrets
