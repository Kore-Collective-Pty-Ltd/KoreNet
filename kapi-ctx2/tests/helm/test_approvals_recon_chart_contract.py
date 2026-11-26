from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CHARTS = ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts"


def load_values(chart: str) -> dict:
    with (CHARTS / chart / "values.yaml").open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def test_payment_reconciliation_is_receipt_digest_bound_and_fail_closed() -> None:
    values = load_values("payment-reconciliation")

    assert values["image"]["digest"].startswith("sha256:")
    assert len(values["image"]["digest"]) == 71
    assert values["readinessProbe"]["httpGet"]["path"] == "/health/ready"
    assert values["env"][0]["name"] == "LICK__HmacKey"
    assert "valueFrom" in values["env"][0]


def test_teams_approvals_uses_dedicated_digest_and_fail_closed_dependencies() -> None:
    values = load_values("teams-approval-integration")
    deployment = (
        CHARTS / "teams-approval-integration" / "templates" / "deployment.yaml"
    ).read_text(encoding="utf-8")
    secret_provider = (
        CHARTS / "teams-approval-integration" / "templates" / "secret-provider.yaml"
    ).read_text(encoding="utf-8")

    assert (
        values["image"]["repository"] == "korenetsacr.azurecr.io/korenet/approvals-host"
    )
    assert values["image"]["digest"].startswith("sha256:")
    assert (
        values["image"]["digest"]
        == "sha256:47d4598fe51871154bdfa7c1519dd2ebaf4c912c8f08232c15132a03a3ae3b5a"
    )
    assert values["probes"]["readiness"]["path"] == "/health/ready"
    assert values["secretProvider"]["enabled"] is True
    assert "ApprovalsConsumer__RequireLickSignature" in str(values["env"])
    assert "mountPath: /mnt/secrets-store" in deployment
    assert "KORENET_SQL_CONNECTION_STRING" in secret_provider
    assert "APPROVALS_SERVICEBUS_CONNECTION_STRING" in secret_provider
    assert "KORE_LICK_HMAC_KEY" in secret_provider
