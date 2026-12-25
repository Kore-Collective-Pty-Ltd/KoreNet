import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]
BANKS = (
    "absa",
    "standard_bank",
    "fnb",
    "capitec",
    "investec",
    "nedbank",
    "bidvest",
)


def test_edge_service_is_azuresql_only_and_postgres_fails_closed():
    project = (ROOT / "EdgeNode.Service/EdgeNode.Service.csproj").read_text()
    health = (ROOT / "EdgeNode.Service/Services/EdgeNodeHealthMonitor.cs").read_text()
    store = (ROOT / "EdgeNode.Service/Services/SqlObservationStore.cs").read_text()
    dockerfile = (ROOT / "EdgeNode.Service/Dockerfile").read_text()
    kore_db = (ROOT / "KoreNet.Common/Persistence/KoreDb.cs").read_text()

    assert 'PackageReference Include="Microsoft.Data.SqlClient"' in project
    assert 'PackageReference Include="Npgsql"' not in project
    assert "SqlConnection" in store
    assert "NpgsqlConnection" not in store
    assert "database.windows.net/.default" in store
    assert "ossrdbms-aad.database.windows.net/.default" not in store
    # SQL Server is the default provider; PostgreSQL selection fails closed
    assert "return NormalizeProvider(v ?? SqlServer);" in kore_db
    assert "PostgreSQL is no longer an application persistence provider" in kore_db
    assert "10.0-preview" not in dockerfile
    assert "mcr.microsoft.com/dotnet/aspnet:10.0@sha256:" in dockerfile
    assert "mcr.microsoft.com/dotnet/sdk:10.0@sha256:" in dockerfile
    assert "USER $APP_UID" in dockerfile
    _ = health


def test_helm_contract_is_azuresql_only_and_fail_closed():
    chart = ROOT / "Infrastructure/edge-nodes/helm/korenet-edge"
    values = yaml.safe_load((chart / "values.yaml").read_text())
    schema = json.loads((chart / "values.schema.json").read_text())
    deployment = (chart / "templates/deployment.yaml").read_text()
    network_policy = (chart / "templates/networkpolicy.yaml").read_text()
    bank_deployment = (chart / "templates/bankserver-deployment.yaml").read_text()
    bank_service = (chart / "templates/bankserver-service.yaml").read_text()
    edge_service = (chart / "templates/regional-edge-service.yaml").read_text()

    assert values["database"] == {
        "host": "",
        "port": 1433,
        "name": "",
        "username": "",
        "encrypt": "true",
    }
    assert values["bankServer"]["enabled"] is True
    assert values["bankServer"]["replicas"] == 2
    assert (
        values["bankServer"]["image"]["repository"] == "korenetsacr.azurecr.io/mcp/bank"
    )
    assert values["bankServer"]["image"]["digest"] == ""
    assert schema["properties"]["database"]["properties"]["port"]["const"] == 1433
    assert (
        "database\\.windows\\.net"
        in schema["properties"]["database"]["properties"]["host"]["pattern"]
    )
    assert (
        "postgres"
        not in schema["properties"]["database"]["properties"]["host"]["pattern"]
    )
    assert "DB_USERNAME" in deployment
    assert "port: 1433" in network_policy
    assert "5432" not in network_policy
    assert "BANK_CODE_SCOPE" in bank_deployment
    assert "bankServer.apiTokenSecret" in bank_deployment
    assert "bankServer.image.repository" in bank_deployment
    # Per-region service naming (#9513): the printf carries the bankRegion
    # helper so JP/other regions can override, while the helper defaults to
    # southafricanorth — SA renders still produce bank-/edge-<slug>-southafricanorth.
    assert (
        'name: {{ printf "bank-%s-%s" .Values.bank.slug (include "korenet-edge.bankRegion" .)'
        in bank_service
    )
    assert (
        'name: {{ printf "edge-%s-%s" .Values.bank.slug (include "korenet-edge.bankRegion" .)'
        in edge_service
    )
    helpers = (chart / "templates/_helpers.tpl").read_text()
    assert '.Values.bank.region | default "southafricanorth"' in helpers


def test_terraform_is_shared_private_passwordless_azuresql_for_seven_banks():
    module = ROOT / "Infrastructure/edge-nodes/terraform-mssql"
    main = (module / "main.tf").read_text()
    outputs = (module / "outputs.tf").read_text()

    assert len(re.findall(r'namespace\s*=\s*"bank-', main)) == 9
    assert len(re.findall(r'bank_server_identity_name\s*=\s*"id-bank-', main)) == 9
    assert 'resource "azurerm_user_assigned_identity" "observer"' in main
    assert 'resource "azurerm_federated_identity_credential" "observer"' in main
    assert 'resource "azurerm_user_assigned_identity" "bank_server"' in main
    assert 'resource "azurerm_federated_identity_credential" "bank_server"' in main
    assert 'resource "azurerm_mssql_server" "observer"' in main
    assert 'resource "azurerm_mssql_database" "observer"' in main
    assert 'resource "azurerm_private_endpoint" "sql"' in main
    assert "azuread_authentication_only = true" in main
    assert "public_network_access_enabled = false" in main
    assert "postgresql" not in main.lower()
    assert "administrator_password" not in main
    assert 'version = "latest"' not in main
    assert "observer_bindings" in outputs
    assert "mssql_bootstrap_parameters" in outputs
    assert "edgeServiceName" in outputs
    assert "bankServerServiceName" in outputs
    assert "bankServerWorkloadIdentityClientId" in outputs


