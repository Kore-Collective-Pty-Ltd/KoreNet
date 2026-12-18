import base64
import copy
import hashlib
import importlib.util
import json
import sys
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Scripts"))
SPEC = importlib.util.spec_from_file_location(
    "gadget_read_grants", ROOT / "Scripts/rb_gadget_audit_read_prerequisites_001.py"
)
rb = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rb)
CID = "11111111-1111-4111-8111-111111111111"
UID = "22222222-2222-4222-8222-222222222222"


def parameters():
    return {
        "sourceSha": "a" * 40,
        "manifestSha256": hashlib.sha256((ROOT / rb.MANIFEST).read_bytes()).hexdigest(),
        "expectedRegistryUid": UID,
        "expectedRegistryResourceVersion": "123",
        "executionIntentObject": copy.deepcopy(rb.INTENT),
        "execute": True,
    }


@pytest.fixture
def approval():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    params = parameters()
    unsigned = {
        "version": 1,
        "algorithm": "RS256",
        "authorityId": "test-authority",
        "authorityRole": "test-role",
        "sourceChannel": "test-channel",
        "runbookId": rb.RUNBOOK_ID,
        "correlationId": CID,
        "parametersSha256": hashlib.sha256(
            rb.canonicalize(params).encode()
        ).hexdigest(),
        "nonce": "test-nonce-not-a-real-approval",
        "issuedAt": now.isoformat(),
        "expiresAt": (now + timedelta(seconds=240)).isoformat(),
    }
    envelope = {
        **unsigned,
        "signature": base64.b64encode(
            key.sign(
                rb.canonicalize(unsigned).encode(), padding.PKCS1v15(), hashes.SHA256()
            )
        ).decode(),
    }
    registry = {
        "metadata": {"uid": UID, "resourceVersion": "123"},
        "data": {
            "registry-json": base64.b64encode(
                json.dumps(
                    [
                        {
                            "authorityId": "test-authority",
                            "enabled": True,
                            "roles": ["test-role"],
                            "sourceChannels": ["test-channel"],
                            "algorithms": ["RS256"],
                            "publicKeyPem": key.public_key()
                            .public_bytes(
                                serialization.Encoding.PEM,
                                serialization.PublicFormat.SubjectPublicKeyInfo,
                            )
                            .decode(),
                        }
                    ]
                ).encode()
            ).decode()
        },
    }
    return params, envelope, registry, now


def test_exact_reviewed_manifest_and_unknown_input_rejected():
    assert (
        parameters()["manifestSha256"]
        == "efa5ec470d9ada4f21412ec9d1c1b7acbb72f80becce240a530b5adcade26e1d"
    )
    assert rb.validate_request(parameters(), CID, ROOT) == rb.expected_documents()
    bad = parameters()
    bad["arbitraryCommand"] = "not-permitted"
    with pytest.raises(ValueError):
        rb.validate_request(bad, CID, ROOT)
    bad = parameters()
    bad["executionIntentObject"]["grantsWritePrivileges"] = True
    with pytest.raises(ValueError):
        rb.validate_request(bad, CID, ROOT)


def test_original_signature_and_current_authority_verified(approval):
    params, envelope, registry, now = approval
    rb.verify_approval(
        params, CID, envelope, Mock(return_value=json.dumps(registry)), now
    )


@pytest.mark.parametrize(
    "change",
    [
        "expired",
        "future",
        "changed-parameters",
        "revoked",
        "registry-version",
        "extra-field",
        "signature",
        "long-lifetime",
    ],
)
def test_approval_failures_reject_before_writes(approval, change):
    params, envelope, registry, now = approval
    if change == "expired":
        now += timedelta(seconds=241)
    elif change == "future":
        now -= timedelta(seconds=1)
    elif change == "changed-parameters":
        params["sourceSha"] = "b" * 40
    elif change == "registry-version":
        registry["metadata"]["resourceVersion"] = "124"
    elif change == "extra-field":
        registry["data"]["another-field"] = "must-not-be-exposed"
    elif change == "signature":
        envelope["signature"] = base64.b64encode(b"invalid").decode()
    elif change == "long-lifetime":
        envelope["expiresAt"] = (now + timedelta(seconds=301)).isoformat()
    else:
        entries = json.loads(base64.b64decode(registry["data"]["registry-json"]))
        entries[0]["enabled"] = False
        registry["data"]["registry-json"] = base64.b64encode(
            json.dumps(entries).encode()
        ).decode()
    with pytest.raises(Exception):
        rb.verify_approval(
            params, CID, envelope, Mock(return_value=json.dumps(registry)), now
        )


