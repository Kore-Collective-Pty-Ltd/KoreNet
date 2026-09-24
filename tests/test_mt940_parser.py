"""MT940 parser guards: comma decimals, C/D direction, reversals, strict balances."""

from decimal import Decimal

import pytest

from korenet_infrastructure.banking_rails.mt940_parser import (
    Mt940ParseError,
    parse_mt940,
    parse_mt940_statements,
)

ACCOUNT = "12345675279"


def _stmt(lines, opening="C260921ZAR1000,00", closing="C260921ZAR1150,25"):
    body = "\n".join(
        [
            ":20:STMT-2026-0921",
            f":25:{ACCOUNT}",
            ":28C:00021/001",
            f":60F:{opening}",
            *lines,
            f":62F:{closing}",
            "-",
        ]
    )
    return body


def test_parses_a_balanced_statement():
    stmt = parse_mt940(
        _stmt(
            [
                ":61:2609210921C250,50NTRFINV-1//BANKREF1",
                ":86:Payment from Inotrah",
                ":61:2609210921D100,25NTRFINV-2//BANKREF2",
                ":86:Supplier payment",
            ]
        )
    )
    assert stmt.account == ACCOUNT
    assert stmt.currency == "ZAR"
    assert stmt.opening_balance == Decimal("1000.00")
    assert stmt.closing_balance == Decimal("1150.25")
    assert len(stmt.entries) == 2
    assert stmt.is_balanced()


def test_comma_is_the_decimal_separator():
    stmt = parse_mt940(
        _stmt([":61:2609210921C250,50NTRFX//B"], closing="C260921ZAR1250,50")
    )
    assert stmt.entries[0].amount == Decimal("250.50")
    assert stmt.closing_balance == Decimal("1250.50")


def test_direction_comes_from_the_cd_mark():
    credit = parse_mt940(
        _stmt([":61:2609210921C10,00NTRFA//B"], closing="C260921ZAR1010,00")
    )
    debit = parse_mt940(
        _stmt([":61:2609210921D10,00NTRFA//B"], closing="C260921ZAR990,00")
    )
    assert credit.entries[0].is_credit is True
    assert debit.entries[0].is_credit is False
    assert credit.is_balanced() and debit.is_balanced()


def test_reversal_marks_invert_direction():
    # RC reverses a credit, so it removes money.
    rc = parse_mt940(
        _stmt([":61:2609210921RC10,00NTRFA//B"], closing="C260921ZAR990,00")
    )
    rd = parse_mt940(
        _stmt([":61:2609210921RD10,00NTRFA//B"], closing="C260921ZAR1010,00")
    )
    assert rc.entries[0].is_credit is False
    assert rd.entries[0].is_credit is True


def test_debit_closing_balance_is_negative():
    stmt = parse_mt940(
        _stmt([":61:2609210921D1500,00NTRFA//B"], closing="D260921ZAR500,00")
    )
    assert stmt.closing_balance == Decimal("-500.00")
    assert stmt.is_balanced()


def test_missing_balances_are_refused():
    # An entry before any :60F: means the currency is unknown.
    with pytest.raises(Mt940ParseError, match="opening balance"):
        parse_mt940(":20:X\n:25:123\n:61:2609210921C1,00NTRFA//B\n")
    # And a statement with no balances at all is refused outright.
    with pytest.raises(Mt940ParseError, match="opening"):
        parse_mt940(":20:X\n:25:123\n")


def test_missing_account_is_refused():
    with pytest.raises(Mt940ParseError, match=":25:"):
        parse_mt940(":20:X\n:60F:C260921ZAR0,00\n:62F:C260921ZAR0,00\n")


def test_malformed_statement_line_is_refused():
    with pytest.raises(Mt940ParseError, match=":61:"):
        parse_mt940(_stmt([":61:not-a-statement-line"]))


def test_malformed_balance_is_refused():
    with pytest.raises(Mt940ParseError, match="balance"):
        parse_mt940(_stmt([], opening="GARBAGE"))


def test_unexpected_currency_is_refused():
    with pytest.raises(Mt940ParseError, match="EUR"):
        parse_mt940(
            _stmt([], opening="C260921EUR0,00", closing="C260921EUR0,00"),
            expected_currency="ZAR",
        )


def test_narrative_is_carried_into_remittance():
    stmt = parse_mt940(
        _stmt(
            [
                ":61:2609210921C250,50NTRFINV-1//BANKREF1",
                ":86:Invoice 1 settlement",
                "continuation of the narrative",
            ],
            closing="C260921ZAR1250,50",
        )
    )
    entry = stmt.entries[0]
    assert entry.entry_ref == "INV-1"
    assert "Invoice 1 settlement" in entry.remittance
    assert "continuation" in entry.remittance


def test_multi_statement_file_yields_each_statement():
    payload = (
        _stmt([":61:2609210921C250,50NTRFA//B"], closing="C260921ZAR1250,50")
        + "\n"
        + "\n".join(
            [
                ":20:STMT-2026-0922",
                f":25:{ACCOUNT}",
                ":60F:C260922ZAR1250,50",
                ":61:2609220922D50,50NTRFB//C",
                ":62F:C260922ZAR1200,00",
                "-",
            ]
        )
    )
    statements = parse_mt940_statements(payload)
    assert len(statements) == 2
    assert all(s.is_balanced() for s in statements)
    with pytest.raises(Mt940ParseError, match="found 2"):
        parse_mt940(payload)


def test_an_empty_period_still_has_to_balance():
    stmt = parse_mt940(_stmt([], closing="C260921ZAR1000,00"))
    assert stmt.entries == ()
    assert stmt.is_balanced()


def test_unbalanced_statement_parses_but_reports_unbalanced():
    # Parsing succeeds; the ledger sync is what refuses to post it.
    stmt = parse_mt940(
        _stmt([":61:2609210921C10,00NTRFA//B"], closing="C260921ZAR9999,00")
    )
    assert stmt.is_balanced() is False
