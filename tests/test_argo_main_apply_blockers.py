from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UMBRELLA = ROOT / "Infrastructure" / "helm" / "korenet-umbrella"


def test_stale_list_resources_use_targeted_replace():
    templates = [
        UMBRELLA / "charts" / "korenet-api" / "templates" / "deployment.yaml",
        UMBRELLA / "charts" / "unify" / "templates" / "deployment.yaml",
        UMBRELLA / "charts" / "watchdog" / "templates" / "deployment.yaml",
        UMBRELLA / "charts" / "watchdog" / "templates" / "service.yaml",
    ]

    for template in templates:
        assert "argocd.argoproj.io/sync-options: Replace=true" in template.read_text()


def test_hex_address_env_values_keep_string_types():
    charts = [
        "cryptohostservice",
        "korebridge",
        "korechain-api",
        "korechain-listener",
        "korepaymentmirror",
        "moneysupply",
        "vale",
    ]

    for chart in charts:
        template = (
            UMBRELLA / "charts" / chart / "templates" / "deployment.yaml"
        ).read_text()
        assert "- {{ . | toJson }}" in template
        assert "toYaml .Values.env" not in template
