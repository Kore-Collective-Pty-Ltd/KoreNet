#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REQUIRED_CHECKS = (
    "BUILD", "UNIT", "INTEGRATION", "SECURITY", "CRYPTO", "POLICY",
    "AUTHORIZATION", "RECONCILIATION", "FAILURE", "CHAOS", "RECOVERY",
    "SBOM", "CONTAINER_SCAN", "DEPLOYMENT", "POST_DEPLOYMENT", "AUDIT",
)
ALLOWED_STATUSES = {"PASS", "FAIL", "BLOCKED", "NOT_RUN"}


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

    production_ready = _assigned_release(manifest.get("releaseId")) and all(check["status"] == "PASS" for check in checks)
    return {
        "schema": "korenet.omega-certification/v1",
        "releaseId": str(manifest.get("releaseId") or "UNASSIGNED"),
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "productionReady": production_ready,
        "verdict": "CERTIFIED" if production_ready else "NOT_CERTIFIED",
        "assessmentType": "INTERNAL_EVIDENCE_REVIEW",
        "externalAccreditationEstablished": False,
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
    expected = _assigned_release(report.get("releaseId")) and all(item["status"] == "PASS" for item in checks)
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