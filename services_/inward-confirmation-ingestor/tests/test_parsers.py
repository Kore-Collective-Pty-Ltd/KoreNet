"""Parser tests: MT910 + camt.054 correlate on UETR and extract the inward ref."""

from __future__ import annotations

import pytest
from ici.models import AckSource
from ici.parsers import ParseError, parse_camt054, parse_mt910

from .conftest import CAMT054_SAMPLE, MT910_SAMPLE

UETR = "8280f2a7-90b7-4a52-ae41-afe56f2b1d3f"


def test_parse_mt910_extracts_inward_reference_and_uetr():
    conf = parse_mt910(MT910_SAMPLE)
    assert conf.uetr == UETR
    assert conf.bank_reference == "INWARD-SB-000481"  # field :20:
    assert conf.related_reference == "SREF-20250428-000380"  # field :21:
    assert conf.source == AckSource.MT910
    assert conf.currency == "ZAR"
    assert conf.amount == "24895294.72"  # comma -> dot, exact
    assert conf.value_date == "2025-04-28"
    assert conf.swift == "SBZAZAJJ"
    assert conf.raw_payload_hash and len(conf.raw_payload_hash) == 64


def test_parse_mt910_missing_uetr_raises():
    bad = MT910_SAMPLE.replace("{121:" + UETR + "}", "").replace(
        ":21:SREF-20250428-000380", ":21:NOTAUUID"
    )
    with pytest.raises(ParseError):
        parse_mt910(bad)


def test_parse_mt910_missing_field20_raises():
    bad = MT910_SAMPLE.replace(":20:INWARD-SB-000481\r\n", "")
    with pytest.raises(ParseError):
        parse_mt910(bad)


def test_parse_camt054_extracts_acct_svcr_ref_and_uetr():
    conf = parse_camt054(CAMT054_SAMPLE)
    assert conf.uetr == UETR
    assert conf.bank_reference == "INWARD-SB-000481"  # AcctSvcrRef
    assert conf.source == AckSource.CAMT_054
    assert conf.currency == "ZAR"
    assert conf.amount == "24895294.72"
    assert conf.swift == "SBZAZAJJ"
    assert conf.value_date == "2025-04-28"


def test_parse_camt054_debit_is_captured_without_credit_status():
    debit = CAMT054_SAMPLE.replace(
        "<CdtDbtInd>CRDT</CdtDbtInd>", "<CdtDbtInd>DBIT</CdtDbtInd>"
    )
    assert parse_camt054(debit).ack_status == "DBIT/BOOK"


def test_parse_camt054_missing_uetr_raises():
    no_uetr = CAMT054_SAMPLE.replace(f"<UETR>{UETR}</UETR>", "")
    with pytest.raises(ParseError):
        parse_camt054(no_uetr)


def test_parse_camt054_malformed_xml_raises():
    with pytest.raises(ParseError):
        parse_camt054("<Document><broken>")


def test_evidence_dict_matches_pcr_contract():
    conf = parse_mt910(MT910_SAMPLE)
    d = conf.evidence_dict()
    # PCR consumes bankReference / source / evidenceRef / capturedAt.
    assert d["bankReference"] == "INWARD-SB-000481"
    assert d["source"] == "MT910"
    assert d["uetr"] == UETR
    assert d["evidenceRef"].startswith("MT910:")
    assert "capturedAt" in d
