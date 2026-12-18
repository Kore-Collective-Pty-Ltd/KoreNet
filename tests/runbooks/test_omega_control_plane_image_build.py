from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "rb_omega_control_plane_image_build_001.py"
sys.path.insert(0, str(SCRIPT.parent))
SPEC = importlib.util.spec_from_file_location("omega_control_plane_image_build", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def test_workflow_is_manual_build_only_and_digest_bound():
    path = ROOT / ".github" / "workflows" / "omega-control-plane-image-build.yml"
    text = path.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)
    assert "workflow_dispatch" in workflow[True]
    assert "push" not in workflow[True]
    assert "pull_request" not in workflow[True]
    assert "kubectl" not in text
    assert "helm " not in text
    assert "koreorchestrator:${SOURCE_SHA}" in text
    assert "koreaudit:${SOURCE_SHA}" in text
    assert "github.actor == 'korenet-mcp-github[bot]'" in text
    assert 'test "$(git rev-parse origin/main)" = "${SOURCE_SHA}"' in text
    assert text.count("az acr repository show") == 2
    assert "@${ORCHESTRATOR_DIGEST}" in text
    assert "@${AUDIT_DIGEST}" in text
    assert '"deploymentPerformed": False' in text
    assert (
        "anchore/sbom-action/download-syft@e22c389904149dbc22b58101806040fa8d37a610"
        in text
    )
    assert (
        text.count(
            "actions/attest-build-provenance@e8998f949152b193b063cb0ec769d69d929409be"
        )
        == 2
    )
    assert text.count("gh attestation verify") == 2
    assert (
        "--signer-workflow Kore-Collective-Pty-Ltd/KoreNet/.github/workflows/omega-control-plane-image-build.yml"
        in text
    )
    assert '--source-digest "${SOURCE_SHA}"' in text
    assert "koreorchestrator.spdx.json" in text
    assert "koreaudit.spdx.json" in text
    for action in re.findall(r"uses:\s+([^\s]+)", text):
        assert re.fullmatch(r"[^@]+@[a-f0-9]{40}", action), action


def test_parameters_fail_closed(monkeypatch):
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        '{"sourceSha":"abc","executionIntentObject":{}}',
    )
    with pytest.raises(runbook.RunbookError, match="sourceSha"):
        runbook.load_parameters()


def test_source_must_equal_current_main(monkeypatch):
    monkeypatch.setattr(runbook.github, "resolve_current_main", lambda _token: "a" * 40)
    runbook.require_source_is_current_main("token", "a" * 40)
    with pytest.raises(runbook.RunbookError, match="not exact current main"):
        runbook.require_source_is_current_main("token", "b" * 40)


def test_receipt_requires_both_immutable_images():
    source_sha = "a" * 40
    correlation_id = "11111111-1111-4111-8111-111111111111"
    receipt = {
        "eventType": "omega.control-plane.images.built",
        "timestampUtc": "2026-08-18T15:00:00Z",
        "runbookId": runbook.RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "sourceSha": source_sha,
        "movesMoney": False,
        "deploymentPerformed": False,
        "images": {
            "orchestratorImage": "korenetsacr.azurecr.io/koreorchestrator@sha256:"
            + "b" * 64,
            "auditImage": "korenetsacr.azurecr.io/koreaudit@sha256:" + "c" * 64,
        },
        "supplyChain": {
            "orchestrator": {
                "sbom": {
                    "format": "spdx-json",
                    "path": "koreorchestrator.spdx.json",
                    "sha256": "d" * 64,
                },
                "provenance": {
                    "provider": "github-artifact-attestations",
                    "attestationId": "attestation-orchestrator",
                    "url": "https://github.com/example/attestations/1",
                    "verified": True,
                    "verificationPath": "koreorchestrator.provenance-verification.json",
                    "verificationSha256": "f" * 64,
                },
            },
            "audit": {
                "sbom": {
                    "format": "spdx-json",
                    "path": "koreaudit.spdx.json",
                    "sha256": "e" * 64,
                },
                "provenance": {
                    "provider": "github-artifact-attestations",
                    "attestationId": "attestation-audit",
                    "url": "https://github.com/example/attestations/2",
                    "verified": True,
                    "verificationPath": "koreaudit.provenance-verification.json",
                    "verificationSha256": "a" * 64,
                },
            },
        },
    }
    evidence = runbook.validate_receipt(receipt, source_sha, correlation_id)
    assert evidence["images"] == receipt["images"]
    assert evidence["supplyChain"] == receipt["supplyChain"]
    assert evidence["gitopsValues"] == {
        "koreorchestrator": {
            "image": {
                "repository": "korenetsacr.azurecr.io/koreorchestrator",
                "digest": "sha256:" + "b" * 64,
                "tag": source_sha,
            }
        },
        "koreaudit": {
            "image": {
                "repository": "korenetsacr.azurecr.io/koreaudit",
                "digest": "sha256:" + "c" * 64,
                "tag": source_sha,
            }
        },
    }
    assert "gitopsValues" not in receipt
    for chart, image_key in (
        ("koreorchestrator", "orchestratorImage"),
        ("koreaudit", "auditImage"),
    ):
        rendered = subprocess.run(
            [
                "helm",
                "template",
                "omega-handoff",
                str(ROOT / "Infrastructure/helm/korenet-umbrella/charts" / chart),
                "--values",
                "-",
            ],
            input=json.dumps(evidence["gitopsValues"][chart]),
            capture_output=True,
            text=True,
            check=False,
        )
        assert rendered.returncode == 0, rendered.stderr
        deployment = next(
            item
            for item in yaml.safe_load_all(rendered.stdout)
            if isinstance(item, dict) and item.get("kind") == "Deployment"
        )
        assert (
            deployment["spec"]["template"]["spec"]["containers"][0]["image"]
            == receipt["images"][image_key]
        )
    for source, correlation in (("invalid", correlation_id), (source_sha, "invalid")):
        with pytest.raises(runbook.RunbookError):
            runbook.validate_receipt(receipt, source, correlation)
    receipt["images"].pop("auditImage")
    with pytest.raises(runbook.RunbookError, match="auditImage"):
        runbook.validate_receipt(receipt, source_sha, correlation_id)


