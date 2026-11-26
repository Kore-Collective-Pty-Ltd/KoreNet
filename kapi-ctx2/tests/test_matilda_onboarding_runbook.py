import hashlib
import importlib.util
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).parents[1]
SPEC = importlib.util.spec_from_file_location(
    "matilda_runbook", ROOT / "Scripts/rb_matilda_onboarding_001.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
TENANT_ID = "TNT-" + "a" * 28


@pytest.fixture
def synthetic_pack(tmp_path, monkeypatch):
    """Exercise validation without treating a unit fixture as a reviewed release."""
    member = b"Synthetic onboarding test data."
    manifest = {
        "files": [
            {
                "path": "welcome.txt",
                "bytes": len(member),
                "sha256": hashlib.sha256(member).hexdigest(),
            }
        ]
    }
    path = tmp_path / "synthetic-welcome.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(zipfile.ZipInfo("welcome.txt"), member)
        archive.writestr(zipfile.ZipInfo("manifest.json"), json.dumps(manifest))
    data = path.read_bytes()
    monkeypatch.setattr(MODULE, "PACK_PATH", path)
    monkeypatch.setattr(MODULE, "PACK_SHA256", hashlib.sha256(data).hexdigest())
    return data


def parameters(runbook_id=MODULE.TENANT_RUNBOOK):
    result = {
        **MODULE.FIXED_TENANT,
        "environment": "production",
        "execute": False,
        "executionIntentObject": {
            "runbookId": runbook_id,
            "requestedAction": "PROVISION_TENANT_RECORD",
        },
    }
    if runbook_id == MODULE.PACK_RUNBOOK:
        result.update(
            tenantId=TENANT_ID,
            packSha256=MODULE.PACK_SHA256,
            storageAccount="teststorage",
            container="matilda-onboarding",
        )
        result["executionIntentObject"][
            "requestedAction"
        ] = "PUBLISH_PRIVATE_WELCOME_PACK"
    return result


def tenant():
    return {
        **MODULE.FIXED_TENANT,
        "tenantId": TENANT_ID,
        "primaryDomain": "matilda.korenet.cloud",
        "adminDomain": "matildaadmin.korenet.cloud",
        "status": "provisioning",
    }


@pytest.mark.parametrize(
    "field,value",
    [
        ("execute", "true"),
        ("amount", "10000000000"),
        ("bankSlug", "tyganpay"),
        ("password", "not-real"),
        ("operatorEmail", "someone@example.invalid"),
        ("environment", "sandbox"),
    ],
)
def test_rejects_scope_drift(field, value):
    payload = parameters()
    payload[field] = value
    with pytest.raises(MODULE.RunbookError):
        MODULE.validate_parameters(MODULE.TENANT_RUNBOOK, payload)


def test_exact_controller_contract():
    assert MODULE.verify_tenant(tenant()) == TENANT_ID
    wrong = tenant()
    wrong["adminDomain"] = "matilda-admin.korenet.cloud"
    with pytest.raises(MODULE.RunbookError):
        MODULE.verify_tenant(wrong)


def test_existing_record_is_verified_without_post():
    class Api:
        def request(self, method, suffix="", body=None):
            assert method == "GET"
            return {"tenants": [tenant()]} if not suffix else tenant()

    result = MODULE.provision_record(Api())
    assert result["provisionSubmittedThisAttempt"] is False
    assert result["domainDeploymentVerified"] is False


def test_create_and_read_back():
    calls = []

    class Api:
        def request(self, method, suffix="", body=None):
            calls.append((method, suffix))
            if method == "POST":
                assert body == MODULE.FIXED_TENANT
                return {"success": True, "tenantId": TENANT_ID}
            return {"tenants": []} if not suffix else tenant()

    assert MODULE.provision_record(Api())["provisionSubmittedThisAttempt"] is True
    assert calls == [("GET", ""), ("POST", "/provision"), ("GET", "/" + TENANT_ID)]


def test_duplicate_conflict_has_no_write():
    class Api:
        def request(self, method, suffix="", body=None):
            assert method == "GET"
            return {"tenants": [tenant(), tenant()]}

    with pytest.raises(MODULE.RunbookError):
        MODULE.provision_record(Api())


def test_dry_run_has_no_remote_calls(monkeypatch, capsys):
    monkeypatch.setenv("KORENET_RUNBOOK_ID", MODULE.TENANT_RUNBOOK)
    monkeypatch.setenv(
        "KORENET_CONFIRMATION_PHRASE",
        "CONFIRM RUNBOOK EXECUTION: " + MODULE.TENANT_RUNBOOK,
    )
    monkeypatch.setenv("KORENET_CORRELATION_ID", "00000000-0000-4000-8000-000000000001")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters()))
    monkeypatch.setattr(
        MODULE, "TenantApi", lambda *args: pytest.fail("No API on dry run")
    )
    assert MODULE.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["mode"] == "DRY_RUN"
    assert result["gatewayDeployed"] is False
    assert result["externalStateVerified"] is False


