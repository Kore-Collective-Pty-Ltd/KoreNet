from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("omega_certification", ROOT / "Scripts/generate_omega_certification.py")
assert SPEC and SPEC.loader
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def _manifest(status: str, evidence: list[str]) -> dict:
    return {
        "schema": "korenet.omega-certification-evidence/v1",
        "releaseId": "test-release",
        "checks": {
            name: {"status": status, "evidence": evidence, "detail": "test"}
            for name in module.REQUIRED_CHECKS
        },
    }


def test_pass_without_evidence_fails_closed(tmp_path: Path) -> None:
    report = module.build_certification(tmp_path, _manifest("PASS", []))
    assert report["productionReady"] is False
    assert report["verdict"] == "NOT_CERTIFIED"
    assert all(check["status"] == "FAIL" for check in report["checks"])


def test_complete_hashed_evidence_can_certify(tmp_path: Path) -> None:
    evidence = tmp_path / "evidence.json"
    evidence.write_text(json.dumps({"passed": True}), encoding="utf-8")
    report = module.build_certification(tmp_path, _manifest("PASS", ["evidence.json"]))
    module.validate_certification(tmp_path, report)
    assert report["productionReady"] is True
    assert all(check["evidence"][0]["sha256"] for check in report["checks"])


def test_tampered_evidence_fails_independent_validation(tmp_path: Path) -> None:
    evidence = tmp_path / "evidence.json"
    evidence.write_text(json.dumps({"passed": True}), encoding="utf-8")
    report = module.build_certification(tmp_path, _manifest("PASS", ["evidence.json"]))
    evidence.write_text(json.dumps({"passed": False}), encoding="utf-8")
    with pytest.raises(ValueError, match="evidence changed"):
        module.validate_certification(tmp_path, report)


def test_forged_pass_without_evidence_is_rejected(tmp_path: Path) -> None:
    report = module.build_certification(tmp_path, _manifest("NOT_RUN", []))
    for check in report["checks"]:
        check.update(status="PASS", declaredStatus="PASS")
    report.update(productionReady=True, verdict="CERTIFIED")
    with pytest.raises(ValueError, match="PASS requires"):
        module.validate_certification(tmp_path, report)


@pytest.mark.parametrize("release", [None, "", "  ", "UNASSIGNED", " UNASSIGNED "])
def test_unassigned_release_cannot_certify(tmp_path: Path, release) -> None:
    (tmp_path / "evidence.json").write_text('{"passed":true}', encoding="utf-8")
    manifest = _manifest("PASS", ["evidence.json"])
    manifest["releaseId"] = release
    report = module.build_certification(tmp_path, manifest)
    assert report["productionReady"] is False
    module.validate_certification(tmp_path, report)


def test_external_certification_claim_is_rejected(tmp_path: Path) -> None:
    report = module.build_certification(tmp_path, _manifest("NOT_RUN", []))
    report["externalAccreditationEstablished"] = True
    with pytest.raises(ValueError, match="external accreditation"):
        module.validate_certification(tmp_path, report)


def test_independent_validation_rejects_evidence_outside_root(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "outside.json"
    outside.write_text('{"passed":true}', encoding="utf-8")
    report = module.build_certification(root, _manifest("NOT_RUN", []))
    report["checks"][0]["evidence"] = [{"path": "../outside.json", "sha256": module._sha256(outside)}]
    with pytest.raises(ValueError, match="evidence changed"):
        module.validate_certification(root, report)


@pytest.mark.parametrize("field,value", [("status", "UNKNOWN"), ("declaredStatus", "FAIL"), ("validationErrors", ["invalid proof"])])
def test_inconsistent_pass_is_rejected(tmp_path: Path, field: str, value) -> None:
    (tmp_path / "evidence.json").write_text('{"passed":true}', encoding="utf-8")
    report = module.build_certification(tmp_path, _manifest("PASS", ["evidence.json"]))
    report["checks"][0][field] = value
    with pytest.raises(ValueError):
        module.validate_certification(tmp_path, report)


def test_outputs_do_not_claim_accreditation_or_fabricate_sbom(tmp_path: Path) -> None:
    (tmp_path / "evidence.json").write_text('{"passed":true}', encoding="utf-8")
    report = module.build_certification(tmp_path, _manifest("PASS", ["evidence.json"]))
    output = tmp_path / "certification"
    module.write_outputs(tmp_path, output, report)
    sbom = json.loads((output / "SBOM.json").read_text(encoding="utf-8"))
    assert sbom["isReleaseSbom"] is False
    assert "spdxVersion" not in sbom
    assert "packages" not in sbom
    assert "external accreditation not established" in (output / "OMEGA_CERTIFICATION.md").read_text(encoding="utf-8")
    assert "NOT_RUN until receipts exist" in (output / "DEPLOYMENT_GUIDE.md").read_text(encoding="utf-8")
    assert "hashes establish local integrity only" in (output / "ASSESSMENT_LIMITATIONS.md").read_text(encoding="utf-8")