"""A UETR must be a UUID. Anything else must be rejected, not stored.

Motivated by a real camt.054 carrying <UETR>KORE-ENT-EFA1FD85-9173</UETR> - an
internal KoreID, not a UETR. Accepting it would have written a reference into the
correlation column that no bank can resolve in the gpi Tracker.
"""

from __future__ import annotations

import pytest
from ici.parsers import ParseError, parse_camt053, parse_camt054, parse_pacs002

GOOD_UETR = "3d2a4631-b94f-4804-8eaa-512454cf4182"
BAD_UETR = "KORE-ENT-EFA1FD85-9173"


def _camt054(uetr: str) -> str:
    return f"""<?xml version="1.0" ?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.054.001.08">
  <BkToCstmrDbtCdtNtfctn><Ntfctn>
    <Id>Internal_Pending</Id>
    <Acct><Id><Othr><Id>8618159373</Id></Othr></Id><Ccy>USD</Ccy></Acct>
    <Ntry>
      <Amt Ccy="USD">100000000.00</Amt>
      <CdtDbtInd>CRDT</CdtDbtInd>
      <Sts>PDNG</Sts>
      <NtryDtls><TxDtls><Refs>
        <UETR>{uetr}</UETR>
        <AcctSvcrRef>Internal_Pending</AcctSvcrRef>
      </Refs></TxDtls></NtryDtls>
    </Ntry>
  </Ntfctn></BkToCstmrDbtCdtNtfctn>
</Document>"""


def test_camt054_rejects_a_non_uuid_uetr():
    with pytest.raises(ParseError) as exc:
        parse_camt054(_camt054(BAD_UETR))
    assert "not a valid UETR" in str(exc.value)
    assert BAD_UETR in str(exc.value)


def test_camt054_accepts_a_real_uetr():
    conf = parse_camt054(_camt054(GOOD_UETR))
    assert conf.uetr == GOOD_UETR
    assert conf.ack_status == "PDNG"  # pending is captured as stated, not as booked


def test_explicit_uetr_override_is_also_validated():
    with pytest.raises(ParseError):
        parse_camt054(_camt054(GOOD_UETR), explicit_uetr=BAD_UETR)


def test_pacs002_rejects_a_non_uuid_original_uetr():
    xml = f"""<?xml version="1.0"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.002.001.10">
  <FIToFIPmtStsRpt><TxInfAndSts>
    <OrgnlTxId>TX-1</OrgnlTxId>
    <OrgnlUETR>{BAD_UETR}</OrgnlUETR>
    <TxSts>ACSP</TxSts>
  </TxInfAndSts></FIToFIPmtStsRpt>
</Document>"""
    with pytest.raises(ParseError) as exc:
        parse_pacs002(xml)
    assert "not a valid UETR" in str(exc.value)


def test_statement_entry_survives_a_bad_uetr_without_storing_it():
    """A statement is still captured; the malformed UETR is simply not promoted."""
    xml = f"""<?xml version="1.0"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.08">
  <BkToCstmrStmt><Stmt>
    <Id>STMT-1</Id>
    <Acct><Id><Othr><Id>8618159373</Id></Othr></Id></Acct>
    <Ntry>
      <Amt Ccy="USD">100000000.00</Amt>
      <CdtDbtInd>CRDT</CdtDbtInd>
      <AcctSvcrRef>WF-1</AcctSvcrRef>
      <NtryDtls><TxDtls><Refs>
        <EndToEndId>OUR-REF-1</EndToEndId>
        <UETR>{BAD_UETR}</UETR>
      </Refs></TxDtls></NtryDtls>
    </Ntry>
  </Stmt></BkToCstmrStmt>
</Document>"""
    stmt = parse_camt053(xml)
    entry = stmt.entries[0]
    assert entry.account_owner_reference == "OUR-REF-1"
    assert entry.amount == "100000000.00"
    assert entry.uetr is None  # the bad value is dropped, never stored as a UETR


def test_camt054_conflicting_explicit_uetr_is_rejected():
    with pytest.raises(ParseError, match="conflicts"):
        parse_camt054(_camt054(GOOD_UETR), explicit_uetr="ab581b09-f2f7-4897-b0e3-8e1294a7f41d")


def test_camt054_debit_remains_debit_evidence():
    raw = _camt054(GOOD_UETR).replace("CRDT", "DBIT")
    assert parse_camt054(raw).ack_status == "DBIT/PDNG"


def test_camt054_absent_status_is_not_invented():
    raw = _camt054(GOOD_UETR).replace("<Sts>PDNG</Sts>", "")
    assert parse_camt054(raw).ack_status is None


def test_pacs002_conflicting_override_and_multiple_transactions_rejected():
    from .test_ack_formats import PACS002_SAMPLE

    with pytest.raises(ParseError, match="conflicts"):
        parse_pacs002(PACS002_SAMPLE, explicit_uetr="ab581b09-f2f7-4897-b0e3-8e1294a7f41d")
    multiple = PACS002_SAMPLE.replace("</TxInfAndSts>", "</TxInfAndSts><TxInfAndSts/>")
    with pytest.raises(ParseError, match="exactly one"):
        parse_pacs002(multiple)


def test_pacs002_prefers_account_servicer_reference():
    from .test_ack_formats import PACS002_SAMPLE

    raw = PACS002_SAMPLE.replace("</TxInfAndSts>", "<AcctSvcrRef>TEST-SERVICER-REF</AcctSvcrRef></TxInfAndSts>")
    conf = parse_pacs002(raw)
    assert conf.bank_reference == "TEST-SERVICER-REF"
    assert conf.evidence_ref == "pacs.002:TEST-SERVICER-REF"
