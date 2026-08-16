import importlib.util
import json
import zipfile
from pathlib import Path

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
    assert result["verifiedFiles"] == 2
    zip_path = Path(result["bundle"])
    assert zip_path.is_file()
    with zipfile.ZipFile(zip_path) as archive:
        assert set(archive.namelist()) == {
            "00-submission-manifest.json",
            "01-hsbc-uk-kore-nem-onboarding.json",
            "02-hsbc-uk-officer-response-template.json",
        }
        manifest = json.loads(archive.read("00-submission-manifest.json"))
        assert manifest["containsCredentials"] is False
        assert manifest["containsPrivateKeys"] is False
        assert manifest["containsSyntheticEvidence"] is False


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
