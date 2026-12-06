import hashlib
import importlib.util
import json
from copy import deepcopy
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "ingress_atomic_rollout",
    ROOT / "Scripts" / "rb_ingress_nginx_atomic_rollout_001.py",
)
assert spec and spec.loader
RB = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RB)

UID = "e8cb9ff8-bea2-4696-9187-4ef1ca9f1bd4"
BASE = "registry.k8s.io/ingress-nginx/controller@sha256:" + "a" * 64
TARGET = "korenetsacr.azurecr.io/ingress-nginx/controller@sha256:" + "b" * 64


def params(execute=False):
    return {
        "image": TARGET,
        "expectedCurrentImage": BASE,
        "rollbackImage": BASE,
        "expectedDeploymentUid": UID,
        "expectedGeneration": 123,
        "verificationReceiptSha256": "c" * 64,
        "execute": execute,
        "executionIntentObject": dict(RB.EXPECTED_INTENT),
    }


def deployment(image=BASE):
    return {
        "metadata": {
            "name": RB.DEPLOYMENT,
            "namespace": RB.NAMESPACE,
            "uid": UID,
            "resourceVersion": "100",
            "generation": 123,
        },
        "spec": {
            "replicas": 2,
            "template": {
                "metadata": {"labels": {"app": "ingress"}},
                "spec": {
                    "serviceAccountName": "preserve",
                    "containers": [
                        {
                            "name": "controller",
                            "image": image,
                            "env": [{"name": "CONFIG", "value": "preserve"}],
                        }
                    ],
                },
            },
        },
        "status": {
            "observedGeneration": 123,
            "replicas": 2,
            "readyReplicas": 2,
            "availableReplicas": 2,
            "updatedReplicas": 2,
        },
    }


def fixture(monkeypatch, execute=False):
    original = deployment()
    monkeypatch.setattr(RB, "assert_permissions", lambda: None)
    monkeypatch.setattr(RB, "deployment", lambda: deepcopy(original))
    monkeypatch.setattr(RB, "owned_ready_pods", lambda *a: [])
    monkeypatch.setattr(
        RB, "apply_image", lambda *a: pytest.fail("Unexpected production write")
    )
    return original, params(execute)


def test_dry_run_never_writes(monkeypatch):
    _, p = fixture(monkeypatch)
    assert RB.execute(p)["status"] == "PREPARED"


@pytest.mark.parametrize(
    "key,value",
    [
        ("namespace", "default"),
        ("image", "repo:latest"),
        ("expectedGeneration", True),
        ("execute", "true"),
        ("rollbackImage", "registry.k8s.io/ingress-nginx/controller:v1.13.2"),
    ],
)
def test_strict_contract_rejects_unbound_input(key, value):
    p = params()
    p[key] = value
    with pytest.raises(ValueError):
        RB.validate(p)


def test_execution_intent_rejects_numeric_false_proxy():
    p = params()
    p["executionIntentObject"]["movesMoney"] = 0
    with pytest.raises(ValueError, match="intent"):
        RB.validate(p)


@pytest.mark.parametrize(
    "mutation", ["uid", "generation", "unready", "one-replica", "gitops"]
)
def test_changed_or_unsafe_baseline_fails_before_patch(monkeypatch, mutation):
    original, p = fixture(monkeypatch, True)
    if mutation == "uid":
        original["metadata"]["uid"] = "00000000-0000-0000-0000-000000000000"
    elif mutation == "generation":
        p["expectedGeneration"] += 1
    elif mutation == "unready":
        original["status"]["readyReplicas"] = 1
    elif mutation == "one-replica":
        original["spec"]["replicas"] = 1
    else:
        original["metadata"]["labels"] = {"argocd.argoproj.io/instance": "owner"}
    with pytest.raises(ValueError):
        RB.execute(p)


def test_patch_only_replaces_image_and_tests_entire_template():
    item = deployment()
    patch = RB.image_patch(item, TARGET)
    assert [p["op"] for p in patch[:-1]] == ["test"] * 5
    assert patch[-3] == {
        "op": "test",
        "path": "/spec/template",
        "value": item["spec"]["template"],
    }
    assert patch[-2] == {"op": "test", "path": "/spec", "value": item["spec"]}
    assert patch[-1] == {
        "op": "replace",
        "path": "/spec/template/spec/containers/0/image",
        "value": TARGET,
    }


