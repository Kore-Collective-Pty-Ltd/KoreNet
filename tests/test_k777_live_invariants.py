"""Invariants of the live K777 / executor setup that stale-branch merges have silently undone.

#8956 and #9002 overwrote these files with pre-K777 copies; each line below was lost once.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_bootstrap_rollout_applies_and_verifies_the_k777_rbac():
    workflow = _read(".github/workflows/runbook-executor-bootstrap-rollout.yml")
    assert (
        "kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-k777-release-rollout.yaml"
        in workflow
    )
    assert '"get statefulsets/ncd-portal"' in workflow


def test_owner_is_a_human_authority_in_the_registry_source_of_record():
    authorities = json.loads(
        _read("docs/runbooks/registration/signer/trusted-authorities.json")
    )
    owner = [a for a in authorities if a["authorityId"] == "bryan-maiden"]
    assert owner and owner[0].get("automated") is False


def test_ledger_dashboard_builds_its_own_dockerfile():
    workflow = _read(".github/workflows/ledger-dashboard-image-build.yml")
    assert (
        "-f services/ledger-dashboard/Dockerfile services/ledger-dashboard" in workflow
    )


def test_deploy_targets_keep_bindings_adoption_and_live_repositories():
    targets = json.loads(_read("release/korenet-777/deploy-targets.json"))["targets"]
    for unit in ("SHARED", "TREASURY", "PAYROLL"):
        assert targets[unit]["kind"] == "WorkflowBinding"
    assert targets["NCD"]["strategy"] == "ADOPT_GOVERNED_ROLLOUT"
    assert targets["NCD"]["readinessPath"] == "/ready"
    for unit in ("CARD", "KCM2"):
        assert targets[unit]["readinessPath"] == "/health/live"
        assert (
            targets[unit]["imageRepository"]
            == "korenetsacr.azurecr.io/korenet/kcm2-portal"
        )


def test_every_k777_runbook_can_be_minted():
    allowlist = set(_read("config/runbooks/approval-mint-allowlist.txt").split())
    source = _read("Tools/runbook-executor/src/k777Runbooks.ts")
    k777_ids = set(re.findall(r"'(RB-K777-[A-Z0-9-]+)'", source))
    assert len(k777_ids) == 16
    assert k777_ids <= allowlist, sorted(k777_ids - allowlist)
