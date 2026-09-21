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