def test_success_uses_bound_target_and_reports_limited_acceptance(monkeypatch):
    original, p = fixture(monkeypatch, True)
    calls = []
    monkeypatch.setattr(RB, "apply_image", lambda item, image: calls.append(image))
    monkeypatch.setattr(RB, "wait_rollout", lambda *args: {"image": args[2]})
    result = RB.execute(p)
    assert calls == [TARGET]
    assert result["status"] == "COMPLETED_LOCAL"
    assert result["productionConfigAcceptanceFullyEstablished"] is False
    assert (
        original["spec"]["template"]["spec"]["containers"][0]["env"][0]["value"]
        == "preserve"
    )


def test_failed_verification_rolls_back_only_our_template(monkeypatch):
    original, p = fixture(monkeypatch, True)
    target = deployment(TARGET)
    target["metadata"]["generation"] = 124
    reads = iter([original, target])
    monkeypatch.setattr(RB, "deployment", lambda: next(reads))
    writes = []
    monkeypatch.setattr(RB, "apply_image", lambda item, image: writes.append(image))

    def verify(parameters, template, image, since):
        if image == TARGET:
            raise ValueError("fixture verification failure")
        return {"image": image}

    monkeypatch.setattr(RB, "wait_rollout", verify)
    result = RB.execute(p)
    assert result["status"] == "FAILED"
    assert result["rollback"] == "VERIFIED"
    assert writes == [TARGET, BASE]


def test_concurrent_template_change_refuses_rollback(monkeypatch):
    original, p = fixture(monkeypatch, True)
    changed = deployment(TARGET)
    changed["spec"]["template"]["metadata"]["labels"]["independent"] = "change"
    reads = iter([original, changed])
    monkeypatch.setattr(RB, "deployment", lambda: next(reads))
    writes = []
    monkeypatch.setattr(RB, "apply_image", lambda item, image: writes.append(image))
    monkeypatch.setattr(
        RB, "wait_rollout", lambda *a: (_ for _ in ()).throw(ValueError("fixture"))
    )
    result = RB.execute(p)
    assert result["rollback"] == "REFUSED_CONCURRENT_CHANGE"
    assert writes == [TARGET]


def test_rollback_failure_is_explicit(monkeypatch):
    original, p = fixture(monkeypatch, True)
    reads = iter([original, deployment(TARGET)])
    monkeypatch.setattr(RB, "deployment", lambda: next(reads))
    monkeypatch.setattr(RB, "apply_image", lambda *a: None)
    monkeypatch.setattr(
        RB, "wait_rollout", lambda *a: (_ for _ in ()).throw(ValueError("fixture"))
    )
    assert RB.execute(p)["rollback"] == "FAILED"


def test_owned_pods_reject_unrelated_ready_digest(monkeypatch):
    pods = {
        "items": [
            {
                "metadata": {
                    "uid": "foreign",
                    "ownerReferences": [
                        {"kind": "ReplicaSet", "controller": True, "uid": "unrelated"},
                    ],
                },
                "status": {
                    "conditions": [{"type": "Ready", "status": "True"}],
                    "containerStatuses": [
                        {"name": "controller", "ready": True, "imageID": BASE}
                    ],
                },
            }
        ]
    }

    def run(*args):
        if args[1] == "replicasets":
            return json.dumps({"items": []})
        return json.dumps(pods)

    monkeypatch.setattr(RB, "command", run)
    with pytest.raises(ValueError, match="pod count"):
        RB.owned_ready_pods(deployment(), BASE)


@pytest.mark.parametrize(
    "message",
    [
        'nginx: [emerg] unknown directive "proxy_cooie_domain"',
        "pread() returned only 665 bytes instead of 4083",
        "Error reloading NGINX",
    ],
)
def test_replica_parse_errors_fail_acceptance(monkeypatch, message):
    monkeypatch.setattr(
        RB, "command", lambda *args: "ok" if args[0] == "get" else message
    )
    with pytest.raises(ValueError, match="parse/reload"):
        RB.verify_pod_health(
            [{"metadata": {"name": "replica"}}], "2026-10-18T00:00:00Z"
        )


