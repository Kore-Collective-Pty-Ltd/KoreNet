from datetime import datetime, timezone
from typing import Dict


def build_pacs008_xml(
    message_id: str,
    amount: float,
    ccy: str,
    beneficiary_name: str,
    beneficiary_account: str,
    kore_id: str,
    uetr: str,
) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{message_id}</MsgId>
      <CreDtTm>{datetime.now(timezone.utc).isoformat()}Z</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf><SttlmMtd>CLRG</SttlmMtd></SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{kore_id}</InstrId>
        <EndToEndId>{beneficiary_name.replace(' ', '').upper()}-END2END</EndToEndId>
        <TxId>TX{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}</TxId>
        <UETR>{uetr}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy="{ccy}">{amount:.2f}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{datetime.now(timezone.utc).strftime('%Y-%m-%d')}</IntrBkSttlmDt>
      <Cdtr><Nm>{beneficiary_name}</Nm></Cdtr>
      <CdtrAcct><Id><Othr><Id>{beneficiary_account}</Id></Othr></Id></CdtrAcct>
      <RmtInf><Ustrd>{kore_id}</Ustrd></RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""
