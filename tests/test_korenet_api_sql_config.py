"""Non-production contract checks for API Azure SQL and local SQL Server wiring."""

from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")
ROOT = Path(__file__).resolve().parents[1]


def test_fastapi_driver_and_secret_reference():
    docs = list(yaml.safe_load_all((ROOT / "api/fastapi/deployment.yaml").read_text()))
    deploy = next(doc for doc in docs if doc and doc["kind"] == "Deployment")
    env = {
        v["name"]: v
        for c in deploy["spec"]["template"]["spec"]["containers"]
        for v in c.get("env", [])
    }
    setting = env["KORENET_SQL_CONNECTION_STRING"]
    assert setting["valueFrom"]["secretKeyRef"]["name"] == "korenet-secrets"
    assert setting["valueFrom"]["secretKeyRef"]["key"] == "sql-connection-string"
    assert "value" not in setting
    req = (ROOT / "api/fastapi/requirements.txt").read_text()
    assert "pyodbc==" in req
    assert "msodbcsql18" in (ROOT / "api/fastapi/Dockerfile").read_text()


def test_local_sqlserver_dependencies_and_secret_requirements():
    doc = yaml.safe_load((ROOT / "deploy/korenet-api/docker-compose.yml").read_text())
    services = doc["services"]
    assert set(services) == {"sqlserver", "sqlserver-init", "korenet-api"}
    db = services["sqlserver"]
    init = services["sqlserver-init"]
    api = services["korenet-api"]
    assert db["ports"] == ["127.0.0.1:1433:1433"]
    assert db["image"] == init["image"]
    assert db["image"].endswith(":2022-CU14-ubuntu-22.04")
    assert db["environment"]["MSSQL_SA_PASSWORD"].startswith(
        "${KORENET_LOCAL_SQL_SA_PASSWORD:?"
    )
    assert (
        init["environment"]["MSSQL_SA_PASSWORD"]
        == db["environment"]["MSSQL_SA_PASSWORD"]
    )
    assert init["depends_on"]["sqlserver"]["condition"] == "service_healthy"
    assert (
        api["depends_on"]["sqlserver-init"]["condition"]
        == "service_completed_successfully"
    )
    env = dict(item.split("=", 1) for item in api["environment"])
    for key in (
        "KORENET_SQL_CONNECTION_STRING",
        "KORENET_JWT_SECRET",
        "KORENET_ADMIN_PASSWORD",
    ):
        assert env[key].startswith("${" + key + ":?")
    assert "sqlcmd" in db["healthcheck"]["test"][1]
    assert "sqlcmd" in init["command"][0]
    assert "pyodbc" in (ROOT / "deploy/korenet-api/requirements.api.txt").read_text()
    assert "msodbcsql18" in (ROOT / "deploy/korenet-api/Dockerfile.api").read_text()
