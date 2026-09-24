"""Tests for the structured KoreID Display Number generator.

Loaded via importlib to sidestep the ``scripts`` namespace shadowing that
pywin32 causes on Windows dev machines, and to avoid heavy package imports.
"""

import asyncio
import datetime as dt
import importlib.util
import os

import pytest

_MODULE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "symbolic",
    "core",
    "koreid_display_service.py",
)


def _load():
    spec = importlib.util.spec_from_file_location("kds_under_test", _MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


kds = _load()

_FIXED_WHEN = dt.datetime(2025, 6, 19, tzinfo=dt.timezone.utc)
_COMMON = dict(
    current_id_type="a1",
    parent_id_type="b2",
    parent_treasury="3",
    parent_network="1f4e5",
    currency_iso_numeric=840,  # USD -> 0x348
    current_network="03e80015",
    current_treasury="4",
    parent_monthly_seq=0x0348,
    current_monthly_seq=0x0154,
    when=_FIXED_WHEN,
    nonce="abc",
)


def test_build_matches_expected_layout():
    d = kds.build_display_number(**_COMMON)
    # <S1>/<S2>-<S3>-<S4>-<S5>-<S6>
    assert d.startswith("190625a1/")  # DDMMYY + CT (spec date is DDMMYY)
    s1, rest = d.split("/", 1)
    s2, s3, s4, s5, s6 = rest.split("-")
    assert (len(s1), len(s2), len(s3), len(s4), len(s5), len(s6)) == (8, 8, 4, 4, 4, 12)
    assert s2 == "b231f4e5"  # PT + treasury + parent network
    assert s3[:3] == "348"  # USD ISO-4217 numeric -> hex
    assert s4 + s5 == "03e80015"  # current network split across S4/S5
    assert s6 == "0348" + "4" + "0154" + "abc"


def test_verify_true_and_deterministic():
    d = kds.build_display_number(**_COMMON)
    assert kds.verify_display_number(d) is True
    assert kds.build_display_number(**_COMMON) == d  # deterministic with fixed nonce


def test_tamper_any_segment_fails_verify():
    d = kds.build_display_number(**_COMMON)
    assert kds.verify_display_number(d[:-4] + "ffff") is False  # S6 (nonce/seq)
    assert kds.verify_display_number(d.replace("b231f4e5", "b231f4e6", 1)) is False  # S2


def test_parse_round_trip_recovers_lineage():
    d = kds.build_display_number(**_COMMON)
    p = kds.parse_display_number(d)
    assert p["current_id_type"] == "a1"
    assert p["parent_id_type"] == "b2"
    assert p["parent_treasury"] == "3"
    assert p["parent_network"] == "1f4e5"
    assert p["current_network"] == "03e80015"
    assert p["current_treasury"] == "4"
    assert p["currency_iso_numeric"] == 840
    assert p["parent_monthly_seq"] == 0x0348
    assert p["current_monthly_seq"] == 0x0154
    assert p["nonce"] == "abc"


def test_fail_closed_on_bad_input():
    bad = dict(_COMMON)
    bad["parent_network"] = "zzzzz"  # not hex
    with pytest.raises(kds.KoreIdDisplayError):
        kds.build_display_number(**bad)

    with pytest.raises(kds.KoreIdDisplayError):
        kds.currency_iso_to_hex(99999)  # out of 3-hex range

    with pytest.raises(kds.KoreIdDisplayError):
        kds.parse_display_number("not-a-koreid")


def test_verify_never_raises_on_garbage():
    assert kds.verify_display_number("") is False
    assert kds.verify_display_number(None) is False  # type: ignore[arg-type]
    assert kds.verify_display_number("garbage") is False


def test_class_structured_method_and_legacy_regex():
    svc = kds.KoreIdDisplayFormatService()

    pair = asyncio.run(
        svc.generate_structured_display_id(context="unit-test", **_COMMON)
    )
    assert pair.is_valid is True
    assert pair.display_format == kds.build_display_number(**_COMMON)

    # The legacy DISPLAY_REGEX must accept the hex CT token per the spec example.
    assert svc.DISPLAY_REGEX.match(pair.display_format) is not None
    assert asyncio.run(svc.verify_structured_display_id(pair.display_format)) is True

    lineage = asyncio.run(svc.parse_structured_display_id(pair.display_format))
    assert lineage["parent_network"] == "1f4e5"
