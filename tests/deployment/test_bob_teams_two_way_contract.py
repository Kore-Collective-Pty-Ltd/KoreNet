from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
CHART_ROOT = (
    REPO_ROOT
    / "Infrastructure"
    / "helm"
    / "korenet-umbrella"
    / "charts"
    / "korenet-msteams"
)
BOB_APP_ID = "8c8a3bd1-bb93-45a6-a495-380783e62b49"
BOB_SECRET_KEY = "bot-secret-bob-the-builder"
AKS_DISABLE_VALUES = REPO_ROOT / "Infrastructure" / "helm" / "akskoreneet-disable-all-subcharts.yaml"


def test_public_bot_chart_keeps_bob_authentication_binding_authoritative() -> None:
    template = (CHART_ROOT / "templates" / "deployment.yaml").read_text(
        encoding="utf-8"
    )
    values = (CHART_ROOT / "values.yaml").read_text(encoding="utf-8")

    operator_env_end = template.index("{{- end }}", template.index(".Values.env"))
    bob_name = template.index("- name: BotAgents__13__Name")
    bob_app_id = template.index("- name: BotAgents__13__AppId")
    bob_password = template.index("- name: BotAgents__13__AppPassword")
    critical_env = template.index("# Critical secret-backed env vars")

    assert operator_env_end < bob_name < bob_app_id < bob_password < critical_env
    assert f"value: {BOB_APP_ID}" in template
    assert f"key: {BOB_SECRET_KEY}" in template
    assert f"key: {BOB_SECRET_KEY}" in values


def test_secondary_aks_release_cannot_own_the_public_teams_ingress() -> None:
    disable_values = AKS_DISABLE_VALUES.read_text(encoding="utf-8")

    assert "korenet-msteams:\n  enabled: false" in disable_values