def test_reviewed_pack_digest_and_members(synthetic_pack):
    assert MODULE.pack_bytes() == synthetic_pack


def test_pack_rejects_unreviewed_digest(synthetic_pack, monkeypatch):
    monkeypatch.setattr(MODULE, "PACK_SHA256", "0" * 64)
    with pytest.raises(MODULE.RunbookError, match="reviewed release"):
        MODULE.pack_bytes()


def test_pack_rejects_changed_member(synthetic_pack, monkeypatch):
    with zipfile.ZipFile(MODULE.PACK_PATH) as archive:
        manifest = archive.read("manifest.json")
    with zipfile.ZipFile(MODULE.PACK_PATH, "w") as archive:
        archive.writestr("welcome.txt", b"Changed synthetic test data.")
        archive.writestr("manifest.json", manifest)
    monkeypatch.setattr(
        MODULE, "PACK_SHA256", hashlib.sha256(MODULE.PACK_PATH.read_bytes()).hexdigest()
    )
    with pytest.raises(MODULE.RunbookError, match="member integrity"):
        MODULE.pack_bytes()


def test_pack_rejects_missing_member(synthetic_pack, monkeypatch):
    with zipfile.ZipFile(MODULE.PACK_PATH) as archive:
        manifest = archive.read("manifest.json")
    with zipfile.ZipFile(MODULE.PACK_PATH, "w") as archive:
        archive.writestr("manifest.json", manifest)
    monkeypatch.setattr(
        MODULE, "PACK_SHA256", hashlib.sha256(MODULE.PACK_PATH.read_bytes()).hexdigest()
    )
    with pytest.raises(MODULE.RunbookError, match="inventory does not match"):
        MODULE.pack_bytes()


def test_missing_pack_is_not_synthesized(tmp_path, monkeypatch):
    path = tmp_path / "absent.zip"
    monkeypatch.setattr(MODULE, "PACK_PATH", path)
    with pytest.raises(FileNotFoundError):
        MODULE.pack_bytes()
    assert not path.exists()


@pytest.mark.parametrize(
    "field,value",
    [
        ("storageAccount", "https://evil.invalid"),
        ("container", "public"),
        ("packSha256", "0" * 64),
        ("tenantId", "TNT-other"),
    ],
)
def test_publication_destination_validation(field, value):
    payload = parameters(MODULE.PACK_RUNBOOK)
    payload[field] = value
    with pytest.raises(MODULE.RunbookError):
        MODULE.validate_parameters(MODULE.PACK_RUNBOOK, payload)


class Api:
    def request(self, method, suffix="", body=None):
        assert method == "GET"
        assert suffix == "/" + TENANT_ID
        return tenant()


