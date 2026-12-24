"""Omega 7.7.7 v1.4 failed-payment response handling tests."""

import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pcf.convergence import ConvergenceState, evaluate_convergence  # noqa: E402
from pcf.mssql_source import OPEN_PAYMENTS_SQL  # noqa: E402
from pcf.payment_response import (  # noqa: E402
    COVERAGE_DOMAIN,
    INCIDENT_DOMAIN,
    FailedResponseCoordinator,
    MemoryOperationalStore,
    analyze_payment_response,
)
from pcf.profiles import PROFILES  # noqa: E402

PAYMENT = {
    "id": "payment-1",
    "kore_id": "KORE-PAY-1",
    "uetr": "11111111-2222-3333-4444-555555555555",
    "amount": "1250.00",
    "currency": "USD",
    "payer_account": "123456789012",
    "payee_account": "998877665544",
    "payer_bic": "BANKUS33",
    "payee_bic": "BANKGB22",
    "submitted_at": "2026-10-02T10:00:00Z",
    "rail": "USETTL",
}

NOW = datetime(2026, 10, 2, 10, 20, tzinfo=timezone.utc)


class Publisher:
    def __init__(self, failures=0):
        self.calls = []
        self.failures = failures

    def publish(self, topic, envelope, message_id):
        self.calls.append((topic, envelope, message_id))
        if self.failures:
            self.failures -= 1
            return False, "simulated publish failure"
        return True, ""


def coordinator(publisher):
    store = MemoryOperationalStore()
    return (
        FailedResponseCoordinator(
            store=store,
            publisher=publisher,
            escalate_after_attempts=2,
        ),
        store,
    )


def test_unknown_response_keeps_payment_in_coverage_matrix():
    pub = Publisher()
    coord, store = coordinator(pub)

    result = coord.process(PAYMENT, {}, now=NOW)

    coverage = result.coverage
    assert coverage["coverageState"] == "ACTIVE_COVERAGE"
    assert coverage["coverageRequired"] is True
    assert coverage["retained"] is True
    assert coverage["authenticatedOutcome"] is False
    assert store.load(COVERAGE_DOMAIN, PAYMENT["uetr"]) is not None
    assert pub.calls == []


def test_authenticated_rejection_emits_deduped_payment_error_with_required_contract():
    ev = {
        "bank_acks": [
            {
                "id": 44,
                "status": "RJCT",
                "ack_ref": "BANK-REJ-44",
                "ack_at": "2026-10-02T10:05:00Z",
                "evidence_ref": "evidence://bank-acks/44",
                "raw_payload": "<pacs.002><StsId>REJ-44</StsId><TxSts>RJCT</TxSts></pacs.002>",
            }
        ]
    }
    pub = Publisher()
    coord, store = coordinator(pub)

    first = coord.process(PAYMENT, ev, now=NOW)
    second = coord.process(PAYMENT, ev, now=NOW)

    assert len(first.incidents) == 1
    incident_record = first.incidents[0]
    incident = incident_record["incident"]
    assert incident["routing"]["topic"] == "korenet-payment-errors"
    assert incident["routing"]["teamsChannel"] == "Payment Errors"
    for key in (
        "paymentId",
        "maskedDetails",
        "provider",
        "rail",
        "bankReference",
        "discrepancy",
        "exceptionId",
        "evidenceLink",
        "owner",
        "nextCheck",
    ):
        assert incident[key] is not None
    assert incident["paymentId"] == "KORE-PAY-1"
    assert incident["bankReference"] == "BANK-REJ-44"
    assert incident["maskedDetails"]["debtorAccount"] != "123456789012"
    assert "123456789012" not in str(incident)
    assert incident["hold"]["automaticResend"] == "NEVER"
    assert (
        len(pub.calls) == 1
    ), "second identical sweep must not emit a duplicate incident"
    assert pub.calls[0][2] == incident_record["notification"]["messageId"]
    assert len(store.record_items(INCIDENT_DOMAIN)) == 1
    assert first.coverage["authenticatedOutcome"] is True
    assert first.coverage["coverageRequired"] is False


