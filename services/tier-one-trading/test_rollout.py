from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNBOOK_ID = "RB-TIER-ONE-TRADING-ROLLOUT-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
IMAGE = "korenetsacr.azurecr.io/korenet/tier-one-trading@sha256:" + "a" * 64


def invoke(parameters, phrase=PHRASE):
    env = {
        **os.environ,
        "REPO_ROOT": str(ROOT),
        "KORENET_RUNBOOK_ID": RUNBOOK_ID,
        "KORENET_CORRELATION_ID": "00000000-0000-4000-8000-000000000001",
        "KORENET_CONFIRMATION_PHRASE": phrase,
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(parameters),
    }
    return subprocess.run(
        [sys.executable, "Scripts/rb_tier_one_trading_rollout_001.py"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def valid_parameters(**overrides):
    parameters = {
        "image": IMAGE,
        "workloadIdentityClientId": "11111111-1111-4111-8111-111111111111",
        "manifestSha256": hashlib.sha256(
            (ROOT / "deploy/k8s/tier-one-trading/deployment.yaml").read_bytes()
        ).hexdigest(),
        "koretradexIngressSha256": hashlib.sha256(
            (ROOT / "clients/kcm1-trading/ingress.yaml").read_bytes()
        ).hexdigest(),
        "executionIntentObject": {"intent": "TIER_ONE_HOST_CUTOVER"},
        "execute": False,
    }
    parameters.update(overrides)
    return parameters


def test_dry_run_validates_both_hosts_without_kubectl():
    result = invoke(valid_parameters())

    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["mode"] == "DRY_RUN"
    assert payload["movesMoney"] is False
    assert payload["plan"]["tierOneHost"] == "trading.korenet.cloud"
    assert payload["plan"]["koreTradeXHost"] == "koretradex.korenet.cloud"
    assert payload["plan"]["requiredWorkspaceBackend"] == "postgresql"
    assert payload["plan"]["workspaceWritesRequired"] is True
    assert payload["plan"]["eventRoutingRequired"] is True
    assert payload["plan"]["rbacRequired"] is True
    assert payload["plan"]["orchestrationRequired"] is True


def test_rejects_floating_image():
    result = invoke(
        valid_parameters(image="korenetsacr.azurecr.io/korenet/tier-one-trading:latest")
    )
    assert result.returncode == 5


def test_rejects_invalid_workload_identity_client_id():
    result = invoke(valid_parameters(workloadIdentityClientId="not-a-uuid"))
    assert result.returncode == 12


def test_rejects_manifest_drift():
    result = invoke(valid_parameters(manifestSha256="0" * 64))
    assert result.returncode == 7


def test_rejects_koretradex_ingress_drift():
    result = invoke(valid_parameters(koretradexIngressSha256="0" * 64))
    assert result.returncode == 8


def test_rejects_confirmation_mismatch():
    result = invoke(valid_parameters(), phrase="wrong")
    assert result.returncode == 3


def test_rollout_verifies_root_identity_and_tracks_secret_provider_rollback():
    script = (ROOT / "Scripts/rb_tier_one_trading_rollout_001.py").read_text()
    runbook = (
        ROOT / "config/runbooks/RB-TIER-ONE-TRADING-ROLLOUT-001.yaml"
    ).read_text()

    assert '"Tier One Trading Platform" not in root' in script
    assert '"KoreTradeX" in root' in script
    assert 'workspace.get("durable") is not True' in script
    assert 'workspace.get("backend") != "postgresql"' in script
    assert 'event_routing.get("ready") is not True' in script
    assert 'rbac.get("enforced") is not True' in script
    assert '"tier_one_operator" not in' in script
    assert '"request-review"' in script
    assert "secretproviderclass/tier-one-trading-keyvault" in runbook
