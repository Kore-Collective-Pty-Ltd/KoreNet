import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest

SPEC = importlib.util.spec_from_file_location(
    "fnb_account_onboard",
    Path(__file__).resolve().parents[1] / "Scripts" / "rb_fnb_account_onboard_001.py",
)
onboarding = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(onboarding)


@pytest.fixture
def parameters():
    values = {key: "TEST" for key in onboarding.REQUIRED_PARAMS}
    values.update(
        accountNumber="11111111", currency="ZAR", swiftCode="TESTZAJJ", role="TREASURY"
    )
    return values


def test_existing_callers_keep_default_custodian(parameters):
    assert onboarding.validate(parameters)["custodian"] == "KoreNet Custody"


def test_explicit_fnb_custodian_is_preserved(parameters):
    parameters["custodian"] = "FNB"
    assert onboarding.validate(parameters)["custodian"] == "FNB"


@pytest.mark.parametrize("custodian", ["", "   ", None, 42, "x" * 201])
def test_invalid_custodian_is_rejected(parameters, custodian):
    parameters["custodian"] = custodian
    with pytest.raises(SystemExit) as failure:
        onboarding.validate(parameters)
    assert failure.value.code == 2


def test_issuance_requires_explicit_boolean_and_no_preselected_koreid(parameters):
    with pytest.raises(SystemExit):
        onboarding.validate(dict(parameters, issueOwnerIdentity="true"))
    with pytest.raises(SystemExit):
        onboarding.validate(dict(parameters, issueOwnerIdentity=True))
    with pytest.raises(SystemExit):
        onboarding.validate(dict(parameters, issueOwnerIdentity=True, koreId=""))
    parameters.pop("koreId")
    onboarding.validate(dict(parameters, issueOwnerIdentity=True))


@pytest.fixture
def owner_record(parameters):
    return {
        "identity_id": "TEST-ISSUED-IDENTITY",
        "subject": parameters["accountHolder"],
        "identity_class": "LEGAL_ENTITY",
        "status": "ACTIVE",
        "claims": {"ownerId": parameters["ownerId"], "koreSlug": parameters["ownerId"]},
        "canonical_sha256": "a" * 64,
        "lick_signature_hex": "b" * 64,
    }


def test_issues_only_one_legal_entity_and_requires_readback(parameters, owner_record):
    service = Mock()
    service.list_identities.return_value = {"identities": []}
    service.issue_identity.return_value = SimpleNamespace(
        identity_id=owner_record["identity_id"]
    )
    persisted = Mock(return_value=owner_record)
    assert (
        onboarding.resolve_owner_koreid(parameters, service, persisted)
        == owner_record["identity_id"]
    )
    service.issue_identity.assert_called_once()
    assert service.issue_identity.call_args.args[1] == "LEGAL_ENTITY"
    assert service.issue_identity.call_args.args[2]["bankAuthorityGranted"] is False
    persisted.assert_called_once_with(owner_record["identity_id"])


def test_existing_matching_owner_is_reused(parameters, owner_record):
    service = Mock()
    service.list_identities.return_value = {"identities": [owner_record]}
    assert (
        onboarding.resolve_owner_koreid(parameters, service, lambda _: owner_record)
        == owner_record["identity_id"]
    )
    service.issue_identity.assert_not_called()


@pytest.mark.parametrize(
    "change",
    [{"status": "REVOKED"}, {"subject": "OTHER"}, {"identity_class": "HUMAN_USER"}],
)
def test_conflicting_owner_cannot_be_reissued(parameters, owner_record, change):
    service = Mock()
    service.list_identities.return_value = {
        "identities": [dict(owner_record, **change)]
    }
    with pytest.raises(SystemExit):
        onboarding.resolve_owner_koreid(parameters, service, lambda _: owner_record)
    service.issue_identity.assert_not_called()


def test_missing_durable_record_prevents_pairing(parameters, owner_record):
    service = Mock()
    service.list_identities.return_value = {"identities": [owner_record]}
    with pytest.raises(SystemExit):
        onboarding.resolve_owner_koreid(parameters, service, lambda _: None)


@pytest.mark.parametrize("flag", ["KORENET_DEV_VOLATILE", "KOREID_ALLOW_DEV_KEY"])
def test_live_issuance_rejects_development_mode(parameters, monkeypatch, flag):
    monkeypatch.setenv(flag, "true")
    with pytest.raises(SystemExit):
        onboarding.issue_persisted_owner(parameters)


def test_live_issuance_requires_database_before_import(parameters, monkeypatch):
    monkeypatch.delenv("KORENET_DEV_VOLATILE", raising=False)
    monkeypatch.delenv("KOREID_ALLOW_DEV_KEY", raising=False)
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
    with pytest.raises(SystemExit):
        onboarding.issue_persisted_owner(parameters)


