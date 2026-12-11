from __future__ import annotations

import importlib.util
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

SERVICE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = SERVICE_ROOT.parents[1]
sys.path.insert(0, str(SERVICE_ROOT))

from employee_activation import (
    CORE_CHECKS,
    ISSUED_CHECKS,
    REQUIRED_ELIGIBILITY_CHECKS,
    TRANSFER_CHECKS,
    checks_for_module,
    evaluate_activation,
)

_spec = importlib.util.spec_from_file_location(
    "generate_register",
    REPO_ROOT / "Scripts" / "generate_korebank_activation_register.py",
)
generate_register = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(generate_register)

KORE_ID = "12072605/05540001-348b-0a1b-03e8-003d5003d6b9"


def _row(**overrides) -> dict:
    row = {
        "employee_id": "EMP-1",
        "full_name": "Test Employee",
        "email": "employee@korenet.cloud",
        "status": "ACTIVE",
        "salary_usd": 1000,
        "kyc_status": "VERIFIED",
        "sanctions_status": "CLEAR",
        "pep_status": "CLEAR",
        "account_number": "123456789",
        "beneficial_holder": "Test Employee",
        "payslip_generated_at": None,
    }
    row.update(overrides)
    return row


# ── Generator derives, never invents ────────────────────────────────────────


def test_generator_passes_only_what_the_row_evidences() -> None:
    checks, evidence = generate_register.evaluate_employee(_row(), KORE_ID)

    assert checks["identityVerification"] == "PASS"
    assert checks["employmentRelationship"] == "PASS"
    assert checks["payrollEnrollment"] == "PASS"
    assert checks["destinationOwnership"] == "PASS"
    # Neither is present in payroll data, so neither may be claimed.
    assert checks["taxAndPayrollRecords"] == generate_register.NOT_EVIDENCED
    assert checks["providerOnboarding"] == generate_register.NOT_EVIDENCED
    assert all(evidence[name] for name in REQUIRED_ELIGIBILITY_CHECKS)


def test_provider_onboarding_is_never_passed_from_payroll_data() -> None:
    generous = _row(payslip_generated_at=datetime.now(timezone.utc))
    checks, _evidence = generate_register.evaluate_employee(generous, KORE_ID)

    assert checks["providerOnboarding"] == generate_register.NOT_EVIDENCED


@pytest.mark.parametrize(
    "mutation,check",
    [
        ({"kyc_status": "NOT_STARTED"}, "identityVerification"),
        ({"status": "TERMINATED"}, "employmentRelationship"),
        ({"salary_usd": None}, "payrollEnrollment"),
        ({"beneficial_holder": None}, "destinationOwnership"),
        ({"account_number": "  "}, "destinationOwnership"),
    ],
)
def test_missing_source_evidence_is_not_passed(mutation, check) -> None:
    checks, _evidence = generate_register.evaluate_employee(_row(**mutation), KORE_ID)

    assert checks[check] == generate_register.NOT_EVIDENCED


def test_employee_without_an_issued_koreid_is_not_activated() -> None:
    register = generate_register.build_register([_row()], {}, "operator")

    assert register["employees"] == {}
    assert register["skipped"] == [
        {"email": "employee@korenet.cloud", "reason": "NO_ACTIVE_KOREID"}
    ]


def test_duplicate_payroll_identity_is_refused_not_silently_collapsed() -> None:
    rows = [_row(employee_id="EMP-1"), _row(employee_id="EMP-2")]

    register = generate_register.build_register(
        rows, {"employee@korenet.cloud": KORE_ID}, "operator"
    )

    assert register["employees"] == {}
    assert {entry["reason"] for entry in register["skipped"]} == {
        "DUPLICATE_PAYROLL_IDENTITY"
    }


def test_generated_record_activates_core_banking_but_not_cards() -> None:
    register = generate_register.build_register(
        [_row()], {"employee@korenet.cloud": KORE_ID}, "operator"
    )
    record = register["employees"]["employee@korenet.cloud"]

    assert record["koreId"] == KORE_ID
    assert (
        evaluate_activation(
            record, employee_email=record["employeeEmail"], module="Accounts"
        )["activated"]
        is True
    )
    assert (
        evaluate_activation(
            record, employee_email=record["employeeEmail"], module="Payments"
        )["activated"]
        is True
    )
    assert (
        evaluate_activation(
            record, employee_email=record["employeeEmail"], module="Cards"
        )["activated"]
        is False
    )