def cluster(fail_create=None):
    objects = {}
    writes = []

    def run(args, data=None):
        if "get" in args:
            index = args.index("get")
            return (
                json.dumps(objects[(args[index + 1], args[index + 2])])
                if (args[index + 1], args[index + 2]) in objects
                else ""
            )
        document = json.loads(data)
        if "--dry-run=server" in args:
            return json.dumps(document)
        if document["kind"] == "SubjectAccessReview":
            return json.dumps({"status": {"allowed": True}})
        writes.append(document)
        if fail_create == len(writes):
            raise RuntimeError("unknown create outcome")
        document = copy.deepcopy(document)
        document["metadata"]["uid"] = UID
        objects[(document["kind"].lower(), document["metadata"]["name"])] = document
        return json.dumps(document)

    return run, writes, objects


def test_applies_only_exact_objects_and_checks_preflight_before_every_write():
    run, writes, _ = cluster()
    preflight = Mock()
    snapshots = []
    result = rb.apply_grants(
        rb.expected_documents(),
        preflight,
        run,
        checkpoint=lambda records: snapshots.append(copy.deepcopy(records)),
    )
    assert result["status"] == "COMPLETED_LOCAL" and result["namedReadsVerified"]
    assert writes == rb.expected_documents()
    assert preflight.call_count == 9
    assert len(snapshots) == 8
    assert snapshots[0][0]["verified"] is False
    assert snapshots[-1][-1]["verified"] is True


def test_existing_objects_and_unapproved_scope_never_overwritten():
    run, writes, objects = cluster()
    first = rb.expected_documents()[0]
    objects[(first["kind"].lower(), first["metadata"]["name"])] = first
    with pytest.raises(ValueError, match="Existing grant"):
        rb.apply_grants(rb.expected_documents(), Mock(), run, checkpoint=Mock())
    assert writes == []
    altered = rb.expected_documents()
    altered[0]["rules"][0]["verbs"].append("patch")
    with pytest.raises(ValueError, match="Exact documents"):
        rb.apply_grants(altered, Mock(), run, checkpoint=Mock())


def test_unknown_create_records_attempt_and_never_retries_or_deletes():
    run, writes, _ = cluster(fail_create=2)
    requested = []
    with pytest.raises(RuntimeError):
        rb.apply_grants(
            rb.expected_documents(), Mock(), run, requested, checkpoint=Mock()
        )
    assert len(writes) == len(requested) == 2
    assert requested[0]["verified"] is True
    assert requested[1]["verified"] is False


@pytest.mark.parametrize("mutation", ["rules", "owner"])
def test_admission_scope_or_ownership_mutation_refused_before_writes(mutation):
    run, writes, _ = cluster()

    def admission(args, data=None):
        response = run(args, data)
        if "--dry-run=server" in args:
            document = json.loads(response)
            if mutation == "rules" and document["kind"] == "Role":
                document["rules"][0]["verbs"].append("patch")
            elif mutation == "owner":
                document["metadata"]["ownerReferences"] = [{"uid": UID}]
            return json.dumps(document)
        return response

    with pytest.raises(ValueError):
        rb.apply_grants(rb.expected_documents(), Mock(), admission, checkpoint=Mock())
    assert writes == []


def test_revocation_or_expiry_stops_before_next_create():
    run, writes, _ = cluster()
    preflight = Mock(side_effect=[None] * 6 + [ValueError("expired")])
    with pytest.raises(ValueError):
        rb.apply_grants(rb.expected_documents(), preflight, run, checkpoint=Mock())
    assert len(writes) == 1


