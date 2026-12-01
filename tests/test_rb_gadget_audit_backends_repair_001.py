import base64
import copy
import hashlib
import importlib.util
import json
import shutil
import sys
import types
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Scripts"))
SPEC = importlib.util.spec_from_file_location(
    "gadget_audit_repair", ROOT / "Scripts" / "rb_gadget_audit_backends_repair_001.py"
)
rb = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rb)
CID = "11111111-1111-4111-8111-111111111111"


@pytest.mark.parametrize(
    "wanted,actual,allowed",
    [
        ({"name": "REDIS_URL", "value": ""}, {"name": "REDIS_URL"}, True),
        (
            {"name": "REDIS_URL", "value": ""},
            {"name": "REDIS_URL", "value": ""},
            True,
        ),
        (
            {"name": "REDIS_URL", "value": ""},
            {"name": "REDIS_URL", "value": "changed"},
            False,
        ),
        (
            {"name": "REDIS_URL", "value": ""},
            {"name": "REDIS_URL", "valueFrom": {}},
            False,
        ),
        ({"name": "OTHER", "value": ""}, {"name": "OTHER"}, False),
        ({"name": "REDIS_URL", "value": ""}, {"name": "OTHER"}, False),
        ({"name": "REDIS_URL", "value": "nonempty"}, {"name": "REDIS_URL"}, False),
    ],
)
def test_admission_accepts_only_observed_empty_redis_value_omission(
    monkeypatch, wanted, actual, allowed
):
    current = deployment("korenet-prime")
    desired = copy.deepcopy(current)
    desired["spec"]["template"]["spec"]["containers"][0]["env"] = [wanted]
    preview = copy.deepcopy(desired)
    preview["spec"]["template"]["spec"]["containers"][0]["env"] = [actual]
    monkeypatch.setattr(rb, "kube", Mock(return_value=json.dumps(preview)))
    if allowed:
        result = rb.admission_preview(current, desired)
        assert result["spec"] == preview["spec"]
    else:
        with pytest.raises(rb.BackendRepairError, match="Admission changed"):
            rb.admission_preview(current, desired)


@pytest.mark.parametrize("code", ["Forbidden", "Unauthorized", "NotFound", None])
def test_kubernetes_failure_identifies_operation_without_sensitive_output(
    monkeypatch, code
):
    monkeypatch.delenv("KORENET_KUBE_CONTEXT", raising=False)
    response = types.SimpleNamespace(
        returncode=1,
        stdout="sensitive-output",
        stderr=f"Error from server ({code}): sensitive-diagnostic",
    )
    monkeypatch.setattr(rb.subprocess, "run", Mock(return_value=response))
    with pytest.raises(rb.BackendRepairError) as error:
        rb.resource("secretproviderclass", "korenet-prime-runtime-keyvault", True)
    assert str(error.value) == (
        "Kubernetes get secretproviderclass failed "
        f"({code or 'COMMAND_FAILED'}); sensitive output withheld"
    )


def deployment(name):
    uid = (
        "22222222-2222-4222-8222-222222222222"
        if name == "korenet-prime"
        else "33333333-3333-4333-8333-333333333333"
    )
    return {
        "metadata": {
            "name": name,
            "namespace": "default",
            "uid": uid,
            "resourceVersion": "1",
            "generation": 1,
        },
        "spec": {
            "replicas": 1,
            "selector": {"matchLabels": {"app": name}},
            "template": {
                "metadata": {"labels": {"app": name}},
                "spec": {
                    "serviceAccountName": (
                        "default" if name == "korenet-prime" else "azuresql-host-sa"
                    ),
                    "containers": [
                        {
                            "name": name,
                            "image": f"korenetsacr.azurecr.io/{name}:old",
                            "env": [
                                {"name": "PRESERVE_SETTING", "value": "existing"},
                                {
                                    "name": "REDIS_URL",
                                    "valueFrom": {
                                        "secretKeyRef": {"name": "old", "key": "url"}
                                    },
                                },
                                {
                                    "name": "KORENET_SIGNING_KEY",
                                    "valueFrom": {
                                        "secretKeyRef": {"name": "old", "key": "key"}
                                    },
                                },
                            ],
                        }
                    ],
                },
            },
        },
        "status": {
            "readyReplicas": 1,
            "updatedReplicas": 1,
            "availableReplicas": 1,
            "observedGeneration": 1,
        },
    }