def test_generated_receipt_is_complete_and_not_future_dated() -> None:
    register = generate_register.build_register(
        [_row()], {"employee@korenet.cloud": KORE_ID}, "operator"
    )
    record = register["employees"]["employee@korenet.cloud"]
    verified = datetime.fromisoformat(record["verifiedAtUtc"].replace("Z", "+00:00"))

    assert record["approvedBy"] == "operator"
    assert record["status"] == "ACTIVATED"
    assert record["employeeIdentifier"] == "EMP-1"
    assert verified <= datetime.now(timezone.utc) + timedelta(seconds=1)
    assert "crm_payroll_employees" in record["verificationSource"]


def test_generator_query_is_read_only_and_scoped_to_the_portal_domain() -> None:
    source = (
        REPO_ROOT / "Scripts" / "generate_korebank_activation_register.py"
    ).read_text(encoding="utf-8")

    # Azure SQL has no SET TRANSACTION READ ONLY: the read is SELECT-only and
    # the transaction is always rolled back, never committed.
    assert "conn.rollback()" in source
    assert ".commit(" not in source
    assert "[crm].[crm_payroll_employees]" in generate_register.EMPLOYEE_QUERY
    assert generate_register.PORTAL_EMAIL_DOMAIN == "@korenet.cloud"
    for forbidden in ("INSERT", "UPDATE ", "DELETE", "DROP", "ALTER"):
        assert forbidden not in generate_register.EMPLOYEE_QUERY.upper()


# ── Tiering ─────────────────────────────────────────────────────────────────


def test_module_tiers_require_only_the_evidence_they_depend_on() -> None:
    assert checks_for_module("Accounts") == CORE_CHECKS
    assert checks_for_module("Vault") == CORE_CHECKS
    assert checks_for_module("Payroll") == CORE_CHECKS
    assert checks_for_module("Payments") == TRANSFER_CHECKS
    assert checks_for_module("Cards") == ISSUED_CHECKS
    assert "providerOnboarding" not in CORE_CHECKS
    assert "destinationOwnership" in TRANSFER_CHECKS


def test_unknown_gated_module_demands_the_full_evidence_set() -> None:
    assert checks_for_module("SomethingNew") == REQUIRED_ELIGIBILITY_CHECKS
    assert checks_for_module(None) == REQUIRED_ELIGIBILITY_CHECKS


# ── Manifest ────────────────────────────────────────────────────────────────


def _deployment() -> dict:
    documents = yaml.safe_load_all(
        (SERVICE_ROOT / "k8s.yaml").read_text(encoding="utf-8")
    )
    return next(doc for doc in documents if doc and doc.get("kind") == "Deployment")


def test_enforcement_never_ships_without_its_register_mounted() -> None:
    container = _deployment()["spec"]["template"]["spec"]["containers"][0]
    environment = {item["name"]: item for item in container["env"]}

    assert environment["KOREBANK_REQUIRE_EMPLOYEE_ACTIVATION"]["value"] == "true"
    register_path = environment["KOREBANK_ACTIVATION_REGISTER"]["value"]

    mount = next(
        item
        for item in container["volumeMounts"]
        if item["name"] == "activation-register"
    )
    assert mount["readOnly"] is True
    assert register_path.startswith(mount["mountPath"] + "/")

    volume = next(
        item
        for item in _deployment()["spec"]["template"]["spec"]["volumes"]
        if item["name"] == "activation-register"
    )
    assert volume["secret"]["secretName"] == "korebank-activation-register"


def test_register_is_not_committed_to_the_repository() -> None:
    """The register carries employee identities; it must stay out of git."""
    ignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")

    assert "artifacts/**" in ignore
    assert not (
        REPO_ROOT / "services" / "banking-portal" / "activation-register.json"
    ).exists()