def test_download_receipt_rejects_tampered_sbom(monkeypatch):
    correlation_id = "11111111-1111-4111-8111-111111111111"
    orchestrator_sbom = b'{"name":"orchestrator"}'
    audit_sbom = b'{"name":"audit"}'
    orchestrator_verification = b'[{"verificationResult":{"verifiedTimestamps":[{}]}}]'
    receipt = {
        "supplyChain": {
            "orchestrator": {
                "sbom": {
                    "path": "koreorchestrator.spdx.json",
                    "sha256": hashlib.sha256(orchestrator_sbom).hexdigest(),
                },
                "provenance": {
                    "verificationPath": "koreorchestrator.provenance-verification.json",
                    "verificationSha256": hashlib.sha256(
                        orchestrator_verification
                    ).hexdigest(),
                },
            },
            "audit": {
                "sbom": {
                    "path": "koreaudit.spdx.json",
                    "sha256": hashlib.sha256(audit_sbom).hexdigest(),
                }
            },
        }
    }
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as receipt_zip:
        receipt_zip.writestr(
            "omega-control-plane-image-build-receipt.json", json.dumps(receipt)
        )
        receipt_zip.writestr("koreorchestrator.spdx.json", orchestrator_sbom)
        receipt_zip.writestr(
            "koreorchestrator.provenance-verification.json",
            orchestrator_verification,
        )
        receipt_zip.writestr("koreaudit.spdx.json", b"tampered")
    monkeypatch.setattr(
        runbook.github,
        "github_json",
        lambda *_args: {
            "artifacts": [
                {
                    "name": f"omega-control-plane-image-build-receipt-{correlation_id}",
                    "expired": False,
                    "archive_download_url": "https://api.github.test/artifact",
                }
            ]
        },
    )
    monkeypatch.setattr(
        runbook.github,
        "github_request",
        lambda *_args, **_kwargs: (200, archive.getvalue()),
    )

    with pytest.raises(runbook.RunbookError, match="audit SBOM hash mismatch"):
        runbook.download_receipt("token", 1, correlation_id)


def test_download_receipt_rejects_tampered_provenance_verification(monkeypatch):
    correlation_id = "11111111-1111-4111-8111-111111111111"
    files = {
        "koreorchestrator.spdx.json": b'{"name":"orchestrator"}',
        "koreaudit.spdx.json": b'{"name":"audit"}',
        "koreorchestrator.provenance-verification.json": b"orchestrator-verified",
        "koreaudit.provenance-verification.json": b"audit-verified",
    }
    supply_chain = {}
    for component, prefix in (
        ("orchestrator", "koreorchestrator"),
        ("audit", "koreaudit"),
    ):
        sbom_path = f"{prefix}.spdx.json"
        verification_path = f"{prefix}.provenance-verification.json"
        supply_chain[component] = {
            "sbom": {
                "path": sbom_path,
                "sha256": hashlib.sha256(files[sbom_path]).hexdigest(),
            },
            "provenance": {
                "verificationPath": verification_path,
                "verificationSha256": hashlib.sha256(
                    files[verification_path]
                ).hexdigest(),
            },
        }
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as receipt_zip:
        receipt_zip.writestr(
            "omega-control-plane-image-build-receipt.json",
            json.dumps({"supplyChain": supply_chain}),
        )
        for path, content in files.items():
            receipt_zip.writestr(
                path,
                (
                    b"tampered"
                    if path == "koreaudit.provenance-verification.json"
                    else content
                ),
            )
    monkeypatch.setattr(
        runbook.github,
        "github_json",
        lambda *_args: {
            "artifacts": [
                {
                    "name": f"omega-control-plane-image-build-receipt-{correlation_id}",
                    "expired": False,
                    "archive_download_url": "https://api.github.test/artifact",
                }
            ]
        },
    )
    monkeypatch.setattr(
        runbook.github,
        "github_request",
        lambda *_args, **_kwargs: (200, archive.getvalue()),
    )

    with pytest.raises(
        runbook.RunbookError, match="audit provenance verification hash mismatch"
    ):
        runbook.download_receipt("token", 1, correlation_id)


def test_executor_binds_and_packages_build_only_runbook():
    index = (ROOT / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )
    dockerfile = (ROOT / "Tools" / "runbook-executor" / "Dockerfile").read_text(
        encoding="utf-8"
    )
    freeze = (
        ROOT / "Tools" / "runbook-executor" / "src" / "changeFreeze.ts"
    ).read_text(encoding="utf-8")
    assert "RUNBOOK_DISABLE_OMEGA_CONTROL_PLANE_IMAGE_BUILD" in index
    assert "Scripts/rb_omega_control_plane_image_build_001.py" in index
    manifest = (
        ROOT / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt"
    ).read_text(encoding="utf-8")
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert (
        "Scripts/rb_omega_control_plane_image_build_001.py|"
        "Scripts/rb_omega_control_plane_image_build_001.py"
    ) in manifest.splitlines()
    assert runbook.RUNBOOK_ID in freeze