def parameters(execute=False, allow_grant=True):
    return {
        "primeImage": "korenetsacr.azurecr.io/korenet-prime@sha256:" + "b" * 64,
        "omegaImage": "korenetsacr.azurecr.io/omegaprime@sha256:" + "c" * 64,
        "primeRollbackImage": "korenetsacr.azurecr.io/korenet-prime@sha256:" + "a" * 64,
        "omegaRollbackImage": "korenetsacr.azurecr.io/omegaprime@sha256:" + "d" * 64,
        "expectedPrimeUid": deployment("korenet-prime")["metadata"]["uid"],
        "expectedOmegaUid": deployment("omegaprime")["metadata"]["uid"],
        "expectedPrimeSpecSha256": rb.fingerprint(deployment("korenet-prime")["spec"]),
        "expectedOmegaSpecSha256": rb.fingerprint(deployment("omegaprime")["spec"]),
        "artifactsSha256": rb.fingerprint(
            {
                path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
                for path in rb.ARTIFACTS
            }
        ),
        "allowAuditSenderGrant": allow_grant,
        "execute": execute,
        "executionIntentObject": {
            "runbookId": rb.RUNBOOK_ID,
            "requestedAction": rb.ACTION,
            "movesMoney": False,
            "setsCustomerVisible": False,
            "allowAuditSenderGrant": allow_grant,
        },
    }


@pytest.fixture
def cluster(monkeypatch):
    state = {
        "korenet-prime": deployment("korenet-prime"),
        "omegaprime": deployment("omegaprime"),
    }
    writes = []
    roles = []
    provider = {}

    def resource(kind, name, optional=False):
        if kind == "deployment":
            return copy.deepcopy(state[name])
        if kind == "serviceaccount":
            return {
                "metadata": {
                    "name": name,
                    "annotations": {
                        "azure.workload.identity/client-id": (
                            rb.PLATFORM_CLIENT
                            if name == "korenet-deploy"
                            else rb.OMEGA_CLIENT
                        ),
                    },
                }
            }
        if kind == "secretproviderclass":
            return copy.deepcopy(provider.get("value"))
        raise AssertionError("Unexpected resource read")

    def kube(*args, document=None):
        if args[0] == "patch":
            name = args[2]
            patch = json.loads(args[args.index("-p") + 1])
            assert patch[0]["value"] == state[name]["metadata"]["uid"]
            assert patch[1]["value"] == state[name]["metadata"]["resourceVersion"]
            assert patch[2]["value"] == state[name]["spec"]
            if "--dry-run=server" in args:
                preview = copy.deepcopy(state[name])
                preview["spec"] = copy.deepcopy(patch[3]["value"])
                return json.dumps(preview)
            state[name]["spec"] = copy.deepcopy(patch[3]["value"])
            state[name]["metadata"]["resourceVersion"] = str(
                int(state[name]["metadata"]["resourceVersion"]) + 1
            )
            writes.append(name)
            return "{}"
        if args[0] == "create":
            provider["value"] = copy.deepcopy(document)
            writes.append("provider")
            return "{}"
        if args[0] == "rollout":
            return ""
        raise AssertionError("Unexpected mutation/command")

    def arm(method, path, body=None):
        roles.append((method, path, body))
        if method == "GET":
            return {"value": []}
        return {"properties": body["properties"]}

    monkeypatch.setattr(rb, "resource", resource)
    monkeypatch.setattr(rb, "kube", kube)
    monkeypatch.setattr(rb, "arm", arm)
    monkeypatch.setattr(rb, "commit_allowed", Mock())
    monkeypatch.setattr(rb, "attest_rollback", Mock())
    monkeypatch.setattr(rb, "verify_deployment", Mock())
    return state, writes, roles, provider


def test_dry_run_reads_but_never_creates_grants_or_changes_workloads(cluster):
    result = rb.repair(parameters(), ROOT, CID)
    assert result["status"] == "DRY_RUN_VALIDATED"
    assert cluster[1] == []
    assert all(method == "GET" for method, _, _ in cluster[2])
    rb.commit_allowed.assert_not_called()


