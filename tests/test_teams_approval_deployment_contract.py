from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / "Infrastructure/helm/korenet-umbrella/charts/teams-approval-integration"
DEPLOYMENT = CHART / "templates/deployment.yaml"
VALUES = CHART / "values.yaml"
SECRET_PROVIDER = CHART / "templates/secret-provider.yaml"
WORKFLOW = ROOT / ".github/workflows/deploy-teams-approval-integration.yml"
PROGRAM = ROOT / "src/modules/KoreNet.Approvals/KoreNet.Approvals.Host/Program.cs"
MIGRATION_RUNNER = ROOT / "Infrastructure/migration-runner/migration_runner.py"


def test_teams_approval_uses_dedicated_host_and_canonical_graph_consumer() -> None:
    deployment = DEPLOYMENT.read_text(encoding="utf-8")
    values = yaml.safe_load(VALUES.read_text(encoding="utf-8"))

    assert values["image"]["repository"] == "korenetsacr.azurecr.io/korenet/approvals-host"
    assert values["env"][1] == {
        "name": "ApprovalsConsumer__TopicName",
        "value": "korenet-graph-events",
    }
    assert {
        "name": "ApprovalsConsumer__RequireLickSignature",
        "value": "true",
    } in values["env"]
    assert "MicrosoftGraph__ClientSecret" not in deployment
    assert "secretProviderClass:" in deployment
    assert "mountPath: /mnt/secrets-store" in deployment
    assert "path: {{ .Values.probes.readiness.path }}" in deployment


def test_secret_provider_uses_existing_key_vault_objects_without_values() -> None:
    secret_provider = SECRET_PROVIDER.read_text(encoding="utf-8")

    for object_name in (
        "FabricDb-ConnectionString",
        "KORENET-APPROVALS-SB-CONNECTION",
        "KORE-LICK-HMAC-KEY",
    ):
        assert f"objectName: {object_name}" in secret_provider
    assert "TEAMS-GRAPH-CLIENT-SECRET" not in secret_provider
    assert "storage-connection-string" in VALUES.read_text(encoding="utf-8")


def test_teams_approval_workflow_health_check_fails_closed() -> None:
    workflow_text = WORKFLOW.read_text(encoding="utf-8")
    workflow = yaml.safe_load(workflow_text)
    steps = workflow["jobs"]["deploy"]["steps"]
    health_step = next(step for step in steps if step["name"] == "Health Check")
    build_step = next(step for step in steps if step["name"] == "Build Dedicated Approvals Host Image")
    migration_step = next(step for step in steps if step["name"] == "Run Existing EF Migration Runner")

    assert "kubectl get --raw" in health_step["run"]
    assert "/health/ready" in health_step["run"]
    assert "KoreNet.Approvals.Host/Dockerfile" in workflow_text
    assert "az acr build" in build_step["run"]
    assert "--from=cronjob/migration-runner" in migration_step["run"]
    assert "Database.Migrate" not in workflow_text
    assert "Post Deployment Event to Teams" not in workflow_text


def test_approvals_migrations_stay_in_existing_runner() -> None:
    program = PROGRAM.read_text(encoding="utf-8")
    migration_runner = MIGRATION_RUNNER.read_text(encoding="utf-8")

    assert "Database.Migrate" not in program
    assert "MigrateAsync" not in program
    # Approvals tables are fabric-owned (dbo synonyms over fabric.*); the runner
    # keeps the legacy inventory visible via EF_PROJECTS_EXEMPT rather than an
    # active EF_PROJECTS entry that EF would try to migrate over the synonyms.
    assert "src/modules/KoreNet.Approvals/KoreNet.Approvals.Infrastructure" in migration_runner
    assert "KoreNet.Approvals.Infrastructure.csproj" in migration_runner