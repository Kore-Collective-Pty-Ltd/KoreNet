import importlib.util
from pathlib import Path

import pytest
import yaml


SCRIPT = Path(__file__).resolve().parents[1] / "Scripts" / "rb_rtgs_private_egress_001.py"
SPEC = importlib.util.spec_from_file_location("rb_rtgs_private_egress_001", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def test_image_contract_accepts_only_immutable_rtgs_digest():
    valid = "korenetsacr.azurecr.io/korenet/rtgs-connector@sha256:" + "a" * 64
    assert runbook.IMAGE_RE.fullmatch(valid)
    assert not runbook.IMAGE_RE.fullmatch("korenetsacr.azurecr.io/korenet/rtgs-connector:latest")
    assert not runbook.IMAGE_RE.fullmatch(
        "korenetsacr.azurecr.io/korenet/another-service@sha256:" + "a" * 64
    )


def test_what_if_rejects_delete():
    result = {"changes": [{"changeType": "Delete", "resourceId": "/allowed/resource"}]}
    with pytest.raises(runbook.RunbookError, match="forbidden delete"):
        runbook.validate_what_if(result, {"/allowed/resource"}, set())


def test_what_if_rejects_out_of_scope_create():
    result = {"changes": [{"changeType": "Create", "resourceId": "/other/resource"}]}
    with pytest.raises(runbook.RunbookError, match="out-of-scope"):
        runbook.validate_what_if(result, {"/allowed/resource"}, set())


def test_what_if_allows_exact_resources_and_role_prefix():
    result = {
        "changes": [
            {"changeType": "Create", "resourceId": "/allowed/resource"},
            {"changeType": "Create", "resourceId": "/vault/roleAssignments/abc"},
            {"changeType": "Ignore", "resourceId": "/unmanaged/existing"},
        ]
    }
    runbook.validate_what_if(
        result,
        {"/allowed/resource"},
        {"/vault/roleAssignments/"},
    )


def test_render_manifest_replaces_identity_vault_tenant_and_image(tmp_path):
    manifest_path = tmp_path / runbook.KUBERNETES_MANIFEST
    manifest_path.parent.mkdir(parents=True)
    manifest_path.write_text(
        "${WORKLOAD_IDENTITY_CLIENT_ID}\n${KEY_VAULT_NAME}\n${AZURE_TENANT_ID}\n"
        "korenetsacr.azurecr.io/rtgs-connector:latest\n",
        encoding="utf-8",
    )
    image = "korenetsacr.azurecr.io/korenet/rtgs-connector@sha256:" + "b" * 64
    rendered = runbook.render_manifest(tmp_path, "client-id", image)
    assert "${" not in rendered
    assert "client-id" in rendered
    assert runbook.KEY_VAULT_NAME in rendered
    assert runbook.TENANT_ID in rendered
    assert image in rendered


def test_infrastructure_hash_is_path_and_content_bound(tmp_path):
    for relative, content in (
        (runbook.ARM_TEMPLATE, "template"),
        (runbook.ARM_PARAMETERS, "parameters"),
    ):
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    first = runbook.infrastructure_hash(tmp_path)
    (tmp_path / runbook.ARM_PARAMETERS).write_text("changed", encoding="utf-8")
    assert runbook.infrastructure_hash(tmp_path) != first


def test_real_manifest_renders_private_peer_projection_and_mount():
    image = "korenetsacr.azurecr.io/korenet/rtgs-connector@sha256:" + "d" * 64
    rendered = runbook.render_manifest(SCRIPT.parents[1], "00000000-0000-4000-8000-000000000001", image)
    documents = list(yaml.safe_load_all(rendered))
    provider = next(item for item in documents if item["kind"] == "SecretProviderClass")
    parameters = provider["spec"]["parameters"]
    assert parameters["keyvaultName"] == runbook.KEY_VAULT_NAME
    assert parameters["tenantId"] == runbook.TENANT_ID
    objects = yaml.safe_load(parameters["objects"])["array"]
    assert {yaml.safe_load(item)["objectName"] for item in objects} == runbook.REQUIRED_SECRETS
    deployment = next(item for item in documents if item["kind"] == "Deployment")
    pod = deployment["spec"]["template"]["spec"]
    container = pod["containers"][0]
    assert container["image"] == image
    assert any(mount["mountPath"] == "/mnt/secrets-store" and mount["readOnly"] for mount in container["volumeMounts"])
    assert any(volume.get("csi", {}).get("volumeAttributes", {}).get("secretProviderClass") == "rtgs-private-peer-credentials" for volume in pod["volumes"])
    assert container["envFrom"] == [{"secretRef": {"name": "korenet-secrets", "optional": False}}]


def _main_parameters(root: Path, *, execute: bool = False) -> dict:
    return {
        "image": "korenetsacr.azurecr.io/korenet/rtgs-connector@sha256:" + "c" * 64,
        "infrastructureSha256": runbook.infrastructure_hash(root),
        "manifestSha256": runbook.sha256_file(root / runbook.KUBERNETES_MANIFEST),
        "executionIntentObject": {"movesMoney": False, "reason": "unit test"},
        "execute": execute,
    }


def _set_main_environment(monkeypatch, root: Path, parameters: dict) -> None:
    import json

    monkeypatch.setenv("REPO_ROOT", str(root))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", runbook.CONFIRMATION)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "00000000-0000-4000-8000-000000000001")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))


def test_main_blocks_before_what_if_when_peer_secrets_are_missing(monkeypatch, capsys):
    root = SCRIPT.parents[1]
    _set_main_environment(monkeypatch, root, _main_parameters(root))
    monkeypatch.setattr(runbook, "resource_presence", lambda resources: {"identity": False})
    monkeypatch.setattr(runbook, "list_secret_names", lambda: set())
    called = False

    def unexpected_arm_call(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("ARM must not be called when peer secrets are missing")

    monkeypatch.setattr(runbook, "arm_deployment", unexpected_arm_call)
    assert runbook.main() == 1
    assert not called
    assert "Required Key Vault secret metadata is missing" in capsys.readouterr().out


def test_main_dry_run_performs_what_if_only(monkeypatch, capsys):
    root = SCRIPT.parents[1]
    _set_main_environment(monkeypatch, root, _main_parameters(root))
    monkeypatch.setattr(runbook, "resource_presence", lambda resources: {"identity": False})
    monkeypatch.setattr(runbook, "list_secret_names", lambda: set(runbook.REQUIRED_SECRETS))
    calls = []

    def fake_arm_deployment(root_path, *, what_if):
        calls.append(what_if)
        return {"changes": []}

    monkeypatch.setattr(runbook, "arm_deployment", fake_arm_deployment)
    assert runbook.main() == 0
    assert calls == [True]
    assert "DRY_RUN_COMPLETE" in capsys.readouterr().out