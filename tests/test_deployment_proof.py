from __future__ import annotations

import importlib.util
import json
from pathlib import Path

MODULE_PATH = (
    Path(__file__).parents[1] / "deploy" / "korenet-prod" / "scripts" / "deployment_proof.py"
)
SPEC = importlib.util.spec_from_file_location("deployment_proof", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
deployment_proof = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(deployment_proof)


def _evidence(tmp_path: Path) -> tuple[Path, Path, Path]:
    manifest = tmp_path / "manifest.yaml"
    sbom = tmp_path / "sbom.json"
    policy = tmp_path / "policy.json"
    manifest.write_text("kind: Deployment\n", encoding="utf-8")
    sbom.write_text(json.dumps({"spdxVersion": "SPDX-2.3", "packages": []}), encoding="utf-8")
    policy.write_text(json.dumps({"passed": True, "errors": []}), encoding="utf-8")
    return manifest, sbom, policy


def test_build_and_verify_deployment_proof(tmp_path: Path) -> None:
    manifest, sbom, policy = _evidence(tmp_path)
    proof = deployment_proof.build_deployment_proof(
        "registry/image@sha256:" + "a" * 64,
        manifest,
        sbom,
        policy,
        "b" * 40,
        "deploy-001",
    )

    assert deployment_proof.verify_deployment_proof(proof, manifest, sbom, policy)
    assert len(proof["proofSha256"]) == 64


def test_verify_rejects_manifest_tampering(tmp_path: Path) -> None:
    manifest, sbom, policy = _evidence(tmp_path)
    proof = deployment_proof.build_deployment_proof(
        "registry/image@sha256:" + "a" * 64, manifest, sbom, policy, "b" * 40, "deploy-001"
    )
    manifest.write_text("kind: Pod\n", encoding="utf-8")

    assert not deployment_proof.verify_deployment_proof(proof, manifest, sbom, policy)


def test_build_rejects_tag_only_image(tmp_path: Path) -> None:
    manifest, sbom, policy = _evidence(tmp_path)
    try:
        deployment_proof.build_deployment_proof(
            "registry/image:latest", manifest, sbom, policy, "b" * 40, "deploy-001"
        )
    except ValueError as error:
        assert "repository@sha256" in str(error)
    else:
        raise AssertionError("Expected tag-only image rejection")


def test_build_rejects_failed_policy_or_invalid_sbom(tmp_path: Path) -> None:
    manifest, sbom, policy = _evidence(tmp_path)
    policy.write_text(json.dumps({"passed": False, "errors": ["blocked"]}), encoding="utf-8")
    try:
        deployment_proof.build_deployment_proof(
            "registry/image@sha256:" + "a" * 64, manifest, sbom, policy, "b" * 40, "deploy-001"
        )
    except ValueError as error:
        assert "did not pass" in str(error)
    else:
        raise AssertionError("Expected failed policy rejection")

    policy.write_text(json.dumps({"passed": True, "errors": []}), encoding="utf-8")
    sbom.write_text("{}", encoding="utf-8")
    try:
        deployment_proof.build_deployment_proof(
            "registry/image@sha256:" + "a" * 64, manifest, sbom, policy, "b" * 40, "deploy-001"
        )
    except ValueError as error:
        assert "SPDX" in str(error)
    else:
        raise AssertionError("Expected invalid SBOM rejection")