"""Unit tests for swift_amount_utils (SWIFT MT field formatting)."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from swift_amount_utils import swift_amount, swift_field_32a, swift_value_date


@pytest.mark.parametrize(
    "value,expected",
    [
        (Decimal("2720007000.00"), "2720007000,00"),
        (10000000, "10000000,00"),
        (10000000.5, "10000000,50"),
        ("230000000", "230000000,00"),
        (Decimal("0.1"), "0,10"),
        (Decimal("2500000.005"), "2500000,01"),  # ROUND_HALF_UP
    ],
)
def test_swift_amount_comma_decimal_no_separators(value, expected):
    assert swift_amount(value) == expected


def test_swift_amount_has_no_thousands_separator():
    assert "," in swift_amount(10000000)  # comma is the decimal, not a separator
    assert swift_amount(10000000).count(",") == 1


def test_swift_value_date_from_iso_string():
    assert swift_value_date("2025-12-19T10:56:38.256916+00:00") == "251219"


def test_swift_value_date_from_datetime():
    assert swift_value_date(datetime(2026, 6, 25, tzinfo=timezone.utc)) == "260625"


def test_swift_field_32a_composition():
    assert (
        swift_field_32a("ZAR", Decimal("2720007000.00"), "2025-12-19T10:56:38+00:00")
        == "251219ZAR2720007000,00"
    )
