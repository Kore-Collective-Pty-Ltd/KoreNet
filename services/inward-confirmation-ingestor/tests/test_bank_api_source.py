"""The bank-API statement source: bank-sourced data, not a bank message.

The collector pulls a bank's own JSON. That is genuinely bank-sourced, but it is
NOT a SWIFT/ISO message the bank delivered, so it carries its own source value
and must never be presented as MT940/camt.053 traffic.
"""

from __future__ import annotations

import json

import pytest
from ici.models import AckSource
from ici.parsers import ParseError, parse_bank_api_statement

VALID = {
    "bankName": "Investec Bank Limited",
    "swift": "IVESZAJJ",
    "account": "10010206147",
    "currency": "ZAR",
    "statementReference": "investec-api:10010206147:2026-08-01:2026-08-14",
    "entries": [
        {
            "creditDebit": "CRDT",
            "amount": "50000.00",
            "currency": "ZAR",
            "valueDate": "2026-08-12",
            "narrative": "INWARD SWIFT TRANSFER",
        }
    ],
    "upstreamPayload": '{"transactions":[]}',
}


def _payload(**over):
    d = dict(VALID)
    d.update(over)
    return json.dumps(d)


def test_parses_a_valid_bank_api_statement():
    stmt = parse_bank_api_statement(_payload())
    assert stmt.source == AckSource.BANK_API
    assert stmt.account == "10010206147"
    assert stmt.bank_name == "Investec Bank Limited"
    assert stmt.currency == "ZAR"
    assert len(stmt.entries) == 1
    assert stmt.entries[0].amount == "50000.00"
    assert stmt.entries[0].credit_debit == "CRDT"


def test_source_is_distinct_from_delivered_messages():
    """A pulled record must never be indistinguishable from MT940/camt.053."""
    stmt = parse_bank_api_statement(_payload())
    assert stmt.source is AckSource.BANK_API
    assert stmt.source not in (AckSource.MT940, AckSource.CAMT_053)
    assert stmt.evidence_ref.startswith("bank.api:")


def test_provenance_is_mandatory():
    with pytest.raises(ParseError) as exc:
        parse_bank_api_statement(_payload(bankName=""))
    assert "bankName" in str(exc.value)


def test_missing_account_is_rejected():
    with pytest.raises(ParseError):
        parse_bank_api_statement(_payload(account=""))


def test_entry_without_an_amount_is_rejected_not_stored_as_unknown():
    bad = [{"creditDebit": "CRDT", "amount": None}]
    with pytest.raises(ParseError) as exc:
        parse_bank_api_statement(_payload(entries=bad))
    assert "no usable amount" in str(exc.value)


@pytest.mark.parametrize("cd", ["", "CREDIT", "X", None])
def test_direction_must_be_explicit(cd):
    with pytest.raises(ParseError) as exc:
        parse_bank_api_statement(
            _payload(entries=[{"creditDebit": cd, "amount": "1.00"}])
        )
    assert "CRDT or DBIT" in str(exc.value)


def test_hash_covers_the_upstream_payload_when_present():
    """Tamper-evidence must bind the BANK's bytes, not our normalised wrapper."""
    a = parse_bank_api_statement(_payload())
    b = parse_bank_api_statement(_payload(statementReference="different-ref"))
    assert a.raw_payload_hash == b.raw_payload_hash  # same upstream bytes


def test_malformed_json_is_rejected():
    with pytest.raises(ParseError):
        parse_bank_api_statement("{not json")


def test_entries_must_be_an_array():
    with pytest.raises(ParseError):
        parse_bank_api_statement(_payload(entries="lots"))


