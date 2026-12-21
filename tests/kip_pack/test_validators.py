import os, sys, pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
from kip_pack.validators import (
    assert_non_blank_swift,
    assert_ack_in_field72,
    validate_beneficiary_account_is_numeric,
    assert_format_continuity,
)


def test_non_blank_swift():
    fields = {
        "20": "REF",
        "32A": "250921USD1000,00",
        "50K": "Kore Treasury",
        "57A": "CITIUS33XXX",
        "59": "/1560706447\nACME LTD",
        "70": "KORE-TXN-ABCDEFGH-ABCD",
        "72": "/ACK/REQUEST ACKNOWLEDGMENT",
        "121": "11111111-1111-1111-1111-111111111111",
    }
    assert_non_blank_swift(fields)


def test_ack_in_field72():
    field72 = "/ACK/REQUEST ACKNOWLEDGMENT"
    assert_ack_in_field72(field72)


@pytest.mark.parametrize(
    "acct,ok",
    [("1234567890", True), ("001560706447", True), ("ABC12345", False), ("", False)],
)
def test_beneficiary_account_numeric(acct, ok):
    if ok:
        validate_beneficiary_account_is_numeric(acct)
    else:
        with pytest.raises(ValueError):
            validate_beneficiary_account_is_numeric(acct)


def test_format_continuity():
    assert_format_continuity("swift")
    assert_format_continuity("iso")
    with pytest.raises(ValueError):
        assert_format_continuity("mixed")
