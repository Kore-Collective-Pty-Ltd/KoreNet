"""Authority/readiness/money/controls tests — addendum §112-§153."""

import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pcf import authority, money  # noqa: E402
from pcf.authority import (  # noqa: E402
    AuthoritativeEvidenceRegistry,
    BankIntegrationContract,
    ExceptionOwnership,
    FinancialEffectLock,
    SafetyControls,
    attest_access,
    check_clock_drift,
    compatibility_check,
    evidence_lineage,
    evidence_receipt,
    expiry_forecast,
    financial_effect_id,
    golive_readiness_report,
    monotonic_check,
)
from pcf.evidence_access import BankEvidenceAccessProfile, CapabilityStatus  # noqa: E402

CFG = os.path.join(
    os.path.dirname(__file__),
    "../../../config/omegafinal/bank-evidence-authority.v1.yaml",
)


# ------------------------------------------------------------- §112 registry

def test_authority_registry_wildcard_and_override():
    reg = AuthoritativeEvidenceRegistry.load(CFG)
    e = reg.authority_for("WISE", "settlementFinal")  # wildcard
    assert e.authoritative_source == "settlement.settlement_confirmation"
    fnb = reg.authority_for("FNB", "customerLedgerPosted")  # bank override
    assert fnb.authoritative_source == "ksscp.sftp.camt053"
    assert reg.is_authoritative("FNB", "customerLedgerPosted", "ksscp.sftp.camt053")
    assert reg.is_authoritative("FNB", "customerLedgerPosted", "settlement.inward_statement_entries")  # fallback
    assert not reg.is_authoritative("FNB", "customerLedgerPosted", "railsync.canonical_payment")  # internal never
    assert reg.authority_for("FNB", "notALeg") is None


# ------------------------------------------------------------- §113 lineage

def test_lineage_answers_why():
    from pcf.convergence import evaluate_convergence
    from pcf.profiles import PROFILES
    ev = {"bank_acks": [{"id": 1, "status": "ACCP", "ack_ref": "A1", "ack_at": "t"}]}
    conv = evaluate_convergence({"kore_id": "K", "uetr": "u"}, ev, PROFILES["default"])
    reg = AuthoritativeEvidenceRegistry.load(CFG)
    leg = next(l for l in conv.legs.values() if l.leg.value == "bankAccepted")
    lin = evidence_lineage(
        leg="bankAccepted", leg_result=leg, bank="default",
        authority_entry=reg.authority_for("default", "bankAccepted"),
    )
    assert lin["bankSource"] == "settlement.bank_ack"
    assert "believed because" in lin["answer"]


def test_lineage_honest_when_unproven():
    lin = evidence_lineage(leg="visible", leg_result=None, bank="FNB",
                           authority_entry=None)
    assert "not believed" in lin["answer"]


# ------------------------------------------------------------- §114 receipt

def test_evidence_receipt_has_all_fields():
    r = evidence_receipt(
        evidence_id="ev-1", source="bank_api", retrieved_at="t1",
        effective_at="t0", content_hash="h", previous_hash="p",
        bank_agent="fnb-agent", trace_id="tr", flight_recorder_ref="fr-1",
    )
    assert r["hash"] == "h" and r["previousHash"] == "p"
    assert len(r["receiptHash"]) == 64
    assert r["flightRecorderReference"] == "fr-1"


# ------------------------------------------------- §115-§117 money conservation

def test_conservation_check_balanced_and_exception():
    ok = money.conservation_check(
        source_value="1000.00", destination_value="990.00",
        authorised_fees="10.00")
    assert ok.conserved and ok.residual == 0
    bad = money.conservation_check(
        source_value="1000.00", destination_value="990.00",
        authorised_fees="5.00")
    assert not bad.conserved
    assert bad.exception == "VALUE_CONSERVATION_EXCEPTION"
    assert bad.residual == money.money("5.00")


def test_no_float_money_and_fx_deterministic():
    fx = money.FxConversion("USD", "ZAR", money.money("18.5", scale="0.0001"), "bankrate/feed")
    out = fx.convert(money.money("1000.00"))
    assert out == money.money("18500.00")
    assert fx.as_dict()["rateSource"] == "bankrate/feed"
    try:
        money.money("not-money")
        assert False
    except ValueError:
        pass


def test_double_entry_amounts_must_match():
    out = money.double_entry_validate([
        {"name": "settlement", "debit": "1000.00", "credit": "1000.00"},
        {"name": "nostro", "debit": "1000.00", "credit": "999.00"},  # imbalance
    ])
    assert not out["balanced"]
    assert out["exception"] == "DOUBLE_ENTRY_IMBALANCE"


# ----------------------------------------------------- §118-§121 time/monotonic

def test_clock_drift_warning():
    now = datetime.now(timezone.utc)
    warn = check_clock_drift("bank-agent-1", (now - timedelta(seconds=60)).isoformat(), now=now)
    assert warn and warn["alert"] == "CLOCK_INTEGRITY_WARNING"
    ok = check_clock_drift("bank-agent-1", now.isoformat(), now=now)
    assert ok is None


def test_monotonic_state_policy():
    assert monotonic_check("PROVEN", "UNOBSERVED") == "STATE_CHANGE_AFTER_FINALITY"
    assert monotonic_check("PROVEN", "REFUTED") is None  # new counter-evidence is allowed
    assert monotonic_check("UNOBSERVED", "PROVEN") is None


# ----------------------------------------------- §126-§127 effect id + lock

