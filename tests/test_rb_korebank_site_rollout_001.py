from __future__ import annotations

import copy
import importlib.util
from pathlib import Path

import pytest
import yaml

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
    monkeypatch.setattr(runbook, "helm", unexpected_transport)
    monkeypatch.setattr(runbook, "helm_run", unexpected_transport)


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


def helm_release(image="old"):
    deployment = {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {"name": runbook.HELM_DEPLOYMENT, "namespace": "korenet"},
        "spec": {
            "template": {
                "spec": {
                    "containers": [
                        {"name": "banking", "image": image},
                        {"name": "sidecar", "image": "unchanged"},
                    ]
                }
            }
        },
    }
    return {
        "name": runbook.HELM_RELEASE,
        "namespace": "korenet",
        "version": 4,
        "manifest": yaml.safe_dump_all(
            [
                deployment,
                ingress("korenet", runbook.HELM_DEPLOYMENT, "banking.korenet.cloud"),
            ]
        ),
    }


def test_helm_plan_accepts_only_banking_image_change():
    runbook.validate_helm_plan(helm_release(), helm_release("new"), "new")
    runbook.validate_helm_plan(helm_release("new"), helm_release("new"), "new")


@pytest.mark.parametrize(
    "change", ["ingress", "sidecar", "duplicate", "extra", "hooks", "release"]
)
def test_helm_plan_rejects_changes_outside_fixed_image(change):
    proposed = helm_release("new")
    documents = list(yaml.safe_load_all(proposed["manifest"]))
    if change == "ingress":
        documents[1]["spec"]["rules"][0]["host"] = "other.korenet.cloud"
    elif change == "sidecar":
        documents[0]["spec"]["template"]["spec"]["containers"][1]["image"] = "changed"
    elif change == "duplicate":
        documents.append(copy.deepcopy(documents[0]))
    elif change == "extra":
        documents.append(ingress("korenet", "new-ingress", "other.korenet.cloud"))
    elif change == "hooks":
        proposed["hooks"] = [{"name": "unexpected"}]
    else:
        proposed["name"] = "other-release"
    proposed["manifest"] = yaml.safe_dump_all(documents)
    with pytest.raises(runbook.RunbookError):
        runbook.validate_helm_plan(helm_release(), proposed, "new")


def both_parameters(monkeypatch, *, execute=False):
    monkeypatch.setattr(runbook, "chart_sha256", lambda: "d" * 64)
    parameters = valid_parameters(execute=execute)
    parameters["rolloutScope"] = "both-sites-images"
    parameters["helmChartSha256"] = "d" * 64
    parameters["executionIntentObject"]["rolloutScope"] = "both-sites-images"
    return parameters


def two_site_fixture(monkeypatch):
    default = {
        "metadata": {"uid": "default-uid"},
        "spec": {
            "template": {
                "spec": {
                    "containers": [{"name": "banking-portal", "image": "old-default"}],
                }
            }
        },
    }
    banking = {
        "metadata": {
            "annotations": {
                "meta.helm.sh/release-name": runbook.HELM_RELEASE,
                "meta.helm.sh/release-namespace": "korenet",
            },
            "labels": {"app.kubernetes.io/managed-by": "Helm"},
        }
    }
    banking["spec"] = {
        "template": {"spec": {"containers": [{"name": "banking", "image": "old"}]}}
    }
    monkeypatch.setattr(
        runbook,
        "kube_json",
        lambda namespace, *_: default if namespace == "default" else banking,
    )
    before = helm_release()
    before["info"] = {"status": "deployed"}
    monkeypatch.setattr(runbook, "helm_snapshot", lambda: copy.deepcopy(before))
    return before, default, banking


def test_both_sites_dry_run_only_plans(monkeypatch):
    parameters = both_parameters(monkeypatch)
    two_site_fixture(monkeypatch)
    calls = []

    def upgrade(image, *, dry_run):
        assert dry_run is True
        calls.append(image)
        return helm_release(image)

    monkeypatch.setattr(runbook, "helm_upgrade", upgrade)
    assert runbook.execute(parameters) == 0
    assert calls == [parameters["bankingImage"]]


