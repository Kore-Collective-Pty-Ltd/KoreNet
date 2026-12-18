"""Tests for the authoritative SWIFT field 86 builder and its wiring into the
NCD registry and euroclear report generators.

Verifies that field 86 is ALWAYS completely populated (fail-closed) for
payments, payroll, NCDs, bonds and treasury bills.
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.sovereign.swift_field86 import (
    Field86ValidationError,
    INSTRUMENT_TAGS,
    SWIFT_LINE_LIMIT,
    build_field86,
    field86_from_instrument,
    format_amount_verbatim,
    normalise_instrument_type,
    validate_field86,
)


# ---------------------------------------------------------------------------
# Complete, non-blank values for every instrument type
# ---------------------------------------------------------------------------
def _complete_values(itype: str) -> dict:
    base = {
        "PURP": "SETTLEMENT",
        "ORDP": "KORENATION SOVEREIGN TREASURY",
        "ISSUER": "KORENATION SOVEREIGN TREASURY",
        "BENM": "FIRST NATIONAL BANK BOTSWANA",
        "ACCT": "EUR-ACCT-ABC123",
        "EMPR": "KORE COLLECTIVE (PTY) LTD",
        "PERIOD": "2026-07",
        "EMP": "EMP-315487",
        "ISIN": "BW0000000019",
        "CUSIP": "037833100",
        "REF": "NCD-DEADBEEF1234",
        "VAL": "20260715",
        "CCY": "USD",
        "AMT": "500000000",
        "COUPON": "5.0 PCT",
        "YIELD": "4.75 PCT",
        "MAT": "2031-07-15",
        "CUST": "EUROCLEAR-CLEARSTREAM",
        "CHGS": "OUR",
        "RMT": "SOVEREIGN TREASURY TRANSFER",
        "SETL": "T+0 IRREVOCABLE CONFIRMED",
        "INSURER": "Lloyds of London",
        "POLICY": "LLOYDS-NCD-ABC123",
        "COVERAGE": "1000000000",
    }
    return {tag: base[tag] for tag in INSTRUMENT_TAGS[itype]}


@pytest.mark.parametrize("itype", sorted(INSTRUMENT_TAGS))
def test_build_field86_complete_for_every_type(itype: str) -> None:
    block = build_field86(itype, _complete_values(itype))
    assert block.startswith(":86:/")
    assert block.endswith("\r\n")
    # every required segment appears
    for tag in INSTRUMENT_TAGS[itype]:
        assert f"/{tag}/" in block
    # and the block validates as complete for its type
    validate_field86(block, itype)


@pytest.mark.parametrize("itype", sorted(INSTRUMENT_TAGS))
def test_missing_required_segment_fails_closed(itype: str) -> None:
    values = _complete_values(itype)
    dropped = INSTRUMENT_TAGS[itype][0]
    del values[dropped]
    with pytest.raises(Field86ValidationError) as exc:
        build_field86(itype, values)
    assert dropped in str(exc.value)


@pytest.mark.parametrize("itype", sorted(INSTRUMENT_TAGS))
def test_blank_required_segment_fails_closed(itype: str) -> None:
    values = _complete_values(itype)
    blanked = INSTRUMENT_TAGS[itype][-1]
    values[blanked] = "   "
    with pytest.raises(Field86ValidationError):
        build_field86(itype, values)


def test_every_line_within_swift_limit() -> None:
    values = _complete_values("NCD")
    values["BENM"] = "A" * 200  # force wrapping
    block = build_field86("NCD", values)
    for line in block.split("\r\n"):
        # continuation lines may carry the 5-space indent; content still <= limit
        assert len(line.lstrip(" ")) <= SWIFT_LINE_LIMIT


def test_extra_segments_appended_and_validated() -> None:
    block = build_field86(
        "PAYROLL", _complete_values("PAYROLL"), extra=[("SOVSTACK", "ACTIVE")]
    )
    assert "/SOVSTACK/ACTIVE" in block
    # blank extra fails closed
    with pytest.raises(Field86ValidationError):
        build_field86("PAYROLL", _complete_values("PAYROLL"), extra=[("SOVSTACK", "")])


def test_no_prefix_option() -> None:
    block = build_field86("NCD", _complete_values("NCD"), prefix=False)
    assert not block.startswith(":86:")
    assert block.startswith("/PURP/")


def test_amount_never_rounded() -> None:
    assert format_amount_verbatim("500000000.55") == "500,000,000.55"
    assert format_amount_verbatim("500000000") == "500,000,000"
    assert format_amount_verbatim(1000) == "1,000"
    # value is preserved digit-for-digit inside the block
    values = _complete_values("BOND")
    values["AMT"] = "123456789.99"
    block = build_field86("BOND", values)
    assert "/AMT/123,456,789.99" in block


def test_slash_in_value_does_not_corrupt_segments() -> None:
    values = _complete_values("NCD")
    values["BENM"] = "BANK A/B DIVISION"
    block = build_field86("NCD", values)
    # embedded slash replaced so parsing stays unambiguous, block still valid
    validate_field86(block, "NCD")
    assert "BANK A-B DIVISION" in block


@pytest.mark.parametrize(
    "alias,expected",
    [
        ("Treasury Bill", "TBILL"),
        ("t-bill", "TBILL"),
        ("Sovereign Bond", "BOND"),
        ("negotiable certificate of deposit", "NCD"),
        ("salary", "PAYROLL"),
        ("credit", "PAYMENT"),
    ],
)
def test_type_aliases(alias: str, expected: str) -> None:
    assert normalise_instrument_type(alias) == expected


def test_unknown_type_raises() -> None:
    with pytest.raises(Field86ValidationError):
        normalise_instrument_type("mortgage")


# ---------------------------------------------------------------------------
# field86_from_instrument mapping
# ---------------------------------------------------------------------------
def test_field86_from_ncd_instrument_dict() -> None:
    inst = {
        "instrument_type": "NCD",
        "issuer": "KoreNation",
        "bank_name": "First National Bank Botswana",
        "currency": "USD",
        "face_value_usd": 500000000.0,
        "coupon_rate_pct": 5.0,
        "maturity_date": "2031-07-15",
        "isin": "BW0000000019",
        "cusip": "037833100",
        "ncd_id": "NCD-DEADBEEF1234",
        "euroclear": {"euroclear_account": "EUR-ACCT-ABC123", "isin": "BW0000000019"},
    }
    block = field86_from_instrument(inst)
    validate_field86(block, "NCD")
    assert "/ISIN/BW0000000019" in block


def test_field86_from_tbill_and_bond_and_surety() -> None:
    for itype in ("BOND", "TBILL", "SURETY"):
        inst = {
            "instrument_type": itype,
            "issuer": "KoreNation",
            "bank_name": "Bank of Botswana",
            "currency": "USD",
            "face_value_usd": 250000000.0,
            "coupon_rate_pct": 4.5,
            "yield_pct": 4.75,
            "maturity_date": "2027-07-15",
            "isin": "BW0000000027",
            "cusip": "037833200",
            "id": f"{itype}-ABCDEF123456",
            "euroclear": {"euroclear_account": "EUR-ACCT-XYZ789"},
            "insurance": {
                "insurer": "Lloyds of London",
                "policy_number": "LLOYDS-XYZ",
                "coverage_usd": 500000000.0,
            },
        }
        block = field86_from_instrument(inst, itype)
        validate_field86(block, itype)


# ---------------------------------------------------------------------------
# NCD registry wiring
# ---------------------------------------------------------------------------
def test_ncd_instrument_to_dict_has_complete_field86() -> None:
    from korenet_infrastructure.sovereign.ncd_registry import (
        NCDInstrument,
        generate_cusip,
        generate_isin,
    )

    ncd = NCDInstrument(
        bank_name="First National Bank Botswana",
        country_name="Botswana",
        country_iso2="BW",
        isin=generate_isin("BW", 1),
        cusip=generate_cusip("BW", 1),
    )
    d = ncd.to_dict()
    assert "swift_field86" in d
    assert d["swift_field86"].startswith(":86:/")
    validate_field86(d["swift_field86"], "NCD")


def test_bare_ncd_instrument_still_populated() -> None:
    """Even a hand-built instrument with no ISIN/CUSIP gets a non-blank,
    complete field 86 (falls back to the instrument id)."""
    from korenet_infrastructure.sovereign.ncd_registry import NCDInstrument

    ncd = NCDInstrument(bank_name="Test Bank", country_name="Testland", country_iso2="TL")
    d = ncd.to_dict()
    validate_field86(d["swift_field86"], "NCD")


# ---------------------------------------------------------------------------
# euroclear report wiring
# ---------------------------------------------------------------------------
def test_euroclear_build_settlement_field86() -> None:
    from korenet_infrastructure.sovereign.euroclear_report import (
        build_settlement_field86,
    )

    inst = {
        "instrument_type": "TBILL",
        "issuer": "KoreNation",
        "bank_name": "Bank of Botswana",
        "currency": "USD",
        "face_value_usd": 100000000.0,
        "coupon_rate_pct": 4.0,
        "maturity_date": "2026-12-31",
        "isin": "BW0000000035",
        "cusip": "037833300",
        "id": "TBILL-112233445566",
        "euroclear": {"euroclear_account": "EUR-ACCT-TBILL1"},
    }
    block = build_settlement_field86(inst)
    validate_field86(block, "TBILL")
