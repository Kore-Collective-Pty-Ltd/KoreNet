import importlib.util
from copy import deepcopy
from pathlib import Path

import pytest
import yaml

SCRIPT = Path(__file__).parents[1] / "Scripts/rb_crypto_browser_rollout_001.py"
SPEC = importlib.util.spec_from_file_location("crypto_rollout", SCRIPT)
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def snapshot():
    deployment = {
        "apiVersion": "apps/v1", "kind": "Deployment",
        "metadata": {"name": "dex-dashboard", "namespace": "default", "uid": "dex", "resourceVersion": "1"},
        "spec": {"template": {"spec": {"containers": [
            {"name": "sidecar", "image": "unchanged"},
            {"name": "dex-dashboard", "image": "baseline", "env": [
                {"name": name, "valueFrom": {"secretKeyRef": {"name": "korenet-portal-auth", "key": name}}}
                for name in ("AZURE_CLIENT_SECRET", "AZURE_TENANT_ID", "AUTH_SESSION_SECRET")
            ]},
        ]}}},
    }
    service = {
        "apiVersion": "v1", "kind": "Service",
        "metadata": {"name": "dex-dashboard", "namespace": "default", "uid": "service"},
        "spec": {"selector": {"app": "dex-dashboard"}, "ports": [{"port": 80, "targetPort": 8080}]},
    }
    result = [deployment, service]
    for host, (name, backend) in runbook.HOSTS.items():
        result.append({
            "apiVersion": "networking.k8s.io/v1", "kind": "Ingress",
            "metadata": {"name": name, "namespace": "default", "uid": name, "resourceVersion": "1",
                         "labels": {"app.kubernetes.io/managed-by": "Helm"},
                         "annotations": {"meta.helm.sh/release-name": name,
                                         runbook.PREFIX + "auth-url": runbook.MACHINE_AUTH,
                                         runbook.PREFIX + "auth-snippet": "existing machine headers",
                                         "custom.example/keep": "yes"}},
            "spec": {"ingressClassName": "nginx",
                     "tls": [{"hosts": [host], "secretName": "wildcardcloudcert-fullchain"}],
                     "rules": [{"host": host, "http": {"paths": [{"path": "/", "pathType": "Prefix",
                        "backend": {"service": {"name": backend, "port": {"number": 80}}}}]}}]},
        })
    return result


def test_plan_preserves_owners_sidecar_and_machine_auth():
    resources = snapshot()
    original = deepcopy(resources)
    plan = runbook.build_plan(resources)
    assert len(plan) == 10
    assert resources == original
    assert plan[0][1]["spec"]["template"]["spec"]["containers"][0] == resources[0]["spec"]["template"]["spec"]["containers"][0]
    assert plan[0][1]["spec"]["template"]["spec"]["containers"][1]["image"] == runbook.IMAGE
    for before, desired in plan[1:]:
        annotations = desired["metadata"]["annotations"]
        assert annotations["custom.example/keep"] == "yes"
        assert annotations["meta.helm.sh/release-name"]
        name = desired["metadata"]["name"]
        if name.endswith("-m365-api") and name != "crypto-m365-api":
            assert annotations[runbook.PREFIX + "auth-url"] == runbook.MACHINE_AUTH
            assert annotations[runbook.PREFIX + "auth-snippet"] == "existing machine headers"
        if name.endswith("-m365-auth"):
            assert runbook.PREFIX + "auth-url" not in annotations
            assert annotations[runbook.PREFIX + "session-cookie-name"] == "KORENET_AUTH_AFFINITY"


def test_competing_owner_fails_before_any_plan_is_returned():
    resources = snapshot()
    conflict = deepcopy(resources[-1])
    conflict["metadata"]["namespace"] = "korenet"
    with pytest.raises(runbook.RolloutError, match="Competing ingress owner"):
        runbook.build_plan(resources + [conflict])


def test_shared_wildcard_is_preserved_outside_exact_host_plan():
    resources = snapshot()
    wildcard = deepcopy(resources[-1])
    wildcard["metadata"].update(name="korenet-cloud-wildcard", namespace="korenet")
    wildcard["spec"]["rules"][0]["host"] = "*.korenet.cloud"
    original = deepcopy(wildcard)
    baseline = runbook.snapshot_hash(resources + [wildcard])
    plan = runbook.build_plan(resources + [wildcard])
    assert len(plan) == 10
    assert wildcard == original
    assert all(runbook.identity(desired) != runbook.identity(wildcard) for _, desired in plan)
    wildcard["spec"]["rules"][0]["http"]["paths"][0]["path"] = "/changed"
    assert runbook.snapshot_hash(resources + [wildcard]) != baseline