@pytest.mark.parametrize(
    "key_name", ["KORE_LICK_HMAC_KEY", "KORENET_SIGNING_KEY", "LICK_HMAC_KEY"]
)
def test_existing_key_alias_is_passed_to_issuer(
    parameters, monkeypatch, tmp_path, key_name
):
    for name in (
        "KORENET_DEV_VOLATILE",
        "KOREID_ALLOW_DEV_KEY",
        "KORE_LICK_HMAC_KEY",
        "KORENET_SIGNING_KEY",
        "LICK_HMAC_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "TEST-CONNECTION-NOT-USED")
    monkeypatch.setenv(key_name, "test-only-signing-material")
    monkeypatch.setenv("KORENET_SOVEREIGN_EVIDENCE_DIR", str(tmp_path))
    constructor = Mock()
    store = Mock()
    monkeypatch.setitem(
        sys.modules,
        "korenet_infrastructure.sovereign.koreid_service",
        SimpleNamespace(KoreIDService=constructor, _IDENTITY_STORE=store),
    )
    resolver = Mock(return_value="TEST-ISSUED-IDENTITY")
    monkeypatch.setattr(onboarding, "resolve_owner_koreid", resolver)
    assert onboarding.issue_persisted_owner(parameters) == "TEST-ISSUED-IDENTITY"
    constructor.assert_called_once_with(
        hmac_key="test-only-signing-material", evidence_root=tmp_path
    )
    resolver.assert_called_once_with(parameters, constructor.return_value, store.get)


def test_dry_run_does_not_issue_or_connect(parameters, monkeypatch, capsys):
    parameters.pop("koreId")
    parameters.update(
        issueOwnerIdentity=True,
        custodian="FNB",
        execute=False,
        executionIntentObject={
            "runbookId": onboarding.RUNBOOK_ID,
            "requestedAction": onboarding.REQUESTED_ACTION,
            "verificationOnly": False,
        },
    )
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    issuer = Mock(side_effect=AssertionError("dry run attempted issuance"))
    connect = Mock(side_effect=AssertionError("dry run attempted database connection"))
    monkeypatch.setattr(onboarding, "issue_persisted_owner", issuer)
    monkeypatch.setattr(onboarding, "connect_postgres", connect)
    onboarding.main()
    assert json.loads(capsys.readouterr().out)["wouldIssueOwnerIdentity"] is True
    issuer.assert_not_called()
    connect.assert_not_called()


def test_issued_identity_is_linked_and_read_back_before_commit(
    parameters, monkeypatch, capsys
):
    parameters.update(
        issueOwnerIdentity=True,
        koreId=None,
        custodian="FNB",
        execute=True,
        executionIntentObject={
            "runbookId": onboarding.RUNBOOK_ID,
            "requestedAction": onboarding.REQUESTED_ACTION,
            "verificationOnly": False,
        },
    )
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "TEST-CONNECTION-NOT-USED")
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.side_effect = [
        (0,),
        None,
        None,
        None,
        None,
        (0, False, "ZAR", 0, 0, 0),
        (parameters["ownerId"], "FNB"),
        (parameters["vaultId"], "TESTZAJJ", "1111", True, False, False, False),
        (
            parameters["vaultId"],
            "TEST-ISSUED-IDENTITY",
            "TESTZAJJ",
            "1111",
            "ZAR",
            "0",
            "0",
            False,
        ),
        (0,),
    ]
    connection.__enter__.return_value = connection
    monkeypatch.setattr(onboarding, "_sql_connect", Mock(return_value=connection))
    issuer = Mock(return_value="TEST-ISSUED-IDENTITY")
    monkeypatch.setattr(onboarding, "issue_persisted_owner", issuer)
    onboarding.main()
    issuer.assert_called_once()
    connection.commit.assert_called_once()
    inserts = [
        call.args
        for call in cursor.execute.call_args_list
        if "INSERT INTO" in call.args[0]
    ]
    assert len(inserts) == 3
    assert '"PairedWallets","IssuedCards","IntegrationTags"' in inserts[0][0]
    assert inserts[2][1][2] == "TEST-ISSUED-IDENTITY"
    result = json.loads(capsys.readouterr().out)
    assert result["koreId"] == "TEST-ISSUED-IDENTITY"
    assert result["movesMoney"] is False


def test_issuance_failure_prevents_vault_inserts(parameters, monkeypatch):
    parameters.update(
        issueOwnerIdentity=True,
        koreId=None,
        execute=True,
        executionIntentObject={
            "runbookId": onboarding.RUNBOOK_ID,
            "requestedAction": onboarding.REQUESTED_ACTION,
            "verificationOnly": False,
        },
    )
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "TEST-CONNECTION-NOT-USED")
    connection = MagicMock()
    connection.__enter__.return_value = connection
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.side_effect = [(0,), None, None, None, None]
    monkeypatch.setattr(onboarding, "_sql_connect", Mock(return_value=connection))
    monkeypatch.setattr(
        onboarding,
        "issue_persisted_owner",
        Mock(side_effect=RuntimeError("test persistence failure")),
    )
    with pytest.raises(RuntimeError, match="test persistence failure"):
        onboarding.main()
    connection.commit.assert_not_called()
    assert not any(
        "INSERT INTO" in call.args[0] for call in cursor.execute.call_args_list
    )
