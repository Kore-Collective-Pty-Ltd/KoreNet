"""Parser tests for the statement, status-report and network-ack formats.

The Wells Fargo reconciliation case is the reason these exist: an MT940 ``:61:``
line is where the bank states the payments it actually booked, and an MT019 is
the only place a NON-delivery is ever reported. Both must survive parsing intact
and neither may invent a correlation key.
"""

from __future__ import annotations

import pytest
from ici.models import AckSource
from ici.parsers import (
    ParseError,
    parse_camt029,
    parse_camt053,
    parse_camt056,
    parse_mt012,
    parse_mt019,
    parse_mt19x,
    parse_mt900,
    parse_mt940,
    parse_mt942,
    parse_mt950,
    parse_pacs002,
    parse_pain002,
)

UETR = "3d2a4631-b94f-4804-8eaa-512454cf4182"

# A Wells Fargo customer statement carrying three booked entries: a credit with
# both our reference and the bank's, a debit, and a reversal.
MT940_SAMPLE = "\r\n".join(
    [
        "{1:F01WFBIUS6SAXXX0000000000}{2:O9401200260813WFBIUS6SAXXX00000000002608131200N}{4:",
        ":20:STMT-20260813-0001",
        ":25:WFBIUS6S/1301599765",
        ":28C:00187/00001",
        ":60F:C260812USD1000000,00",
        ":61:2608130813CD250000,00NTRFOUR-REF-000481//WF-INW-99001",
        "SUPPLEMENTARY DETAIL",
        ":86:/UETR/3d2a4631-b94f-4804-8eaa-512454cf4182",
        ":61:2608130813D50000,00NTRFOUR-REF-000482//WF-INW-99002",
        ":86:OUTGOING WIRE FEE",
        ":61:2608130813RC10000,00NTRFNONREF//WF-INW-99003",
        ":62F:C260813USD1190000,00",
        "-}",
    ]
)

MT019_SAMPLE = (
    "{1:F01WFBIUS6SAXXX0000000000}{2:O0191200260813WFBIUS6SAXXX00000000002608131200N}"
    "{4:{175:1200}{106:260813WFBIUS6SAXXX0000000001}{108:OUR-REF-000481}"
    "{102:WFBIUS6SXXX}{432:13}}"
)

MT012_SAMPLE = (
    "{1:F01WFBIUS6SAXXX0000000000}{2:O0121200260813WFBIUS6SAXXX00000000002608131200N}"
    "{4:{175:1200}{106:260813WFBIUS6SAXXX0000000001}{108:OUR-REF-000481}"
    "{102:WFBIUS6SXXX}}"
)

MT900_SAMPLE = "\r\n".join(
    [
        "{1:F01WFBIUS6SAXXX0000000000}{2:O9001200260813WFBIUS6SAXXX00000000002608131200N}"
        "{3:{121:" + UETR + "}}{4:",
        ":20:DEBIT-CONF-0001",
        ":21:OUR-REF-000481",
        ":25:1301599765",
        ":32A:260813USD250000,00",
        "-}",
    ]
)

MT199_SAMPLE = "\r\n".join(
    [
        "{1:F01WFBIUS6SAXXX0000000000}{2:O1991200260813WFBIUS6SAXXX00000000002608131200N}"
        "{3:{121:" + UETR + "}}{4:",
        ":20:GPI-ADVICE-0001",
        ":21:OUR-REF-000481",
        ":79:PAYMENT CREDITED TO BENEFICIARY STATUS ACCC",
        "-}",
    ]
)

PACS002_SAMPLE = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.002.001.10">
  <FIToFIPmtStsRpt>
    <TxInfAndSts>
      <StsId>STS-0001</StsId>
      <OrgnlInstrId>OUR-REF-000481</OrgnlInstrId>
      <OrgnlEndToEndId>E2E-000481</OrgnlEndToEndId>
      <OrgnlTxId>TX-000481</OrgnlTxId>
      <OrgnlUETR>{UETR}</OrgnlUETR>
      <TxSts>RJCT</TxSts>
      <StsRsnInf><Rsn><Cd>AC04</Cd></Rsn></StsRsnInf>
      <InstgAgt><FinInstnId><BICFI>WFBIUS6S</BICFI></FinInstnId></InstgAgt>
    </TxInfAndSts>
  </FIToFIPmtStsRpt>
