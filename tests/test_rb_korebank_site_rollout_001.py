from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_korebank_site_rollout_001.py"
SPEC = importlib.util.spec_from_file_location("rb_korebank_site_rollout_001", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


@pytest.fixture(autouse=True)
def block_external_transports(monkeypatch):
    def unexpected_transport(*args, **kwargs):
        pytest.fail("KoreBank unit tests must not invoke external transports")

    monkeypatch.setattr(runbook, "kubectl", unexpected_transport)
    monkeypatch.setattr(runbook, "http_json", unexpected_transport)


def valid_parameters(*, execute: bool = False):
    return {
        "bankingImage": "korenetsacr.azurecr.io/korebank-portal@sha256:" + "a" * 64,
        "pipelineMapSha256": runbook.file_sha256(runbook.PIPELINE_MAP),
        "fleetInventorySha256": runbook.file_sha256(runbook.FLEET_INVENTORY),
        "operatorIdentity": "bryan@korenet.cloud",
        "reason": "Deploy confirmed KoreBank site functionality",
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": runbook.REQUESTED_ACTION,
            "verificationOnly": False,
        },
        "execute": execute,
    }


def ingress(namespace: str, name: str, host: str):
    return {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "Ingress",
        "metadata": {"namespace": namespace, "name": name},
        "spec": {
            "rules": [{"host": host}],
            "tls": [{"hosts": [host]}],
        },
    }


def test_parameters_and_mapping_are_hash_bound():
    parameters = valid_parameters()
    runbook.validate_parameters(parameters)
    evidence = runbook.validate_mapping_contracts()

    assert evidence["bankingOwner"] == "CRM"
    assert evidence["cardsOwner"] == "CRM"
    assert evidence["host"] == runbook.HOST
    with pytest.raises(runbook.RunbookError, match="immutable"):
        runbook.validate_parameters({**parameters, "bankingImage": "banking:latest"})
    with pytest.raises(runbook.RunbookError, match="packaged source"):
        runbook.validate_parameters({**parameters, "pipelineMapSha256": "0" * 64})


def test_rejects_legacy_banking_portal_image():
    parameters = valid_parameters()
    parameters["bankingImage"] = (
        "korenetsacr.azurecr.io/banking-portal@sha256:" + "a" * 64
    )

    with pytest.raises(runbook.RunbookError, match="immutable korebank-portal"):
        runbook.validate_parameters(parameters)


def test_canonical_ingress_changes_only_host_and_tls():
    source = ingress("default", "banking-portal", "banking.korenet.cloud")
    desired = runbook.canonical_ingress(source)

    assert desired["spec"]["rules"][0]["host"] == runbook.HOST
    assert desired["spec"]["tls"][0]["hosts"] == [runbook.HOST]
    assert source["spec"]["rules"][0]["host"] == "banking.korenet.cloud"


def test_failure_restores_image_and_canonical_ingress(monkeypatch):
    canonical = ingress("default", "banking-portal", "banking.korenet.cloud")
    legacy = [
        ingress("default", "banking", "banking.korenet.cloud"),
        ingress("korenet", "korenet-akskoreneet-banking", "banking.korenet.cloud"),
    ]
    image_changes = []
    ingress_changes = []

    monkeypatch.setattr(runbook, "current_image", lambda: "banking-portal:old")
    monkeypatch.setattr(runbook, "set_image", image_changes.append)

    def get_resource(namespace, kind, name):
        assert kind == "ingress"
        if (namespace, name) == runbook.CANONICAL_INGRESS:
            return canonical
        return next(
            item
            for item in legacy
            if item["metadata"] == {"namespace": namespace, "name": name}
        )

    monkeypatch.setattr(runbook, "kube_json", get_resource)
    monkeypatch.setattr(runbook, "replace_ingress", ingress_changes.append)
    monkeypatch.setattr(
        runbook,
        "verify_exclusive_owner",
        lambda: (_ for _ in ()).throw(runbook.RunbookError("owner failure")),
    )

    with pytest.raises(runbook.RunbookError, match=r"rollback errors=\[\]"):
        runbook.execute(valid_parameters(execute=True))

    assert image_changes == [valid_parameters()["bankingImage"], "banking-portal:old"]
    assert ingress_changes[0]["spec"]["rules"][0]["host"] == runbook.HOST
    assert ingress_changes[-1] == canonical


def test_dry_run_records_actor_reason_and_does_not_mutate(monkeypatch, capsys):
    canonical = ingress("default", "banking-portal", "banking.korenet.cloud")
    legacy = [
        ingress("default", "banking", "banking.korenet.cloud"),
        ingress("korenet", "korenet-akskoreneet-banking", "banking.korenet.cloud"),
    ]
    monkeypatch.setattr(runbook, "current_image", lambda: "banking-portal:old")
    monkeypatch.setattr(
        runbook,
        "kube_json",
        lambda namespace, _kind, name: (
            canonical
            if (namespace, name) == runbook.CANONICAL_INGRESS
            else next(item for item in legacy if item["metadata"]["name"] == name)
        ),
    )
    monkeypatch.setattr(
        runbook,
        "set_image",
        lambda _image: (_ for _ in ()).throw(AssertionError("must not mutate")),
    )

    assert runbook.execute(valid_parameters()) == 0
    output = capsys.readouterr().out
    assert "bryan@korenet.cloud" in output
    assert "Deploy confirmed KoreBank site functionality" in output
