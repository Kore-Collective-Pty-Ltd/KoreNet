from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "Scripts" / "validate_proving_transaction_proposal.py"
PROPOSAL = (
    REPO
    / "docs"
    / "runbooks"
    / "proving-transactions"
    / "fnb-bw-maiden-zar1-proposal.json"
)
SOURCE_PROPOSALS = [
    PROPOSAL.with_name("fnb-bw-maiden-zar1-standard-source-proposal.json"),
    PROPOSAL.with_name("fnb-bw-maiden-zar1-rmb-source-proposal.json"),
]
SPEC = importlib.util.spec_from_file_location("proving_transaction_validator", SCRIPT)
assert SPEC and SPEC.loader
VALIDATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VALIDATOR)


def proposal() -> dict:
    return json.loads(PROPOSAL.read_text(encoding="utf-8"))


def test_zar_one_proposal_is_valid_but_remains_blocked() -> None:
    value = proposal()
    assert VALIDATOR.validate_proposal(value) == []
    assert value["amount"] == "1.00"
    assert value["executable"] is False
    assert value["status"] == "BLOCKED_PENDING_HUMAN_VERIFICATION"


def test_each_treasury_source_has_a_separate_blocked_proposal() -> None:
    values = [json.loads(path.read_text(encoding="utf-8")) for path in SOURCE_PROPOSALS]
    assert [value["source"]["bank"] for value in values] == [
        "Standard Bank",
        "Rand Merchant Bank",
    ]
    assert all(VALIDATOR.validate_proposal(value) == [] for value in values)
    assert all(value["amount"] == "1.00" for value in values)
    assert all(value["executable"] is False for value in values)


def test_source_reference_drift_or_claimed_verification_fails_closed() -> None:
    value = json.loads(SOURCE_PROPOSALS[1].read_text(encoding="utf-8"))
    value["source"]["controlledReference"] = "unverified-account"
    assert "controlledReference" in " ".join(VALIDATOR.validate_proposal(value))

    value = json.loads(SOURCE_PROPOSALS[0].read_text(encoding="utf-8"))
    value["source"]["verificationStatus"] = "VERIFIED"
    assert "current bank evidence" in " ".join(VALIDATOR.validate_proposal(value))


def test_amount_above_one_rand_fails_closed() -> None:
    value = proposal()
    value["amount"] = "1.01"
    assert "no more than ZAR 1.00" in " ".join(VALIDATOR.validate_proposal(value))


def test_executable_or_execution_intent_fails_closed() -> None:
    executable = proposal()
    executable["executable"] = True
    assert "executable must be false" in VALIDATOR.validate_proposal(executable)

    intent = proposal()
    intent["executionIntentObject"] = {"requestedAction": "PAY"}
    assert "executionIntentObject" in " ".join(VALIDATOR.validate_proposal(intent))


def test_raw_account_number_fails_closed() -> None:
    value = proposal()
    value["beneficiary"]["accountNumber"] = "not-a-real-account"
    assert "accountNumber" in " ".join(VALIDATOR.validate_proposal(value))


def test_wrong_beneficiary_or_unasserted_control_fails_closed() -> None:
    wrong_beneficiary = proposal()
    wrong_beneficiary["beneficiary"]["accountSuffix"] = "0000"
    assert "beneficiary accountSuffix must be 6273" in VALIDATOR.validate_proposal(
        wrong_beneficiary
    )

    missing_control = copy.deepcopy(proposal())
    missing_control["controls"]["beneficiaryAccountVerificationRequired"] = False
    assert "beneficiaryAccountVerificationRequired" in " ".join(
        VALIDATOR.validate_proposal(missing_control)
    )