@pytest.mark.parametrize(
    "name,value",
    [
        ("primeImage", "untrusted:latest"),
        ("execute", "true"),
        ("allowAuditSenderGrant", 1),
        ("namespace", "other"),
        ("expectedPrimeSpecSha256", "not-a-digest"),
    ],
)
def test_invalid_request_fails_before_cluster_access(monkeypatch, name, value):
    params = parameters()
    params[name] = value
    read = Mock()
    monkeypatch.setattr(rb, "resource", read)
    with pytest.raises((rb.BackendRepairError, ValueError)):
        rb.repair(params, ROOT, CID)
    read.assert_not_called()


def test_audit_grant_is_not_implicit(cluster):
    with pytest.raises(rb.BackendRepairError, match="explicit signed permission"):
        rb.repair(parameters(True, False), ROOT, CID)
    assert cluster[1] == []
    assert all(method == "GET" for method, _, _ in cluster[2])


def test_success_preserves_unrelated_state_and_scopes_grants_to_two_audit_topics(
    cluster,
):
    result = rb.repair(parameters(True), ROOT, CID)
    assert result["backendReadinessVerified"] is True
    assert result["financialExecution"] is False
    assert result["gadgetIngressChanged"] is False
    prime = cluster[0]["korenet-prime"]["spec"]["template"]["spec"]
    omega = cluster[0]["omegaprime"]["spec"]["template"]["spec"]
    assert prime["serviceAccountName"] == "korenet-deploy"
    assert omega["serviceAccountName"] == "azuresql-host-sa"
    env = {row["name"]: row for row in prime["containers"][0]["env"]}
    assert env["PRESERVE_SETTING"]["value"] == "existing"
    assert env["REDIS_URL"] == {"name": "REDIS_URL", "value": ""}
    assert "KORENET_SIGNING_KEY" not in env
    puts = [(path, body) for method, path, body in cluster[2] if method == "PUT"]
    assert len(puts) == 2
    for path, body in puts:
        assert any(rb.TOPIC_SCOPE + topic in path for topic in rb.AUDIT_TOPICS)
        assert body["properties"]["principalId"] == rb.OMEGA_PRINCIPAL
        assert body["properties"]["roleDefinitionId"] == rb.SENDER_ROLE
    assert cluster[1] == ["provider", "korenet-prime", "omegaprime"]


def test_backend_failure_restores_owned_specs_with_immutable_rollback_images(cluster):
    rb.verify_deployment.side_effect = [None, rb.BackendRepairError("readiness failed")]
    with pytest.raises(rb.BackendRepairError, match="captured specs restored"):
        rb.repair(parameters(True), ROOT, CID)
    for name, key in (
        ("korenet-prime", "primeRollbackImage"),
        ("omegaprime", "omegaRollbackImage"),
    ):
        restored = cluster[0][name]["spec"]
        expected = copy.deepcopy(deployment(name)["spec"])
        expected["template"]["spec"]["containers"][0]["image"] = parameters()[key]
        assert restored == expected
    assert len(rb._retained_resources) == 3


def test_rollback_never_overwrites_a_concurrent_backend_change(cluster):
    def fail(_):
        cluster[0]["korenet-prime"]["spec"]["replicas"] = 2
        raise rb.BackendRepairError("readiness failed")

    rb.verify_deployment.side_effect = fail
    with pytest.raises(rb.BackendRepairError, match="operator review"):
        rb.repair(parameters(True), ROOT, CID)
    assert cluster[0]["korenet-prime"]["spec"]["replicas"] == 2


@pytest.mark.parametrize(
    "response", [{"unexpected": []}, {"value": None}, {"value": [], "nextLink": "more"}]
)
def test_incomplete_permission_evidence_never_becomes_a_grant(monkeypatch, response):
    arm = Mock(return_value=response)
    monkeypatch.setattr(rb, "arm", arm)
    with pytest.raises(rb.BackendRepairError):
        rb.sender_grants(True, True, CID)
    assert all(call.args[0] == "GET" for call in arm.call_args_list)


def test_conditional_permission_is_never_silently_widened(monkeypatch):
    arm = Mock(
        return_value={
            "value": [
                {
                    "properties": {
                        "principalId": rb.OMEGA_PRINCIPAL,
                        "roleDefinitionId": rb.SENDER_ROLE,
                        "scope": rb.TOPIC_SCOPE + rb.AUDIT_TOPICS[0],
                        "condition": "existing restriction",
                    }
                }
            ]
        }
    )
    monkeypatch.setattr(rb, "arm", arm)
    with pytest.raises(rb.BackendRepairError, match="no widening"):
        rb.sender_grants(True, True, CID)
    assert arm.call_count == 1


