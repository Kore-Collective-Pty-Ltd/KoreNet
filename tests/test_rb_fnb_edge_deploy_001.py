"""Fail-closed coverage for the FNB edge dormant deployment runbook.

The properties that matter are negative: refuse a wrong artifact, refuse a
mutable tag, refuse an Ingress, refuse execution without the phrase, and treat a
READY edge as a failure — a ready edge means credentials arrived outside the
runbook.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "Scripts" / "rb_fnb_edge_deploy_001.py"
MANIFEST = REPO_ROOT / "services" / "fnb-edge" / "k8s.yaml"
RUNBOOK_ID = "RB-FNB-EDGE-DEPLOY-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"


def load_module():
    spec = importlib.util.spec_from_file_location("rb_fnb_edge_deploy_001", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


rb = load_module()


def manifest_sha() -> str:
    return hashlib.sha256(MANIFEST.read_bytes()).hexdigest()


def image_digest() -> str:
    import re

    match = re.search(r"korenetsacr\.azurecr\.io/fnb-edge@(sha256:[a-f0-9]{64})", MANIFEST.read_text(encoding="utf-8"))
    assert match, "manifest must pin an immutable digest"
    return match.group(1)


def valid_parameters(**overrides):
    params = {
        "manifestSha256": manifest_sha(),
        "imageDigest": image_digest(),
        "executionIntentObject": {
            "runbookId": RUNBOOK_ID,
            "requestedAction": "DEPLOY_FNB_EDGE_DORMANT",
            "movesMoney": False,
            "financialExecution": False,
            "enablesPaymentRails": False,
            "linksVaults": False,
        },
    }
    params.update(overrides)
    return params


# -- artifact binding ------------------------------------------------------
def test_manifest_digest_matches_repository_artifact():
    manifest, actual = rb.verify_manifest(valid_parameters())
    assert manifest == MANIFEST
    assert actual == manifest_sha()


def test_tampered_manifest_digest_is_refused():
    with pytest.raises(rb.RunbookError, match="sha256 mismatch"):
        rb.verify_manifest(valid_parameters(manifestSha256="a" * 64))


def test_non_hex_manifest_digest_is_refused():
    with pytest.raises(rb.RunbookError, match="lowercase hex"):
        rb.verify_manifest(valid_parameters(manifestSha256="not-a-digest"))


def test_image_digest_must_match_the_pinned_manifest():
    with pytest.raises(rb.RunbookError, match="immutable image digest"):
        rb.verify_image_digest(valid_parameters(imageDigest="sha256:" + "b" * 64), MANIFEST)


def test_image_digest_shape_is_enforced():
    with pytest.raises(rb.RunbookError, match="sha256:"):
        rb.verify_image_digest(valid_parameters(imageDigest="1.0.0"), MANIFEST)


def test_mutable_tag_in_manifest_is_refused(tmp_path):
    tampered = tmp_path / "k8s.yaml"
    tampered.write_text(
        MANIFEST.read_text(encoding="utf-8").replace(
            f"korenetsacr.azurecr.io/fnb-edge@{image_digest()}",
            "korenetsacr.azurecr.io/fnb-edge:1.0.0",
        ),
        encoding="utf-8",
    )
    with pytest.raises(rb.RunbookError):
        rb.verify_image_digest(valid_parameters(), tampered)


# -- scope -----------------------------------------------------------------
def test_manifest_has_no_ingress():
    rb.forbid_ingress(MANIFEST)


def test_ingress_in_manifest_is_refused(tmp_path):
    published = tmp_path / "k8s.yaml"
    published.write_text(
        MANIFEST.read_text(encoding="utf-8") + "\n---\napiVersion: networking.k8s.io/v1\nkind: Ingress\n",
        encoding="utf-8",
    )
    with pytest.raises(rb.RunbookError, match="publishing is out of scope"):
        rb.forbid_ingress(published)


# -- intent ----------------------------------------------------------------
def test_intent_is_required():
    with pytest.raises(rb.RunbookError, match="executionIntentObject is required"):
        rb.validate_intent({})


def test_intent_action_must_match():
    params = valid_parameters()
    params["executionIntentObject"]["requestedAction"] = "SOMETHING_ELSE"
    with pytest.raises(rb.RunbookError, match="requestedAction"):
        rb.validate_intent(params)


@pytest.mark.parametrize(
    "flag", ["movesMoney", "financialExecution", "enablesPaymentRails", "linksVaults"]
)
def test_financial_intent_flags_must_be_false(flag):
    params = valid_parameters()
    params["executionIntentObject"][flag] = True
    with pytest.raises(rb.RunbookError, match=flag):
        rb.validate_intent(params)


def test_runbook_id_mismatch_is_refused(monkeypatch):
    monkeypatch.setenv("KORENET_RUNBOOK_ID", "RB-SOMETHING-ELSE-001")
    with pytest.raises(rb.RunbookError, match="runbook id mismatch"):
        rb.require_identity()


# -- parameter transport ---------------------------------------------------
def test_parameters_must_be_present(monkeypatch):
    monkeypatch.delenv("KORENET_RUNBOOK_PARAMETERS", raising=False)
    with pytest.raises(rb.RunbookError, match="required"):
        rb.load_parameters()


def test_parameters_must_be_json_object(monkeypatch):
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", "[1,2]")
    with pytest.raises(rb.RunbookError, match="JSON object"):
        rb.load_parameters()


# -- dormancy is the success condition -------------------------------------
def test_ready_edge_is_treated_as_failure(monkeypatch):
    monkeypatch.setattr(rb, "probe", lambda path: (200, {"status": "ready"}))
    with pytest.raises(rb.RunbookError, match="credentials were projected outside"):
        rb.verify_dormant()


def test_dormant_readyz_must_name_unmet_requirements(monkeypatch):
    def fake(path):
        if path == "/health":
            return 200, None
        return 200, {
            "status": "degraded",
            "degraded": True,
            "transportConfigured": False,
            "transportMode": "none",
            "unmetRequirements": [],
        }

    monkeypatch.setattr(rb, "probe", fake)
    with pytest.raises(rb.RunbookError, match="unmet requirements"):
        rb.verify_dormant()


def test_dormant_verification_passes_when_failclosed(monkeypatch):
    def fake(path):
        if path == "/health":
            return 200, None
        return 200, {
            "status": "degraded",
            "degraded": True,
            "transportConfigured": False,
            "transportMode": "none",
            "unmetRequirements": ["transport authentication not provisioned"],
        }

    monkeypatch.setattr(rb, "probe", fake)
    body = rb.verify_dormant()
    assert body["status"] == "degraded"


# -- executor dispatch contract -------------------------------------------
def test_dispatches_with_env_only_and_reaches_dry_run():
    """The executor spawns the script with NO argv; parameters come from env."""
    env = dict(os.environ)
    env.update(
        {
            "REPO_ROOT": str(REPO_ROOT),
            "KORENET_RUNBOOK_ID": RUNBOOK_ID,
            "KORENET_CORRELATION_ID": "test-correlation",
            "KORENET_CONFIRMATION_PHRASE": "",
            "KORENET_RUNBOOK_PARAMETERS": json.dumps(valid_parameters()),
        }
    )
    # Server-side dry-run needs a cluster; stub kubectl out of the path.
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    # Either it reached the dry-run gate, or it failed closed at kubectl — never
    # at argument parsing, which would mean the env contract is broken.
    assert "the following arguments are required" not in result.stderr
    assert RUNBOOK_ID in result.stdout or RUNBOOK_ID in result.stderr


def test_execute_without_confirmation_phrase_is_refused(monkeypatch):
    """execute=true must still fail closed when the phrase is absent."""
    monkeypatch.setenv("KORENET_RUNBOOK_ID", RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "wrong phrase")
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS", json.dumps(valid_parameters(execute=True))
    )
    monkeypatch.setattr(rb, "server_side_dry_run", lambda manifest: None)

    def explode(*args, **kwargs):  # pragma: no cover - must never run
        raise AssertionError("cluster must not be mutated without the phrase")

    monkeypatch.setattr(rb, "snapshot", explode)
    with pytest.raises(rb.RunbookError, match="confirmation phrase"):
        rb.main()


def test_dry_run_default_changes_nothing(monkeypatch):
    """Without execute=true the runbook stops before touching the cluster."""
    monkeypatch.setenv("KORENET_RUNBOOK_ID", RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", CONFIRMATION)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(valid_parameters()))
    monkeypatch.setattr(rb, "server_side_dry_run", lambda manifest: None)

    def explode(*args, **kwargs):  # pragma: no cover - must never run
        raise AssertionError("dry run must not mutate the cluster")

    monkeypatch.setattr(rb, "snapshot", explode)
    assert rb.main() == 0