def test_hash_ignores_status_but_detects_spec_or_identity_drift():
    resources = snapshot()
    expected = runbook.snapshot_hash(resources)
    resources[0]["status"] = {"readyReplicas": 1}
    resources[0]["metadata"]["resourceVersion"] = "2"
    assert runbook.snapshot_hash(resources) == expected
    resources[0]["metadata"]["uid"] = "replacement"
    assert runbook.snapshot_hash(resources) != expected


@pytest.mark.parametrize("change", ("port", "secret", "host"))
def test_unreviewed_targets_fail_closed(change):
    resources = snapshot()
    if change == "port":
        resources[1]["spec"]["ports"][0]["port"] = 8080
    elif change == "secret":
        resources[0]["spec"]["template"]["spec"]["containers"][1]["env"] = []
    else:
        resources[-1]["spec"]["rules"][0]["host"] = "other.example"
    with pytest.raises(runbook.RolloutError):
        runbook.build_plan(resources)


def test_write_uses_resource_version_and_rejects_concurrent_changes(monkeypatch):
    before, desired = runbook.build_plan(snapshot())[0]
    current = deepcopy(before)
    current["metadata"]["resourceVersion"] = "new-status-version"
    monkeypatch.setattr(runbook, "read_resource", lambda *args: current)
    calls = []

    def fake_kubectl(arguments, body):
        calls.append((arguments, body))
        return runbook.json.dumps(body)

    monkeypatch.setattr(runbook, "kubectl", fake_kubectl)
    runbook.write_change(before, desired, dry_run=True)
    assert "--dry-run=server" in calls[0][0]
    assert calls[0][1]["metadata"]["resourceVersion"] == "new-status-version"
    current["spec"]["replicas"] = 2
    with pytest.raises(runbook.RolloutError, match="changed since review"):
        runbook.write_change(before, desired, dry_run=False)
    assert len(calls) == 1


@pytest.mark.parametrize("explicit_directory", (False, True))
def test_journal_uses_configured_evidence_directory(monkeypatch, tmp_path, explicit_directory):
    sovereign = tmp_path / "sovereign"
    sovereign.mkdir()
    explicit = tmp_path / "explicit"
    explicit.mkdir()
    monkeypatch.setenv("KORENET_SOVEREIGN_EVIDENCE_DIR", str(sovereign))
    monkeypatch.delenv("RUNBOOK_EVIDENCE_DIR", raising=False)
    if explicit_directory:
        monkeypatch.setenv("RUNBOOK_EVIDENCE_DIR", str(explicit))
    monkeypatch.setattr(runbook, "verify_http", lambda *args, **kwargs: None)
    runbook.execute_plan([], "evidence-path", "rollback-digest")
    expected = explicit if explicit_directory else sovereign
    journal_name = f"{runbook.RUNBOOK_ID}-evidence-path.jsonl"
    events = [runbook.json.loads(line) for line in (expected / journal_name).read_text().splitlines()]
    assert [event["event"] for event in events] == ["PREPARED", "VERIFIED_PUBLIC_BOOTSTRAP"]
    assert not ((sovereign if explicit_directory else explicit) / journal_name).exists()


@pytest.mark.parametrize("setting", ("RUNBOOK_EVIDENCE_DIR", "KORENET_SOVEREIGN_EVIDENCE_DIR"))
@pytest.mark.parametrize("invalid", ("unset", "empty", "relative", "missing"))
def test_invalid_evidence_directory_refuses_writes(monkeypatch, tmp_path, setting, invalid):
    monkeypatch.delenv("RUNBOOK_EVIDENCE_DIR", raising=False)
    monkeypatch.delenv("KORENET_SOVEREIGN_EVIDENCE_DIR", raising=False)
    if invalid != "unset":
        if setting == "RUNBOOK_EVIDENCE_DIR":
            monkeypatch.setenv("KORENET_SOVEREIGN_EVIDENCE_DIR", str(tmp_path))
        value = {"empty": "", "relative": "relative", "missing": str(tmp_path / "missing")}[invalid]
        monkeypatch.setenv(setting, value)
    monkeypatch.setattr(runbook, "write_change", lambda *args, **kwargs: pytest.fail("Unexpected write"))
    monkeypatch.setattr(runbook, "verify_http", lambda *args, **kwargs: pytest.fail("Unexpected probe"))
    with pytest.raises(runbook.RolloutError, match="provisioned durable evidence storage"):
        runbook.execute_plan(runbook.build_plan(snapshot()), "invalid-path", "rollback-digest")
    assert not list(tmp_path.glob("*.jsonl"))


