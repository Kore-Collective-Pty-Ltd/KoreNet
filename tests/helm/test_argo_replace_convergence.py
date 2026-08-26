from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
UMBRELLA = ROOT / "Infrastructure" / "helm" / "korenet-umbrella"
REPLACE_ANNOTATION = "argocd.argoproj.io/sync-options: Replace=true"
BLOCKED_TEMPLATES = (
    "charts/bank-onboarding-enhanced/templates/deployment.yaml",
    "charts/bank-onboarding/templates/deployment.yaml",
    "charts/benjii-dashboard/templates/deployment.yaml",
    "charts/compliance-dashboard/templates/deployment.yaml",
    "charts/dex-dashboard/templates/deployment.yaml",
    "charts/frontend-server/templates/deployment.yaml",
    "charts/gbcc/templates/deployment.yaml",
    "charts/genesis-reconcile/templates/deployment.yaml",
    "charts/grandmaster/templates/deployment.yaml",
    "charts/jpm-primeval-source/templates/deployment.yaml",
    "charts/jpm/templates/deployment.yaml",
    "charts/kma/templates/deployment.yaml",
    "charts/kore-jpm-callback-unifier/templates/deployment.yaml",
    "charts/kore-jpm-gateway-v2/templates/deployment.yaml",
    "charts/kore-jpm-ledger-oracle/templates/deployment.yaml",
    "charts/kore-jpm-liquidity-turbine/templates/deployment.yaml",
    "charts/kore-jpm-regulator-hologram/templates/deployment.yaml",
    "charts/kore-jpm-simulator-multiverse/templates/deployment.yaml",
    "charts/kore-jpm-visibility-godmode/templates/deployment.yaml",
    "charts/korecard/templates/deployment.yaml",
    "charts/korecardorchestrator/templates/deployment.yaml",
    "charts/kors-golive/templates/deployment.yaml",
    "charts/ledger-dashboard/templates/deployment.yaml",
    "charts/licksovereign/templates/deployment.yaml",
    "charts/omegaomega-korenet-portal/templates/deployment.yaml",
    "charts/omniview/templates/deployment.yaml",
    "charts/one-dashboard/templates/deployment.yaml",
    "charts/one-dashboard/templates/service.yaml",
    "charts/orchestration/templates/deployment.yaml",
    "charts/regulatory-gateway/templates/deployment.yaml",
    "charts/sentinel-dashboard/templates/deployment.yaml",
    "charts/sentinel-krpt-api/templates/deployment.yaml",
    "charts/sentinel-live-monitor/templates/deployment.yaml",
    "charts/sentinel-omniview/templates/deployment.yaml",
    "charts/settlements-dashboard/templates/deployment.yaml",
)


@pytest.mark.parametrize("relative_path", BLOCKED_TEMPLATES)
def test_server_apply_blocker_uses_exact_resource_replace(relative_path: str) -> None:
    template = (UMBRELLA / relative_path).read_text(encoding="utf-8")

    assert template.count(REPLACE_ANNOTATION) == 1


def test_application_set_does_not_enable_broad_replace() -> None:
    application_set = (
        ROOT / "deploy" / "korenet-prod" / "gitops" / "argocd-appset-multicluster.yaml"
    ).read_text(encoding="utf-8")

    assert REPLACE_ANNOTATION not in application_set