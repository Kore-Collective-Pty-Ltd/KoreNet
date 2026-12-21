import copy

import pytest
import quest_evidence
import quest_spec

SHA = "ab" * 32


def _approved_records(keys):
    register = {"evidence": []}
    for k in keys:
        rec = quest_evidence.build_record(
            claim_key=k,
            doc_type=sorted(quest_evidence.allowed_doc_types(k))[0],
            issuer="Independent Auditor LLP",
            document_sha256=f"{abs(hash(k)) % 10**8:064x}",
            document_ref="dataroom://x",
            issued_on="2026-01-01",
            submitted_by="alice",
        )
        quest_evidence.submit(register, rec)
        for who in ("bob", "carol"):
            quest_evidence.review(
                register, rec["id"], reviewer=who, decision="APPROVED", note="ok"
            )
    return quest_evidence.validate_register(register).records


@pytest.fixture()
def spec():
    return quest_spec.load_spec()


def _verify_all(spec):
    s = copy.deepcopy(spec)
    keys = [c.key for c in quest_spec.validate_spec(s).claims]
    records = _approved_records(keys)
    ids = {r["claimKey"]: r["id"] for r in records}
    s["liquidity_architecture"]["smart_contract_pools"]["depth"]["verification"] = {
        "status": "VERIFIED",
        "evidence_ref": ids["liquidity.depth"],
    }
    s["insurance"]["verification"] = {
        "status": "VERIFIED",
        "evidence_ref": ids["insurance.policy"],
    }
    for cp in s["deployment"]["counterparties"]:
        cp["verification"] = {
            "status": "VERIFIED",
            "evidence_ref": ids[f"deployment.{cp['name']}"],
        }
    return s, records


def test_committed_spec_is_valid_and_proposed(spec):
    report = quest_spec.validate_spec(spec)
    assert report.ok, report.errors
    assert spec["system"]["status"] == "PROPOSED"
    assert spec["deployment"]["phase"] == "DESIGN"


def test_committed_spec_marks_all_external_claims_unverified(spec):
    report = quest_spec.validate_spec(spec)
    keys = {c.key for c in report.claims}
    assert {
        "liquidity.depth",
        "insurance.policy",
        "deployment.US_FED",
        "deployment.JPMORGAN",
    } <= keys
    assert len(report.unverified_claims) == len(report.claims) == 11


def test_production_status_blocked_while_claims_unverified(spec):
    spec["system"]["status"] = "GLOBAL_PRODUCTION_ACTIVE"
    report = quest_spec.validate_spec(spec)
    assert not report.ok
    assert any("GLOBAL_PRODUCTION_ACTIVE blocked" in e for e in report.errors)


def test_global_scale_blocked_while_claims_unverified(spec):
    spec["deployment"]["phase"] = "GLOBAL_SCALE"
    report = quest_spec.validate_spec(spec)
    assert any("GLOBAL_SCALE blocked" in e for e in report.errors)


def test_production_allowed_once_every_claim_has_evidence(spec):
    s, records = _verify_all(spec)
    s["system"]["status"] = "GLOBAL_PRODUCTION_ACTIVE"
    s["deployment"]["phase"] = "GLOBAL_SCALE"
    assert quest_spec.validate_spec(s, records).ok


def test_verified_refs_fail_closed_without_register(spec):
    s, _ = _verify_all(spec)
    s["system"]["status"] = "GLOBAL_PRODUCTION_ACTIVE"
    report = quest_spec.validate_spec(s)
    assert not report.ok
    assert any("got NOT_IN_REGISTER" in e for e in report.errors)
    assert len(report.unverified_claims) == 11


def test_free_text_evidence_ref_is_not_enough(spec):
    spec["insurance"]["verification"] = {
        "status": "VERIFIED",
        "evidence_ref": "doc://policy",
    }
    report = quest_spec.validate_spec(spec, [])
    assert any(
        "insurance.policy: VERIFIED requires evidence_ref" in e for e in report.errors
    )


def test_evidence_for_another_claim_is_rejected(spec):
    records = _approved_records(["deployment.HSBC"])
    spec["insurance"]["verification"] = {
        "status": "VERIFIED",
        "evidence_ref": records[0]["id"],
    }
    report = quest_spec.validate_spec(spec, records)
    assert any("got WRONG_CLAIM" in e for e in report.errors)


def test_pending_evidence_does_not_verify(spec):
    register = {"evidence": []}
    rec = quest_evidence.build_record(
        claim_key="insurance.policy",
        doc_type="POLICY_SCHEDULE",
        issuer="Placing Broker Ltd",
        document_sha256=SHA,
        document_ref="dataroom://p",
        issued_on="2026-01-01",
        submitted_by="alice",
    )
    quest_evidence.submit(register, rec)
    quest_evidence.review(
        register, rec["id"], reviewer="bob", decision="APPROVED", note="ok"
    )
    records = quest_evidence.validate_register(register).records
    spec["insurance"]["verification"] = {
        "status": "VERIFIED",
        "evidence_ref": rec["id"],
    }
    report = quest_spec.validate_spec(spec, records)
    assert any("got PENDING_REVIEW" in e for e in report.errors)


def test_verified_without_evidence_is_rejected(spec):
    spec["insurance"]["verification"] = {"status": "VERIFIED", "evidence_ref": ""}
    report = quest_spec.validate_spec(spec)
    assert any("insurance.policy: VERIFIED requires" in e for e in report.errors)
    assert not next(c for c in report.claims if c.key == "insurance.policy").verified


@pytest.mark.parametrize("bad", [0, -5, "50B", True, None])
def test_coverage_limit_must_be_positive_int(spec, bad):
    spec["insurance"]["coverage"]["cyber_risk"]["limit_usd"] = bad
    assert any(
        "cyber_risk.limit_usd" in e for e in quest_spec.validate_spec(spec).errors
    )


def test_missing_section_and_bad_enums(spec):
    del spec["compliance"]
    assert "missing section: compliance" in quest_spec.validate_spec(spec).errors


def test_rail_connection_enum(spec):
    spec["liquidity_architecture"]["payment_rails"]["traditional"][0][
        "connection"
    ] = "LIVE"
    assert any(
        "payment_rails.traditional" in e for e in quest_spec.validate_spec(spec).errors
    )


def test_load_spec_missing_file(tmp_path):
    with pytest.raises(quest_spec.SpecError):
        quest_spec.load_spec(tmp_path / "nope.yaml")