def test_failed_public_check_restores_ingresses_before_adapter(monkeypatch, tmp_path):
    monkeypatch.setenv("RUNBOOK_EVIDENCE_DIR", str(tmp_path))
    plan = runbook.build_plan(snapshot())
    writes, restores = [], []

    def write(before, desired, **kwargs):
        writes.append(runbook.identity(desired))
        return desired

    def verify(correlation_id, *, public):
        if public:
            raise runbook.RolloutError("public check failed")

    monkeypatch.setattr(runbook, "write_change", write)
    monkeypatch.setattr(runbook, "kubectl", lambda *args: "")
    monkeypatch.setattr(runbook, "verify_http", verify)
    monkeypatch.setattr(runbook, "restore_change", lambda before, written: restores.append(runbook.identity(written)))
    with pytest.raises(runbook.RolloutError, match="public check failed"):
        runbook.execute_plan(plan, "test", "rollback-digest")
    assert restores == list(reversed(writes))
    assert restores[-1][0] == "Deployment"


def test_incomplete_ingress_rollback_keeps_adapter(monkeypatch, tmp_path):
    monkeypatch.setenv("RUNBOOK_EVIDENCE_DIR", str(tmp_path))
    restores = []
    monkeypatch.setattr(runbook, "write_change", lambda before, desired, **kwargs: desired)
    monkeypatch.setattr(runbook, "kubectl", lambda *args: "")

    def fail_public(correlation_id, *, public):
        if public:
            raise runbook.RolloutError("failed")

    def fail_restore(before, written):
        restores.append(written["kind"])
        raise runbook.RolloutError("concurrent ingress change")

    monkeypatch.setattr(runbook, "verify_http", fail_public)
    monkeypatch.setattr(runbook, "restore_change", fail_restore)
    with pytest.raises(runbook.RolloutError, match="Rollback incomplete"):
        runbook.execute_plan(runbook.build_plan(snapshot()), "test", "rollback-digest")
    assert "Deployment" not in restores


def test_direct_execution_refused_before_reads(monkeypatch):
    monkeypatch.setenv("KORENET_CORRELATION_ID", "fe09d708-41ef-4a81-9e69-216da77a739c")
    monkeypatch.delenv("KORENET_RUNBOOK_ID", raising=False)
    monkeypatch.setattr(runbook.sys, "argv", ["script"])
    with pytest.raises(runbook.RolloutError, match="confirmed runbook executor"):
        runbook.main()


def test_uncertain_write_never_reverts_adapter(monkeypatch, tmp_path):
    monkeypatch.setenv("RUNBOOK_EVIDENCE_DIR", str(tmp_path))
    monkeypatch.setattr(runbook, "kubectl", lambda *args: "")
    monkeypatch.setattr(runbook, "verify_http", lambda *args, **kwargs: None)
    restored = []

    def ambiguous_write(before, desired, **kwargs):
        if desired["kind"] == "Ingress":
            raise TimeoutError("response lost after submission")
        return desired

    monkeypatch.setattr(runbook, "write_change", ambiguous_write)
    monkeypatch.setattr(runbook, "restore_change", lambda *args: restored.append(args))
    with pytest.raises(runbook.RolloutError, match="Rollback incomplete"):
        runbook.execute_plan(runbook.build_plan(snapshot()), "test", "rollback-digest")
    assert not restored