class Blob:
    def __init__(self, data, existing=False):
        self.data = data
        self.existing = existing
        self.uploads = 0
        self.metadata = {"tenant": "matilda", "sha256": MODULE.PACK_SHA256}

    def exists(self):
        return self.existing

    def upload_blob(self, data, overwrite, metadata, content_settings):
        assert overwrite is False
        assert metadata == self.metadata
        assert content_settings.content_type == "application/zip"
        self.uploads += 1
        self.data = data

    def get_blob_properties(self):
        return SimpleNamespace(size=len(self.data), metadata=self.metadata)

    def download_blob(self):
        return SimpleNamespace(chunks=lambda: iter([self.data]))


class Container:
    def __init__(self, blob, privacy=None):
        self.blob = blob
        self.privacy = {"public_access": None} if privacy is None else privacy

    def get_container_properties(self):
        return self.privacy

    def get_blob_client(self, name):
        assert name == f"{TENANT_ID}/{MODULE.PACK_SHA256}/{MODULE.PACK_NAME}"
        return self.blob


@pytest.mark.parametrize("existing", [False, True])
def test_private_publication_verifies_bytes_without_overwriting(
    existing, synthetic_pack
):
    data = MODULE.pack_bytes()
    blob = Blob(data, existing=existing)
    result = MODULE.publish_pack(
        Api(), Container(blob), parameters(MODULE.PACK_RUNBOOK), data
    )
    assert blob.uploads == (0 if existing else 1)
    assert result["blobCreatedThisAttempt"] is not existing
    assert result["recipientAccessGranted"] is False
    assert result["verification"] == "PRIVATE_BLOB_READBACK"


@pytest.mark.parametrize(
    "privacy", [{"public_access": "blob"}, {"public_access": "container"}, {}]
)
def test_public_or_unknown_privacy_has_no_upload(privacy):
    blob = Blob(b"test")
    with pytest.raises(MODULE.RunbookError, match="private container"):
        MODULE.publish_pack(
            Api(), Container(blob, privacy), parameters(MODULE.PACK_RUNBOOK), b"test"
        )
    assert blob.uploads == 0


def test_existing_blob_mismatch_is_not_replaced(synthetic_pack):
    data = MODULE.pack_bytes()
    blob = Blob(b"wrong", existing=True)
    with pytest.raises(MODULE.RunbookError, match="not overwritten"):
        MODULE.publish_pack(
            Api(), Container(blob), parameters(MODULE.PACK_RUNBOOK), data
        )
    assert blob.uploads == 0


def test_readback_hash_mismatch_fails_without_delete(synthetic_pack):
    data = MODULE.pack_bytes()
    blob = Blob(data, existing=True)
    blob.download_blob = lambda: SimpleNamespace(
        chunks=lambda: iter([b"x" * len(data)])
    )
    with pytest.raises(MODULE.RunbookError, match="read-back failed"):
        MODULE.publish_pack(
            Api(), Container(blob), parameters(MODULE.PACK_RUNBOOK), data
        )
    assert blob.uploads == 0


def test_publication_tenant_mismatch_prevents_storage_access():
    class WrongApi:
        def request(self, *args):
            return {**tenant(), "operatorEmail": "other@example.invalid"}

    with pytest.raises(MODULE.RunbookError, match="identity"):
        MODULE.publish_pack(WrongApi(), None, parameters(MODULE.PACK_RUNBOOK), b"test")


def test_privacy_drift_fails_final_verification(synthetic_pack):
    data = MODULE.pack_bytes()
    container = Container(Blob(data, existing=True))
    responses = iter([{"public_access": None}, {"public_access": "blob"}])
    container.get_container_properties = lambda: next(responses)
    with pytest.raises(MODULE.RunbookError, match="privacy changed"):
        MODULE.publish_pack(Api(), container, parameters(MODULE.PACK_RUNBOOK), data)


