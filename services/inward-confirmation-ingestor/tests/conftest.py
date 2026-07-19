"""Shared test fixtures for the Inward Confirmation Ingestor."""

from __future__ import annotations

import pytest
from ici.config import Settings
from ici.store import InMemoryStore


@pytest.fixture
def settings() -> Settings:
    return Settings()


@pytest.fixture
def store() -> InMemoryStore:
    return InMemoryStore()


# A realistic MT910 Confirmation of Credit. UETR in block-3 tag 121; the
# account-servicer reference is field :20:; value/ccy/amount in :32A:.
MT910_SAMPLE = (
    "{1:F01SBZAZAJJAXXX0000000000}"
    "{2:O9101200260101NEDSZAJJAXXX00000000002601011200N}"
    "{3:{121:8280f2a7-90b7-4a52-ae41-afe56f2b1d3f}}"
    "{4:\r\n"
    ":20:INWARD-SB-000481\r\n"
    ":21:SREF-20250428-000380\r\n"
    ":25:1234567890\r\n"
    ":32A:250428ZAR24895294,72\r\n"
    ":52A:NEDSZAJJ\r\n"
    ":72:/BNF/Credit confirmed to beneficiary\r\n"
    "-}"
    "{5:{CHK:0123456789AB}}"
)

# A realistic camt.054 credit notification with AcctSvcrRef + UETR.
CAMT054_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.054.001.08">
  <BkToCstmrDbtCdtNtfctn>
    <Ntfctn>
      <Id>NTFCTN-1</Id>
      <Ntry>
        <Amt Ccy="ZAR">24895294.72</Amt>
        <CdtDbtInd>CRDT</CdtDbtInd>
        <Sts><Cd>BOOK</Cd></Sts>
        <ValDt><Dt>2025-04-28</Dt></ValDt>
        <AcctSvcr><FinInstnId><BICFI>SBZAZAJJ</BICFI></FinInstnId></AcctSvcr>
        <NtryDtls><TxDtls><Refs>
          <AcctSvcrRef>INWARD-SB-000481</AcctSvcrRef>
          <EndToEndId>SREF-20250428-000380</EndToEndId>
          <UETR>8280f2a7-90b7-4a52-ae41-afe56f2b1d3f</UETR>
        </Refs></TxDtls></NtryDtls>
      </Ntry>
    </Ntfctn>
  </BkToCstmrDbtCdtNtfctn>
</Document>
"""