def test_disabled_adapter_does_not_access_cluster(monkeypatch, capsys):
    monkeypatch.setenv("KORENET_CORRELATION_ID", UID)
    monkeypatch.setenv("KORENET_RUNBOOK_ID", RB.RUNBOOK_ID)
    monkeypatch.setenv(
        "KORENET_CONFIRMATION_PHRASE", f"CONFIRM RUNBOOK EXECUTION: {RB.RUNBOOK_ID}"
    )
    monkeypatch.delenv("RUNBOOK_ENABLE_INGRESS_NGINX_ATOMIC_ROLLOUT", raising=False)
    monkeypatch.setattr(
        RB, "command", lambda *a: pytest.fail("Must not access cluster")
    )
    assert RB.main() == 1
    assert "disabled pending reviewed registration" in capsys.readouterr().out


def test_timeout_diagnostic_does_not_echo_patch_arguments(monkeypatch):
    def timeout(*args, **kwargs):
        raise RB.subprocess.TimeoutExpired(
            ["kubectl", "sensitive-template-marker"], 660
        )

    monkeypatch.setattr(RB.subprocess, "run", timeout)
    with pytest.raises(RuntimeError, match="timed out") as error:
        RB.command("patch", "sensitive-template-marker")
    assert "sensitive-template-marker" not in str(error.value)


def test_concurrent_replica_change_refuses_rollback(monkeypatch):
    original, p = fixture(monkeypatch, True)
    changed = deployment(TARGET)
    changed["spec"]["replicas"] = 3
    reads = iter([original, changed])
    monkeypatch.setattr(RB, "deployment", lambda: next(reads))
    writes = []
    monkeypatch.setattr(RB, "apply_image", lambda item, image: writes.append(image))
    monkeypatch.setattr(
        RB, "wait_rollout", lambda *a: (_ for _ in ()).throw(ValueError("fixture"))
    )
    assert RB.execute(p)["rollback"] == "REFUSED_CONCURRENT_CHANGE"
    assert writes == [TARGET]


def test_permission_preflight_uses_actual_identity_and_only_required_verbs(monkeypatch):
    calls = []
    monkeypatch.setattr(RB, "command", lambda *args: calls.append(args) or "yes\n")
    RB.assert_permissions()
    assert len(calls) == 8
    assert all(
        call[:2] == ("auth", "can-i")
        and call[-2:] == ("-n", "ingress-nginx")
        and "--as" not in call
        for call in calls
    )
    for subresource in ("log", "proxy"):
        assert (
            "auth",
            "can-i",
            "get",
            "pods",
            f"--subresource={subresource}",
            "-n",
            "ingress-nginx",
        ) in calls
    # "pods/log" as a can-i argument checks a pod named "log", not the subresource.
    assert not any("pods/log" in call or "pods/proxy" in call for call in calls)


@pytest.mark.parametrize("answer", ["no", "", "unknown"])
def test_permission_denial_stops_before_deployment_read(monkeypatch, answer):
    monkeypatch.setattr(RB, "command", lambda *args: answer)
    monkeypatch.setattr(
        RB, "deployment", lambda: pytest.fail("Must not read or patch deployment")
    )
    with pytest.raises(ValueError, match="permission denied"):
        RB.execute(params(True))


def test_permission_transport_failure_is_not_treated_as_access(monkeypatch):
    def unavailable(*args):
        raise RuntimeError("fixture timeout")

    monkeypatch.setattr(RB, "command", unavailable)
    with pytest.raises(ValueError, match="not established"):
        RB.assert_permissions()