def test_missing_confirmation_and_invalid_correlation_fail(monkeypatch):
    monkeypatch.setenv("KORENET_RUNBOOK_ID", MODULE.TENANT_RUNBOOK)
    monkeypatch.delenv("KORENET_CONFIRMATION_PHRASE", raising=False)
    with pytest.raises(MODULE.RunbookError, match="confirmation"):
        MODULE.main()
    monkeypatch.setenv(
        "KORENET_CONFIRMATION_PHRASE",
        "CONFIRM RUNBOOK EXECUTION: " + MODULE.TENANT_RUNBOOK,
    )
    monkeypatch.setenv("KORENET_CORRELATION_ID", "not-a-uuid")
    with pytest.raises(MODULE.RunbookError, match="correlationId"):
        MODULE.main()


def test_payload_generator_requires_real_publication_inputs(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "Scripts"))
    import prepare_matilda_onboarding_payloads as generator

    target = tmp_path / "tenant"
    assert len(generator.generate(target)) == 2
    assert (
        json.loads((target / "handoff.json").read_text())["packPublicationPrepared"]
        is False
    )
    for mode, execute in (("dry-run", False), ("execute", True)):
        payload = json.loads((target / f"tenant.{mode}.parameters.json").read_text())
        MODULE.validate_parameters(MODULE.TENANT_RUNBOOK, payload)
        assert payload["execute"] is execute
    with pytest.raises(ValueError, match="both"):
        generator.generate(tmp_path / "incomplete", TENANT_ID)
    assert not (tmp_path / "incomplete").exists()
    complete = tmp_path / "complete"
    assert len(generator.generate(complete, TENANT_ID, "teststorage")) == 4
    MODULE.validate_parameters(
        MODULE.PACK_RUNBOOK,
        json.loads((complete / "welcome.execute.parameters.json").read_text()),
    )
    with pytest.raises(ValueError, match="already exists"):
        generator.generate(complete)


def test_api_redirect_never_follows_external_location():
    with pytest.raises(MODULE.RunbookError, match="redirects"):
        MODULE.NoRedirect().redirect_request(
            None, None, 302, "Redirect", {}, "https://external.invalid"
        )


def test_yaml_workflow_and_generated_payloads_match_handler():
    import yaml

    for runbook_id in (MODULE.TENANT_RUNBOOK, MODULE.PACK_RUNBOOK):
        spec = yaml.safe_load(
            (ROOT / "config/runbooks" / f"{runbook_id}.yaml").read_text()
        )
        payload = parameters(runbook_id)
        assert set(spec["requiredParameters"]) == set(payload) - {"execute"}
        assert spec["executionIntent"] == payload["executionIntentObject"]
        assert (
            spec["implementation"]["scriptPath"]
            == "Scripts/rb_matilda_onboarding_001.py"
        )
        assert spec["contract"]["movesMoney"] is False
        assert spec["contract"]["pnrPreflightRequired"] is True
        assert spec["contract"]["approvalEnvelopeRequired"] is True
    workflow = yaml.safe_load(
        (ROOT / "config/tenants/matilda/workflow.yaml").read_text()
    )
    assert workflow["automaticallyExecute"] is False
    assert [stage["runbookId"] for stage in workflow["stages"]] == [
        MODULE.TENANT_RUNBOOK,
        MODULE.PACK_RUNBOOK,
    ]
    payload_root = ROOT / "config/tenants/matilda/payloads"
    for mode in ("dry-run", "execute"):
        payload = json.loads(
            (payload_root / f"tenant.{mode}.parameters.json").read_text()
        )
        MODULE.validate_parameters(MODULE.TENANT_RUNBOOK, payload)
        assert payload["execute"] is (mode == "execute")


def test_racing_upload_verifies_existing_object(synthetic_pack):
    from azure.core.exceptions import ResourceExistsError

    data = MODULE.pack_bytes()
    blob = Blob(data)

    def race(*args, **kwargs):
        raise ResourceExistsError("Expected conditional-create conflict")

    blob.upload_blob = race
    result = MODULE.publish_pack(
        Api(), Container(blob), parameters(MODULE.PACK_RUNBOOK), data
    )
    assert result["blobCreatedThisAttempt"] is False
    assert result["verification"] == "PRIVATE_BLOB_READBACK"