</Document>"""

PAIN002_SAMPLE = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.002.001.10">
  <CstmrPmtStsRpt>
    <OrgnlPmtInfAndSts>
      <TxInfAndSts>
        <OrgnlEndToEndId>E2E-000481</OrgnlEndToEndId>
        <OrgnlUETR>{UETR}</OrgnlUETR>
        <TxSts>ACSP</TxSts>
      </TxInfAndSts>
    </OrgnlPmtInfAndSts>
  </CstmrPmtStsRpt>
</Document>"""

CAMT029_SAMPLE = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.029.001.09">
  <RsltnOfInvstgtn>
    <CxlDtls>
      <TxInfAndSts>
        <OrgnlEndToEndId>E2E-000481</OrgnlEndToEndId>
        <OrgnlUETR>{UETR}</OrgnlUETR>
        <CxlStsRsnInf><Rsn><Cd>ARDT</Cd></Rsn></CxlStsRsnInf>
      </TxInfAndSts>
    </CxlDtls>
    <Sts><Conf>RJCR</Conf></Sts>
  </RsltnOfInvstgtn>
</Document>"""

CAMT056_SAMPLE = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.056.001.08">
  <FIToFIPmtCxlReq>
    <Undrlyg>
      <TxInf>
        <CxlId>CXL-0001</CxlId>
        <OrgnlEndToEndId>E2E-000481</OrgnlEndToEndId>
        <OrgnlUETR>{UETR}</OrgnlUETR>
        <CxlRsnInf><Rsn><Cd>DUPL</Cd></Rsn></CxlRsnInf>
      </TxInf>
    </Undrlyg>
  </FIToFIPmtCxlReq>
</Document>"""

CAMT053_SAMPLE = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.08">
  <BkToCstmrStmt>
    <Stmt>
      <Id>STMT-20260813-0001</Id>
      <ElctrncSeqNb>187</ElctrncSeqNb>
      <Acct><Id><Othr><Id>1301599765</Id></Othr></Id></Acct>
      <Bal>
        <Tp><CdOrPrtry><Cd>OPBD</Cd></CdOrPrtry></Tp>
        <Amt Ccy="USD">1000000.00</Amt>
        <CdtDbtInd>CRDT</CdtDbtInd>
        <Dt><Dt>2026-08-12</Dt></Dt>
      </Bal>
      <Bal>
        <Tp><CdOrPrtry><Cd>CLBD</Cd></CdOrPrtry></Tp>
        <Amt Ccy="USD">1190000.00</Amt>
        <CdtDbtInd>CRDT</CdtDbtInd>
        <Dt><Dt>2026-08-13</Dt></Dt>
      </Bal>
      <Ntry>
        <Amt Ccy="USD">250000.00</Amt>
        <CdtDbtInd>CRDT</CdtDbtInd>
        <AcctSvcrRef>WF-INW-99001</AcctSvcrRef>
        <ValDt><Dt>2026-08-13</Dt></ValDt>
        <NtryDtls><TxDtls><Refs>
          <EndToEndId>OUR-REF-000481</EndToEndId>
          <UETR>{UETR}</UETR>
        </Refs></TxDtls></NtryDtls>
      </Ntry>
    </Stmt>
  </BkToCstmrStmt>
</Document>"""


# ---------------------------------------------------------------------------
# MT940 / MT950 / MT942 statements
# ---------------------------------------------------------------------------


def test_mt940_header_and_balances():
    stmt = parse_mt940(MT940_SAMPLE)
    assert stmt.source == AckSource.MT940
    assert stmt.statement_reference == "STMT-20260813-0001"
    assert stmt.account == "WFBIUS6S/1301599765"
    assert stmt.statement_number == "00187"
    assert stmt.sequence_number == "00001"
    assert stmt.opening_balance == "1000000.00"
    assert stmt.opening_balance_date == "2026-08-12"
    assert stmt.closing_balance == "1190000.00"
    assert stmt.currency == "USD"
    assert stmt.swift == "WFBIUS6S"
    assert len(stmt.entries) == 3


def test_mt940_credit_entry_keeps_both_references():
    """The whole point: OUR reference and the BANK's are captured separately."""
    entry = parse_mt940(MT940_SAMPLE).entries[0]
    assert entry.credit_debit == "CRDT"
    assert entry.is_reversal is False
    assert entry.amount == "250000.00"
    assert entry.currency == "USD"  # inherited from the statement balance
    assert entry.transaction_type == "NTRF"
    assert entry.account_owner_reference == "OUR-REF-000481"
    assert entry.account_servicer_reference == "WF-INW-99001"
    assert entry.supplementary == "SUPPLEMENTARY DETAIL"
    assert entry.value_date == "2026-08-13"


