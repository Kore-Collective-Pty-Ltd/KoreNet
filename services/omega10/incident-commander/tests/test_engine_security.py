"""Behavioural + security tests for the Autonomous Incident Commander engine.

Covers correlation dedupe, deterministic incident IDs, SEV classification,
resolved-incident reviews, LICK signing/verification, propose-only runbook
discipline, and fail-closed security posture.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from aic.config import Settings
from aic.engine import IncidentEngine
from aic.models import IncidentState, SevLevel
from aic.runbooks import (
    RB_DECLARE_INCIDENT,
    RB_ESCALATE_SEV1,
    RB_PAGE_COMMANDER,
    RB_POST_INCIDENT_REVIEW,
    confirmation_phrase,
)
from aic.security import JwtVerifier, LickSignature, LickSigner, SecurityError


def _as_signature(payload: dict) -> LickSignature:
    return LickSignature(
        signature=payload["signature"],
        timestamp=payload["timestamp"],
        nonce=payload["nonce"],
        key_id=payload["keyId"],
    )


def test_correlation_dedupes_into_single_incident(settings, signer, financial_signals):
    engine = IncidentEngine(settings, signer)
    report = engine.analyze(financial_signals, "cid-1")

    assert len(report.incidents) == 1
    incident = report.incidents[0]
    assert incident.signal_count == 3
    assert incident.signal_ids == ["SIG-SET-1", "SIG-SET-2", "SIG-SET-3"]
    assert incident.affected_services == ["settlement-engine"]


def test_incident_id_is_deterministic(settings, signer, financial_signals):
    engine = IncidentEngine(settings, signer)
    first = engine.analyze(financial_signals, "cid-a").incidents[0].incident_id
    second = engine.analyze(financial_signals, "cid-b").incidents[0].incident_id

    assert first == second
    assert first.startswith("INC-")
    assert len(first) == len("INC-") + 12


def test_critical_financial_is_sev1_with_value_at_risk(settings, signer, financial_signals):
    engine = IncidentEngine(settings, signer)
    incident = engine.analyze(financial_signals, "cid-2").incidents[0]

    assert incident.severity is SevLevel.SEV1
    assert incident.value_at_risk == Decimal("200000.00")
    assert incident.commander_role == "Settlement Incident Commander"


def test_infra_medium_is_sev3(settings, signer, infra_signals):
    engine = IncidentEngine(settings, signer)
    report = engine.analyze(infra_signals, "cid-3")
    incident = report.incidents[0]

    assert incident.severity is SevLevel.SEV3
    assert report.sev1_count == 0
    assert incident.value_at_risk == Decimal("0")


def test_resolved_cluster_yields_signed_review(settings, signer, resolved_signals):
    engine = IncidentEngine(settings, signer)
    report = engine.analyze(resolved_signals, "cid-4")
    incident = report.incidents[0]

    assert incident.state is IncidentState.RESOLVED
    assert report.open_count == 0
    assert len(report.reviews) == 1

    review = report.reviews[0]
    assert review.incident_id == incident.incident_id
    assert review.detection_to_triage_seconds == pytest.approx(120.0)
    assert review.lick_signature is not None
    review_signable = review.model_dump(
        mode="json", by_alias=True, exclude={"lick_signature"}
    )
    assert signer.verify(review_signable, _as_signature(review.lick_signature)) is True


def test_report_is_lick_signed_and_verifiable(settings, signer, financial_signals):
    engine = IncidentEngine(settings, signer)
    report = engine.analyze(financial_signals, "cid-5")

    assert report.lick_signature is not None
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"
    signable = report.model_dump(
        mode="json", by_alias=True, exclude={"lick_signature"}
    )
    assert signer.verify(signable, _as_signature(report.lick_signature)) is True

    tampered = dict(report.lick_signature)
    tampered["signature"] = "0" * len(tampered["signature"])
    assert signer.verify(signable, _as_signature(tampered)) is False


def test_proposals_are_propose_only_and_gated(settings, signer, financial_signals):
    engine = IncidentEngine(settings, signer)
    incident = engine.analyze(financial_signals, "cid-6").incidents[0]

    ids = {p["runbookId"] for p in incident.proposed_runbooks}
    assert RB_DECLARE_INCIDENT in ids
    assert RB_PAGE_COMMANDER in ids
    # SEV1 financial → escalation proposal present.
    assert RB_ESCALATE_SEV1 in ids

    for proposal in incident.proposed_runbooks:
        assert proposal["executionTool"] == "runbooks_execute"
        assert proposal["confirmationPhrase"] == confirmation_phrase(
            proposal["runbookId"]
        )
        assert "PROPOSE-ONLY" in proposal["note"]


def test_non_sev1_has_no_escalation_proposal(settings, signer, infra_signals):
    engine = IncidentEngine(settings, signer)
    incident = engine.analyze(infra_signals, "cid-7").incidents[0]

    ids = {p["runbookId"] for p in incident.proposed_runbooks}
    assert RB_DECLARE_INCIDENT in ids
    assert RB_PAGE_COMMANDER in ids
    assert RB_ESCALATE_SEV1 not in ids
    assert RB_POST_INCIDENT_REVIEW not in ids


def test_resolved_incident_proposes_post_incident_review(settings, signer, resolved_signals):
    engine = IncidentEngine(settings, signer)
    incident = engine.analyze(resolved_signals, "cid-8").incidents[0]

    ids = {p["runbookId"] for p in incident.proposed_runbooks}
    assert RB_POST_INCIDENT_REVIEW in ids


def test_jwt_verifier_fails_closed_without_key():
    hardened = Settings(auth_enforce=True, jwt_public_key=None)
    verifier = JwtVerifier(hardened)

    assert verifier.enforced is True
    with pytest.raises(SecurityError) as excinfo:
        verifier.verify("some.jwt.token")
    assert excinfo.value.http_status == 503


def test_jwt_verifier_rejects_missing_token_when_enforced():
    hardened = Settings(auth_enforce=True, jwt_public_key="-----dummy-----")
    verifier = JwtVerifier(hardened)

    with pytest.raises(SecurityError) as excinfo:
        verifier.verify(None)
    assert excinfo.value.http_status == 401
    assert excinfo.value.code == "JWT_MISSING"


def test_lick_signer_fails_closed_without_key():
    hardened = Settings(lick_allow_dev_key=False, lick_key=None)
    signer = LickSigner(hardened)

    assert signer.enabled is False
    with pytest.raises(SecurityError) as excinfo:
        signer.sign({"any": "payload"})
    assert excinfo.value.code == "LICK_KEY_NOT_PROVISIONED"
    assert excinfo.value.http_status == 503