def test_rejection_acceptance_conflict_preserves_evidence_holds_and_blocks_final():
    ev = {
        "bank_acks": [
            {
                "id": 45,
                "status": "RJCT",
                "ack_ref": "BANK-REJ-45",
                "ack_at": "2026-10-02T10:05:00Z",
                "evidence_ref": "evidence://bank-acks/45",
            },
            {
                "id": 46,
                "status": "ACCP",
                "ack_ref": "BANK-ACC-46",
                "ack_at": "2026-10-02T10:06:00Z",
                "evidence_ref": "evidence://bank-acks/46",
            },
        ]
    }
    pub = Publisher()
    coord, store = coordinator(pub)

    result = coord.process(PAYMENT, ev, now=NOW)
    analysis = analyze_payment_response(PAYMENT, ev, now=NOW)

    assert analysis.outcome == "CONFLICTED"
    assert len(analysis.conflicts) == 1
    assert (
        len(analysis.evidence) == 2
    ), "both contradictory provider records must remain represented"
    assert result.coverage["hold"]["state"] == "HOLD"
    assert result.coverage["hold"]["finalityBlocked"] is True
    assert result.coverage["hold"]["automaticResend"] == "NEVER"
    assert (
        result.incidents[0]["incident"]["routing"]["topic"]
        == "korenet-settlement-errors"
    )
    assert (
        result.incidents[0]["incident"]["routing"]["teamsChannel"]
        == "Settlement Errors"
    )
    assert (
        result.incidents[0]["incident"]["investigation"]["originalUetr"]
        == PAYMENT["uetr"]
    )
    assert (
        result.incidents[0]["incident"]["investigation"]["reconcileKoreLedgerFabric"]
        is True
    )

    convergence = evaluate_convergence(PAYMENT, ev, PROFILES["default"])
    assert convergence.convergence_state == ConvergenceState.CONVERGENCE_EXCEPTION
    assert convergence.closed_outcome.value != "CLOSED_DELIVERED"
    assert any(
        v.rule.startswith("CONFLICTING_PAYMENT_RESPONSE")
        for v in convergence.violations
    )


def test_valid_return_after_credit_is_terminal_response_not_false_conflict():
    ev = {
        "statement_entries": [
            {
                "id": 50,
                "credit_debit": "C",
                "account_servicer_reference": "BEN-CR-50",
                "value_date": "2026-10-02T10:04:00Z",
                "evidence_ref": "evidence://statement/50",
                "amount": "1250.00",
                "currency": "USD",
            }
        ],
        "inward_confirmations": [
            {
                "id": 51,
                "status": "RETURNED",
                "bank_reference": "RET-51",
                "confirmed_at": "2026-10-02T10:09:00Z",
                "evidence_ref": "evidence://inward/51",
                "amount": "1250.00",
                "currency": "USD",
            }
        ],
    }
    analysis = analyze_payment_response(PAYMENT, ev, now=NOW)
    assert analysis.outcome == "RETURNED"
    assert analysis.conflicts == ()


def test_response_overdue_under_configured_rail_sla_emits_payment_error(monkeypatch):
    monkeypatch.setenv("PCF_RESPONSE_SLA_SECONDS", '{"USETTL": 300}')
    pub = Publisher()
    coord, _store = coordinator(pub)

    result = coord.process(PAYMENT, {}, now=NOW)

    assert result.incidents, "overdue response must create an incident"
    incident = result.incidents[0]["incident"]
    assert incident["incidentType"] == "RESPONSE_OVERDUE"
    assert incident["routing"]["topic"] == "korenet-payment-errors"
    assert incident["responseSlaSeconds"] == 300
    assert result.coverage["exceptionId"] == incident["exceptionId"]
    assert result.coverage["releaseReason"] == "ASSIGNED_EXCEPTION"


def test_publish_failure_is_retried_and_escalated_without_duplicate_alert():
    pub = Publisher(failures=99)
    escalations = []
    store = MemoryOperationalStore()
    coord = FailedResponseCoordinator(
        store=store,
        publisher=pub,
        publish_escalation=lambda envelope: (
            escalations.append(envelope) or (True, "")
        ),
        escalate_after_attempts=2,
    )
    ev = {
        "bank_acks": [
            {
                "id": 60,
                "status": "FAILED",
                "ack_ref": "FAIL-60",
                "ack_at": "2026-10-02T10:03:00Z",
                "evidence_ref": "evidence://bank-acks/60",
            }
        ]
    }

    first = coord.process(PAYMENT, ev, now=NOW)
    second = coord.process(PAYMENT, ev, now=NOW)
    third = coord.process(PAYMENT, ev, now=NOW)

    assert len(pub.calls) == 3, "unpublished incident is retried, not silently dropped"
    assert (
        len(escalations) == 1
    ), "notification failure escalation itself is deduplicated"
    assert escalations[0]["eventType"] == "payment.response.notification.failure"
    assert escalations[0]["routing"]["topic"] == "korenet-infrastructure-errors"
    assert len(store.record_items(INCIDENT_DOMAIN)) == 1
    assert (
        first.incidents[0]["incident"]["incidentId"]
        == second.incidents[0]["incident"]["incidentId"]
        == third.incidents[0]["incident"]["incidentId"]
    )


