#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REQUIRED_CHECKS = (
    "BUILD", "UNIT", "INTEGRATION", "SECURITY", "CRYPTO", "POLICY",
    "AUTHORIZATION", "RECONCILIATION", "FAILURE", "CHAOS", "RECOVERY",
    "SBOM", "CONTAINER_SCAN", "DEPLOYMENT", "POST_DEPLOYMENT", "AUDIT",
)
ALLOWED_STATUSES = {"PASS", "FAIL", "BLOCKED", "NOT_RUN"}
IMAGE_LABELS = {
    "org.korenet.delivery.profile": "omegafinal",
    "org.korenet.branding.profile": "omega_full",
    "org.korenet.brand": "KoreNet",
    "org.korenet.sovereignty": "sovereign",
}
BOUNDARY_CHECKS = (
    "TLS", "AUTHENTICATION", "AUTHORIZATION", "TENANT_ISOLATION",
    "CORRELATION", "AUDIT", "TIMEOUT", "FAILURE_HANDLING",
)


def assess_images(repo_root: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    errors = []
    images = manifest.get("images")
    expected = manifest.get("expectedImages")
    if not isinstance(expected, list) or not expected or not all(isinstance(item, str) for item in expected) or len(set(expected)) != len(expected):
        return {"verified": False, "errors": ["Non-empty unique expectedImages build inventory required"], "images": []}
    if not isinstance(images, list) or not all(isinstance(item, dict) for item in images):
        return {"verified": False, "errors": ["Image evidence records required"], "images": []}
    names = [item.get("image") for item in images]
    if len(names) != len(expected) or sorted(str(name) for name in names) != sorted(expected):
        errors.append("Image evidence must cover the exact build inventory without duplicates")
    records = []
    for item in images:
        image = item.get("image")
        image_errors = []
        if not isinstance(image, str) or not re.fullmatch(r"[^\s@]+@sha256:[0-9a-f]{64}", image):
            image_errors.append("Immutable image digest required")
        path = item.get("evidence")
        evidence, path_errors = _collect_evidence(repo_root, [path] if isinstance(path, str) else [])
        image_errors.extend(path_errors)
        if not evidence:
            image_errors.append("Image evidence document required")
        else:
            try:
                document = _read_object(repo_root / evidence[0]["path"])
                if document.get("schema") != "korenet.image-assurance-evidence/v1" or document.get("image") != image or document.get("releaseId") != manifest.get("releaseId"):
                    image_errors.append("Image evidence schema, release or digest mismatch")
                labels = document.get("labels")
                if not isinstance(labels, dict) or any(labels.get(key) != value for key, value in IMAGE_LABELS.items()):
                    image_errors.append("OmegaFinal, omega_full and sovereign branding labels required")
                for group, required in (("build", ("BUILD", "SBOM", "CONTAINER_SCAN", "BRANDING")), ("ingress", BOUNDARY_CHECKS), ("egress", BOUNDARY_CHECKS)):
                    checks = document.get(group)
                    if not isinstance(checks, dict) or set(checks) != set(required):
                        image_errors.append(f"{group}: exact check coverage required")
                        continue
                    for name in required:
                        check = checks[name]
                        paths = check.get("evidence") if isinstance(check, dict) else None
                        if not isinstance(paths, list) or not paths or not all(isinstance(value, str) for value in paths):
                            image_errors.append(f"{group}/{name}: evidence required")
                            continue
                        proofs, proof_errors = _collect_evidence(repo_root, paths)
                        evidence.extend(proofs)
                        image_errors.extend(proof_errors)
                        if check.get("status") != "PASS" or check.get("image") != image or check.get("releaseId") != manifest.get("releaseId"):
                            image_errors.append(f"{group}/{name}: passing digest-bound release evidence required")
            except (ValueError, OSError):
                image_errors.append("Invalid image evidence document")
        records.append({"image": image, "verified": not image_errors, "errors": image_errors, "evidence": evidence})
    return {"verified": not errors and bool(records) and all(item["verified"] for item in records), "errors": errors, "images": records}


def _assigned_release(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and value.strip() != "UNASSIGNED"


def _read_object(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _collect_evidence(repo_root: Path, names: list[str]) -> tuple[list[dict[str, str]], list[str]]:
    records: list[dict[str, str]] = []
    errors: list[str] = []
    for name in names:
        candidate = (repo_root / name).resolve()
        try:
            relative = candidate.relative_to(repo_root.resolve()).as_posix()
        except ValueError:
            errors.append(f"evidence path escapes repository: {name}")
            continue
        if not candidate.is_file():
            errors.append(f"evidence file missing: {relative}")
            continue
        if candidate.stat().st_size == 0:
            errors.append(f"evidence file empty: {relative}")
            continue
        records.append({"path": relative, "sha256": _sha256(candidate)})
    return records, errors


def build_certification(repo_root: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    if manifest.get("schema") != "korenet.omega-certification-evidence/v1":
        raise ValueError("unsupported certification evidence schema")
    supplied = manifest.get("checks")
    if not isinstance(supplied, dict):
        raise ValueError("checks must be an object")
    if set(supplied) != set(REQUIRED_CHECKS):
        missing = sorted(set(REQUIRED_CHECKS) - set(supplied))
        extra = sorted(set(supplied) - set(REQUIRED_CHECKS))
        raise ValueError(f"certification checks mismatch; missing={missing}, extra={extra}")

    checks: list[dict[str, Any]] = []
    for name in REQUIRED_CHECKS:
        source = supplied[name]
        if not isinstance(source, dict):
            raise ValueError(f"{name} must be an object")
        status = source.get("status")
        if status not in ALLOWED_STATUSES:
            raise ValueError(f"{name} has invalid status {status!r}")
        evidence_names = source.get("evidence")
        if not isinstance(evidence_names, list) or not all(isinstance(item, str) for item in evidence_names):
            raise ValueError(f"{name} evidence must be a string array")
        evidence, errors = _collect_evidence(repo_root, evidence_names)
        effective_status = status
        if status == "PASS" and (not evidence or errors):
            effective_status = "FAIL"
            errors.append("PASS requires at least one present, non-empty evidence file")
        checks.append({
            "name": name,
            "status": effective_status,
            "declaredStatus": status,
            "detail": str(source.get("detail") or ""),
            "evidence": evidence,
            "validationErrors": errors,
        })

    image_assurance = assess_images(repo_root, manifest)
    production_ready = _assigned_release(manifest.get("releaseId")) and all(check["status"] == "PASS" for check in checks) and image_assurance["verified"]
    return {
        "schema": "korenet.omega-certification/v1",
        "releaseId": str(manifest.get("releaseId") or "UNASSIGNED"),
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "productionReady": production_ready,
        "verdict": "CERTIFIED" if production_ready else "NOT_CERTIFIED",
        "assessmentType": "INTERNAL_EVIDENCE_REVIEW",
        "externalAccreditationEstablished": False,
        "imageAssurance": image_assurance,
        "imageScope": {"expectedImages": manifest.get("expectedImages"), "images": manifest.get("images")},
        "checks": checks,
    }


def validate_certification(repo_root: Path, report: dict[str, Any]) -> None:
    if report.get("schema") != "korenet.omega-certification/v1":
        raise ValueError("unsupported certification report schema")
    if report.get("assessmentType") != "INTERNAL_EVIDENCE_REVIEW" or report.get("externalAccreditationEstablished") is not False:
        raise ValueError("report cannot establish external accreditation")
    checks = report.get("checks")
    if not isinstance(checks, list) or not all(isinstance(item, dict) for item in checks) or [item.get("name") for item in checks] != list(REQUIRED_CHECKS):
        raise ValueError("certification report check order or coverage is invalid")
    for check in checks:
        if check.get("status") not in ALLOWED_STATUSES or check.get("declaredStatus") not in ALLOWED_STATUSES:
            raise ValueError("invalid certification check status")
        records = check.get("evidence")
        errors = check.get("validationErrors")
        if not isinstance(records, list) or not isinstance(errors, list) or not all(isinstance(error, str) for error in errors):
            raise ValueError("invalid certification evidence or errors")
        if check["status"] == "PASS" and (not records or errors or check["declaredStatus"] != "PASS"):
            raise ValueError("PASS requires validated evidence and a matching declaration")
        for evidence in records:
            if not isinstance(evidence, dict) or set(evidence) != {"path", "sha256"} or not all(isinstance(value, str) for value in evidence.values()):
                raise ValueError("invalid certification evidence record")
            collected, path_errors = _collect_evidence(repo_root, [evidence["path"]])
            if path_errors or collected != [evidence]:
                raise ValueError(f"certification evidence changed: {evidence['path']}")
    image_scope = report.get("imageScope")
    if not isinstance(image_scope, dict):
        raise ValueError("Image scope required")
    assessed = assess_images(repo_root, {**image_scope, "releaseId": report.get("releaseId")})
    if report.get("imageAssurance") != assessed:
        raise ValueError("Image assurance evidence changed or report is inconsistent")
    expected = _assigned_release(report.get("releaseId")) and all(item["status"] == "PASS" for item in checks) and assessed["verified"]
    if report.get("productionReady") is not expected:
        raise ValueError("productionReady does not match required check results")
    if report.get("verdict") != ("CERTIFIED" if expected else "NOT_CERTIFIED"):
        raise ValueError("certification verdict is inconsistent")


def _table(checks: list[dict[str, Any]]) -> str:
    rows = ["| Gate | Status | Evidence | Detail |", "|---|---|---:|---|"]
    for check in checks:
        detail = check["detail"].replace("|", "\\|")
        rows.append(f"| {check['name']} | {check['status']} | {len(check['evidence'])} | {detail} |")
    return "\n".join(rows)


def _write_report(path: Path, title: str, report: dict[str, Any], names: set[str]) -> None:
    checks = [item for item in report["checks"] if item["name"] in names]
    path.write_text(
        f"# {title}\n\nRelease: `{report['releaseId']}`\n"
        "Internal evidence review only; not external accreditation or sovereign certification.\n\n"
        f"Verdict: **{report['verdict']}**\n\n{_table(checks)}\n\n"
        "Evidence hashes and validation errors are authoritative in `OMEGA_CERTIFICATION.json`.\n",
        encoding="utf-8",
    )


def _catalog(repo_root: Path, patterns: tuple[str, ...]) -> list[str]:
    found: set[str] = set()
    excluded = {".git", "bin", "obj", "node_modules", "LogicAppsNew", "certification"}
    for pattern in patterns:
        found.update(
            path.relative_to(repo_root).as_posix()
            for path in repo_root.glob(pattern)
            if path.is_file() and excluded.isdisjoint(path.relative_to(repo_root).parts)
        )
    return sorted(found)


def write_outputs(repo_root: Path, output_dir: Path, report: dict[str, Any]) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "OMEGA_CERTIFICATION.json"
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    validate_certification(repo_root, _read_object(json_path))
    (output_dir / "OMEGA_CERTIFICATION.md").write_text(
        f"# OMEGA Certification\n\nProduction ready: **{str(report['productionReady']).lower()}**\n"
        "Assessment: **Internal evidence review only; external accreditation not established.**\n\n"
        f"Verdict: **{report['verdict']}**\n\n{_table(report['checks'])}\n",
        encoding="utf-8",
    )
    _write_report(output_dir / "SECURITY_REPORT.md", "Security Report", report,
                  {"SECURITY", "POLICY", "AUTHORIZATION", "CONTAINER_SCAN", "AUDIT"})
    _write_report(output_dir / "CRYPTOGRAPHY_REPORT.md", "Cryptography Report", report, {"CRYPTO"})
    _write_report(output_dir / "RECONCILIATION_REPORT.md", "Reconciliation Report", report, {"RECONCILIATION"})
    _write_report(output_dir / "DISASTER_RECOVERY_REPORT.md", "Disaster Recovery Report", report,
                  {"FAILURE", "CHAOS", "RECOVERY"})

    sbom_check = next(item for item in report["checks"] if item["name"] == "SBOM")
    (output_dir / "SBOM.json").write_text(json.dumps({
        "schema": "korenet.sbom-evidence-index/v1",
        "releaseId": report["releaseId"],
        "isReleaseSbom": False,
        "certificationStatus": sbom_check["status"],
        "evidence": sbom_check["evidence"],
        "comment": "Evidence index only, never an SPDX/CycloneDX SBOM. Validate the referenced release SBOM independently, even when the declared gate is PASS.",
    }, indent=2) + "\n", encoding="utf-8")

    catalog_specs = {
        "API_CONTRACT.md": ("API Contract Catalog", ("**/*openapi*.json", "**/*openapi*.yaml", "**/*openapi*.yml")),
        "RUNBOOK_INDEX.md": ("Runbook Index", ("config/runbooks/*", "docs/runbooks/*")),
        "KRPT_CATALOG.md": ("KRPT Catalog", ("**/*KRPT*.json", "**/*krpt*.json", "**/*KRPT*.md", "**/*krpt*.md")),
        "LOGICAPP_CATALOG.md": ("Logic App Catalog", ("LogicApps*/**/*.json", "logicapps*/**/*.json")),
    }
    for filename, (title, patterns) in catalog_specs.items():
        entries = _catalog(repo_root, patterns)
        body = "\n".join(f"- [{item}](../{item})" for item in entries) or "No matching repository records found."
        (output_dir / filename).write_text(f"# {title}\n\nGenerated from repository records.\n\n{body}\n", encoding="utf-8")

    (output_dir / "DEPLOYMENT_GUIDE.md").write_text(
        "# Omega Deployment Guide\n\n1. Assign a release and define its scope, applicable standards and accountable reviewers.\n"
        "2. Collect pre-deployment evidence; independently review its results, release binding, freshness and provenance.\n"
        "3. Generate the report with DEPLOYMENT and POST_DEPLOYMENT marked NOT_RUN until receipts exist. The final verdict remains NOT_CERTIFIED.\n"
        "4. Obtain separate deployment authorization through the existing governed workflow; this report does not grant execution authority.\n"
        "5. Capture deployment, rollback/health and post-deployment receipts. Bind all required evidence, regenerate and independently validate.\n"
        "6. Require all internal gates for final readiness. External certification requires the named assessor and applicable standard; this generator cannot issue it.\n",
        encoding="utf-8",
    )
    (output_dir / "OPERATIONS_MANUAL.md").write_text(
        "# Omega Operations Manual\n\nState promotions require verified evidence and TruthGuard approval. "
        "On failure: contain the affected domain, preserve the evidence chain, reject replay, reconcile against independent records, "
        "attribute the command identity, and resume only after recovery evidence passes certification.\n",
        encoding="utf-8",
    )
    (output_dir / "ASSESSMENT_LIMITATIONS.md").write_text(
        "# Assessment Limitations\n\nThis is an internal evidence inventory, not sovereign certification or external accreditation.\n\n"
        "File existence and hashes establish local integrity only. They do not prove test success, signer identity, release applicability, freshness, completeness, "
        "tenant isolation, regulatory compliance or bank settlement. Declared PASS results require accountable independent human review.\n\n"
        "Before external assessment, supply the standard and version, jurisdiction, legal entity, system and release scope, accredited assessor, "
        "control mapping, evidence retention policy and signed assessment decision. None can be inferred from branding or generated seals.\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate fail-closed Omega certification reports")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    repo_root = args.repo_root.resolve()
    manifest_path = args.manifest or repo_root / "config/certification/omega-certification-evidence.v1.json"
    output_dir = args.output_dir or repo_root / "certification"
    report = build_certification(repo_root, _read_object(manifest_path))
    write_outputs(repo_root, output_dir, report)
    print(json.dumps({"verdict": report["verdict"], "productionReady": report["productionReady"], "output": str(output_dir)}))
    return 0 if report["productionReady"] else 2


if __name__ == "__main__":
    raise SystemExit(main())