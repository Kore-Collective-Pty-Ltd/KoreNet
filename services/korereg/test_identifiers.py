"""KoreReg identifier engine — unit tests (no stubs; real ISO 17442 LEI)."""

from __future__ import annotations

from datetime import date

import pytest

from identifiers import (
    LeiError,
    lei_check_digits,
    normalize_lei,
    reporting_due_date,
    validate_lei,
)

# --------------------------------------------------------------- LEI


def test_validate_known_valid_leis():
    for good in (
        "7LTWFZYICNSX8D621K86",
        "549300ABCDEFGH123439",
        "529900T8BM49AURSDO55",
    ):
        assert validate_lei(good) == good


def test_check_digits_roundtrip():
    prefix = "213800QILIUD4ROSUO"
    cd = lei_check_digits(prefix)
    assert validate_lei(prefix + cd) == prefix + cd


def test_normalize_lowercase_and_spaces():
    assert validate_lei(" 7ltwfzyicnsx8d621k86 ") == "7LTWFZYICNSX8D621K86"


def test_wrong_check_digits_rejected():
    with pytest.raises(LeiError):
        validate_lei("7LTWFZYICNSX8D621K87")  # correct is ...86


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "7LTWFZYICNSX8D621K8",
        "7LTWFZYICNSX8D621K867",
        "7LTWFZYICNSX8D621K8_",
    ],
)
def test_structural_rejections(bad):
    with pytest.raises(LeiError):
        validate_lei(bad)


def test_check_digits_prefix_length_guard():
    with pytest.raises(LeiError):
        lei_check_digits("TOO-SHORT")


# --------------------------------------------------------------- due dates


def test_due_date_adds_business_days():
    # Tue 2026-06-30 + 5 business days -> Tue 2026-07-07 (skips weekend)
    assert reporting_due_date(date(2026, 6, 30), 5) == date(2026, 7, 7)


def test_due_date_zero_lag_rolls_off_weekend():
    # Sat 2026-07-04 + 0 -> rolls to Mon 2026-07-06
    assert reporting_due_date(date(2026, 7, 4), 0) == date(2026, 7, 6)


def test_due_date_negative_lag_rejected():
    with pytest.raises(LeiError):
        reporting_due_date(date(2026, 6, 30), -1)
