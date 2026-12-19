from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC_PATH = (
    REPO_ROOT / "config" / "runbooks" / "RB-CRM-PAYROLL-KOREID-BACKFILL-001.yaml"
)
SCRIPT_PATH = REPO_ROOT / "Scripts" / "rb_crm_payroll_koreid_backfill_001.py"

_spec = importlib.util.spec_from_file_location("rb_koreid_backfill", SCRIPT_PATH)
backfill = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(backfill)

KORE_ID = "12072605/05540001-348b-0a1b-03e8-003d5003d6b9"
OTHER_KORE_ID = "13072605/05540002-348b-0a1b-03e8-003d5003d6c0"


def _mapping_file(tmp_path: Path, rows: list[dict]) -> tuple[str, str]:
    lines = ["email,kore_id,status"]
    lines += [f"{row['email']},{row['kore_id']},{row['status']}" for row in rows]
    path = tmp_path / "allocation.csv"
    payload = ("\n".join(lines) + "\n").encode("utf-8")
    path.write_bytes(payload)
    return str(path), hashlib.sha256(payload).hexdigest()


# ── Specification ───────────────────────────────────────────────────────────


def test_specification_declares_a_non_financial_non_minting_contract() -> None:
    spec = yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))

    assert spec["runbookId"] == "RB-CRM-PAYROLL-KOREID-BACKFILL-001"
    assert spec["confirmationPhrase"].endswith(spec["runbookId"])
    contract = spec["contract"]
    for guarantee in (
        "movesMoney",
        "assertsBalance",
        "touchesVaults",
        "touchesSalary",
        "touchesScreening",
        "mintsIdentity",
    ):
        assert contract[guarantee] is False
    for control in (
        "idempotent",
        "pnrPreflightRequired",
        "approvalEnvelopeRequired",
        "confirmationPhraseRequired",
        "atomic",
    ):
        assert contract[control] is True
    # dryRunByDefault follows the declared executable posture: live-production
    # runbooks may execute directly (owner directive 2026-11-22); every other
    # posture must default to dry-run.
    assert contract["dryRunByDefault"] is (
        contract.get("executablePosture") != "live-production"
    )


def test_specification_is_not_registered_for_execution() -> None:
    """Authoring a runbook must not make it executable; registration is an owner act."""
    spec = yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))

    assert spec["implementation"]["registrationStatus"] == "PENDING_OWNER_REGISTRATION"
    executor = (
        REPO_ROOT / "Tools" / "runbook-executor" / "src" / "index.ts"
    ).read_text(encoding="utf-8")
    assert "RB-CRM-PAYROLL-KOREID-BACKFILL-001" not in executor


def test_specification_writes_only_the_identity_column() -> None:
    spec = yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))

    assert spec["persistence"]["table"] == "public.crm_payroll_employees"
    assert spec["persistence"]["columns"] == ["kore_id", "updated_at"]
    assert (
        spec["implementation"]["scriptPath"]
        == "Scripts/rb_crm_payroll_koreid_backfill_001.py"
    )


def test_script_never_writes_a_payroll_or_screening_field() -> None:
    source = SCRIPT_PATH.read_text(encoding="utf-8")
    mutated = source.split("UPDATE", 1)[1]

    for protected in (
        "salary_usd",
        "account_number",
        "status",
        "kyc_status",
        "sanctions_status",
        "beneficial_holder",
    ):
        assert f"SET {protected}" not in mutated
        assert f"{protected} =" not in mutated.split("WHERE", 1)[0]
    for forbidden in ("DELETE", "DROP ", "TRUNCATE", "ALTER "):
        assert forbidden not in source.upper()


# ── Mapping is bound by hash ────────────────────────────────────────────────


def test_mapping_loads_when_the_hash_matches(tmp_path) -> None:
    path, digest = _mapping_file(
        tmp_path,
        [
            {"email": "a@korenet.cloud", "kore_id": KORE_ID, "status": "ACTIVE"},
        ],
    )

    assert backfill.load_mapping(path, digest) == {"a@korenet.cloud": KORE_ID}


def test_changed_mapping_is_refused(tmp_path) -> None:
    path, digest = _mapping_file(
        tmp_path,
        [
            {"email": "a@korenet.cloud", "kore_id": KORE_ID, "status": "ACTIVE"},
        ],
    )
    Path(path).write_bytes(Path(path).read_bytes() + b"b@korenet.cloud,X,ACTIVE\n")

    with pytest.raises(SystemExit):
        backfill.load_mapping(path, digest)


def test_absent_mapping_is_refused(tmp_path) -> None:
    with pytest.raises(SystemExit):
        backfill.load_mapping(str(tmp_path / "absent.csv"), "0" * 64)


