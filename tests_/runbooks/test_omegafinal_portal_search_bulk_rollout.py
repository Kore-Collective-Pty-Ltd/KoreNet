from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).parents[2]
    / "Scripts"
    / "rb_omegafinal_portal_search_bulk_rollout_001.py"
)
sys.path.insert(0, str(SCRIPT.parent))
SPEC = importlib.util.spec_from_file_location("rb_omegafinal_bulk", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def test_image_contracts_are_immutable_and_scoped():
    assert runbook.BENJII_IMAGE_RE.fullmatch(
        "korenetsacr.azurecr.io/benjii-prime@sha256:" + "a" * 64
    )
    assert runbook.SEARCH_IMAGE_RE.fullmatch(
        "korenetsacr.azurecr.io/search-events@sha256:" + "b" * 64
    )
    assert not runbook.BENJII_IMAGE_RE.fullmatch(
        "korenetsacr.azurecr.io/benjii-prime:latest"
    )
    assert not runbook.SEARCH_IMAGE_RE.fullmatch(
        "korenetsacr.azurecr.io/search-events:latest"
    )


def test_search_domain_contract_is_exact():
    assert len(runbook.SEARCH_DOMAINS) == 11
    assert len(set(runbook.SEARCH_DOMAINS)) == 11
    assert "korebank.cloud" in runbook.SEARCH_DOMAINS
    assert "verify.korenet.cloud" in runbook.SEARCH_DOMAINS


def test_direct_invocation_is_rejected(monkeypatch):
    monkeypatch.delenv("KORENET_RUNBOOK_ID", raising=False)
    monkeypatch.delenv("KORENET_CONFIRMATION_PHRASE", raising=False)
    with pytest.raises(runbook.RunbookError, match="KORENET_RUNBOOK_ID"):
        runbook.main()


def test_ingress_ownership_rejects_another_exact_host_owner(monkeypatch):
    monkeypatch.setattr(
        runbook,
        "kubectl_json",
        lambda _args: {
            "items": [
                {
                    "metadata": {"namespace": "default", "name": "wrong-ingress"},
                    "spec": {"rules": [{"host": "benjiiprime.korenet.cloud"}]},
                }
            ]
        },
    )
    with pytest.raises(runbook.RunbookError, match="host collision"):
        runbook.verify_ingress_ownership(require_all_hosts=False)


def test_verify_pods_rejects_stale_uid_after_image_change(monkeypatch):
    image = "korenetsacr.azurecr.io/search-events@sha256:" + "b" * 64
    monkeypatch.setattr(
        runbook,
        "deployment",
        lambda _namespace, _name: {
            "spec": {
                "replicas": 1,
                "selector": {"matchLabels": {"app": "search-events"}},
            },
            "status": {
                "updatedReplicas": 1,
                "readyReplicas": 1,
                "availableReplicas": 1,
            },
        },
    )
    monkeypatch.setattr(
        runbook,
        "kubectl_json",
        lambda _args: {
            "items": [
                {
                    "metadata": {"name": "search-events-old", "uid": "old-uid"},
                    "status": {
                        "containerStatuses": [
                            {"image": image, "ready": True, "restartCount": 0}
                        ]
                    },
                }
            ]
        },
    )
    with pytest.raises(runbook.RunbookError, match="stale pod UIDs"):
        runbook.verify_pods("default", "search-events", image, {"old-uid"}, True)


def test_dry_run_preflights_approvals_without_mutation(monkeypatch, tmp_path):
    ingress = tmp_path / runbook.BENJII_INGRESS
    ingress.parent.mkdir(parents=True)
    ingress.write_text(
        "apiVersion: networking.k8s.io/v1\nkind: Ingress\n", encoding="utf-8"
    )
    benjii_image = "korenetsacr.azurecr.io/benjii-prime@sha256:" + "a" * 64
    search_image = "korenetsacr.azurecr.io/search-events@sha256:" + "b" * 64
    monkeypatch.setenv("REPO_ROOT", str(tmp_path))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", runbook.CONFIRMATION)
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "benjiiImage": benjii_image,
                "searchImage": search_image,
                "benjiiIngressSha256": runbook.sha256(ingress),
                "executionIntentObject": {"action": "bulk-rollout"},
            }
        ),
    )
    monkeypatch.setattr(runbook, "verify_ingress_ownership", lambda **_kwargs: {})
    monkeypatch.setattr(
        runbook,
        "kubectl_json",
        lambda args: (
            {"metadata": {}, "spec": {}} if "ingress" in args else {"items": []}
        ),
    )
    monkeypatch.setattr(
        runbook,
        "deployment",
        lambda _namespace, name: {
            "spec": {
                "replicas": 1,
                "selector": {"matchLabels": {"app": name}},
                "template": {
                    "spec": {"containers": [{"name": name, "image": "old/image:1"}]}
                },
            }
        },
    )
    apply_calls = []
    approvals_calls = []
    monkeypatch.setattr(
        runbook,
        "apply_manifest",
        lambda path, **kwargs: apply_calls.append((path, kwargs)),
    )
    monkeypatch.setattr(
        runbook.approvals,
        "repair",
        lambda parameters: approvals_calls.append(parameters) or 0,
    )
    monkeypatch.setattr(
        runbook, "set_image", lambda *_args: pytest.fail("dry-run mutated an image")
    )
    monkeypatch.setattr(runbook, "emit", lambda *_args, **_kwargs: None)

    assert runbook.main() == 0
    assert apply_calls == [(ingress, {"dry_run": True})]
    assert approvals_calls == [
        {"executionIntentObject": {"action": "bulk-rollout"}, "execute": False}
    ]
