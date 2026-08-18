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