def test_mt940_uetr_only_when_bank_stated_it():
    entries = parse_mt940(MT940_SAMPLE).entries
    assert entries[0].uetr == UETR  # stated via /UETR/ in :86:
    assert entries[1].uetr is None  # not stated -> never invented
    assert entries[2].uetr is None


def test_mt940_narrative_is_bound_to_its_own_entry():
    entries = parse_mt940(MT940_SAMPLE).entries
    assert entries[1].narrative == "OUTGOING WIRE FEE"
    assert entries[0].narrative != entries[1].narrative


def test_mt940_debit_and_reversal_marks():
    entries = parse_mt940(MT940_SAMPLE).entries
    assert entries[1].credit_debit == "DBIT"
    assert entries[1].is_reversal is False
    assert entries[2].credit_debit == "CRDT"
    assert entries[2].is_reversal is True


def test_mt940_nonref_is_not_treated_as_a_reference():
    assert parse_mt940(MT940_SAMPLE).entries[2].account_owner_reference is None


def test_mt940_amounts_use_exact_decimal_not_float():
    for entry in parse_mt940(MT940_SAMPLE).entries:
        assert isinstance(entry.amount, str)
        assert "," not in entry.amount


def test_mt940_missing_field20_raises():
    with pytest.raises(ParseError):
        parse_mt940(MT940_SAMPLE.replace(":20:STMT-20260813-0001\r\n", ""))


def test_mt940_missing_account_raises():
    with pytest.raises(ParseError):
        parse_mt940(MT940_SAMPLE.replace(":25:WFBIUS6S/1301599765\r\n", ""))


def test_mt940_missing_both_balances_raises():
    stripped = MT940_SAMPLE.replace(":60F:C260812USD1000000,00\r\n", "").replace(
        ":62F:C260813USD1190000,00\r\n", ""
    )
    with pytest.raises(ParseError):
        parse_mt940(stripped)


def test_mt940_empty_payload_raises():
    with pytest.raises(ParseError):
        parse_mt940("   ")


def test_mt950_parses_same_structure():
    stmt = parse_mt950(MT940_SAMPLE)
    assert stmt.source == AckSource.MT950
    assert len(stmt.entries) == 3


def test_mt942_does_not_require_balances():
    interim = MT940_SAMPLE.replace(":60F:C260812USD1000000,00\r\n", "").replace(
        ":62F:C260813USD1190000,00\r\n", ""
    )
    stmt = parse_mt942(interim)
    assert stmt.source == AckSource.MT942
    assert len(stmt.entries) == 3


def test_debit_opening_balance_is_negative():
    stmt = parse_mt940(MT940_SAMPLE.replace(":60F:C260812USD", ":60F:D260812USD"))
    assert stmt.opening_balance == "-1000000.00"


# ---------------------------------------------------------------------------
# MT900 / MT199
# ---------------------------------------------------------------------------


def test_mt900_debit_confirmation():
    conf = parse_mt900(MT900_SAMPLE)
    assert conf.source == AckSource.MT900
    assert conf.uetr == UETR
    assert conf.bank_reference == "DEBIT-CONF-0001"
    assert conf.ack_status == "DEBITED"
    assert conf.amount == "250000.00"
    assert conf.currency == "USD"


def test_mt900_without_uetr_raises():
    with pytest.raises(ParseError):
        parse_mt900(MT900_SAMPLE.replace("{121:" + UETR + "}", ""))


def test_mt199_extracts_gpi_status():
    conf = parse_mt19x(MT199_SAMPLE)
    assert conf.source == AckSource.MT199
    assert conf.uetr == UETR
    assert conf.ack_status == "ACCC"