def test_inactive_allocations_are_ignored(tmp_path) -> None:
    path, digest = _mapping_file(
        tmp_path,
        [
            {"email": "a@korenet.cloud", "kore_id": KORE_ID, "status": "ACTIVE"},
            {"email": "b@korenet.cloud", "kore_id": OTHER_KORE_ID, "status": "REVOKED"},
            {"email": "c@korenet.cloud", "kore_id": OTHER_KORE_ID, "status": "PENDING"},
        ],
    )

    assert backfill.load_mapping(path, digest) == {"a@korenet.cloud": KORE_ID}


def test_one_email_mapped_to_two_identities_is_refused(tmp_path) -> None:
    path, digest = _mapping_file(
        tmp_path,
        [
            {"email": "a@korenet.cloud", "kore_id": KORE_ID, "status": "ACTIVE"},
            {"email": "a@korenet.cloud", "kore_id": OTHER_KORE_ID, "status": "ACTIVE"},
        ],
    )

    with pytest.raises(SystemExit):
        backfill.load_mapping(path, digest)


def test_mapping_with_no_active_rows_is_refused(tmp_path) -> None:
    path, digest = _mapping_file(
        tmp_path,
        [
            {"email": "a@korenet.cloud", "kore_id": KORE_ID, "status": "REVOKED"},
        ],
    )

    with pytest.raises(SystemExit):
        backfill.load_mapping(path, digest)


# ── Parameter gate ──────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "parameters",
    [
        {},
        {
            "executionIntentObject": {
                "runbookId": "OTHER",
                "requestedAction": "BACKFILL_CRM_PAYROLL_KOREID",
                "verificationOnly": False,
            }
        },
        {
            "executionIntentObject": {
                "runbookId": "RB-CRM-PAYROLL-KOREID-BACKFILL-001",
                "requestedAction": "SOMETHING_ELSE",
                "verificationOnly": False,
            }
        },
        {
            "executionIntentObject": {
                "runbookId": "RB-CRM-PAYROLL-KOREID-BACKFILL-001",
                "requestedAction": "BACKFILL_CRM_PAYROLL_KOREID",
                "verificationOnly": True,
            }
        },
    ],
)
def test_intent_mismatch_refuses(monkeypatch, parameters) -> None:
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))

    with pytest.raises(SystemExit):
        backfill.main()


@pytest.mark.parametrize("bad", [None, 0, -1, "12", 1.5])
def test_expected_row_count_must_be_a_positive_integer(monkeypatch, bad) -> None:
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "executionIntentObject": {
                    "runbookId": "RB-CRM-PAYROLL-KOREID-BACKFILL-001",
                    "requestedAction": "BACKFILL_CRM_PAYROLL_KOREID",
                    "verificationOnly": False,
                },
                "expectedRowCount": bad,
                "mappingSha256": "a" * 64,
            }
        ),
    )

    with pytest.raises(SystemExit):
        backfill.main()


@pytest.mark.parametrize("bad", [None, "", "short", "z" * 64, 12345])
def test_mapping_digest_must_be_a_sha256(monkeypatch, bad) -> None:
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "executionIntentObject": {
                    "runbookId": "RB-CRM-PAYROLL-KOREID-BACKFILL-001",
                    "requestedAction": "BACKFILL_CRM_PAYROLL_KOREID",
                    "verificationOnly": False,
                },
                "expectedRowCount": 1,
                "mappingSha256": bad,
            }
        ),
    )
    monkeypatch.setenv("KOREID_ALLOCATION_PATH", "/tmp/whatever.csv")

    with pytest.raises(SystemExit):
        backfill.main()


def test_disable_switch_refuses(monkeypatch) -> None:
    monkeypatch.setenv("RUNBOOK_DISABLE_CRM_PAYROLL_KOREID_BACKFILL", "true")

    with pytest.raises(SystemExit):
        backfill.main()


def test_missing_database_configuration_refuses(monkeypatch) -> None:
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "executionIntentObject": {
                    "runbookId": "RB-CRM-PAYROLL-KOREID-BACKFILL-001",
                    "requestedAction": "BACKFILL_CRM_PAYROLL_KOREID",
                    "verificationOnly": False,
                },
                "expectedRowCount": 1,
                "mappingSha256": "a" * 64,
            }
        ),
    )
    monkeypatch.setenv("KOREID_ALLOCATION_PATH", "/tmp/whatever.csv")
<<<<<<< origin/main
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
=======
    for var in (
        "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "ConnectionStrings__SqlConnection",
        "ConnectionStrings__FabricSqlDb",
        "ConnectionStrings__KoreNetDb",
        "SQL_SERVER",
        "SQL_DATABASE",
    ):
        monkeypatch.delenv(var, raising=False)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

    with pytest.raises(SystemExit):
        backfill.main()
