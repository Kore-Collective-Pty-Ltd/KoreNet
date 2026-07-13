#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

DIGEST_REFERENCE = re.compile(r"^[^\s@]+@sha256:[a-f0-9]{64}$")
SHA256 = re.compile(r"^[a-f0-9]{64}$")


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canonical(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def build_deployment_proof(
    image_reference: str,
    manifest_path: Path,
    sbom_path: Path,
    policy_result_path: Path,
    git_commit_sha: str,
    correlation_id: str,
) -> dict[str, Any]:
    if not DIGEST_REFERENCE.fullmatch(image_reference):
        raise ValueError("image reference must be repository@sha256:<64 lowercase hex>")
    if not re.fullmatch(r"[a-f0-9]{40}", git_commit_sha):
        raise ValueError("git commit SHA must be 40 lowercase hexadecimal characters")
    if not correlation_id.strip():
        raise ValueError("correlation ID is required")
    for path in (manifest_path, sbom_path, policy_result_path):
        if not path.is_file() or path.stat().st_size == 0:
            raise ValueError(f"required deployment evidence is missing or empty: {path}")

    sbom = json.loads(sbom_path.read_text(encoding="utf-8"))
    if not isinstance(sbom, dict) or not str(sbom.get("spdxVersion", "")).startswith("SPDX-"):
        raise ValueError("SBOM must be a valid SPDX JSON document")
    policy = json.loads(policy_result_path.read_text(encoding="utf-8"))
    if not isinstance(policy, dict) or policy.get("passed") is not True or policy.get("errors") not in ([], None):
        raise ValueError("deployment policy result did not pass")

    claim: dict[str, Any] = {
        "schemaVersion": 1,
        "eventType": "deployment.proof.created",
        "correlationId": correlation_id,
        "causationId": git_commit_sha,
        "gitCommitSha": git_commit_sha,
        "imageReference": image_reference,
        "manifestSha256": _sha256_file(manifest_path),
        "sbomSha256": _sha256_file(sbom_path),
        "policyResultSha256": _sha256_file(policy_result_path),
    }
    return {**claim, "proofSha256": hashlib.sha256(_canonical(claim)).hexdigest()}


def verify_deployment_proof(
    proof: dict[str, Any],
    manifest_path: Path,
    sbom_path: Path,
    policy_result_path: Path,
) -> bool:
    proof_hash = proof.get("proofSha256")
    if not isinstance(proof_hash, str) or not SHA256.fullmatch(proof_hash):
        return False
    claim = {key: value for key, value in proof.items() if key != "proofSha256"}
    return (
        hashlib.sha256(_canonical(claim)).hexdigest() == proof_hash
        and proof.get("manifestSha256") == _sha256_file(manifest_path)
        and proof.get("sbomSha256") == _sha256_file(sbom_path)
        and proof.get("policyResultSha256") == _sha256_file(policy_result_path)
        and isinstance(proof.get("imageReference"), str)
        and DIGEST_REFERENCE.fullmatch(proof["imageReference"]) is not None
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Build and verify a KoreNet deployment proof")
    parser.add_argument("--image-reference", required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--sbom", type=Path, required=True)
    parser.add_argument("--policy-result", type=Path, required=True)
    parser.add_argument("--git-commit-sha", required=True)
    parser.add_argument("--correlation-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        proof = build_deployment_proof(
            args.image_reference,
            args.manifest,
            args.sbom,
            args.policy_result,
            args.git_commit_sha,
            args.correlation_id,
        )
        if not verify_deployment_proof(proof, args.manifest, args.sbom, args.policy_result):
            raise ValueError("generated deployment proof failed self-verification")
        args.output.write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Deployment proof passed: {proof['proofSha256']}")
        return 0
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        print(f"DEPLOYMENT PROOF FAILED: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())