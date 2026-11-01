import copy

import pytest
import quest_spec


@pytest.fixture()
def spec():
    return quest_spec.load_spec()


def _verify_all(spec):
    s = copy.deepcopy(spec)
    s["liquidity_architecture"]["smart_contract_pools"]["depth"]["verification"] = {
        "status": "VERIFIED",
        "evidence_ref": "doc://tvl",
    }
    s["insurance"]["verification"] = {
        "status": "VERIFIED",
        "evidence_ref": "doc://policy",
    }
    for cp in s["deployment"]["counterparties"]:
        cp["verification"] = {
            "status": "VERIFIED",
            "evidence_ref": f"doc://{cp['name']}",
        }
    return s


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
    s = _verify_all(spec)
    s["system"]["status"] = "GLOBAL_PRODUCTION_ACTIVE"
    s["deployment"]["phase"] = "GLOBAL_SCALE"
    assert quest_spec.validate_spec(s).ok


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
