from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "bob_keyvault_mount", ROOT / "Scripts/rb_bob_executor_keyvault_mount_001.py"
)
assert spec and spec.loader
RB = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RB)
IMAGE = "korenetsacr.azurecr.io/mcp/bob@sha256:" + "a" * 64


def deployment():
    return {
        "metadata": {
            "uid": "d1a98389-cf04-4c72-a240-9ead4e0580b8",
            "name": "mcp-bob",
            "namespace": "korenet-copilot",
            "generation": 12,
            "resourceVersion": "1",
        },
        "spec": {
            "replicas": 1,
            "template": {
                "metadata": {"labels": {"preserve": "yes"}},
                "spec": {
                    "serviceAccountName": "mcp-korenet-sa",
                    "containers": [
                        {
                            "name": "mcp-bob",
                            "image": IMAGE,
                            "env": [{"name": "OTHER", "value": "preserve"}],
                            "volumeMounts": [{"name": "tmp", "mountPath": "/tmp"}],
                        }
                    ],
                    "volumes": [{"name": "tmp", "emptyDir": {}}],
                },
            },
        },
        "status": {
            "observedGeneration": 12,
            "replicas": 1,
            "readyReplicas": 1,
            "updatedReplicas": 1,
            "availableReplicas": 1,
        },
    }


def params(execute=False):
    item = deployment()
    return {
        "expectedDeploymentUid": item["metadata"]["uid"],
        "expectedGeneration": 12,
        "expectedSpecSha256": RB.digest(item["spec"]),
        "expectedCurrentImage": IMAGE,
        **{field: value[1] for field, value in RB.ARTIFACTS.items()},
        "execute": execute,
        "executionIntentObject": dict(RB.INTENT),
    }


@pytest.mark.parametrize("field", ["spcSha256", "patchSha256"])
@pytest.mark.parametrize("mutation", ["crlf", "content"])
def test_projection_bytes_must_match_exact_reviewed_hash(tmp_path, field, mutation):
    for relative, _ in RB.ARTIFACTS.values():
        destination = tmp_path / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((ROOT / relative).read_bytes())
    target = tmp_path / RB.ARTIFACTS[field][0]
    raw = target.read_bytes()
    target.write_bytes(
        raw.replace(b"\n", b"\r\n") if mutation == "crlf" else raw + b"# changed\n"
    )
    with pytest.raises(ValueError, match="checksum mismatch"):
        RB.validate(params(), tmp_path)


def setup(monkeypatch, execute=False):
    original = deployment()
    calls = []
    spc, patch = RB.validate(params(), ROOT)

    def command(*args, input_text=None):
        calls.append((args, input_text))
        if "serviceaccount" in args:
            return json.dumps(
                {
                    "metadata": {
                        "annotations": {
                            "azure.workload.identity/client-id": RB.CLIENT_ID
                        }
                    }
                }
            )
        if "secretproviderclass" in args:
            return "" if "--ignore-not-found" in args else json.dumps(spc)
        return ""

    monkeypatch.setattr(RB, "command", command)
    monkeypatch.setattr(RB, "current_deployment", lambda: deepcopy(original))
    return original, params(execute), calls, spc, patch


def test_dry_run_reads_only_metadata(monkeypatch):
    _, p, calls, _, _ = setup(monkeypatch)
    assert RB.execute(p, ROOT)["status"] == "PREPARED"
    assert all(args[0] == "get" for args, _ in calls)
    assert not any("secret" in args for args, _ in calls)


def enabled_context(monkeypatch, p):
    monkeypatch.setenv("KORENET_CORRELATION_ID", "03be99a0-33c2-4463-88ed-3c2a8ffbf526")
    monkeypatch.setenv("KORENET_RUNBOOK_ID", RB.RUNBOOK_ID)
    monkeypatch.setenv(
        "KORENET_CONFIRMATION_PHRASE", f"CONFIRM RUNBOOK EXECUTION: {RB.RUNBOOK_ID}"
    )
    monkeypatch.setenv("RUNBOOK_ENABLE_BOB_EXECUTOR_KEYVAULT_MOUNT", "true")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(p))
    monkeypatch.setenv("REPO_ROOT", str(ROOT))