@pytest.mark.parametrize(
    "field,value",
    [("rolloutScope", "all"), ("execute", "true"), ("helmChartSha256", "0" * 64)],
)
def test_both_sites_rejects_invalid_scope_or_chart(monkeypatch, field, value):
    parameters = both_parameters(monkeypatch)
    parameters[field] = value
    with pytest.raises(runbook.RunbookError):
        runbook.validate_parameters(parameters)


def test_both_sites_requires_scope_in_intent(monkeypatch):
    parameters = both_parameters(monkeypatch)
    del parameters["executionIntentObject"]["rolloutScope"]
    with pytest.raises(runbook.RunbookError, match="rolloutScope mismatch"):
        runbook.validate_parameters(parameters)


def test_both_sites_rejects_wrong_helm_owner_before_planning(monkeypatch):
    parameters = both_parameters(monkeypatch)
    _, _, banking = two_site_fixture(monkeypatch)
    banking["metadata"]["annotations"]["meta.helm.sh/release-name"] = "other"
    with pytest.raises(runbook.RunbookError, match="ownership mismatch"):
        runbook.execute(parameters)


def test_both_sites_rejects_live_image_drift_before_planning(monkeypatch):
    parameters = both_parameters(monkeypatch, execute=True)
    _, _, banking = two_site_fixture(monkeypatch)
    banking["spec"]["template"]["spec"]["containers"][0]["image"] = "unrecorded-image"
    with pytest.raises(runbook.RunbookError, match="beyond the fixed banking image"):
        runbook.execute(parameters)


def test_two_site_failure_rolls_back_exact_helm_revision_and_default_image(monkeypatch):
    parameters = both_parameters(monkeypatch, execute=True)
    before, default, _ = two_site_fixture(monkeypatch)
    current = copy.deepcopy(before)

    def upgrade(image, *, dry_run):
        proposed = helm_release(image)
        proposed["version"] = 5
        if not dry_run:
            current.update(proposed)
        return proposed

    monkeypatch.setattr(runbook, "helm_snapshot", lambda: copy.deepcopy(current))
    monkeypatch.setattr(runbook, "helm_upgrade", upgrade)
    patches = []

    def patch(snapshot, expected, desired):
        assert default["spec"]["template"]["spec"]["containers"][0]["image"] == expected
        patches.append((expected, desired))
        default["spec"]["template"]["spec"]["containers"][0]["image"] = desired

    monkeypatch.setattr(runbook, "default_image_patch", patch)
    monkeypatch.setattr(
        runbook,
        "verify_banking_hosts",
        lambda: (_ for _ in ()).throw(runbook.RunbookError("health failed")),
    )
    rollbacks = []
    monkeypatch.setattr(
        runbook, "helm_run", lambda args: rollbacks.append(args) or "rolled back"
    )
    with pytest.raises(runbook.RunbookError, match=r"rollback errors=\[\]"):
        runbook.execute(parameters)
    assert patches == [
        ("old-default", parameters["bankingImage"]),
        (parameters["bankingImage"], "old-default"),
    ]
    assert rollbacks[0][:3] == ["rollback", runbook.HELM_RELEASE, "4"]
    assert "-o" not in rollbacks[0]


def test_two_site_success_updates_only_fixed_images(monkeypatch):
    parameters = both_parameters(monkeypatch, execute=True)
    two_site_fixture(monkeypatch)
    upgrades = []
    patches = []

    def upgrade(image, *, dry_run):
        upgrades.append(dry_run)
        result = helm_release(image)
        result["version"] = 5
        return result

    monkeypatch.setattr(runbook, "helm_upgrade", upgrade)
    monkeypatch.setattr(
        runbook, "default_image_patch", lambda *args: patches.append(args[1:])
    )
    monkeypatch.setattr(
        runbook, "verify_banking_hosts", lambda: {"bothHosts": "passed"}
    )
    assert runbook.execute(parameters) == 0
    assert upgrades == [True, False]
    assert patches == [("old-default", parameters["bankingImage"])]