def test_instruction_echo_requires_no_movement_direction_and_keeps_type():
    stmt = parse_bank_api_statement(
        _payload(entries=[{
            "amount": "50000.00",
            "transactionType": "INSTRUCTION_ECHO",
            "accountServicerReference": "258450f9-c644-44ee-b05a-9f1203efa4fe",
        }])
    )
    entry = stmt.entries[0]
    assert entry.transaction_type == "INSTRUCTION_ECHO"
    assert entry.credit_debit is None
    assert entry.to_dict()["transactionType"] == "INSTRUCTION_ECHO"
    assert "creditDebit" not in entry.to_dict()
    assert "evidenceClass" not in stmt.to_dict()


@pytest.mark.parametrize("cd", ["CRDT", "DBIT"])
def test_instruction_echo_with_movement_direction_is_rejected(cd):
    with pytest.raises(ParseError, match="must not carry creditDebit"):
        parse_bank_api_statement(
            _payload(entries=[{
                "amount": "50000.00",
                "transactionType": "INSTRUCTION_ECHO",
                "creditDebit": cd,
            }])
        )


# ---------------------------------------------------------------------------
# UETR population (OMEGA777 audit gap — forward-only fix)
# ---------------------------------------------------------------------------

UETR = "258450f9-c644-44ee-b05a-9f1203efa4fe"


def test_entry_with_explicit_uetr_field_populates_uetr():
    stmt = parse_bank_api_statement(
        _payload(entries=[{
            "creditDebit": "CRDT",
            "amount": "1.00",
            "uetr": UETR.upper(),
        }])
    )
    assert stmt.entries[0].uetr == UETR


def test_entry_with_uetr_only_in_account_servicer_reference():
    stmt = parse_bank_api_statement(
        _payload(entries=[{
            "amount": "50000.00",
            "transactionType": "INSTRUCTION_ECHO",
            "accountServicerReference": UETR.upper(),
        }])
    )
    assert stmt.entries[0].uetr == UETR


def test_entry_with_uetr_in_upstream_payload():
    stmt = parse_bank_api_statement(
        _payload(entries=[{
            "creditDebit": "CRDT",
            "amount": "1.00",
            "accountServicerReference": "BANK-REF-123",
            "upstreamPayload": {"uetr": UETR},
        }])
    )
    assert stmt.entries[0].uetr == UETR


def test_entry_with_uuid_end_to_end_id_in_upstream_payload():
    stmt = parse_bank_api_statement(
        _payload(entries=[{
            "creditDebit": "CRDT",
            "amount": "1.00",
            "upstreamPayload": json.dumps({"endToEndId": UETR}),
        }])
    )
    assert stmt.entries[0].uetr == UETR


def test_entry_with_no_uetr_anywhere_stays_null():
    stmt = parse_bank_api_statement(
        _payload(entries=[{
            "creditDebit": "CRDT",
            "amount": "1.00",
            "accountServicerReference": "BANK-REF-123",
            "narrative": "INWARD SWIFT TRANSFER",
        }])
    )
    assert stmt.entries[0].uetr is None


def test_non_uuid_servicer_reference_is_not_promoted():
    """A bank's own reference is not a UETR; storing it as one corrupts correlation."""
    stmt = parse_bank_api_statement(
        _payload(entries=[{
            "creditDebit": "CRDT",
            "amount": "1.00",
            "accountServicerReference": "not-a-uuid",
        }])
    )
    assert stmt.entries[0].uetr is None
    assert stmt.entries[0].account_servicer_reference == "not-a-uuid"


def test_uetr_stated_in_narrative_is_captured():
    stmt = parse_bank_api_statement(
        _payload(entries=[{
            "creditDebit": "CRDT",
            "amount": "1.00",
            "narrative": f"INWARD PAYMENT /UETR/{UETR}",
        }])
    )
    assert stmt.entries[0].uetr == UETR


def test_explicit_uetr_wins_over_servicer_reference():
    other = "11111111-2222-3333-4444-555555555555"
    stmt = parse_bank_api_statement(
        _payload(entries=[{
            "creditDebit": "CRDT",
            "amount": "1.00",
            "uetr": other,
            "accountServicerReference": UETR,
        }])
    )
    assert stmt.entries[0].uetr == other
