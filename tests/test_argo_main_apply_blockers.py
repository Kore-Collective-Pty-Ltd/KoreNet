from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UMBRELLA = ROOT / "Infrastructure" / "helm" / "korenet-umbrella"


def test_stale_list_resources_do_not_use_destructive_sync():
    # #9403 removed Replace/Force/ServerSideApply sync semantics umbrella-wide;
    # RespectIgnoreDifferences + client-side apply govern convergence now.
    templates = [
        UMBRELLA / "charts" / "korenet-api" / "templates" / "deployment.yaml",
        UMBRELLA / "charts" / "watchdog" / "templates" / "deployment.yaml",
    ]

    for template in templates:
        assert "argocd.argoproj.io/sync-options" not in template.read_text()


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
        # Env entries must render through toJson so hex-looking values keep
        # their string type. Most charts emit "- {{ . | toJson }}"; vale ranges
        # with a reservedEnv filter and emits "- {{ $item | toJson }}" — same
        # string-typing guarantee.
        assert (
            "- {{ . | toJson }}" in template or "- {{ $item | toJson }}" in template
        ), chart
        assert "toYaml .Values.env" not in template
