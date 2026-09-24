"""Regression tests for the real FNB 50k MT910 held on file.

That message is non-conformant in two ways that silently lost data:
  * the UETR sits in block-3 tag 108, not 121  -> was not correlated at all
  * :32A: reads ``260625ZAR50,000.00``          -> comma AND period, amount dropped
It also motivated retaining the raw message, not just its SHA-256, so the
content can actually be read back during a dispute.
"""

from __future__ import annotations

import pytest
from ici.models import AckSource, payload_hash
from ici.parsers import ParseError, _swift_amount, parse_mt910

UETR = "33405611-69b2-4547-a3ca-c1ce0f91466a"

FNB_50K_MT910 = "\r\n".join(
    [
        "{1:F01FIRNZAJJAXXX0000000000}{2:O9100522260102FIRNZAJJXXXX00000000002501021200N}"
        "{3:{108:" + UETR + "}}{4:",
        ":20:MT910-20260102-3F205FD5",
        ":21:FC-FNB-50K-ZAR-BW-MAIDEN",
        ":25:63143136273",
        ":32A:260625ZAR50,000.00",
        ":50K:/62792142095",
        "KORE COLLECTIVE PTY LTD",
        "FNB TREASURY ACCOUNT",
        "JOHANNESBURG ZA",
        ":52A:FIRNZAJJ",
        ":72:/ACC/CREDIT CONFIRMED",
        "/INS/FORCED CREDIT APPLICATION",
        "/REF/FC-FNB-50K-ZAR-BW-MAIDEN",
        "/KOREID/historical_import",
        ":86:/KORE/MT910-20260102-3F205FD5/VAL/260625/CHGS/OUR/RMT/KORENET SETTLEMENT",
        "-}{5:{MAC:00000000}{CHK:431589B04B6E}}",
    ]
)


def test_uetr_is_read_from_block3_tag_108():
    assert parse_mt910(FNB_50K_MT910).uetr == UETR


def test_tag_108_is_only_accepted_when_it_is_a_real_uuid():
    """A normal 16x MUR in tag 108 must NOT be mistaken for a UETR."""
    bad = FNB_50K_MT910.replace(UETR, "OUR-REF-000481")
    with pytest.raises(ParseError):
        parse_mt910(bad)


def test_non_conformant_amount_is_parsed_exactly():
    conf = parse_mt910(FNB_50K_MT910)
    assert conf.amount == "50000.00"
    assert conf.currency == "ZAR"
    assert conf.value_date == "2026-06-25"


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("50000,00", "50000.00"),  # SWIFT standard: comma is the decimal
        ("50000.00", "50000.00"),  # period only
        ("50,000.00", "50000.00"),  # comma groups, period decimals
        ("50.000,00", "50000.00"),  # period groups, comma decimals
        ("24895294,72", "24895294.72"),
        ("1,234,567.89", "1234567.89"),
    ],
)
def test_amount_separator_rules(raw, expected):
    assert _swift_amount(raw) == expected


@pytest.mark.parametrize("raw", ["", "  ", "12.34.56", "abc", "1,2,3"])
def test_unresolvable_amounts_are_rejected_not_guessed(raw):
    assert _swift_amount(raw) is None


def test_remaining_fields_are_captured():
    conf = parse_mt910(FNB_50K_MT910)
    assert conf.bank_reference == "MT910-20260102-3F205FD5"
    assert conf.related_reference == "FC-FNB-50K-ZAR-BW-MAIDEN"
    assert conf.swift == "FIRNZAJJ"
    assert conf.source == AckSource.MT910
    assert conf.ack_status == "CREDITED"


def test_payload_hash_matches_the_exact_bytes():
    conf = parse_mt910(FNB_50K_MT910)
    assert conf.raw_payload_hash == payload_hash(FNB_50K_MT910)
    assert len(conf.raw_payload_hash) == 64


def test_capture_retains_the_message_content_verbatim():
    """The point of the raw_payload column: read back what was actually sent."""
    from ici.config import Settings
    from ici.service import capture_message
    from ici.store import InMemoryStore

    store = InMemoryStore()
    result = capture_message(
        Settings(),
        store,
        source=AckSource.MT910,
        raw=FNB_50K_MT910,
        correlation_id="test-cid",
    )
    assert result.confirmation.raw_payload == FNB_50K_MT910
    evidence = store.get(UETR).evidence_dict()
    assert evidence["rawPayload"] == FNB_50K_MT910
    assert evidence["rawPayloadSha256"] == payload_hash(FNB_50K_MT910)
    # the :72: narrative must survive intact - it is what shows provenance
    assert "/INS/FORCED CREDIT APPLICATION" in evidence["rawPayload"]
    assert "/KOREID/historical_import" in evidence["rawPayload"]