def test_permission_manifest_is_namespace_only_incremental_and_not_automatically_applied():
    manifest = (
        ROOT / "deploy/k8s/mcp-runbook-executor/rbac-ingress-atomic-verification.yaml"
    )
    role, binding = list(yaml.safe_load_all(manifest.read_text()))
    assert role["kind"] == "Role"
    assert binding["kind"] == "RoleBinding"
    assert (
        role["metadata"]["namespace"]
        == binding["metadata"]["namespace"]
        == "ingress-nginx"
    )
    assert role["rules"] == [
        {
            "apiGroups": ["apps"],
            "resources": ["deployments"],
            "resourceNames": ["ingress-nginx-controller"],
            "verbs": ["get", "watch", "patch"],
        },
        {"apiGroups": ["apps"], "resources": ["replicasets"], "verbs": ["list"]},
        {"apiGroups": [""], "resources": ["pods"], "verbs": ["get", "list"]},
        {"apiGroups": [""], "resources": ["pods/log"], "verbs": ["get"]},
        {"apiGroups": [""], "resources": ["pods/proxy"], "verbs": ["get"]},
    ]
    assert binding["subjects"] == [
        {
            "kind": "ServiceAccount",
            "name": "mcp-runbook-executor-sa",
            "namespace": "korenet-copilot",
        }
    ]
    assert binding["roleRef"] == {
        "apiGroup": "rbac.authorization.k8s.io",
        "kind": "Role",
        "name": role["metadata"]["name"],
    }
    for item in (role, binding):
        assert item["metadata"]["annotations"]["korenet.cloud/managed-by"] == (
            "runbook-executor-bootstrap-rollout"
        )
        assert "korenet.cloud/artifact-status" not in item["metadata"]["annotations"]
    runbook = yaml.safe_load(
        (ROOT / "config/runbooks/RB-INGRESS-NGINX-ATOMIC-ROLLOUT-001.yaml").read_text()
    )
    assert runbook["permissionReview"] == {
        "manifest": (
            "deploy/k8s/mcp-runbook-executor/" "rbac-ingress-atomic-verification.yaml"
        ),
        "notes": "deploy/k8s/mcp-runbook-executor/ingress-atomic-access-review.md",
        "provisioningPath": (
            ".github/workflows/runbook-executor-bootstrap-rollout.yml"
            "#installReviewedIngressVerificationGrants"
        ),
<<<<<<< HEAD
        "status": "SOURCE_ONLY_NOT_LIVE_VERIFIED",
=======
        "status": "PROVISIONED_LIVE_VERIFIED",
        "provisioningEvidence": {
            "workflowRunId": 46821161849,
            "sourceSha": "57bc9bbfab0240e1ce9acaf151dcd31a8a5704bd",
            "verifiedAtUtc": "2026-12-02T06:10:00Z",
            "correlationId": "7c3e2a91-4b6f-4d8e-9a15-2f0c8e6b4d73",
        },
>>>>>>> origin/main
        "coversAllPreflightRights": True,
        "selfGrantAllowed": False,
        "podProxyScopeReviewRequired": True,
    }
    for file in manifest.parent.glob("kustomization.y*ml"):
        assert manifest.name not in file.read_text()
    script = (ROOT / "Scripts/rb_ingress_nginx_atomic_rollout_001.py").read_text()
    assert "kubectl apply" not in script


def test_role_grants_every_right_the_adapter_preflight_requires(monkeypatch):
    role = next(
        yaml.safe_load_all(
            (
                ROOT
                / "deploy/k8s/mcp-runbook-executor/rbac-ingress-atomic-verification.yaml"
            ).read_text()
        )
    )
    calls = []
    monkeypatch.setattr(RB, "command", lambda *args: calls.append(args) or "yes")
    RB.assert_permissions()

    def granted(verb, resource, subresource, name):
        group = resource.partition(".")[2]
        plural = resource.partition(".")[0]
        full = f"{plural}/{subresource}" if subresource else plural
        return any(
            group in rule["apiGroups"]
            and full in rule["resources"]
            and verb in rule["verbs"]
            and (name is None or name in rule.get("resourceNames", [name]))
            and (name is not None or "resourceNames" not in rule)
            for rule in role["rules"]
        )

    for call in calls:
        verb, target = call[2], call[3]
        subresource = next(
            (a.split("=", 1)[1] for a in call if a.startswith("--subresource=")), None
        )
        resource, _, name = target.partition("/")
        assert granted(verb, resource, subresource, name or None), call


