"""camt.053 parser guards: strict balances, correct signs, no silent empties,
and no XML entity expansion."""

from decimal import Decimal

import pytest

from korenet_infrastructure.banking_rails.csob_sk_camt053 import (
    Camt053ParseError,
    parse_camt053,
)

NS = "urn:iso:std:iso:20022:tech:xsd:camt.053.001.08"


def _doc(balances: str, entries: str = "", ccy: str = "EUR") -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="{NS}">
  <BkToCstmrStmt>
    <Stmt>
      <Id>STMT-2026-09-19</Id>
      <Acct><Id><IBAN>SK8675000000004034671206</IBAN></Id><Ccy>{ccy}</Ccy></Acct>
      {balances}
      {entries}
    </Stmt>
  </BkToCstmrStmt>
</Document>"""


def _bal(code: str, amount: str, ind: str = "CRDT", ccy: str = "EUR") -> str:
    return f"""<Bal><Tp><CdOrPrtry><Cd>{code}</Cd></CdOrPrtry></Tp>
      <Amt Ccy="{ccy}">{amount}</Amt><CdtDbtInd>{ind}</CdtDbtInd></Bal>"""


def _ntry(amount: str, ind: str, ref: str, ccy: str = "EUR") -> str:
    return f"""<Ntry>
      <Amt Ccy="{ccy}">{amount}</Amt>
      <CdtDbtInd>{ind}</CdtDbtInd>
      <ValDt><Dt>2026-09-19</Dt></ValDt>
      <AcctSvcrRef>{ref}</AcctSvcrRef>
      <NtryDtls><TxDtls>
        <Refs><EndToEndId>E2E-{ref}</EndToEndId></Refs>
        <RltdPties><Dbtr><Nm>Payer s.r.o.</Nm></Dbtr><Cdtr><Nm>Payee s.r.o.</Nm></Cdtr></RltdPties>
        <RmtInf><Ustrd>INV-{ref}</Ustrd></RmtInf>
      </TxDtls></NtryDtls>
    </Ntry>"""


def test_parses_a_balanced_statement():
    xml = _doc(
        _bal("OPBD", "1000.00") + _bal("CLBD", "1150.25"),
        _ntry("250.50", "CRDT", "A1") + _ntry("100.25", "DBIT", "A2"),
    )
    stmt = parse_camt053(xml)
    assert stmt.account == "SK8675000000004034671206"
    assert stmt.currency == "EUR"
    assert stmt.opening_balance == Decimal("1000.00")
    assert stmt.closing_balance == Decimal("1150.25")
    assert len(stmt.entries) == 2
    assert stmt.is_balanced()


def test_credit_and_debit_sides_are_read_from_the_indicator():
    xml = _doc(
        _bal("OPBD", "0.00") + _bal("CLBD", "150.25"),
        _ntry("250.50", "CRDT", "A1") + _ntry("100.25", "DBIT", "A2"),
    )
    stmt = parse_camt053(xml)
    credit, debit = stmt.entries
    assert credit.is_credit and not debit.is_credit
    assert stmt.credit_total() == Decimal("250.50")
    assert stmt.debit_total() == Decimal("100.25")


def test_debit_side_closing_balance_is_negative():
    xml = _doc(_bal("OPBD", "0.00") + _bal("CLBD", "40.00", ind="DBIT"))
    assert parse_camt053(xml).closing_balance == Decimal("-40.00")


def test_missing_balances_are_refused_not_defaulted():
    with pytest.raises(Camt053ParseError, match="opening"):
        parse_camt053(_doc(_bal("OPBD", "1.00")))
    with pytest.raises(Camt053ParseError, match="opening"):
        parse_camt053(_doc(_bal("CLBD", "1.00")))


def test_malformed_xml_is_an_error_not_an_empty_statement():
    with pytest.raises(Camt053ParseError, match="well-formed"):
        parse_camt053("<Document><unclosed>")


def test_missing_account_is_refused():
    xml = f"""<?xml version="1.0"?><Document xmlns="{NS}"><BkToCstmrStmt><Stmt>
      <Id>S1</Id><Acct><Ccy>EUR</Ccy></Acct>
      {_bal("OPBD", "0.00")}{_bal("CLBD", "0.00")}
    </Stmt></BkToCstmrStmt></Document>"""
    with pytest.raises(Camt053ParseError, match="account"):
        parse_camt053(xml)


def test_unexpected_currency_is_refused():
    xml = _doc(
        _bal("OPBD", "0.00", ccy="USD") + _bal("CLBD", "0.00", ccy="USD"), ccy="USD"
    )
    with pytest.raises(Camt053ParseError, match="USD"):
        parse_camt053(xml, expected_currency="EUR")


def test_entry_metadata_is_carried_through():
    xml = _doc(
        _bal("OPBD", "0.00") + _bal("CLBD", "10.00"), _ntry("10.00", "CRDT", "A1")
    )
    entry = parse_camt053(xml).entries[0]
    assert entry.entry_ref == "A1"
    assert entry.value_date == "2026-09-19"
    assert entry.remittance == "INV-A1"
    assert entry.counterparty == "Payer s.r.o."


def test_statement_period_and_entry_provenance_fields():
    """G-P0-007: statement_date/period + booking/end-to-end/bank-ref/account."""
    ntry = """<Ntry>
      <Amt Ccy="EUR">10.00</Amt><CdtDbtInd>CRDT</CdtDbtInd>
      <ValDt><Dt>2026-09-20</Dt></ValDt>
      <BookgDt><Dt>2026-09-19</Dt></BookgDt>
      <AcctSvcrRef>A1</AcctSvcrRef>
      <NtryDtls><TxDtls>
        <Refs><EndToEndId>E2E-9</EndToEndId><TxId>TX-9</TxId></Refs>
        <RltdPties><Dbtr><Id><IBAN>DE89370400440532013000</IBAN></Id></Dbtr></RltdPties>
        <RmtInf><Ustrd>INV-9</Ustrd></RmtInf>
      </TxDtls></NtryDtls>
    </Ntry>"""
    xml = _doc(
        _bal("OPBD", "0.00") + _bal("CLBD", "10.00"), ntry
    ).replace(
        "<Id>STMT-2026-09-19</Id>",
        "<Id>STMT-2026-09-19</Id><CreDtTm>2026-09-19T22:00:00</CreDtTm>"
        "<FrToDt><FrDtTm>2026-09-01</FrDtTm><ToDtTm>2026-09-19</ToDtTm></FrToDt>",
    )
    stmt = parse_camt053(xml)
    assert stmt.statement_date == "2026-09-19T22:00:00"
    assert stmt.period_from == "2026-09-01"
    assert stmt.period_to == "2026-09-19"
    entry = stmt.entries[0]
    assert entry.booking_date == "2026-09-19"
    assert entry.end_to_end_id == "E2E-9"
    assert entry.bank_reference == "TX-9"
    assert entry.counterparty_account == "DE89370400440532013000"


def test_statement_with_no_entries_still_requires_balances_to_agree():
    # A genuinely empty statement period is legitimate, but must still balance.
    xml = _doc(_bal("OPBD", "500.00") + _bal("CLBD", "500.00"))
    stmt = parse_camt053(xml)
    assert stmt.entries == ()
    assert stmt.is_balanced()


def test_billion_laughs_is_not_expanded():
    bomb = """<?xml version="1.0"?>
    <!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;&lol;">]>
    <Document><BkToCstmrStmt><Stmt><Id>&lol2;</Id></Stmt></BkToCstmrStmt></Document>"""
    with pytest.raises(Camt053ParseError):
        parse_camt053(bomb)