def test_two_site_rejects_helm_drift_without_any_write(monkeypatch):
    parameters = both_parameters(monkeypatch, execute=True)
    two_site_fixture(monkeypatch)

    def upgrade(image, *, dry_run):
        assert dry_run is True
        proposed = helm_release(image)
        documents = list(yaml.safe_load_all(proposed["manifest"]))
        documents[1]["spec"]["tls"] = []
        proposed["manifest"] = yaml.safe_dump_all(documents)
        return proposed

    monkeypatch.setattr(runbook, "helm_upgrade", upgrade)
    with pytest.raises(runbook.RunbookError, match="beyond the fixed banking image"):
        runbook.execute(parameters)


def test_two_site_failure_does_not_rollback_newer_revision(monkeypatch):
    parameters = both_parameters(monkeypatch, execute=True)
    before, _, _ = two_site_fixture(monkeypatch)
    current = copy.deepcopy(before)

    def upgrade(image, *, dry_run):
        proposed = helm_release(image)
        proposed["version"] = 5
        if not dry_run:
            current.update(proposed)
            current["version"] = 6
            raise runbook.RunbookError("lost connection during upgrade")
        return proposed

    monkeypatch.setattr(runbook, "helm_upgrade", upgrade)
    monkeypatch.setattr(runbook, "helm_snapshot", lambda: copy.deepcopy(current))
    with pytest.raises(runbook.RunbookError, match="Helm rollback failed or refused"):
        runbook.execute(parameters)


def test_default_patch_uses_uid_and_image_compare_and_swap(monkeypatch):
    _, snapshot, _ = two_site_fixture(monkeypatch)
    commands = []

    def kubectl(args, **kwargs):
        commands.append(args)
        return type("Result", (), {"returncode": 0})()

    monkeypatch.setattr(runbook, "kubectl", kubectl)
    runbook.default_image_patch(snapshot, "old-default", "new")
    import json

    patch = json.loads(commands[0][-1])
    assert patch[0] == {"op": "test", "path": "/metadata/uid", "value": "default-uid"}
    assert patch[1]["op"] == "test" and patch[1]["value"] == "old-default"
    assert patch[2]["op"] == "replace" and patch[2]["value"] == "new"
    assert commands[0][:5] == ["-n", "default", "patch", "deployment", "banking-portal"]


def test_chart_hash_binds_paths_and_content(monkeypatch, tmp_path):
    chart = tmp_path / "chart"
    chart.mkdir()
    manifest = chart / "Chart.yaml"
    manifest.write_text("version: 1.0.0\n", encoding="utf-8")
    monkeypatch.setattr(runbook, "HELM_CHART", chart)
    first = runbook.chart_sha256()
    assert len(first) == 64 and runbook.chart_sha256() == first
    manifest.write_text("version: 1.0.1\n", encoding="utf-8")
    second = runbook.chart_sha256()
    assert second != first
    manifest.rename(chart / "values.yaml")
    assert runbook.chart_sha256() != second


def test_scope_contract_preserves_existing_execution_gates():
    spec = yaml.safe_load(
        (ROOT / "config/runbooks/RB-KOREBANK-SITE-ROLLOUT-001.yaml").read_text(
            encoding="utf-8"
        )
    )
    assert spec["contract"]["pnrPreflightRequired"] is True
    assert spec["contract"]["approvalEnvelopeRequired"] is True
    # owner-directive-2026-11-22 amended this runbook to live-production
    # posture (79443ce60c); the contract must carry that amendment explicitly.
    assert spec["contract"]["dryRunByDefault"] is False
    assert spec["contract"]["amendedBy"] == "owner-directive-2026-11-22"
    assert spec["contract"]["executablePosture"] == "live-production"
    scope = spec["rolloutScopes"]["both-sites-images"]
    assert scope["ingressMutation"] is False
    assert scope["requiredParameters"] == ["helmChartSha256"]
    assert len(scope["targets"]) == 2