def test_expired_parent_approval_blocks_before_resource_or_pnr_calls(monkeypatch):
    monkeypatch.setenv("KORENET_APPROVAL_EXPIRES_AT", "2000-01-01T00:00:00Z")
    kube = Mock()
    monkeypatch.setattr(rb, "kube", kube)
    with pytest.raises(rb.BackendRepairError, match="Approval expired"):
        rb.commit_allowed()
    kube.assert_not_called()


def test_revoked_parent_authority_blocks_mutations(monkeypatch):
    monkeypatch.setenv("KORENET_APPROVAL_EXPIRES_AT", "2099-01-01T00:00:00Z")
    monkeypatch.setenv("KORENET_APPROVED_AUTHORITY_ID", "test-authority")
    encoded = base64.b64encode(
        json.dumps([{"authorityId": "test-authority", "enabled": False}]).encode()
    ).decode()
    monkeypatch.setattr(rb, "kube", Mock(return_value=encoded))
    with pytest.raises(rb.BackendRepairError, match="revoked or changed"):
        rb.commit_allowed()


def test_owned_pod_attestation_ignores_other_controllers(monkeypatch):
    current = deployment("korenet-prime")
    expected = parameters()["primeRollbackImage"]
    replicas = {
        "items": [
            {
                "metadata": {
                    "uid": "owned-rs",
                    "ownerReferences": [
                        {
                            "uid": current["metadata"]["uid"],
                            "controller": True,
                        }
                    ],
                }
            }
        ]
    }
    pods = {
        "items": [
            {
                "metadata": {
                    "ownerReferences": [{"uid": "owned-rs", "controller": True}]
                },
                "status": {
                    "conditions": [{"type": "Ready", "status": "True"}],
                    "containerStatuses": [
                        {"name": "korenet-prime", "ready": True, "imageID": expected}
                    ],
                },
            },
            {
                "metadata": {
                    "ownerReferences": [{"uid": "other-rs", "controller": True}]
                },
                "status": {
                    "conditions": [{"type": "Ready", "status": "True"}],
                    "containerStatuses": [
                        {"name": "korenet-prime", "ready": True, "imageID": "unrelated"}
                    ],
                },
            },
        ]
    }
    monkeypatch.setattr(
        rb, "kube", Mock(side_effect=[json.dumps(replicas), json.dumps(pods)])
    )
    rb.attest_rollback(current, expected)


def test_missing_adapter_enablement_cannot_reach_cloud_or_cluster(monkeypatch, capsys):
    monkeypatch.setenv("KORENET_CORRELATION_ID", CID)
    monkeypatch.delenv("RUNBOOK_ENABLE_GADGET_AUDIT_BACKEND_REPAIR", raising=False)
    read = Mock()
    monkeypatch.setattr(rb, "resource", read)
    assert rb.main() == 1
    assert json.loads(capsys.readouterr().out)["status"] == "FAILED"
    read.assert_not_called()


@pytest.mark.parametrize(
    "change",
    ["missing-env", "duplicate-env", "other-secret", "omega-identity", "other-mount"],
)
def test_even_rehashed_artifacts_cannot_widen_the_repair_surface(tmp_path, change):
    for relative in rb.ARTIFACTS:
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
    relative = rb.ARTIFACTS[2] if change == "omega-identity" else rb.ARTIFACTS[0]
    target = tmp_path / relative
    document = rb.yaml.safe_load(target.read_text())
    pod = document["spec"]["template"]["spec"]
    container = pod["containers"][0]
    if change == "missing-env":
        container["env"].pop()
    elif change == "duplicate-env":
        container["env"].append(copy.deepcopy(container["env"][0]))
    elif change == "other-secret":
        entry = next(
            row for row in container["env"] if row["name"] == "KORENET_LICK_KEY"
        )
        entry["valueFrom"]["secretKeyRef"]["name"] = "other-secret"
    elif change == "omega-identity":
        pod["serviceAccountName"] = "other-account"
    else:
        container["volumeMounts"].append(
            {"name": "other-volume", "mountPath": "/other"}
        )
    target.write_text(rb.yaml.safe_dump(document))
    params = parameters()
    params["artifactsSha256"] = rb.fingerprint(
        {
            path: hashlib.sha256((tmp_path / path).read_bytes()).hexdigest()
            for path in rb.ARTIFACTS
        }
    )
    with pytest.raises(rb.BackendRepairError):
        rb.validate(params, tmp_path)


