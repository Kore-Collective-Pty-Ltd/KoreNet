"""KoreCustody ISIN engine — unit tests (no stubs; real ISO 6166)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from isin import IsinError, isin_check_digit, parse_quantity, validate_isin

# --------------------------------------------------------------- check digit


def test_apple_isin_check_digit():
    # US0378331005 (Apple) — body US037833100, check digit 5
    assert isin_check_digit("US037833100") == 5


def test_validate_known_valid_isins():
    for good in ("US0378331005", "GB0002634946", "DE000BAY0017", "NL0000009165"):
        assert validate_isin(good) == good


def test_build_and_validate_roundtrip():
    body = "GB000263494"
    check = isin_check_digit(body)
    isin = body + str(check)
    assert validate_isin(isin) == isin


def test_normalize_lowercase_and_spaces():
    assert validate_isin(" us0378331005 ") == "US0378331005"


# --------------------------------------------------------------- rejections


def test_wrong_check_digit_rejected():
    with pytest.raises(IsinError):
        validate_isin("US0378331004")  # correct is ...5


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "US037833100",
        "US03783310055",
        "120378331005",
        "US0378_31005",
    ],
)
def test_structural_rejections(bad):
    with pytest.raises(IsinError):
        validate_isin(bad)


def test_check_digit_body_length_guard():
    with pytest.raises(IsinError):
        isin_check_digit("TOO-SHORT")


# --------------------------------------------------------------- quantity


def test_parse_quantity_ok():
    assert parse_quantity("100") == Decimal("100")
    assert parse_quantity("1.5") == Decimal("1.5")


def test_parse_quantity_rejects_float():
    with pytest.raises(IsinError):
        parse_quantity(1.5)


@pytest.mark.parametrize("bad", ["0", "-1", "abc"])
def test_parse_quantity_rejections(bad):
    with pytest.raises(IsinError):
        parse_quantity(bad)


def test_parse_quantity_scale_guard():
    with pytest.raises(IsinError):
        parse_quantity("1.1234567")  # 7 dp > max 6
