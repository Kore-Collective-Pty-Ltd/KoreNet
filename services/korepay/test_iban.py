"""Tests for the KorePay IBAN / BIC engine — real ISO 13616 & ISO 9362."""

from __future__ import annotations

import pytest
from iban import (
    IbanError,
    compute_check_digits,
    format_iban,
    normalize_iban,
    validate_bic,
    validate_iban,
)

# Canonical valid IBANs (ISO 13616 registry examples).
VALID = [
    "GB82WEST12345698765432",
    "DE89370400440532013000",
    "FR1420041010050500013M02606",
    "NL91ABNA0417164300",
    "CH9300762011623852957",
    "BE68539007547034",
    "ES9121000418450200051332",
]


# --------------------------------------------------------------------- validate_iban


@pytest.mark.parametrize("iban", VALID)
def test_valid_ibans_pass(iban):
    assert validate_iban(iban) == iban


def test_validate_strips_spaces():
    assert validate_iban("GB82 WEST 1234 5698 7654 32") == "GB82WEST12345698765432"


def test_bad_check_digits_fail():
    # flip the check digits of a valid IBAN
    with pytest.raises(IbanError):
        validate_iban("GB99WEST12345698765432")


def test_wrong_length_fails():
    with pytest.raises(IbanError):
        validate_iban("DE8937040044053201300")  # one short


def test_unknown_country_fails():
    with pytest.raises(IbanError):
        validate_iban("ZZ8937040044053201300000")


def test_non_alphanumeric_fails():
    with pytest.raises(IbanError):
        validate_iban("GB82WEST1234569876543$")


def test_non_numeric_check_digits_fail():
    with pytest.raises(IbanError):
        validate_iban("GBAAWEST12345698765432")


def test_empty_fails():
    with pytest.raises(IbanError):
        validate_iban("   ")


# --------------------------------------------------------------------- compute_check_digits


def test_compute_check_digits_reconstructs_valid_iban():
    # DE BBAN from the canonical example
    cd = compute_check_digits("DE", "370400440532013000")
    assert cd == "89"
    assert validate_iban("DE" + cd + "370400440532013000") == "DE89370400440532013000"


def test_compute_check_digits_gb():
    cd = compute_check_digits("GB", "WEST12345698765432")
    assert cd == "82"


def test_compute_check_digits_bad_bban():
    with pytest.raises(IbanError):
        compute_check_digits("DE", "37040044053201300$")


def test_compute_check_digits_bad_country():
    with pytest.raises(IbanError):
        compute_check_digits("D", "370400440532013000")


# --------------------------------------------------------------------- format_iban


def test_format_iban_groups_of_four():
    assert format_iban("GB82WEST12345698765432") == "GB82 WEST 1234 5698 7654 32"


def test_format_invalid_raises():
    with pytest.raises(IbanError):
        format_iban("GB99WEST12345698765432")


# --------------------------------------------------------------------- validate_bic


@pytest.mark.parametrize("bic", ["DEUTDEFF", "DEUTDEFF500", "NEDSZAJJ", "ABNANL2A"])
def test_valid_bics(bic):
    assert validate_bic(bic) == bic


def test_bic_lowercase_normalized():
    assert validate_bic("deutdeff") == "DEUTDEFF"


def test_bic_bad_length():
    with pytest.raises(IbanError):
        validate_bic("DEUTDE")


def test_bic_bad_structure():
    with pytest.raises(IbanError):
        validate_bic("1234DEFF")  # bank code must be letters


def test_normalize_rejects_non_string():
    with pytest.raises(IbanError):
        normalize_iban(None)  # type: ignore[arg-type]