def test_mt199_without_recognised_status_leaves_it_unset():
    conf = parse_mt19x(MT199_SAMPLE.replace("STATUS ACCC", "UNDER REVIEW"))
    assert conf.ack_status is None  # never guessed


# ---------------------------------------------------------------------------
# MT012 / MT019 network system messages
# ---------------------------------------------------------------------------


def test_mt012_is_a_positive_delivery_ack():
    ack = parse_mt012(MT012_SAMPLE)
    assert ack.source == AckSource.MT012
    assert ack.delivered is True
    assert ack.mir == "260813WFBIUS6SAXXX0000000001"
    assert ack.mur == "OUR-REF-000481"


def test_mt019_is_a_negative_ack_with_verbatim_reason():
    ack = parse_mt019(MT019_SAMPLE)
    assert ack.source == AckSource.MT019
    assert ack.delivered is False
    assert ack.reason_code == "13"  # passed through, not interpreted
    assert ack.mir == "260813WFBIUS6SAXXX0000000001"


def test_mt019_without_mir_or_mur_raises():
    with pytest.raises(ParseError):
        parse_mt019("{1:F01WFBIUS6SAXXX0000000000}{4:{432:13}}")


# ---------------------------------------------------------------------------
# ISO 20022 status reports
# ---------------------------------------------------------------------------


def test_pacs002_rejection_carries_reason_code():
    conf = parse_pacs002(PACS002_SAMPLE)
    assert conf.source == AckSource.PACS_002
    assert conf.uetr == UETR
    assert conf.ack_status == "RJCT/AC04"
    assert conf.swift == "WFBIUS6S"


def test_pacs002_without_uetr_raises():
    with pytest.raises(ParseError):
        parse_pacs002(PACS002_SAMPLE.replace(f"<OrgnlUETR>{UETR}</OrgnlUETR>", ""))


def test_pacs002_without_status_raises():
    with pytest.raises(ParseError):
        parse_pacs002(PACS002_SAMPLE.replace("<TxSts>RJCT</TxSts>", ""))


def test_pain002_accepted_status():
    conf = parse_pain002(PAIN002_SAMPLE)
    assert conf.source == AckSource.PAIN_002
    assert conf.ack_status == "ACSP"
    assert conf.uetr == UETR


def test_camt029_resolution_status():
    conf = parse_camt029(CAMT029_SAMPLE)
    assert conf.source == AckSource.CAMT_029
    assert conf.uetr == UETR
    assert conf.ack_status.startswith("RJCR")


def test_camt056_is_a_request_not_an_outcome():
    conf = parse_camt056(CAMT056_SAMPLE)
    assert conf.source == AckSource.CAMT_056
    assert conf.ack_status.startswith("CANCELLATION_REQUESTED")
    assert conf.uetr == UETR


def test_malformed_xml_raises_for_every_iso_parser():
    for parser in (parse_pacs002, parse_pain002, parse_camt029, parse_camt056):
        with pytest.raises(ParseError):
            parser("<Document><broken>")


# ---------------------------------------------------------------------------
# camt.053
# ---------------------------------------------------------------------------


def test_camt053_header_and_balances():
    stmt = parse_camt053(CAMT053_SAMPLE)
    assert stmt.source == AckSource.CAMT_053
    assert stmt.statement_reference == "STMT-20260813-0001"
    assert stmt.account == "1301599765"
    assert stmt.statement_number == "187"
    assert stmt.opening_balance == "1000000.00"
    assert stmt.closing_balance == "1190000.00"
    assert stmt.currency == "USD"


def test_camt053_entry_references_and_uetr():
    entry = parse_camt053(CAMT053_SAMPLE).entries[0]
    assert entry.amount == "250000.00"
    assert entry.credit_debit == "CRDT"
    assert entry.account_owner_reference == "OUR-REF-000481"
    assert entry.account_servicer_reference == "WF-INW-99001"
    assert entry.uetr == UETR


def test_camt053_missing_account_raises():
    with pytest.raises(ParseError):
        parse_camt053(CAMT053_SAMPLE.replace("<Othr><Id>1301599765</Id></Othr>", ""))


def test_camt053_malformed_xml_raises():
    with pytest.raises(ParseError):
        parse_camt053("<Document><broken>")