def test_enabled_entrypoint_executes_real_mount_workflow_with_fixture_cluster(
    monkeypatch, capsys
):
    original, p, calls, _, patch = setup(monkeypatch, True)
    expected = RB.desired_spec(original, patch, 0)
    verified = deepcopy(original)
    verified["spec"] = expected
    reads = iter([original, verified])
    monkeypatch.setattr(RB, "current_deployment", lambda: next(reads))
    enabled_context(monkeypatch, p)
    assert RB.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "NOT_EVIDENCED"
    assert result["configurationAppliedAndReplicasReady"] is True
    assert result["trustVerified"] is False
    assert any(args[0] == "create" for args, _ in calls)
    assert any(args[0] == "patch" for args, _ in calls)
    assert any(args[:2] == ("rollout", "status") for args, _ in calls)
    assert not any("secret" in args for args, _ in calls)


def test_enabled_entrypoint_does_not_bypass_confirmation(monkeypatch, capsys):
    _, p, _, _, _ = setup(monkeypatch, True)
    enabled_context(monkeypatch, p)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "wrong phrase")
    monkeypatch.setattr(
        RB,
        "current_deployment",
        lambda: pytest.fail("Gate must reject before cluster access"),
    )
    assert RB.main() == 1
    assert "human confirmation required" in capsys.readouterr().out


@pytest.mark.parametrize(
    "field,value",
    [
        ("execute", "true"),
        ("expectedGeneration", True),
        ("expectedCurrentImage", "repo:tag"),
        ("spcSha256", "0" * 64),
        ("patchSha256", "0" * 64),
        ("namespace", "other"),
    ],
)
def test_changed_or_unbound_parameters_fail(field, value):
    p = params()
    p[field] = value
    with pytest.raises((ValueError, KeyError)):
        RB.validate(p, ROOT)


def test_mount_patch_preserves_existing_image_replicas_identity_and_config():
    original = deployment()
    _, patch = RB.validate(params(), ROOT)
    result = RB.desired_spec(original, patch, 0)
    assert result["replicas"] == original["spec"]["replicas"]
    assert result["template"]["spec"]["serviceAccountName"] == RB.SERVICE_ACCOUNT
    container = result["template"]["spec"]["containers"][0]
    assert container["image"] == IMAGE
    assert {"name": "OTHER", "value": "preserve"} in container["env"]
    assert {"name": "tmp", "mountPath": "/tmp"} in container["volumeMounts"]
    assert original == deployment()


def test_conflicting_credential_volume_is_not_overwritten():
    original = deployment()
    original["spec"]["template"]["spec"]["volumes"].append(
        {
            "name": "executor-client-keyvault",
            "secret": {"secretName": "different-identity"},
        }
    )
    _, patch = RB.validate(params(), ROOT)
    with pytest.raises(ValueError, match="overwrite refused"):
        RB.desired_spec(original, patch, 0)


def test_success_reports_mount_not_unverified_trust(monkeypatch):
    original, p, calls, _, patch = setup(monkeypatch, True)
    expected = RB.desired_spec(original, patch, 0)
    verified = deepcopy(original)
    verified["metadata"]["generation"] = 13
    verified["spec"] = expected
    monkeypatch.setattr(
        RB, "patch_spec", lambda item, value: calls.append(("patch", value))
    )
    monkeypatch.setattr(RB, "verify_mount", lambda *args: verified)
    result = RB.execute(p, ROOT)
    assert result["status"] == "NOT_EVIDENCED"
    assert result["trustVerified"] is False
    assert result["credentialValuesRead"] is False
    assert result["providerCreated"] is True


def test_changed_identity_fails_before_any_create(monkeypatch):
    original, p, calls, _, _ = setup(monkeypatch, True)
    original["metadata"]["uid"] = "00000000-0000-0000-0000-000000000000"
    with pytest.raises(ValueError, match="identity"):
        RB.execute(p, ROOT)
    assert calls == []