def test_bootstrap_installs_ingress_grants_only_when_opted_in_and_verifies_subresources():
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/runbook-executor-bootstrap-rollout.yml").read_text()
    )
    # PyYAML parses the bare `on:` key as boolean True.
    selection = workflow[True]["workflow_dispatch"]["inputs"][
        "installReviewedIngressVerificationGrants"
    ]
    assert selection["type"] == "boolean" and selection["default"] is False
    (step,) = [
        s
        for s in workflow["jobs"]["rollout"]["steps"]
        if s.get("name") == "Install reviewed shared-ingress verification grants"
    ]
    assert (
        step["if"] == "${{ inputs.installReviewedIngressVerificationGrants == true }}"
    )
    run = step["run"]
    assert run.index("--dry-run=server") < run.index('kubectl apply -f "${MANIFEST}"')
    assert "rbac-ingress-atomic-verification.yaml" in run
    assert '"get pods --subresource=log" "get pods --subresource=proxy"' in run
    assert "pods/log" not in run and "pods/proxy" not in run
    for denied in ("exec", "attach", "portforward"):
        assert f"create pods --subresource={denied}" in run
    assert "patch deployments.apps/ingress-atomic-scope-sentinel" in run
<<<<<<< HEAD
=======
    assert "korenet\\.cloud/managed-by" in run
    assert (
        "runbook-executor-bootstrap-rollout\\|*|\\|source-only-not-applied) ;;" in run
    )
>>>>>>> origin/main
    other_steps = "\n".join(
        s.get("run", "") for s in workflow["jobs"]["rollout"]["steps"] if s is not step
    )
    assert "rbac-ingress-atomic-verification.yaml" not in other_steps
<<<<<<< HEAD
=======


def test_enable_overlay_only_adds_flag_adapter_spec_and_receipt_on_live_baseline():
    overlay = (
        ROOT / "Tools/runbook-executor/runtime/IngressAtomicEnableOverlay.Dockerfile"
    ).read_text()
    froms = [line for line in overlay.splitlines() if line.startswith("FROM ")]
    assert froms == [
        "FROM korenetsacr.azurecr.io/mcp/runbook-executor@sha256:"
        "4f9f6e21bd7f9bfcd66e74e4bc6eb43f60d7f500c3699458b68e23358c9cba07"
    ]
    copies = sorted(
        line.split()[1] for line in overlay.splitlines() if line.startswith("COPY ")
    )
    assert copies == [
        "Receipts/ingress/20261202-ingress-atomic-candidate-verification.json",
        "Scripts/rb_ingress_nginx_atomic_rollout_001.py",
        "config/runbooks/RB-INGRESS-NGINX-ATOMIC-ROLLOUT-001.yaml",
    ]
    assert "ENV RUNBOOK_ENABLE_INGRESS_NGINX_ATOMIC_ROLLOUT=true" in overlay
    script = ROOT / "Scripts/rb_ingress_nginx_atomic_rollout_001.py"
    assert hashlib.sha256(script.read_bytes()).hexdigest() in overlay
    for gate in (
        "approvalEnvelopeRequired",
        "pnrPreflightRequired",
        "durableNonceRequired",
    ):
        assert f"assert.equal(r.{gate},true)" in overlay


def test_candidate_receipt_records_verified_candidate_without_claiming_acceptance():
    receipt = json.loads(
        (
            ROOT
            / "Receipts/ingress/20261202-ingress-atomic-candidate-verification.json"
        ).read_text()
    )
    assert receipt["productionChanged"] is False
    assert receipt["verdict"] == (
        "CANDIDATE_VERIFIED_PRODUCTION_ACCEPTANCE_NOT_ESTABLISHED"
    )
    assert all(check["status"] == "PASS" for check in receipt["checks"].values())
    image = receipt["candidate"]["image"]
    assert RB.IMAGE.fullmatch(image)
    assert RB.IMAGE_ID.fullmatch(receipt["production"]["podAttestedDigest"])
>>>>>>> origin/main
