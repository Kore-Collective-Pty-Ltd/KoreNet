"""Offline tests for the owner-approved FNB binding read grant."""

import copy
import hashlib
import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "fnb_rbac", ROOT / "Scripts/rb_fnb_r1_binding_rbac_apply_001.py"
)
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)
CORRELATION = "123e4567-e89b-42d3-a456-426614174000"


def parameters():
    return {
        "sourceSha": "a" * 40,
        "manifestSha256": hashlib.sha256(
            (ROOT / module.MANIFEST).read_bytes()
        ).hexdigest(),
        "execute": False,
        "executionIntentObject": {
            "runbookId": module.RUNBOOK_ID,
            "requestedAction": "APPLY_FNB_R1_BINDING_READ_RBAC",
            "financialExecution": False,
        },
    }


def documents():
    return module.validate_manifest((ROOT / module.MANIFEST).read_bytes())


@pytest.mark.parametrize(
    "field,value",
    [
        ("verbs", ["get", "list"]),
        ("resourceNames", ["other"]),
        ("resources", ["*"]),
        ("apiGroups", ["*"]),
    ],
)
def test_rejects_widened_rule(field, value):
    docs = documents()
    docs[0]["rules"][0][field] = value
    with pytest.raises(ValueError):
        module.validate_manifest(yaml.safe_dump_all(docs).encode())


def test_rejects_other_subject():
    docs = documents()
    docs[1]["subjects"][0]["name"] = "other"
    with pytest.raises(ValueError):
        module.validate_manifest(yaml.safe_dump_all(docs).encode())


@pytest.mark.parametrize(
    "field,value",
    [
        ("sourceSha", "main"),
        ("manifestSha256", "0" * 64),
        ("execute", "true"),
        ("namespace", "default"),
    ],
)
def test_rejects_request_drift(field, value):
    request = parameters()
    request[field] = value
    with pytest.raises(ValueError):
        module.validate_request(request, CORRELATION, ROOT)


def test_dry_run_never_dispatches(monkeypatch, capsys):
    monkeypatch.setenv("REPO_ROOT", str(ROOT))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", module.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", module.PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", CORRELATION)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters()))
    monkeypatch.setattr(
        module, "dispatch", lambda *args: pytest.fail("Dry run dispatched")
    )
    assert module.main() == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["mode"] == "DRY_RUN"
    assert receipt["paymentSubmitted"] is False
    assert receipt["readsSecretContents"] is False


def fake_cluster(existing=None, broad=False):
    objects = copy.deepcopy(existing or {})
    writes = []

    def run(args, input_text=None):
        if args[0] == "get":
            assert args[1] in ("role", "rolebinding")
            return json.dumps(objects[args[1]]) if args[1] in objects else ""
        if args[0] == "apply":
            assert "--dry-run=server" in args
            return "validated"
        assert args[0] == "create"
        if input_text:
            assert "--validate=false" in args
            assert args[args.index("--as") + 1] == module.SUBJECT
            assert json.loads(input_text)["kind"] == "SelfSubjectAccessReview"
            review = json.loads(input_text)["spec"]["resourceAttributes"]
            allowed = broad or (
                review["verb"] == "get" and review.get("name") == module.SECRET
            )
            return json.dumps({"status": {"allowed": allowed}})
        document = json.loads(Path(args[2]).read_text())
        objects[document["kind"].lower()] = document
        writes.append(document["kind"])
        return "created"

    return run, objects, writes


def test_install_and_repeat_are_exact_scope():
    run, _, writes = fake_cluster()
    result = module.apply_grant(ROOT, documents(), run)
    assert result["status"] == "COMPLETED_LOCAL"
    assert writes == ["Role", "RoleBinding"]
    assert result["permissions"] == {
        "getBinding": True,
        "getOtherSecret": False,
        "listSecrets": False,
        "createSecrets": False,
        "updateBinding": False,
    }
    assert module.apply_grant(ROOT, documents(), run)["createdObjects"] == []
    assert writes == ["Role", "RoleBinding"]


def test_conflicting_role_causes_no_writes():
    role = documents()[0]
    role["rules"][0]["verbs"] = ["*"]
    run, _, writes = fake_cluster({"role": role})
    with pytest.raises(ValueError, match="Conflicting"):
        module.apply_grant(ROOT, documents(), run)
    assert writes == []


def test_overbroad_effective_permission_is_not_reported_as_success():
    run, objects, _ = fake_cluster(broad=True)
    with pytest.raises(RuntimeError, match="retained"):
        module.apply_grant(ROOT, documents(), run)
    assert set(objects) == {"role", "rolebinding"}


def test_workflow_mode_without_workflow_identity_refuses(monkeypatch, capsys):
    request = {**parameters(), "execute": True}
    monkeypatch.setenv("REPO_ROOT", str(ROOT))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", module.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", module.PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", CORRELATION)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(request))
    monkeypatch.delenv("GITHUB_WORKFLOW_REF", raising=False)
    monkeypatch.syspath_prepend(str(ROOT / "Scripts"))
    monkeypatch.setattr(module.sys, "argv", ["script", "--workflow-apply"])
    monkeypatch.setattr(
        module, "apply_grant", lambda *args: pytest.fail("Unauthorized apply")
    )
    assert module.main() == 1
    assert json.loads(capsys.readouterr().out)["status"] == "FAILED"


