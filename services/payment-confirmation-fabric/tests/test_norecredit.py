"""NO_RECREDIT register tests — spec rule 24 / §78."""

import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pcf import service  # noqa: E402
from pcf.assurance import CaseRegister  # noqa: E402
from pcf.norecredit import NoRecreditRegister  # noqa: E402

CFG = os.path.join(
    os.path.dirname(__file__), "../../../config/omegafinal/no-recredit-register.v1.yaml"
)


def _reg():
    return NoRecreditRegister.load(CFG)


def test_register_loads_with_hash():
    reg = _reg()
    assert {c.case_id for c in reg.cases} >= {
        "NRC-SBSA-ZAR-7777777.77-20261002",
        "NRC-JPM-USD-7777777.77-20261002",
        "NRC-WISE-USD-10000000-20260929",
    }
    assert len(reg.config_hash) == 64


def test_original_and_resend_uetrs_blocked():
    reg = _reg()
    for uetr, case in (
        ("1819cd40-a549-476f-80c3-d62dbfe42683", "NRC-SBSA-ZAR-7777777.77-20261002"),
        ("C2030C59-7DD3-42C3-AFDC-A5B983179615", "NRC-SBSA-ZAR-7777777.77-20261002"),
        ("cc9cf5a5-7a78-4c08-b928-e166b0216e13", "NRC-JPM-USD-7777777.77-20261002"),
        ("57d2d423-4836-4f45-b3f4-c3a8f579a0ff", "NRC-WISE-USD-10000000-20260929"),
    ):
        r = reg.check({"uetr": uetr})
        assert r["decision"] == "DO_NOT_RESUBMIT" and r["caseId"] == case


def test_instruction_pk_and_reference_blocked():
    reg = _reg()
    assert (
        reg.check({"instruction_pk": 15003})["caseId"]
        == "NRC-JPM-USD-7777777.77-20261002"
    )
    assert (
        reg.check({"external_reference": "P2398890377"})["decision"]
        == "DO_NOT_RESUBMIT"
    )


def test_new_uetr_same_beneficiary_needs_manual_review():
    r = _reg().check(
        {
            "uetr": "new-uetr",
            "creditor_account": "10277185279",
            "currency": "ZAR",
            "amount": "7777777.7700",
        }
    )
    assert r["decision"] == "MANUAL_REVIEW"
    assert r["reason"] == "POSSIBLE_RESEND_OF_NO_RECREDIT_EFFECT"


def test_amount_alone_never_matches():
    reg = _reg()
    assert reg.check({"uetr": "x", "currency": "ZAR", "amount": "7777777.77"}) is None
    assert (
        reg.check(
            {"creditor_account": "10277185279", "currency": "ZAR", "amount": "50.00"}
        )
        is None
    )


def test_unknown_identifier_kind_rejected(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("cases:\n  - caseId: X\n    identifiers:\n      names: [Bob]\n")
    try:
        NoRecreditRegister.load(str(p))
    except ValueError:
        return
    raise AssertionError("unknown identifier kind accepted")


def _assure(monkeypatch, payment, register=None, error=None):
    monkeypatch.setattr(service, "_NO_RECREDIT", register)
    monkeypatch.setattr(service, "_NO_RECREDIT_ERROR", error)
    monkeypatch.setattr(service, "CASES", CaseRegister())
    report = SimpleNamespace(convergence=None, payment_id=payment.get("uetr"))
    return service.evaluate_assurance(payment, {}, report)


def test_assurance_overrides_duplicate_guard(monkeypatch):
    out = _assure(
        monkeypatch, {"uetr": "cc9cf5a5-7a78-4c08-b928-e166b0216e13"}, register=_reg()
    )
    assert out["duplicateGuard"]["decision"] == "DO_NOT_RESUBMIT"
    assert out["duplicateGuard"]["noRecreditCase"] == "NRC-JPM-USD-7777777.77-20261002"
    assert out["noRecredit"]["match"]["matchedKind"] == "uetrs"


def test_assurance_unrelated_payment_untouched(monkeypatch):
    out = _assure(monkeypatch, {"uetr": "unrelated-uetr-1"}, register=_reg())
    assert out["noRecredit"]["match"] is None
    assert out["duplicateGuard"].get("noRecreditCase") is None


def test_assurance_register_unavailable_reported(monkeypatch):
    out = _assure(monkeypatch, {"uetr": "unrelated-uetr-2"}, error="boom")
    assert out["noRecredit"]["loadError"] == "boom"
    assert out["duplicateGuard"]["decision"] != "SAFE_TO_PROPOSE"