@pytest.mark.parametrize("field,value", [("uid", "changed"), ("spec", {"replicas": 2})])
def test_stale_baselines_cannot_change_workloads(cluster, field, value):
    if field == "uid":
        cluster[0]["korenet-prime"]["metadata"]["uid"] = value
    else:
        cluster[0]["korenet-prime"]["spec"]["template"]["metadata"]["annotations"] = {
            "concurrent-change": "present"
        }
    with pytest.raises(rb.BackendRepairError):
        rb.repair(parameters(True), ROOT, CID)
    assert cluster[1] == []
    assert not any(method == "PUT" for method, _, _ in cluster[2])


def test_pnr_refusal_after_current_authority_check(monkeypatch):
    authority = {
        "authorityId": "test-authority",
        "enabled": True,
        "roles": ["test-role"],
        "sourceChannels": ["test-channel"],
        "algorithms": ["RS256"],
        "publicKeyPem": "public-test-only",
    }
    for key, value in {
        "KORENET_APPROVAL_EXPIRES_AT": "2099-01-01T00:00:00Z",
        "KORENET_APPROVED_AUTHORITY_ID": authority["authorityId"],
        "KORENET_APPROVED_AUTHORITY_ROLE": "test-role",
        "KORENET_APPROVED_SOURCE_CHANNEL": "test-channel",
        "KORENET_APPROVED_PUBLIC_KEY_SHA256": hashlib.sha256(
            b"public-test-only"
        ).hexdigest(),
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("PNR_PREFLIGHT_DISABLED", raising=False)
    encoded = base64.b64encode(json.dumps([authority]).encode()).decode()
    monkeypatch.setattr(rb, "kube", Mock(return_value=encoded))
    preflight = Mock(return_value={"allowed": False})
    monkeypatch.setitem(
        sys.modules,
        "pnr_preflight_check",
        types.SimpleNamespace(check_pnr_preflight=preflight),
    )
    with pytest.raises(rb.BackendRepairError, match="PNR preflight refused"):
        rb.commit_allowed()
    preflight.assert_called_once_with()


def test_unknown_role_write_outcome_is_retained_for_reconciliation(
    cluster, monkeypatch
):
    def denied(method, path, body=None):
        if method == "GET":
            return {"value": []}
        raise rb.BackendRepairError("ARM response unknown")

    monkeypatch.setattr(rb, "arm", denied)
    with pytest.raises(rb.BackendRepairError, match="ARM response unknown"):
        rb.repair(parameters(True), ROOT, CID)
    assert cluster[1] == []
    assert len(rb._retained_resources) == 1
    assert rb._retained_resources[0]["verified"] is False


@pytest.mark.parametrize("unexpected", [False, True])
def test_admission_allows_only_known_probe_defaults(monkeypatch, unexpected):
    current = deployment("omegaprime")
    desired = copy.deepcopy(current)
    desired["spec"]["template"]["spec"]["containers"][0]["startupProbe"] = {
        "httpGet": {"path": "/livez", "port": 8080},
        "periodSeconds": 5,
        "timeoutSeconds": 3,
        "failureThreshold": 24,
    }
    preview = copy.deepcopy(desired)
    probe = preview["spec"]["template"]["spec"]["containers"][0]["startupProbe"]
    probe.update({"initialDelaySeconds": 0, "successThreshold": 1})
    probe["httpGet"]["scheme"] = "HTTP"
    if unexpected:
        preview["spec"]["template"]["spec"]["hostNetwork"] = True
    command = Mock(return_value=json.dumps(preview))
    monkeypatch.setattr(rb, "kube", command)
    if unexpected:
        with pytest.raises(rb.BackendRepairError, match="more than approved"):
            rb.admission_preview(current, desired)
    else:
        assert rb.admission_preview(current, desired)["spec"] == preview["spec"]
    assert "--dry-run=server" in command.call_args.args
