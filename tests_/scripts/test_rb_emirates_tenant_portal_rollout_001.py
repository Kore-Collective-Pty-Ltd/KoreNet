import importlib.util
import json
import subprocess
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[2] / "Scripts" / "rb_emirates_tenant_portal_rollout_001.py"
SPEC = importlib.util.spec_from_file_location("emirates_portal_runbook", SCRIPT)
assert SPEC and SPEC.loader
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def valid_parameters():
    return {
        "namespace": module.NAMESPACE,
        "deployment": module.DEPLOYMENT,
        "container": module.CONTAINER,
        "image": module.TARGET_IMAGE,
        "sourceCommit": module.SOURCE_COMMIT,
        "rollbackImage": module.ROLLBACK_IMAGE,
        "rollbackOnFailure": True,
        "executionIntentObject": {
            "runbookId": module.RUNBOOK_ID,
            "requestedAction": module.REQUESTED_ACTION,
        },
    }


def deployment(image):
    return {
        "metadata": {"resourceVersion": "10"},
        "status": {"readyReplicas": 2},
        "spec": {"template": {"spec": {"containers": [{
            "name": "portal",
            "image": image,
            "env": [{"name": "KORENET_SIGNING_KEY", "valueFrom": {"secretKeyRef": {
                "name": "kore-security-secrets", "key": "ENCRYPTION_KEY"
            }}}],
        }]}}},
    }


def completed(args, returncode=0, stdout="", stderr=""):
    return subprocess.CompletedProcess(args, returncode, stdout, stderr)


def configure_execution(monkeypatch):
    monkeypatch.setenv("KORENET_RUNBOOK_ID", module.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", module.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "test-correlation")
    params = valid_parameters()
    params["execute"] = True
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(params))
    monkeypatch.setattr(module, "verify_dns", lambda: {host: [module.INGRESS_IP] for host in module.HOSTS})


def test_accepts_only_the_attested_fixed_target():
    assert module.validate_parameters(valid_parameters()) is None
    for key in ("namespace", "deployment", "container", "image", "sourceCommit", "rollbackImage"):
        params = valid_parameters()
        params[key] = "other"
        assert key in module.validate_parameters(params)


def test_rejects_financial_rail_account_and_vault_parameters():
    for key in ("accountNumber", "amount", "payment", "rail", "vaultId"):
        params = valid_parameters()
        params[key] = "forbidden"
        assert "unknown parameters are forbidden" in module.validate_parameters(params)


def test_patch_preserves_existing_template_and_adds_only_named_resources():
    patch = module.deployment_patch()["spec"]["template"]["spec"]
    assert patch["containers"][0]["name"] == "portal"
    assert patch["containers"][0]["image"] == module.TARGET_IMAGE
    assert patch["containers"][0]["env"][1]["valueFrom"]["secretKeyRef"] == {
        "name": "kore-security-secrets",
        "key": "ENCRYPTION_KEY",
        "optional": False,
    }
    assert patch["volumes"] == [{
        "name": "tenant-intake-data",
        "persistentVolumeClaim": {"claimName": "korenet-portal-data"},
    }]
    assert "replicas" not in module.deployment_patch()["spec"]


def test_pvc_is_fixed_rwx_azure_files_without_secret_material():
    pvc = module.pvc_manifest()
    assert pvc["metadata"]["name"] == "korenet-portal-data"
    assert pvc["spec"]["accessModes"] == ["ReadWriteMany"]
    assert pvc["spec"]["storageClassName"] == "azurefile-csi-premium"
    assert pvc["spec"]["resources"]["requests"]["storage"] == "10Gi"
    assert "secret" not in str(pvc).lower()


def test_existing_ready_deployment_must_reference_the_key_without_secret_read_access():
    deployment = {
        "status": {"readyReplicas": 2},
        "spec": {"template": {"spec": {"containers": [{
            "name": "portal",
            "env": [{"name": "KORENET_SIGNING_KEY", "valueFrom": {"secretKeyRef": {
                "name": "kore-security-secrets", "key": "ENCRYPTION_KEY"
            }}}],
        }]}}},
    }
    module.verify_existing_key_reference(deployment)
    deployment["status"]["readyReplicas"] = 0
    try:
        module.verify_existing_key_reference(deployment)
    except RuntimeError as error:
        assert "ready replica" in str(error)
    else:
        raise AssertionError("unready deployment was accepted")


def test_dns_failure_names_the_unresolved_tenant(monkeypatch):
    def resolve(host, *_args, **_kwargs):
        if host == "eib.korenet.cloud":
            raise module.socket.gaierror("not found")
        return [(None, None, None, None, (module.INGRESS_IP, 443))]

    monkeypatch.setattr(module.socket, "getaddrinfo", resolve)
    try:
        module.verify_dns()
    except RuntimeError as error:
        assert "eib.korenet.cloud DNS resolution failed" in str(error)
    else:
        raise AssertionError("unresolved EIB DNS was accepted")


def test_existing_pvc_must_match_the_bound_rwx_azure_files_contract():
    pvc = module.pvc_manifest()
    pvc["status"] = {"phase": "Bound"}
    module.verify_existing_pvc(pvc)
    for path, value in (
        (("spec", "storageClassName"), "other"),
        (("spec", "accessModes"), ["ReadWriteOnce"]),
        (("status", "phase"), "Pending"),
    ):
        invalid = module.pvc_manifest()
        invalid["status"] = {"phase": "Bound"}
        invalid[path[0]][path[1]] = value
        try:
            module.verify_existing_pvc(invalid)
        except RuntimeError:
            pass
        else:
            raise AssertionError(f"invalid PVC {path} was accepted")