def test_all_seven_profiles_require_runtime_azuresql_bindings():
    configs = ROOT / "Infrastructure/edge-nodes/configs"
    for bank in BANKS:
        values = yaml.safe_load((configs / f"{bank}.yaml").read_text())
        assert values["database"]["host"] == ""
        assert values["database"]["username"] == ""
        assert values["database"]["name"].startswith("edge_ledger_")
        assert values["bank"]["sarbLicense"] == ""


def test_ci_validates_all_seven_complete_charts_without_direct_deployment():
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/edge-node-deploy.yml").read_text()
    )
    jobs = workflow["jobs"]
    validation = jobs["validate-seven-bank-chart"]
    build_steps = {
        step.get("name"): step for step in jobs["build"]["steps"] if step.get("name")
    }
    triggers = workflow.get("on", workflow.get(True))

    assert validation["strategy"]["matrix"]["bank"] == list(BANKS)
    for step_name in (
        "Build and push Docker image",
        "Validate bank MCP image",
        "Validate mTLS gateway image",
    ):
        assert build_steps[step_name]["with"]["push"] is False
    assert "Build BIC-scoped read-only bank MCP" in build_steps
    for event in ("push", "pull_request"):
        paths = triggers[event]["paths"]
        assert "EdgeNode.Service.Tests/**" in paths
        assert "Tools/mcp-bank-server/**" in paths
    assert jobs["deploy-edge-nodes-za"]["if"] == "${{ false }}"
    assert jobs["deploy-edge-nodes-ug"]["if"] == "${{ false }}"
    assert jobs["apply-ug-compliance-routes"]["if"] == "${{ false }}"
    lint_command = validation["steps"][2]["run"]
    for binding in (
        "bankServer.image.digest",
        "gateway.image.digest",
        "bankServer.workloadIdentityClientId",
        "bankServer.apiTokenSecret",
        "bankServer.serviceBusNamespaceFqdn",
        "database.username",
    ):
        assert binding in lint_command
    assert "database.windows.net" in lint_command
    assert "postgres" not in lint_command


def test_executor_docker_context_includes_bank_server_and_gateway_sources():
    dockerignore = (ROOT / ".dockerignore").read_text()

    assert "!Infrastructure/edge-nodes/gateway/**" in dockerignore
    assert "!Tools/mcp-bank-server/**" in dockerignore
    assert "Tools/mcp-bank-server/node_modules/" in dockerignore
    assert "Tools/mcp-bank-server/dist/" in dockerignore
    assert "!deploy/omega10/treasury-os/k8s.yaml" in dockerignore


def test_mssql_bootstrap_and_service_use_append_only_observation_storage():
    bootstrap = (ROOT / "Scripts/rb_sa_bank_edge_mssql_bootstrap_001.py").read_text()
    store = (ROOT / "EdgeNode.Service/Services/SqlObservationStore.cs").read_text()

    assert "observer.observation_events" in bootstrap
    assert "DENY UPDATE, DELETE" in bootstrap
    assert "GRANT SELECT, INSERT" in bootstrap
    assert "CREATE USER" in bootstrap and "WITH SID" in bootstrap
    assert "GRANT USAGE, CREATE" not in bootstrap
    assert (
        "IF NOT EXISTS (SELECT 1 FROM observer.observation_events WHERE event_id"
        in store
    )
    assert "uetrSha256" in store
    assert (
        "AUDIT_PERSISTENCE_FAILED"
        in (ROOT / "EdgeNode.Service/Services/TransactionRelayService.cs").read_text()
    )


def test_no_active_runbook_provisions_postgres():
    import json as _json

    registry = _json.loads(
        (ROOT / "artifacts/library_scan/registered_runbooks.json").read_text()
    )
    active = [
        r["runbookId"]
        for r in registry["runbooks"]
        if "POSTGRES" in r.get("runbookId", "")
        and r.get("registrationStatus") == "ACTIVE"
        and r.get("status") != "RETIRED"
    ]
    assert active == [], f"active Postgres runbooks remain: {active}"


def test_bank_server_is_read_only_bic_scoped_and_backend_gated():
    source = (ROOT / "Tools/mcp-bank-server/src/index.ts").read_text()

    assert "BANK_CODE_SCOPE" in source
    assert "sessionIdGenerator: undefined" in source
    assert "new Map<string" not in source
    assert "BANK_CODE_SCOPE && t.name !== 'bank_getBank'" in source
    assert "Requested bank does not match BANK_CODE_SCOPE" in source
    assert "API_TOKEN is required for a bank-scoped server" in source
    assert "/api/bank-dashboard/banks/${encodeURIComponent(BANK_CODE_SCOPE)}" in source
    assert "res.status(503)" in source