def test_workload_identity_client_change_refuses_write(monkeypatch):
    _, p, _, _, _ = setup(monkeypatch, True)
    monkeypatch.setattr(
        RB,
        "command",
        lambda *args, **kwargs: json.dumps(
            {
                "metadata": {
                    "annotations": {"azure.workload.identity/client-id": "other"}
                }
            }
        ),
    )
    with pytest.raises(ValueError, match="client ID"):
        RB.execute(p, ROOT)


def test_existing_provider_conflict_is_not_overwritten(monkeypatch):
    _, p, _, spc, _ = setup(monkeypatch, True)
    wrong = deepcopy(spc)
    wrong["spec"]["parameters"]["keyvaultName"] = "different"

    def command(*args, **kwargs):
        if "serviceaccount" in args:
            return json.dumps(
                {
                    "metadata": {
                        "annotations": {
                            "azure.workload.identity/client-id": RB.CLIENT_ID
                        }
                    }
                }
            )
        return json.dumps(wrong)

    monkeypatch.setattr(RB, "command", command)
    with pytest.raises(ValueError, match="overwrite refused"):
        RB.execute(p, ROOT)


def test_failed_mount_rolls_back_only_owned_spec_and_never_deletes_provider(
    monkeypatch,
):
    original, p, calls, _, patch = setup(monkeypatch, True)
    expected = RB.desired_spec(original, patch, 0)
    changed = deepcopy(original)
    changed["spec"] = expected
    reads = iter([original, changed])
    monkeypatch.setattr(RB, "current_deployment", lambda: next(reads))
    writes = []
    monkeypatch.setattr(RB, "patch_spec", lambda item, value: writes.append(value))

    def verify(parameters, value):
        if value == expected:
            raise ValueError("fixture mount failure")
        return original

    monkeypatch.setattr(RB, "verify_mount", verify)
    result = RB.execute(p, ROOT)
    assert result["rollback"] == "VERIFIED"
    assert writes == [expected, original["spec"]]
    assert result["providerCreatedAndRetained"] is True
    assert not any(args[0] == "delete" for args, _ in calls if isinstance(args, tuple))


def test_concurrent_spec_change_refuses_rollback(monkeypatch):
    original, p, _, _, patch = setup(monkeypatch, True)
    changed = deepcopy(original)
    changed["spec"] = RB.desired_spec(original, patch, 0)
    changed["spec"]["replicas"] = 3
    reads = iter([original, changed])
    monkeypatch.setattr(RB, "current_deployment", lambda: next(reads))
    writes = []
    monkeypatch.setattr(RB, "patch_spec", lambda item, value: writes.append(value))
    monkeypatch.setattr(
        RB,
        "verify_mount",
        lambda *args: (_ for _ in ()).throw(ValueError("fixture failure")),
    )
    assert RB.execute(p, ROOT)["rollback"] == "REFUSED_CONCURRENT_CHANGE"
    assert len(writes) == 1


def test_disabled_adapter_never_accesses_cluster(monkeypatch, capsys):
    monkeypatch.setenv("KORENET_CORRELATION_ID", "03be99a0-33c2-4463-88ed-3c2a8ffbf526")
    monkeypatch.setenv("KORENET_RUNBOOK_ID", RB.RUNBOOK_ID)
    monkeypatch.setenv(
        "KORENET_CONFIRMATION_PHRASE", f"CONFIRM RUNBOOK EXECUTION: {RB.RUNBOOK_ID}"
    )
    monkeypatch.delenv("RUNBOOK_ENABLE_BOB_EXECUTOR_KEYVAULT_MOUNT", raising=False)
    monkeypatch.setattr(
        RB,
        "command",
        lambda *args: pytest.fail("Disabled adapter cannot query cluster"),
    )
    assert RB.main() == 1
    assert "disabled" in capsys.readouterr().out
