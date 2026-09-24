import importlib.util
import hashlib
import json
import zipfile
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "Scripts"
    / "build_hsbc_uk_secure_submission.py"
)
SPEC = importlib.util.spec_from_file_location("hsbc_bundle", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def _entity_source(tmp_path: Path) -> Path:
    path = tmp_path / "entities.py"
    path.write_text(
        """
NEM_ENTITY = {
    "legal_name": "NEM Limited", "entity_code": "NEM",
    "corporate_identity_number": "NEM-REG", "address": "Pune",
}
KORE_COLLECTIVE_ENTITY = {
    "legal_name": "Kore Collective Pty Ltd", "entity_code": "KORE",
    "registration_number": "2020/118214/07", "address": "Old address",
    "company_documents": {"registered_office": "Old address"},
}
""",
        encoding="utf-8",
    )
    return path


def test_builds_and_verifies_exact_submission_bundle(tmp_path):
    output_dir = tmp_path / "output"

    result = MODULE.build_bundle(
        _entity_source(tmp_path), None, output_dir, "169 Trichardt Street"
    )

    assert result["status"] == "BUNDLE_VERIFIED"
    assert result["entities"] == ["NEM", "KORE"]
    assert result["verifiedFiles"] == 4
    zip_path = Path(result["bundle"])
    assert zip_path.is_file()
    with zipfile.ZipFile(zip_path) as archive:
        assert set(archive.namelist()) == {
            "00-submission-manifest.json",
            "01-hsbc-uk-kore-nem-onboarding.json",
            "02-hsbc-uk-officer-response-template.json",
            "03-kore-engagement-letter.md",
            "04-hsbc-uk-rail-requirements.json",
        }
        manifest = json.loads(archive.read("00-submission-manifest.json"))
        package = json.loads(archive.read("01-hsbc-uk-kore-nem-onboarding.json"))
        engagement = archive.read("03-kore-engagement-letter.md").decode("utf-8")
        requirements = json.loads(archive.read("04-hsbc-uk-rail-requirements.json"))
        assert manifest["containsCredentials"] is False
        assert manifest["containsPrivateKeys"] is False
        assert manifest["containsSyntheticEvidence"] is False
        assert package["packageId"] in engagement
        assert requirements["packageId"] == package["packageId"]
        assert requirements["packageSha256"] == package["sha256"]
        assert requirements["status"] == "PENDING_HSBC_RESPONSE"
        assert [item["rail"] for item in requirements["candidateRails"]] == [
            "CHAPS",
            "SWIFT",
        ]
        assert all(
            not item["productionAuthorized"] for item in requirements["candidateRails"]
        )
        assert (
            requirements["paymentInitiation"]["requestedInCurrentApplication"] is False
        )


def test_verifier_rejects_unexpected_bundle_file(tmp_path):
    output_dir = tmp_path / "output"
    result = MODULE.build_bundle(
        _entity_source(tmp_path), None, output_dir, "169 Trichardt Street"
    )
    zip_path = Path(result["bundle"])
    with zipfile.ZipFile(zip_path, "a") as archive:
        archive.writestr("unexpected.txt", "not allowed")

    try:
        MODULE.verify_bundle(zip_path)
    except ValueError as error:
        assert "unexpected file set" in str(error)
    else:
        raise AssertionError("Expected unexpected bundle file to fail")


def test_verifier_rejects_preconfirmed_hsbc_rail(tmp_path):
    output_dir = tmp_path / "output"
    result = MODULE.build_bundle(
        _entity_source(tmp_path), None, output_dir, "169 Trichardt Street"
    )
    zip_path = Path(result["bundle"])
    with zipfile.ZipFile(zip_path, "r") as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    requirements = json.loads(files["04-hsbc-uk-rail-requirements.json"])
    requirements["candidateRails"][0]["productionAuthorized"] = True
    files["04-hsbc-uk-rail-requirements.json"] = (
        json.dumps(requirements, indent=2) + "\n"
    ).encode("utf-8")
    manifest = json.loads(files["00-submission-manifest.json"])
    requirements_entry = next(
        item
        for item in manifest["files"]
        if item["name"] == "04-hsbc-uk-rail-requirements.json"
    )
    requirements_entry["bytes"] = len(files["04-hsbc-uk-rail-requirements.json"])
    requirements_entry["sha256"] = hashlib.sha256(
        files["04-hsbc-uk-rail-requirements.json"]
    ).hexdigest()
    files["00-submission-manifest.json"] = (
        json.dumps(manifest, indent=2) + "\n"
    ).encode("utf-8")
    with zipfile.ZipFile(zip_path, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)

    try:
        MODULE.verify_bundle(zip_path)
    except ValueError as error:
        assert "pre-confirm" in str(error)
    else:
        raise AssertionError("Expected pre-confirmed HSBC rail to fail")


@pytest.mark.parametrize("mutation", ["missing-manifest-entry", "duplicate-manifest-entry", "wrong-package", "requested-payment"])
def test_verifier_rejects_rehashed_contract_tampering(tmp_path, mutation):
    result = MODULE.build_bundle(_entity_source(tmp_path), None, tmp_path / "output", "test-address")
    path = Path(result["bundle"])
    with zipfile.ZipFile(path) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    manifest = json.loads(files["00-submission-manifest.json"])
    if mutation == "missing-manifest-entry":
        manifest["files"].pop()
    elif mutation == "duplicate-manifest-entry":
        manifest["files"][0] = manifest["files"][1]
    else:
        name = "04-hsbc-uk-rail-requirements.json"
        requirements = json.loads(files[name])
        if mutation == "wrong-package":
            requirements["packageId"] = "different-package"
        else:
            requirements["paymentInitiation"]["requestedInCurrentApplication"] = True
        files[name] = json.dumps(requirements).encode()
        entry = next(item for item in manifest["files"] if item["name"] == name)
        entry["sha256"] = hashlib.sha256(files[name]).hexdigest()
        entry["bytes"] = len(files[name])
    files["00-submission-manifest.json"] = json.dumps(manifest).encode()
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    with pytest.raises(ValueError):
        MODULE.verify_bundle(path)
