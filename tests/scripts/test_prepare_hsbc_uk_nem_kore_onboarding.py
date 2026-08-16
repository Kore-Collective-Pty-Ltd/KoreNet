import importlib.util
import json
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "Scripts"
    / "prepare_hsbc_uk_nem_kore_onboarding.py"
)
SPEC = importlib.util.spec_from_file_location("hsbc_onboarding", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def _entity_source(tmp_path: Path) -> Path:
    source = tmp_path / "entities.py"
    source.write_text(
        """
NEM_ENTITY = {
    "legal_name": "Nature Environmental Management and Solutions Private Limited",
    "entity_code": "NEM",
    "corporate_identity_number": "NEM-REG",
    "country": "IN",
    "address": "Pune, India",
    "signatory": {"name": "NEM Signatory"},
    "treasury_config": {"initial_balance_usd": 10000000000},
}
KORE_COLLECTIVE_ENTITY = {
    "legal_name": "Kore Collective Pty Ltd",
    "entity_code": "KORE",
    "registration_number": "2020/118214/07",
    "country": "ZA",
    "address": "Old address",
    "company_documents": {"registered_office": "Old address"},
    "signatory": {"name": "Kore Signatory"},
    "treasury_config": {"initial_balance_usd": 100000000000},
}
""",
        encoding="utf-8",
    )
    return source


def test_builds_two_pending_applications_without_bank_claims(tmp_path):
    internal_values = [
        {
            "source": "public.VaultBalances",
            "recordClass": "VAULT",
            "currency": "USD",
            "amount": "10000000000.00",
            "classification": "KORENET_INTERNAL_PENDING_BANK_RECONCILIATION",
        }
    ]
    package = MODULE.build_package(
        _entity_source(tmp_path), "169 Trichardt Street", internal_values
    )

    assert package["status"] == "PENDING_BANK_ACTIVATION"
    assert [item["applicant"]["entity_code"] for item in package["applications"]] == [
        "NEM",
        "KORE",
    ]
    for application in package["applications"]:
        assert application["status"] == "PENDING_BANK_ACTIVATION"
        assert all(
            value is None for value in application["bankAssignedIdentifiers"].values()
        )
        assert application["koreNetTopology"]["balance"] is None
        assert "treasury_config" not in application["applicant"]
        assert application["openBanking"]["phase"] == "POST_ACCOUNT_ACTIVATION"

    nem = package["applications"][0]
    assert nem["koreNetTopology"]["state"] == "BANK_ONBOARDING_PENDING"
    assert nem["koreNetTopology"]["existingInternalValuesPreserved"] is False
    assert nem["koreNetTopology"]["internalReconciliationSchedule"] == []
    assert (
        "CREATE_NEW_NEM_CORPORATE_TREASURY_ACCOUNT"
        in nem["bankOfficerHandoff"]["requestedActions"]
    )

    kore = package["applications"][1]["applicant"]
    assert kore["address"] == "169 Trichardt Street"
    assert kore["company_documents"]["registered_office"] == "169 Trichardt Street"
    kore_application = package["applications"][1]
    assert kore_application["koreNetTopology"]["state"] == "PENDING_BANK_RECONCILIATION"
    assert (
        kore_application["koreNetTopology"]["existingInternalValuesPreserved"] is True
    )
    assert (
        kore_application["koreNetTopology"]["internalReconciliationSchedule"]
        == internal_values
    )
    assert (
        "RETAIN_EXISTING_KORE_ACCOUNT_RELATIONSHIP"
        in kore_application["bankOfficerHandoff"]["requestedActions"]
    )
    assert kore_application["bankOfficerHandoff"]["secretsPermittedInPackage"] is False
    assert (
        kore_application["bankOfficerHandoff"][
            "paymentInitiationRequiresSeparateApproval"
        ]
        is True
    )


def test_package_hash_changes_if_payload_changes(tmp_path):
    package = MODULE.build_package(_entity_source(tmp_path), "169 Trichardt Street")
    original_hash = package["sha256"]
    package["applications"][0]["applicant"]["address"] = "Changed"

    recalculated = MODULE.hashlib.sha256(
        json.dumps(
            {key: value for key, value in package.items() if key != "sha256"},
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    assert recalculated != original_hash


def test_response_template_is_bound_to_package_and_contains_no_bank_values(tmp_path):
    package = MODULE.build_package(_entity_source(tmp_path), "169 Trichardt Street")

    template = MODULE.build_response_template(package)

    assert template["packageId"] == package["packageId"]
    assert template["packageSha256"] == package["sha256"]
    assert template["correlationId"] == package["correlationId"]
    assert [item["entityCode"] for item in template["responses"]] == ["NEM", "KORE"]
    for response in template["responses"]:
        assert response["bankApplicationReference"] is None
        assert response["accountIdentifier"] is None
        assert response["officerApprovalReference"] is None
        assert response["apiOnboardingReference"] is None
        assert response["activationEffectiveDate"] is None
        assert response["evidenceFile"] is None
        assert response["evidenceSha256"] is None


def test_rejects_bank_assigned_identifier_before_activation(tmp_path):
    package = MODULE.build_package(_entity_source(tmp_path), "169 Trichardt Street")
    application = package["applications"][0]
    application["bankAssignedIdentifiers"]["accountNumber"] = "invented"

    try:
        MODULE._assert_safe(application)
    except ValueError as error:
        assert "Bank-assigned identifiers" in str(error)
    else:
        raise AssertionError("Expected pre-activation account number to be rejected")


def test_rejects_internal_value_without_pending_reconciliation_classification(tmp_path):
    input_path = tmp_path / "internal-values.json"
    input_path.write_text(
        json.dumps(
            [
                {
                    "source": "public.VaultBalances",
                    "recordClass": "VAULT",
                    "currency": "USD",
                    "amount": "10000000000.00",
                    "classification": "BANK_CONFIRMED",
                }
            ]
        ),
        encoding="utf-8",
    )

    try:
        MODULE._load_internal_values(input_path)
    except ValueError as error:
        assert "unsafe classification" in str(error)
    else:
        raise AssertionError("Expected unsafe balance classification to be rejected")
