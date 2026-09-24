import importlib.util
import json
import sys
from copy import deepcopy
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "Scripts"
    / "validate_hsbc_uk_activation_response.py"
)
SPEC = importlib.util.spec_from_file_location("hsbc_response", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def _package():
    package = {
        "packageId": "PKG-1",
        "correlationId": "corr-1",
        "status": "PENDING_BANK_ACTIVATION",
        "applications": [
            {
                "applicationId": "APP-NEM",
                "applicant": {"entity_code": "NEM"},
                "koreNetTopology": {
                    "state": "BANK_ONBOARDING_PENDING",
                    "existingInternalValuesPreserved": False,
                },
            },
            {
                "applicationId": "APP-KORE",
                "applicant": {"entity_code": "KORE"},
                "koreNetTopology": {
                    "state": "PENDING_BANK_RECONCILIATION",
                    "existingInternalValuesPreserved": True,
                },
            },
        ],
    }
    package["sha256"] = MODULE._canonical_package_hash(package)
    return package


def _response(evidence_dir):
    package = _package()
    for code in ("NEM", "KORE"):
        (evidence_dir / f"{code.lower()}-hsbc-response.bin").write_bytes(
            f"HSBC evidence for {code}".encode()
        )
    return {
        "sourceChannel": "HSBC_SECURE_CHANNEL",
        "packageId": "PKG-1",
        "packageSha256": package["sha256"],
        "correlationId": "corr-1",
        "responses": [
            {
                "entityCode": code,
                "applicationId": f"APP-{code}",
                "bankApplicationReference": f"HSBC-REF-{code}",
                "accountIdentifier": f"HSBC-ACCOUNT-{code}",
                "officerApprovalReference": f"HSBC-OFFICER-{code}",
                "apiOnboardingReference": f"HSBC-API-{code}",
                "activationEffectiveDate": "2026-08-15",
                "evidenceFile": f"{code.lower()}-hsbc-response.bin",
                "evidenceSha256": MODULE.hashlib.sha256(
                    f"HSBC evidence for {code}".encode()
                ).hexdigest(),
            }
            for code in ("NEM", "KORE")
        ],
    }


def test_valid_response_creates_verification_proposal_without_mutation(tmp_path):
    result = MODULE.validate_response(_package(), _response(tmp_path), tmp_path)

    assert result["status"] == "BANK_RESPONSE_RECEIVED_PENDING_VERIFICATION"
    assert result["financialStateMutated"] is False
    assert [item["entityCode"] for item in result["bindings"]] == ["NEM", "KORE"]
    assert result["bindings"][1]["internalValuesPreserved"] is True
    assert "VERIFY_HSBC_RESPONSE_PROVENANCE" in result["nextRequiredActions"]


def test_rejects_wrong_package_hash(tmp_path):
    response = _response(tmp_path)
    response["packageSha256"] = "c" * 64

    try:
        MODULE.validate_response(_package(), response, tmp_path)
    except ValueError as error:
        assert "package hash" in str(error)
    else:
        raise AssertionError("Expected package hash mismatch to fail")


def test_rejects_tampered_package_content(tmp_path):
    package = _package()
    package["applications"][0]["koreNetTopology"]["state"] = "ACTIVE"

    try:
        MODULE.validate_response(package, _response(tmp_path), tmp_path)
    except ValueError as error:
        assert "content hash" in str(error)
    else:
        raise AssertionError("Expected tampered package content to fail")


def test_rejects_placeholder_bank_identifier(tmp_path):
    response = _response(tmp_path)
    response["responses"][0]["accountIdentifier"] = "REPLACE_ME"

    try:
        MODULE.validate_response(_package(), response, tmp_path)
    except ValueError as error:
        assert "accountIdentifier" in str(error)
    else:
        raise AssertionError("Expected placeholder identifier to fail")


def test_rejects_fixture_bank_identifier(tmp_path):
    response = _response(tmp_path)
    response["responses"][0]["accountIdentifier"] = "FIXTURE-ACCOUNT-NEM"

    try:
        MODULE.validate_response(_package(), response, tmp_path)
    except ValueError as error:
        assert "accountIdentifier" in str(error)
    else:
        raise AssertionError("Expected fixture identifier to fail")


def test_rejects_duplicate_entity_response(tmp_path):
    response = deepcopy(_response(tmp_path))
    response["responses"][1] = deepcopy(response["responses"][0])

    try:
        MODULE.validate_response(_package(), response, tmp_path)
    except ValueError as error:
        assert "duplicate entity" in str(error)
    else:
        raise AssertionError("Expected duplicate entity response to fail")


def test_cli_rejection_is_structured_and_creates_no_output(
    tmp_path, capsys, monkeypatch
):
    package_path = tmp_path / "package.json"
    response_path = tmp_path / "response.json"
    output_path = tmp_path / "result.json"
    package_path.write_text(json.dumps(_package()), encoding="utf-8")
    response = _response(tmp_path)
    response["responses"][0]["accountIdentifier"] = None
    response_path.write_text(json.dumps(response), encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(SCRIPT),
            "--package",
            str(package_path),
            "--response",
            str(response_path),
            "--evidence-dir",
            str(tmp_path),
            "--output",
            str(output_path),
        ],
    )

    assert MODULE.main() == 2
    rejection = json.loads(capsys.readouterr().err)
    assert rejection["status"] == "REJECTED"
    assert rejection["correlationId"] == "corr-1"
    assert rejection["financialStateMutated"] is False
    assert rejection["outputCreated"] is False
    assert not output_path.exists()


def test_rejects_evidence_hash_mismatch(tmp_path):
    response = _response(tmp_path)
    response["responses"][0]["evidenceSha256"] = "b" * 64

    try:
        MODULE.validate_response(_package(), response, tmp_path)
    except ValueError as error:
        assert "evidence file hash" in str(error)
    else:
        raise AssertionError("Expected evidence hash mismatch to fail")


def test_rejects_empty_evidence_file(tmp_path):
    response = _response(tmp_path)
    evidence_path = tmp_path / response["responses"][0]["evidenceFile"]
    evidence_path.write_bytes(b"")
    response["responses"][0]["evidenceSha256"] = MODULE.hashlib.sha256(b"").hexdigest()

    try:
        MODULE.validate_response(_package(), response, tmp_path)
    except ValueError as error:
        assert "evidenceFile is empty" in str(error)
    else:
        raise AssertionError("Expected empty evidence to fail")


def test_rejects_invalid_activation_date(tmp_path):
    response = _response(tmp_path)
    response["responses"][0]["activationEffectiveDate"] = "2026-02-30"

    try:
        MODULE.validate_response(_package(), response, tmp_path)
    except ValueError as error:
        assert "valid calendar date" in str(error)
    else:
        raise AssertionError("Expected invalid activation date to fail")


def test_rejects_evidence_path_traversal(tmp_path):
    outside = tmp_path.parent / "outside-hsbc-response.bin"
    outside.write_bytes(b"outside")
    response = _response(tmp_path)
    response["responses"][0]["evidenceFile"] = "../outside-hsbc-response.bin"
    response["responses"][0]["evidenceSha256"] = MODULE.hashlib.sha256(
        b"outside"
    ).hexdigest()

    try:
        MODULE.validate_response(_package(), response, tmp_path)
    except ValueError as error:
        assert "escapes evidence directory" in str(error)
    else:
        raise AssertionError("Expected evidence path traversal to fail")