def test_additional_conflict_evidence_does_not_duplicate_existing_conflict_incident():
    base_rows = [
        {
            "id": 80,
            "status": "RJCT",
            "ack_ref": "BANK-REJ-80",
            "ack_at": "2026-10-02T10:05:00Z",
            "evidence_ref": "evidence://bank-acks/80",
        },
        {
            "id": 81,
            "status": "ACCP",
            "ack_ref": "BANK-ACC-81",
            "ack_at": "2026-10-02T10:06:00Z",
            "evidence_ref": "evidence://bank-acks/81",
        },
    ]
    pub = Publisher()
    coord, store = coordinator(pub)

    first = coord.process(PAYMENT, {"bank_acks": base_rows}, now=NOW)
    expanded_rows = base_rows + [
        {
            "id": 82,
            "status": "RJCT",
            "ack_ref": "BANK-REJ-82",
            "ack_at": "2026-10-02T10:07:00Z",
            "evidence_ref": "evidence://bank-acks/82",
        }
    ]
    second = coord.process(PAYMENT, {"bank_acks": expanded_rows}, now=NOW)

    assert len(pub.calls) == 1
    assert (
        first.incidents[0]["incident"]["incidentId"]
        == second.incidents[0]["incident"]["incidentId"]
    )
    assert len(store.record_items(INCIDENT_DOMAIN)) == 1
    assert len(second.coverage["evidence"]) == 3


def test_same_negative_provider_outcome_across_sources_emits_one_deduped_incident():
    ev = {
        "bank_acks": [
            {
                "id": 90,
                "status": "RJCT",
                "ack_ref": "BANK-REJ-90",
                "ack_at": "2026-10-02T10:05:00Z",
                "evidence_ref": "evidence://bank-acks/90",
            }
        ],
        "inward_confirmations": [
            {
                "id": 91,
                "status": "REJECTED",
                "bank_reference": "BANK-REJ-90",
                "confirmed_at": "2026-10-02T10:05:30Z",
                "evidence_ref": "evidence://inward/91",
            }
        ],
    }
    pub = Publisher()
    coord, store = coordinator(pub)

    first = coord.process(PAYMENT, ev, now=NOW)
    second = coord.process(PAYMENT, ev, now=NOW)

    assert len(first.incidents) == 1
    assert len(pub.calls) == 1
    assert len(store.record_items(INCIDENT_DOMAIN)) == 1
    assert (
        first.incidents[0]["incident"]["incidentId"]
        == second.incidents[0]["incident"]["incidentId"]
    )


def test_failed_response_state_domain_migration_is_additive_and_bounded():
    migration = (
        open(
            os.path.join(
                os.path.dirname(__file__),
                "..",
                "pcf",
                "migrations",
                "20261223_failed_response_state_domains.sql",
            ),
            encoding="utf-8",
        )
        .read()
        .upper()
    )

    assert "PAYMENT_COVERAGE" in migration
    assert "FAILED_RESPONSE_INCIDENT" in migration
    assert "TRANSACTION_TWIN" in migration
    assert "CASE_STATE" in migration
    assert "BEGIN TRANSACTION" in migration
    assert "COMMIT TRANSACTION" in migration
    for forbidden in ("DELETE ", "UPDATE ", "TRUNCATE ", "INSERT ", "DROP TABLE"):
        assert forbidden not in migration


def test_open_payment_scan_includes_unclassified_submissions_for_coverage_retention():
    assert "finality_state IS NULL" in OPEN_PAYMENTS_SQL


def test_amount_conflict_between_authenticated_movement_records():
    ev = {
        "statement_entries": [
            {
                "id": 70,
                "credit_debit": "C",
                "account_servicer_reference": "CR-70",
                "value_date": "2026-10-02T10:04:00Z",
                "evidence_ref": "evidence://statement/70",
                "amount": "1250.00",
                "currency": "USD",
            }
        ],
        "settlement_confirmations": [
            {
                "id": 71,
                "status": "CONFIRMED",
                "bank_reference": "SET-71",
                "confirmed_at": "2026-10-02T10:04:30Z",
                "evidence_ref": "evidence://settlement/71",
                "amount": "1249.00",
                "currency": "USD",
            }
        ],
    }

    analysis = analyze_payment_response(PAYMENT, ev, now=NOW)

    assert analysis.outcome == "CONFLICTED"
    assert any(c.kind == "AMOUNT_MISMATCH" for c in analysis.conflicts)