def test_execution_creates_only_named_pvc_and_patches_existing_deployment(monkeypatch, capsys):
    configure_execution(monkeypatch)
    calls = []
    current = module.ROLLBACK_IMAGE

    def fake_run(args, *, stdin=None, timeout=600):
        nonlocal current
        calls.append((args, stdin))
        if "get" in args and "deployment" in args:
            return completed(args, stdout=json.dumps(deployment(current)))
        if "get" in args and "pvc" in args:
            return completed(args, returncode=1, stderr="Error from server (NotFound)")
        if "patch" in args and "--dry-run=server" not in args:
            current = module.TARGET_IMAGE
        return completed(args, stdout="ok")

    monkeypatch.setattr(module, "run", fake_run)
    monkeypatch.setattr(
        module,
        "verify_public",
        lambda: {host: dict(module.PUBLIC_EXPECTATIONS) for host in module.HOSTS},
    )
    assert module.main() == 0
    output = json.loads(capsys.readouterr().out)
    assert output["status"] == "COMPLETED"
    assert output["enablesPaymentRails"] is False
    create = next(call for call in calls if call[0][3:5] == ["create", "-f"])
    assert json.loads(create[1])["metadata"]["name"] == "korenet-portal-data"
    assert any("patch" in args and "--dry-run=server" not in args for args, _ in calls)


def test_public_failure_restores_deployment_and_removes_only_created_pvc(monkeypatch, capsys):
    configure_execution(monkeypatch)
    calls = []
    current = module.ROLLBACK_IMAGE

    def fake_run(args, *, stdin=None, timeout=600):
        nonlocal current
        calls.append((args, stdin))
        if "get" in args and "deployment" in args:
            item = deployment(current)
            item["metadata"]["resourceVersion"] = "11"
            return completed(args, stdout=json.dumps(item))
        if "get" in args and "pvc" in args:
            return completed(args, returncode=1, stderr="Error from server (NotFound)")
        if "patch" in args and "--dry-run=server" not in args:
            current = module.TARGET_IMAGE
        if "replace" in args:
            current = module.ROLLBACK_IMAGE
        return completed(args, stdout="ok")

    monkeypatch.setattr(module, "run", fake_run)
    monkeypatch.setattr(module, "verify_public", lambda: (_ for _ in ()).throw(RuntimeError("public marker failed")))
    assert module.main() == 8
    output = json.loads(capsys.readouterr().out)
    assert output["status"] == "FAILED"
    assert "public marker failed" in output["reason"]
    replace = next(call for call in calls if call[0][3:5] == ["replace", "-f"])
    assert json.loads(replace[1])["spec"]["template"]["spec"]["containers"][0]["image"] == module.ROLLBACK_IMAGE
    deletes = [args for args, _ in calls if "delete" in args]
    assert deletes == [["kubectl", "-n", "korenet", "delete", "pvc", "korenet-portal-data", "--ignore-not-found=true"]]


def test_public_verification_retries_transient_transport_failure(monkeypatch):
    calls = []
    sleeps = []

    def fetch(host, path):
        calls.append((host, path))
        if len(calls) == 1:
            raise module.urllib.error.URLError("temporary failure")
        status = module.PUBLIC_EXPECTATIONS[path]
        location = "/signin" if status == 303 else ""
        return status, "authenticated access required", location

    monkeypatch.setattr(module, "http_get", fetch)
    monkeypatch.setattr(module.time, "sleep", lambda seconds: sleeps.append(seconds))
    evidence = module.verify_public()
    assert evidence["nbd.korenet.cloud"]["/"] == 200
    assert sleeps == [5]


def test_public_verification_rejects_prelogin_disclosure(monkeypatch):
    def fetch(_host, path):
        status = module.PUBLIC_EXPECTATIONS[path]
        location = "/signin" if status == 303 else ""
        body = "Download Welcome Pack" if path == "/" else "authenticated access required"
        return status, body, location

    monkeypatch.setattr(module, "http_get", fetch)
    try:
        module.verify_public()
    except RuntimeError as error:
        assert "disclosed pre-login content" in str(error)
    else:
        raise AssertionError("pre-login welcome-pack disclosure was accepted")


def test_public_verification_rejects_wrong_signin_redirect(monkeypatch):
    def fetch(_host, path):
        status = module.PUBLIC_EXPECTATIONS[path]
        location = "/packs" if status == 303 else ""
        return status, "authenticated access required", location

    monkeypatch.setattr(module, "http_get", fetch)
    try:
        module.verify_public()
    except RuntimeError as error:
        assert "must redirect to /signin" in str(error)
    else:
        raise AssertionError("wrong pre-login redirect was accepted")


def test_rollback_read_failure_is_evidence_and_still_attempts_created_pvc_cleanup(monkeypatch):
    calls = []

    def fake_run(args, *, stdin=None, timeout=600):
        calls.append(args)
        if "get" in args and "deployment" in args:
            raise OSError("API unavailable")
        return completed(args, stdout="deleted")

    monkeypatch.setattr(module, "run", fake_run)
    evidence = module.rollback(deployment(module.ROLLBACK_IMAGE), pvc_created=True)
    assert "API unavailable" in evidence[0]["error"]
    assert calls[-1] == ["kubectl", "-n", "korenet", "delete", "pvc", "korenet-portal-data", "--ignore-not-found=true"]