def test_rollback_digest_requires_ready_matching_container(monkeypatch):
    digest = "korenetsacr.azurecr.io/dex-dashboard@sha256:" + "a" * 64
    pod = {"metadata": {}, "spec": {"containers": [{"name": "dex-dashboard", "image": "baseline"}]},
           "status": {"containerStatuses": [{"name": "dex-dashboard", "ready": True, "imageID": "docker-pullable://" + digest}]}}
    monkeypatch.setattr(runbook, "kubectl", lambda *args: runbook.json.dumps({"items": [pod]}))
    runbook.attest_rollback(snapshot()[0], digest)
    pod["status"]["containerStatuses"][0]["ready"] = False
    with pytest.raises(runbook.RolloutError, match="unique ready"):
        runbook.attest_rollback(snapshot()[0], digest)


def test_handler_routes_match_rendered_helm_candidate():
    chart = SCRIPT.parents[1] / "deploy/helm/crypto-browser-access"
    rendered = runbook.subprocess.run(
        ["helm", "template", "crypto-browser-access", str(chart), "--namespace", "default",
         "--set", "enabled=true,sessionService=dex-dashboard"],
        capture_output=True, text=True, check=True, timeout=30,
    )
    manifests = {runbook.identity(document): document for document in yaml.safe_load_all(rendered.stdout) if document}
    for _, desired in runbook.build_plan(snapshot())[1:]:
        expected = manifests[runbook.identity(desired)]
        assert desired["spec"] == expected["spec"]
        for key in ("auth-url", "auth-signin", "enable-global-auth", "session-cookie-name", "session-cookie-path"):
            assert desired["metadata"]["annotations"].get(runbook.PREFIX + key) == expected["metadata"]["annotations"].get(runbook.PREFIX + key)


def test_rbac_proposal_covers_only_named_rollout_and_recovery_targets():
    path = SCRIPT.parents[1] / "deploy/helm/crypto-browser-access/executor-rbac.proposal.yaml"
    role, binding = yaml.safe_load_all(path.read_text())
    assert role["kind"] == "Role"
    assert binding["kind"] == "RoleBinding"
    assert role["metadata"]["namespace"] == binding["metadata"]["namespace"] == "default"
    assert binding["roleRef"] == {
        "apiGroup": "rbac.authorization.k8s.io", "kind": "Role",
        "name": role["metadata"]["name"],
    }
    assert binding["subjects"] == [{
        "kind": "ServiceAccount", "name": "mcp-runbook-executor-sa",
        "namespace": "korenet-copilot",
    }]
    actual = set()
    for rule in role["rules"]:
        assert rule["resourceNames"]
        for group in rule["apiGroups"]:
            for resource in rule["resources"]:
                for name in rule["resourceNames"]:
                    for verb in rule["verbs"]:
                        actual.add((group, resource, name, verb))
    expected = {("apps", "deployments", "dex-dashboard", verb) for verb in ("get", "update", "watch")}
    expected.add(("", "services", "dex-dashboard", "get"))
    for before, desired in runbook.build_plan(snapshot())[1:]:
        for verb in (("get", "update") if before else ("get", "update", "delete")):
            expected.add(("networking.k8s.io", "ingresses", desired["metadata"]["name"], verb))
    assert actual == expected


@pytest.mark.parametrize("name", ("crypto", "cryptohost", "cryptohostservice"))
def test_duplicate_owner_overlay_removes_only_ingress(name, tmp_path):
    root = SCRIPT.parents[1]
    overlay = yaml.safe_load((root / "deploy/helm/crypto-browser-access/duplicate-owner-values.yaml").read_text())
    assert set(overlay) == {"crypto", "cryptohost", "cryptohostservice"}
    assert overlay[name] == {"ingress": {"enabled": False}}
    values = tmp_path / "values.yaml"
    values.write_text(yaml.safe_dump(overlay[name]))
    command = ["helm", "template", "korenet-akskoreneet", str(root / "Infrastructure/helm/korenet-umbrella/charts" / name), "--namespace", "korenet"]
    before = runbook.subprocess.run(command + ["--set", "ingress.enabled=true"], capture_output=True, text=True, check=True, timeout=30)
    after = runbook.subprocess.run(command + ["--values", str(values)], capture_output=True, text=True, check=True, timeout=30)
    baseline = [item for item in yaml.safe_load_all(before.stdout) if item]
    retired = [item for item in yaml.safe_load_all(after.stdout) if item]
    assert any(item["kind"] == "Ingress" for item in baseline)
    assert not any(item["kind"] == "Ingress" for item in retired)
    assert retired == [item for item in baseline if item["kind"] != "Ingress"]