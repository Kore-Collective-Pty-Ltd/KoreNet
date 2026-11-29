from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UMBRELLA = ROOT / "Infrastructure" / "helm" / "korenet-umbrella"


def test_stale_list_resources_use_targeted_replace():
    templates = [
        UMBRELLA / "charts" / "korenet-api" / "templates" / "deployment.yaml",
        UMBRELLA / "charts" / "watchdog" / "templates" / "deployment.yaml",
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
        # items must be serialised with toJson so hex addresses stay strings;
        # either the plain range form or the reserved-key-filtered $item form.
        assert (
            "- {{ . | toJson }}" in template or "- {{ $item | toJson }}" in template
        )
        assert "toYaml .Values.env" not in template