def test_workflow_has_independent_oidc_replay_refusal_and_no_self_grant_path():
    workflow = (
        ROOT / ".github/workflows/gadget-audit-read-prerequisites.yml"
    ).read_text()
    for required in [
        "azure/login@v2",
        "id-token: write",
        "admin: 'false'",
        "GITHUB_RUN_ATTEMPT",
        "len(matches) != 1",
        "require_executor_publisher(event, os.environ['GITHUB_ACTOR_ID'])",
        "len(nonce_matches) != 1",
        "--workflow-apply",
        "PNR_PREFLIGHT_DISABLED: 'false'",
        "Publish result and preserve partial outcomes",
        "actions/upload-artifact@v4",
    ]:
        assert required in workflow
    assert "kubectl apply" not in workflow
    assert "keyvault secret" not in workflow.lower()
    assert "/apps/korenet-mcp-github" not in workflow
    assert "PRE_EXECUTION_VALIDATION" in workflow


def test_apply_refuses_execution_outside_reviewed_workflow(monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    with pytest.raises(ValueError, match="workflow context"):
        rb.require_workflow_context(parameters())


@pytest.mark.parametrize("matches", [False, True])
def test_dispatch_checks_actual_client_identity_without_exposing_it(
    monkeypatch, capsys, matches
):
    for key, value in {
        "KORENET_RUNBOOK_ID": rb.RUNBOOK_ID,
        "KORENET_CONFIRMATION_PHRASE": rb.PHRASE,
        "KORENET_CORRELATION_ID": CID,
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(parameters()),
        "KORENET_APPROVAL_ENVELOPE_JSON": '{"testOnlyParentEnvelope":true}',
        "RUNBOOK_ENABLE_GADGET_AUDIT_READ_PREREQUISITES": "true",
        "REPO_ROOT": str(ROOT),
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("RECEIPT_PATH", raising=False)
    monkeypatch.delenv("KORENET_KUBE_CONTEXT", raising=False)
    monkeypatch.setattr(sys, "argv", ["grant.py"])
    identity = rb.SUBJECT if matches else "not-the-grant-subject"
    monkeypatch.setattr(
        rb.subprocess,
        "run",
        Mock(
            return_value=types.SimpleNamespace(
                returncode=0,
                stdout=json.dumps({"status": {"userInfo": {"username": identity}}}),
            )
        ),
    )
    dispatch = Mock(return_value={"status": "ACCEPTED", "completionVerified": False})
    monkeypatch.setattr(rb, "dispatch", dispatch)
    assert rb.main() == (0 if matches else 1)
    output = capsys.readouterr().out
    assert identity not in output
    assert json.loads(output)["status"] == ("ACCEPTED" if matches else "FAILED")
    assert dispatch.call_count == int(matches)


@pytest.mark.parametrize("history_kind", ["new", "same-correlation", "same-nonce"])
def test_dispatch_rejects_reused_nonce_or_correlation_before_post(
    monkeypatch, approval, history_kind
):
    params, envelope, _, _ = approval
    history = []
    if history_kind == "same-correlation":
        history = [{"display_title": f"Gadget audit read grants {CID} / another-nonce"}]
    elif history_kind == "same-nonce":
        history = [
            {
                "display_title": "Gadget audit read grants other-correlation / "
                + envelope["nonce"]
            }
        ]
    post = Mock()
    monkeypatch.setitem(
        sys.modules,
        "rb_globalpipelines_image_build_001",
        types.SimpleNamespace(
            github_json=Mock(
                return_value={"workflow_runs": history, "total_count": len(history)}
            ),
            github_request=post,
            mint_installation_token=Mock(return_value="unit-test-token"),
            require_github_app_credentials=Mock(
                return_value=(rb.EXECUTOR_APP_ID, "test-installation", "unit-test-only")
            ),
            resolve_current_main=Mock(return_value=params["sourceSha"]),
        ),
    )
    if history_kind == "new":
        assert rb.dispatch(params, CID, envelope)["completionVerified"] is False
        post.assert_called_once()
    else:
        with pytest.raises(ValueError, match="nonce already dispatched"):
            rb.dispatch(params, CID, envelope)
        post.assert_not_called()


def test_atomic_receipt_checkpoints_preserve_requested_state(monkeypatch, tmp_path):
    path = tmp_path / "receipt.json"
    monkeypatch.setenv("RECEIPT_PATH", str(path))
    event = {"status": "UNKNOWN_RECONCILIATION_REQUIRED", "correlationId": CID}
    rb.save_receipt(event)
    assert json.loads(path.read_text()) == event
    assert not path.with_suffix(".json.tmp").exists()
