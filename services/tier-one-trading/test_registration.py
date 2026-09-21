from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "Tools/runbook-executor/src/index.ts"
DOCKERFILE = ROOT / "Tools/runbook-executor/Dockerfile"
SPEC = ROOT / "config/runbooks/RB-TIER-ONE-TRADING-ROLLOUT-001.yaml"


def test_executor_registers_fully_gated_tier_one_rollout():
    text = INDEX.read_text(encoding="utf-8")

    assert "const TIER_ONE_TRADING_ROLLOUT_RUNBOOK_ID" in text
    assert "RUNBOOK_DISABLE_TIER_ONE_TRADING_ROLLOUT" in text
    assert "Scripts/rb_tier_one_trading_rollout_001.py" in text
    assert "pnrPreflightRequired: true" in text
    assert "approvalEnvelopeRequired: true" in text
    assert "autoRollbackOnFailure: true" in text


def test_executor_registers_build_only_tier_one_launch():
    text = INDEX.read_text(encoding="utf-8")

    assert "const TIER_ONE_TRADING_IMAGE_BUILD_RUNBOOK_ID" in text
    assert text.count("runbookId: TIER_ONE_TRADING_IMAGE_BUILD_RUNBOOK_ID") == 2
    assert "RUNBOOK_DISABLE_TIER_ONE_TRADING_IMAGE_BUILD" in text
    assert "runbookId === TIER_ONE_TRADING_IMAGE_BUILD_RUNBOOK_ID" in text
    assert "Scripts', 'rb_tier_one_trading_image_build_001.py" in text
    assert "CONFIRM RUNBOOK EXECUTION: RB-TIER-ONE-TRADING-IMAGE-BUILD-001" in text


def test_executor_image_contains_handler_and_both_reviewed_manifests():
    text = DOCKERFILE.read_text(encoding="utf-8")

    assert "COPY Scripts/rb_tier_one_trading_rollout_001.py" in text
    assert "COPY deploy/k8s/tier-one-trading/deployment.yaml" in text
    assert "COPY clients/kcm1-trading/ingress.yaml" in text
    assert "COPY Scripts/rb_tier_one_trading_image_build_001.py" in text
    assert "COPY config/runbooks/RB-TIER-ONE-TRADING-IMAGE-BUILD-001.yaml" in text


def test_spec_forbids_direct_financial_execution():
    spec = yaml.safe_load(SPEC.read_text(encoding="utf-8"))

    assert spec["contract"]["movesMoney"] is False
    assert spec["contract"]["pnrPreflightRequired"] is True
    assert spec["contract"]["approvalEnvelopeRequired"] is True
    assert "direct asset mint" in spec["forbiddenCapabilities"]
    assert "direct settlement" in spec["forbiddenCapabilities"]


def test_only_readiness_and_identity_are_extra_auth_bypasses():
    documents = [
        document
        for document in yaml.safe_load_all(
            (ROOT / "deploy/k8s/tier-one-trading/deployment.yaml").read_text()
        )
        if document
    ]
    deployment = next(
        document for document in documents if document["kind"] == "Deployment"
    )
    env = deployment["spec"]["template"]["spec"]["containers"][0]["env"]
    value = next(item["value"] for item in env if item["name"] == "AUTH_BYPASS_PATHS")

    assert value == "/readyz,/identityz"
