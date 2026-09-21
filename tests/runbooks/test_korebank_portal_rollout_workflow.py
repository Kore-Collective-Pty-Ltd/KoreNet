from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "korebank-portal-rollout.yml"
SCRIPT = ROOT / "Scripts" / "rb_korebank_site_rollout_001.py"


def test_human_rollout_is_manual_digest_only_and_exact_scope() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)

    assert "workflow_dispatch" in workflow[True]
    assert "push" not in workflow[True]
    assert "pull_request" not in workflow[True]
    assert 'DISPATCH_ACTOR_TYPE: ${{ github.event.sender.type }}' in text
    assert 'test "${DISPATCH_ACTOR_TYPE}" = "User"' in text
    assert "korenetsacr\\.azurecr\\.io/korebank-portal@sha256" in text
    assert "korenetsacr\\.azurecr\\.io/banking-portal@sha256" not in text
    assert "NAMESPACE: default" in text
    assert "DEPLOYMENT: banking-portal" in text
    assert "CONTAINER: banking-portal" in text
    assert "kubectl apply" not in text
    assert "runbooks_execute" not in text


def test_human_rollout_is_health_gated_and_rollback_capable() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")

    assert "previous_image=" in text
    assert "rollback()" in text
    assert "trap rollback ERR" in text
    assert "rollout status" in text
    assert '"/pipeline-project"' in text
    assert '"/payroll-readiness"' in text
    assert '"financialExecution":false' in text


def test_human_rollout_has_bounded_cluster_and_http_checks() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")

    assert "timeout-minutes: 10" in text
    assert text.count("--request-timeout=30s") >= 6
    assert text.count("--connect-timeout 10 --max-time 30") == 2


def test_human_rollout_converges_email_only_access_policy() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")

    assert "BANKING_WHITELISTED_IPS-" in text
    assert "environment_names=" in text
    assert "! grep -Fxq 'BANKING_WHITELISTED_IPS'" in text


def test_runbook_matches_current_pipeline_ownership() -> None:
    source = SCRIPT.read_text(encoding="utf-8")

    assert 'get("KoreBank")' in source
    assert '["CRM", "KCM1", "KCM2", "Trading", "NCD"]' in source
    assert 'get("Banking")' not in source
    assert "korebank-portal@sha256" in source
    assert "banking-portal@sha256" not in source