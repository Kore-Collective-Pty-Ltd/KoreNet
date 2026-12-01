"""Governance tests for the Euroclear registration & KYC remediation layer.

Covers the handoff acceptance criteria:
  * No operator can force EUROCLEAR_REGISTERED / SETTLED.
  * Existing instruments are not grandfathered into Euroclear status.
  * Registered instruments need verified eligibility/admission evidence.
  * Settled instruments need position evidence + MATCHED reconciliation.
  * KYC/AML failure blocks submission (incl. four-eyes).
  * Corrections create new versions; transitions are audited; failures are
    never silent (outbox + audit).
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import euroclear_governance as ecgov  # noqa: E402


@pytest.fixture()
def engine(tmp_path):
    store = ecgov.GovernanceStore(str(tmp_path), tenant="t1")
    return ecgov.GovernanceEngine(store)


def _instrument(**over):
    inst = {
        "ncd_id": "NCD-TEST-001",
        "instrument_kore_id": "KORE-NCD-TEST-001",
        "isin": "US0378331005",  # valid Apple ISIN (correct check digit)
        "cusip": "037833100",  # valid Apple CUSIP
        "currency": "USD",
        "amount": 50000000,
        "bank_name": "Test Issuer Bank",
    }
    inst.update(over)
    return inst


def _create(engine, **kw):
    params = {
        "instrument": _instrument(),
        "destination": "EUROCLEAR_BANK",
        "actor": "maker1",
    }
    params.update(kw)
    return engine.create_registration(**params)


def _approve_all_kyc(engine, rid):
    for party in ecgov.KYC_PARTIES:
        case = engine.open_kyc_case(
            rid,
            party=party,
            checks=["sanctions_screening", "PEP_screening"],
            actor="maker1",
        )
        for check in ("sanctions_screening", "PEP_screening"):
            engine.complete_kyc_check(case["id"], check, "PASSED", actor="maker1")
        engine.approve_kyc_case(case["id"], "APPROVED", actor="checker1")
        case = engine.approve_kyc_case(case["id"], "APPROVED", actor="checker2")
        assert case["status"] == "APPROVED"


def _verify_evidence(engine, rid, evidence_type, ref):
    item = engine.record_evidence(
        rid, evidence_type=evidence_type, reference=ref, actor="maker1"
    )
    return engine.verify_evidence(
        item["id"], actor="checker1", verification_source="EUROCLEAR"
    )


def test_blockchain_destination_is_not_euroclear(engine):
    assert not ecgov.is_euroclear_destination("PUBLIC_BLOCKCHAIN")
    assert ecgov.is_euroclear_destination("EUROCLEAR_BANK")
    assert ecgov.is_euroclear_destination("EUROCLEAR_DFMI_DSI")
    reg = _create(engine, destination="PUBLIC_BLOCKCHAIN")
    assert reg["euroclear_infrastructure"] == ""


def test_non_euroclear_destination_rejects_infra(engine):
    with pytest.raises(ValueError):
        _create(
            engine,
            destination="PUBLIC_BLOCKCHAIN",
            euroclear_infrastructure="EUROCLEAR_TRADITIONAL",
        )


def test_no_operator_forced_registration(engine):
    """Reaching REGISTERED without verified evidence must fail."""
    reg = _create(engine)
    engine.transition(reg["id"], "KYC_REVIEW", actor="maker1")
    with pytest.raises(ecgov.TransitionBlocked):
        engine.transition(reg["id"], "READY_FOR_SUBMISSION", actor="maker1")
    # Illegal direct jump DRAFT->REGISTERED is also blocked.
    reg2 = _create(engine, instrument=_instrument(ncd_id="NCD-TEST-002"))
    with pytest.raises(ecgov.TransitionBlocked):
        engine.transition(reg2["id"], "REGISTERED", actor="maker1")


def test_kyc_failure_blocks_submission(engine):
    reg = _create(engine)
    engine.transition(reg["id"], "KYC_REVIEW", actor="maker1")
    # All parties approved except custodian, whose case is REJECTED.
    for party in ecgov.KYC_PARTIES:
        case = engine.open_kyc_case(
            reg["id"], party=party, checks=["sanctions_screening"], actor="maker1"
        )
        if party == "custodian":
            engine.approve_kyc_case(case["id"], "REJECTED", actor="checker1")
            continue
        engine.complete_kyc_check(
            case["id"], "sanctions_screening", "PASSED", actor="maker1"
        )
        engine.approve_kyc_case(case["id"], "APPROVED", actor="checker1")
        engine.approve_kyc_case(case["id"], "APPROVED", actor="checker2")
    engine.store.update(
        "euroclear_registrations", reg["id"], {"compliance_status": "APPROVED"}
    )
    with pytest.raises(ecgov.TransitionBlocked) as blocked:
        engine.transition(reg["id"], "READY_FOR_SUBMISSION", actor="maker1")
    assert any("custodian" in f for f in blocked.value.failures)


def test_four_eyes_opener_cannot_approve(engine):
    reg = _create(engine)
    case = engine.open_kyc_case(
        reg["id"], party="issuer", checks=["sanctions_screening"], actor="maker1"
    )
    with pytest.raises(ecgov.TransitionBlocked):
        engine.approve_kyc_case(case["id"], "APPROVED", actor="maker1")


def test_four_eyes_requires_two_distinct_approvers(engine):
    reg = _create(engine)
    case = engine.open_kyc_case(
        reg["id"], party="issuer", checks=["sanctions_screening"], actor="maker1"
    )
    engine.complete_kyc_check(
        case["id"], "sanctions_screening", "PASSED", actor="maker1"
    )
    case = engine.approve_kyc_case(case["id"], "APPROVED", actor="checker1")
    assert case["status"] == "PENDING_SECOND_APPROVAL"
    with pytest.raises(ecgov.TransitionBlocked):
        engine.approve_kyc_case(case["id"], "APPROVED", actor="checker1")
    case = engine.approve_kyc_case(case["id"], "APPROVED", actor="checker2")
    assert case["status"] == "APPROVED"


def test_evidence_verification_requires_external_source(engine):
    reg = _create(engine)
    item = engine.record_evidence(
        reg["id"],
        evidence_type="EUROCLEAR_ADMISSION_CONFIRMATION",
        reference="EC-ADM-123",
        actor="maker1",
    )
    with pytest.raises(ecgov.TransitionBlocked):
        engine.verify_evidence(
            item["id"], actor="checker1", verification_source="KORENET_INTERNAL"
        )
    # Separation of duties: recorder cannot verify.
    with pytest.raises(ecgov.TransitionBlocked):
        engine.verify_evidence(
            item["id"], actor="maker1", verification_source="EUROCLEAR"
        )
    verified = engine.verify_evidence(
        item["id"], actor="checker1", verification_source="EUROCLEAR"
    )
    assert verified["status"] == "VERIFIED"


def _drive_to_eligible(engine, rid):
    engine.transition(rid, "KYC_REVIEW", actor="maker1")
    _approve_all_kyc(engine, rid)
    engine.store.update(
        "euroclear_registrations",
        rid,
        {
            "compliance_status": "APPROVED",
            "isin_externally_verified": True,
            "fields": {
                "isin": "US0378331005",
                "issuing_agent": "Agent Bank",
                "paying_agent": "Paying Bank",
            },
        },
    )
    engine.transition(rid, "READY_FOR_SUBMISSION", actor="maker1")
    engine.transition(rid, "SUBMITTED", actor="maker1")
    engine.transition(rid, "ELIGIBILITY_PENDING", actor="maker1")
    _verify_evidence(engine, rid, "EUROCLEAR_ELIGIBILITY_CONFIRMATION", "EC-ELIG-1")
    engine.transition(
        rid,
        "ELIGIBLE",
        actor="maker1",
        verification={"eligibility_status": "CONFIRMED"},
        fields_update={"verification_source": "EUROCLEAR"},
    )


def test_happy_path_to_registered(engine):
    reg = _create(engine)
    _drive_to_eligible(engine, reg["id"])
    engine.transition(reg["id"], "ISSUANCE_PENDING", actor="maker1")
    _verify_evidence(
        engine, reg["id"], "EUROCLEAR_ADMISSION_CONFIRMATION", "EC-ADM-9"
    )
    updated = engine.transition(
        reg["id"],
        "REGISTERED",
        actor="maker1",
        verification={"external_confirmation_status": "VERIFIED"},
        fields_update={
            "external_confirmation_ref": "EC-CONF-9",
            "verification_source": "EUROCLEAR",
        },
    )
    assert updated["status"] == "REGISTERED"
    assert updated["fields"]["registered_at"]


def test_registered_requires_admission_evidence(engine):
    reg = _create(engine)
    _drive_to_eligible(engine, reg["id"])
    engine.transition(reg["id"], "ISSUANCE_PENDING", actor="maker1")
    with pytest.raises(ecgov.TransitionBlocked) as blocked:
        engine.transition(
            reg["id"],
            "REGISTERED",
            actor="maker1",
            verification={"external_confirmation_status": "VERIFIED"},
        )
    assert any("ADMISSION" in f for f in blocked.value.failures)


def test_settled_requires_reconciliation_and_evidence(engine):
    reg = _create(engine)
    _drive_to_eligible(engine, reg["id"])
    engine.transition(reg["id"], "ISSUANCE_PENDING", actor="maker1")
    _verify_evidence(
        engine, reg["id"], "EUROCLEAR_ADMISSION_CONFIRMATION", "EC-ADM-9"
    )
    engine.transition(
        reg["id"],
        "REGISTERED",
        actor="maker1",
        verification={"external_confirmation_status": "VERIFIED"},
    )
    with pytest.raises(ecgov.TransitionBlocked):
        engine.transition(reg["id"], "SETTLED", actor="maker1")
    _verify_evidence(
        engine, reg["id"], "SECURITIES_SETTLEMENT_CONFIRMATION", "EC-SET-1"
    )
    _verify_evidence(
        engine, reg["id"], "CUSTODY_POSITION_STATEMENT", "CUST-1"
    )
    engine.record_reconciliation(
        reg["id"],
        securities_ref="EC-SET-1",
        cash_ref="CASH-1",
        settled_nominal=50000000,
        expected_nominal=50000000,
        custody_position=50000000,
        actor="ops1",
    )
    updated = engine.transition(
        reg["id"],
        "SETTLED",
        actor="maker1",
        fields_update={
            "securities_settlement_reference": "EC-SET-1",
            "cash_settlement_reference": "CASH-1",
            "settlement_method": "DVP",
            "settled_nominal": 50000000,
        },
    )
    assert updated["status"] == "SETTLED"
    assert updated["fields"]["settled_at"]


def test_dvp_requires_cash_reference(engine):
    reg = _create(engine)
    _drive_to_eligible(engine, reg["id"])
    engine.transition(reg["id"], "ISSUANCE_PENDING", actor="maker1")
    _verify_evidence(
        engine, reg["id"], "EUROCLEAR_ADMISSION_CONFIRMATION", "EC-ADM-9"
    )
    engine.transition(
        reg["id"],
        "REGISTERED",
        actor="maker1",
        verification={"external_confirmation_status": "VERIFIED"},
    )
    _verify_evidence(
        engine, reg["id"], "SECURITIES_SETTLEMENT_CONFIRMATION", "EC-SET-1"
    )
    _verify_evidence(engine, reg["id"], "CUSTODY_POSITION_STATEMENT", "CUST-1")
    engine.record_reconciliation(
        reg["id"], settled_nominal=50000000, expected_nominal=50000000,
        custody_position=50000000, actor="ops1",
    )
    with pytest.raises(ecgov.TransitionBlocked) as blocked:
        engine.transition(
            reg["id"],
            "SETTLED",
            actor="maker1",
            fields_update={
                "securities_settlement_reference": "EC-SET-1",
                "settlement_method": "DVP",
                "settled_nominal": 50000000,
            },
        )
    assert any("CASH_SETTLEMENT" in f for f in blocked.value.failures)


def test_amend_creates_new_version(engine):
    reg = _create(engine)
    amended = engine.amend_registration(
        reg["id"], {"fields": {"issuing_agent": "New Agent"}}, actor="maker1"
    )
    assert amended["version"] == 2
    assert len(amended["versions"]) == 1
    assert amended["versions"][0]["version"] == 1
    assert amended["fields"]["issuing_agent"] == "New Agent"


def test_failures_are_never_silent(engine):
    reg = _create(engine)
    with pytest.raises(ecgov.TransitionBlocked):
        engine.transition(reg["id"], "REGISTERED", actor="maker1")
    outbox = engine.store.records("integration_error_outbox")
    audit = engine.store.records("euroclear_audit_events")
    assert outbox, "failed transition must produce an outbox record"
    assert any(e["outcome"] == "FAIL" for e in audit)


def test_audit_events_recorded(engine):
    reg = _create(engine)
    events = engine.store.find("euroclear_audit_events", registration_id=reg["id"])
    assert any(e["event_type"] == "REGISTRATION_CREATED" for e in events)
    assert all(e["correlation_id"] for e in events)


def test_remediation_marks_existing_instruments_unverified(engine):
    inst = _instrument(include_euroclear=True)
    result = engine.remediate_instrument(inst, actor="system")
    reg = result["registration"]
    assert result["action"] == "remediated"
    assert reg["status"] == "KYC_REVIEW"
    assert reg["claimed"]["euroclear_status"] == "PENDING_EXTERNAL_VERIFICATION"
    # Idempotent — second run does not duplicate.
    again = engine.remediate_instrument(inst, actor="system")
    assert again["action"] == "already_registered"


def test_seed_initial_remediation_target(engine):
    result = ecgov.seed_initial_remediation_target(engine)
    reg = result["registration"]
    assert reg["status"] == "KYC_REVIEW"
    assert reg["instrument_koreid"] == "KORE-NCD-CHAS-54B1FB87-1B49"
    assert reg["claimed"]["euroclear_status"] == "PENDING_EXTERNAL_VERIFICATION"
    # Claimed identifiers must NOT pass the submission gate.
    with pytest.raises(ecgov.TransitionBlocked) as blocked:
        engine.transition(reg["id"], "READY_FOR_SUBMISSION", actor="maker1")
    assert blocked.value.failures
    again = ecgov.seed_initial_remediation_target(engine)
    assert again["action"] == "already_present"


def test_prohibited_event_data_rejected(engine):
    with pytest.raises(ValueError):
        engine.record_evidence(
            _create(engine)["id"],
            evidence_type="ISSUER_INCORPORATION",
            reference="ref",
            metadata={"passport_image": "b64..."},
            actor="maker1",
        )


def test_identifier_check_digits():
    assert ecgov.validate_isin_format("US0378331005")
    assert not ecgov.validate_isin_format("US0378331006")
    assert ecgov.validate_cusip_format("037833100")
    # The claimed remediation-target identifiers are syntactically well-formed
    # (check digits valid) — which is exactly why syntactic validity alone can
    # never promote a record: external verification is still required.
    assert ecgov.validate_cusip_format("CHASUS301")
    assert ecgov.validate_isin_format("USCHASUS3019")