def test_workflow_and_spec_preserve_fixed_scope():
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/fnb-r1-binding-rbac-apply.yml").read_text()
    )
    spec = yaml.safe_load(
        (ROOT / "config/runbooks/RB-FNB-R1-BINDING-RBAC-APPLY-001.yaml").read_text()
    )
    assert workflow["permissions"] == {"contents": "read", "id-token": "write"}
    assert workflow["concurrency"]["cancel-in-progress"] is False
    steps = workflow["jobs"]["apply"]["steps"]
    assert any(step.get("uses") == "azure/login@v2" for step in steps)
    text = "\n".join(step.get("run", "") for step in steps)
    assert 'test "$SOURCE_SHA" = "$GITHUB_SHA"' in text
    assert "python Scripts/rb_fnb_r1_binding_rbac_apply_001.py --workflow-apply" in text
    assert spec["contract"]["verbs"] == ["get"]
    assert spec["contract"]["resourceNames"] == [module.SECRET]
    assert spec["contract"]["pnrPreflightRequired"] is True
    assert spec["contract"]["movesMoney"] is False


def test_executor_registration_and_packaging():
    index = (ROOT / "Tools/runbook-executor/src/index.ts").read_text(encoding="utf-8")
    assert f"'{module.RUNBOOK_ID}'" in index
    assert "runbookId === FNB_R1_BINDING_RBAC_APPLY_RUNBOOK_ID" in index
    assert "receipt.completionVerified !== false" in index
    assets = (
        "Scripts/rb_fnb_r1_binding_rbac_apply_001.py",
        "Scripts/pnr_preflight_check.py",
        "config/runbooks/RB-FNB-R1-BINDING-RBAC-APPLY-001.yaml",
        module.MANIFEST,
    )
    # The main image assembles its runtime payload from a curated manifest
    # rather than one COPY per file.
    docker = (ROOT / "Tools/runbook-executor/Dockerfile").read_text()
    manifest = (ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt").read_text(
        encoding="utf-8"
    )
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in docker
    assert "COPY --from=payload-assembler /payload/ ./" in docker
    for asset in assets:
        assert f"{asset}|{asset}" in manifest.splitlines()
    overlay_path = ROOT / "Tools/runbook-executor/Dockerfile.r1-schema-overlay"
    if overlay_path.exists():
        overlay = overlay_path.read_text()
        for asset in assets:
            assert f"COPY {asset}" in overlay


@pytest.mark.parametrize("existing", [False, True])
def test_workflow_dispatch_is_accepted_and_deduplicated(monkeypatch, existing):
    calls = []
    transport = types.ModuleType("rb_globalpipelines_image_build_001")
    transport.require_github_app_credentials = lambda: (
        "test-app",
        "test-install",
        "test-only-key",
    )
    transport.mint_installation_token = lambda *args: "test-only-token"
    transport.resolve_current_main = lambda token: "a" * 40
    transport.github_json = lambda *args: {
        "workflow_runs": (
            [
                {
                    "display_title": f"FNB R1 binding RBAC {CORRELATION}",
                    "head_sha": "a" * 40,
                }
            ]
            if existing
            else []
        )
    }
    transport.github_request = lambda *args, **kwargs: calls.append((args, kwargs))
    monkeypatch.setitem(sys.modules, "rb_globalpipelines_image_build_001", transport)
    result = module.dispatch(parameters(), CORRELATION)
    assert result["status"] == "ACCEPTED"
    assert result["completionVerified"] is False
    assert len(calls) == (0 if existing else 1)
    if calls:
        request = calls[0][0][3]
        assert request["ref"] == "main"
        assert request["inputs"]["confirmationPhrase"] == module.PHRASE
        assert request["inputs"]["manifestSha256"] == parameters()["manifestSha256"]


def test_pnr_refusal_prevents_installation(monkeypatch, capsys):
    monkeypatch.setenv("REPO_ROOT", str(ROOT))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", module.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", module.PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", CORRELATION)
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS", json.dumps({**parameters(), "execute": True})
    )
    monkeypatch.setenv(
        "GITHUB_WORKFLOW_REF",
        f"{module.REPOSITORY}/.github/workflows/{module.WORKFLOW}@refs/heads/main",
    )
    monkeypatch.setenv("GITHUB_SHA", "a" * 40)
    monkeypatch.setenv("PNR_PREFLIGHT_DISABLED", "false")
    monkeypatch.setenv("PNR_PREFLIGHT_URL", "http://127.0.0.1:28081")
    monkeypatch.setattr(module.sys, "argv", ["script", "--workflow-apply"])
    preflight = types.ModuleType("pnr_preflight_check")
    preflight.check_pnr_preflight = lambda: {"allowed": False}
    monkeypatch.setitem(sys.modules, "pnr_preflight_check", preflight)
    monkeypatch.setattr(
        module,
        "apply_grant",
        lambda *args: pytest.fail("PNR rejected but installer ran"),
    )
    assert module.main() == 1
    assert json.loads(capsys.readouterr().out)["status"] == "FAILED"


def test_reporting_validation_precedes_rbac_installation():
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/fnb-r1-binding-rbac-apply.yml").read_text()
    )
    names = [step.get("name") for step in workflow["jobs"]["apply"]["steps"]]
    assert names.index("Require result-reporting configuration") < names.index(
        "Verify PNR and install exact read grant"
    )