def test_financial_effect_id_stable():
    p = {"kore_id": "K", "uetr": "u", "amount": "100", "currency": "ZAR",
         "creditor_name": "Ben"}
    assert financial_effect_id(p) == financial_effect_id(dict(p))
    assert financial_effect_id(p) != financial_effect_id(dict(p, amount="200"))


def test_effect_lock_blocks_resubmit():
    lock = FinancialEffectLock()
    lock.acquire("FE-1", reason="ambiguous acceptance", correlation_id="c1")
    assert lock.is_locked("FE-1")
    assert lock.release("FE-1", actor="ops", reason="bank confirmed rejected")
    assert not lock.is_locked("FE-1")


# ------------------------------------------------------- §128-§132 controls

def test_safe_mode_preserves_observation():
    s = SafetyControls()
    s.pause_bank_execution("FNB", initiator="ops", reason="bank API degraded")
    assert s.execution_paused("FNB") and s.observation_active("FNB")
    assert not s.execution_paused("ABSA")  # §129 — pause is bank-scoped
    s.engage_safe_mode(initiator="ops", reason="maintenance")
    assert s.safe_mode
    assert s.execution_paused("ABSA")  # §128 — global pause on execution
    assert s.observation_active("ABSA")  # §131 — never blinded


def test_kill_switch_requires_authorisation():
    s = SafetyControls()
    try:
        s.engage_kill_switch(initiator="x", authorisation="", reason="r",
                             scope="global", affected_banks=[], affected_rails=[],
                             recovery_requirements="")
        assert False, "unauthorised kill switch must fail"
    except PermissionError:
        pass
    rec = s.engage_kill_switch(initiator="owner", authorisation="CONFIRM-123",
                               reason="fraud pattern", scope="global",
                               affected_banks=["FNB"], affected_rails=["SAMOS_RTGS"],
                               recovery_requirements="review + re-enable")
    assert rec["initiator"] == "owner" and rec["affectedBanks"] == ["FNB"]
    assert any(j["type"] == "GLOBAL_KILL_SWITCH" for j in s.journal())


# ------------------------------------------------- §137-§141 readiness ladder

def test_readiness_vector_never_false_green():
    p = BankEvidenceAccessProfile(
        bank="FNB",
        capabilities={
            "SETTLEMENT_STATUS": CapabilityStatus.AVAILABLE_AUTHORISED,
            "GL_ENTRY": CapabilityStatus.AVAILABLE_AUTHORISED,
            "CUSTOMER_LEDGER": CapabilityStatus.AVAILABLE_AUTHORISED,
        },
        authentication_method="SFTP_KEY",
        network_path="SFTP",
        channels=({"type": "sftp"},),
    )
    rv = authority.bank_readiness_vector(p)
    # observable core but no visibility/availability → EVIDENCE_LIMITED, §141
    assert rv["observabilityClass"] == "EVIDENCE_LIMITED"
    assert not rv["omegafinalReady"]
    assert rv["explicitLimitation"]


def test_golive_report_statuses():
    empty = BankEvidenceAccessProfile(bank="EMPTY_BANK")
    out = golive_readiness_report([empty])
    assert out["banks"][0]["status"] == "BLOCKED"
    assert out["banks"][0]["missingComponents"]


# ----------------------------------------------------- §134-§135 attestation

def test_attestation_and_expiry_forecast():
    p = BankEvidenceAccessProfile(bank="FNB", expiry="2026-10-20T00:00:00Z")
    att = attest_access(p, observed={"last_successful_auth": "2026-10-02T09:00Z"})
    assert att["bank"] == "FNB" and att["lastSuccessfulAuth"]
    soon = expiry_forecast([p], now=datetime(2026, 10, 10, tzinfo=timezone.utc), horizon_days=30)
    assert soon and soon[0]["alert"] == "KRPT.BEV.CREDENTIAL_EXPIRING"


# ----------------------------------------------------- §146-§150 misc records

def test_incident_snapshot_and_exception_ownership():
    snap = authority.incident_snapshot(
        payment_key="P", recorder_ref={"headHash": "h"},
        twin={"observedState": "X"}, config_hashes={"cfg": "1"},
        agent_health={}, evidence_health={})
    assert snap["snapshotHash"] and snap["type"] == "INCIDENT_SNAPSHOT"
    orphan = ExceptionOwnership(exception_id="e1", kind="HOLD")
    assert orphan.orphaned  # no owner, no watcher → OWNER_REQUIRED
    watched = ExceptionOwnership(exception_id="e2", kind="HOLD", watcher="pcf.watch")
    assert not watched.orphaned


def test_export_audited_and_contract_never_guesses():
    s = SafetyControls()
    out = authority.export_evidence_package(
        payment_key="P", exported_by="audit", purpose="review",
        evidence={"a": 1}, journal=s)
    assert any(j["type"] == "EVIDENCE_EXPORT" for j in s.journal())
    c = BankIntegrationContract(bank="FNB", version="1.0")
    assert c.authentication == "UNKNOWN"  # §122 — unknowns never guessed


def test_compatibility_matrix():
    ok = compatibility_check(agent_version="1.2", contract_version="1.0",
                             matrix={"compatible": ["1.2|1.0"]})
    assert ok["compatible"]
    unk = compatibility_check(agent_version="9.9", contract_version="1.0",
                              matrix={"compatible": []})
    assert unk["status"] == "UNKNOWN_NOT_ASSUMED_COMPATIBLE"  # §123
