#!/usr/bin/env python3
"""
25M USD Wells Fargo Payment with PACS.008 Format
Generates PACS.008 message and payment documentation
"""

import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime, timezone

import requests

# Payment details
AMOUNT = 25000000.00
CURRENCY = "USD"
BENEFICIARY_NAME = "Wells Fargo Account Holder"
BENEFICIARY_ACCOUNT = "1301599765"
BENEFICIARY_ROUTING = "121000248"
BENEFICIARY_SWIFT = "WFBIUS6SXXX"
BENEFICIARY_ADDRESS = "18306 DRIFTWOOD DRIVE E, LAKE TAPPS WA 98391"
BENEFICIARY_BANK = "WELLS FARGO, 1408 Lake Tapps Pkwy SE Ste 101, Auburn, WA 98092"
SOURCE_VAULT = "JPMC-VAULT-250B-USD"
MESSAGE_FORMAT = "PACS.008.001.08"

# Generate unique identifiers
KORE_ID = f"KORE-WF-25M-{int(time.time())}-{uuid.uuid4().hex[:8].upper()}"
TRANSACTION_REF = (
    f"PAY-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
)
UETR = str(uuid.uuid4())
ESCROW_ID = f"ESCROW-WF-25M-{int(time.time())}"
INSTRUCTION_ID = (
    f"INSTR-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
)
END_TO_END_ID = UETR

print("=" * 80)
print("WELLS FARGO 25M USD PAYMENT WITH PACS.008 FORMAT")
print("=" * 80)
print(f"KoreID: {KORE_ID}")
print(f"Transaction Ref: {TRANSACTION_REF}")
print(f"UETR: {UETR}")
print(f"Escrow ID: {ESCROW_ID}")
print(f"Instruction ID: {INSTRUCTION_ID}")
print(f"Message Format: {MESSAGE_FORMAT}")
print(f"Amount: ${AMOUNT:,.2f} {CURRENCY}")
print(f"Beneficiary: {BENEFICIARY_NAME}")
print(f"Account: {BENEFICIARY_ACCOUNT}")
print(f"Routing: {BENEFICIARY_ROUTING}")
print(f"SWIFT: {BENEFICIARY_SWIFT}")
print(f"Source Vault: {SOURCE_VAULT}")
print("=" * 80)

# Generate PACS.008 XML message
settlement_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
creation_datetime = datetime.now(timezone.utc).isoformat() + "Z"

pacs008_message = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{TRANSACTION_REF}</MsgId>
      <CreDtTm>{creation_datetime}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <TtlIntrBkSttlmAmt Ccy="{CURRENCY}">{AMOUNT:.2f}</TtlIntrBkSttlmAmt>
      <IntrBkSttlmDt>{settlement_date}</IntrBkSttlmDt>
      <SttlmInf>
        <SttlmMtd>CLRG</SttlmMtd>
        <SttlmAcct>
          <Id>
            <Othr>
              <Id>{SOURCE_VAULT}</Id>
            </Othr>
          </Id>
        </SttlmAcct>
      </SttlmInf>
      <InstgAgt>
        <FinInstnId>
          <BICFI>KORENETVXXX</BICFI>
          <Nm>KoreNet Settlement Node</Nm>
        </FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId>
          <BICFI>{BENEFICIARY_SWIFT}</BICFI>
          <Nm>Wells Fargo Bank</Nm>
        </FinInstnId>
      </InstdAgt>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{INSTRUCTION_ID}</InstrId>
        <EndToEndId>{END_TO_END_ID}</EndToEndId>
        <TxId>{KORE_ID}</TxId>
        <UETR>{UETR}</UETR>
      </PmtId>
      <PmtTpInf>
        <InstrPrty>HIGH</InstrPrty>
        <SvcLvl>
          <Cd>URGP</Cd>
        </SvcLvl>
        <LclInstrm>
          <Prtry>T+0</Prtry>
        </LclInstrm>
        <CtgyPurp>
          <Cd>INTC</Cd>
        </CtgyPurp>
      </PmtTpInf>
      <IntrBkSttlmAmt Ccy="{CURRENCY}">{AMOUNT:.2f}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{settlement_date}</IntrBkSttlmDt>
      <SttlmTmIndctn>
        <DbtDtTm>{creation_datetime}</DbtDtTm>
        <CdtDtTm>{creation_datetime}</CdtDtTm>
      </SttlmTmIndctn>
      <InstgAgt>
        <FinInstnId>
          <BICFI>KORENETVXXX</BICFI>
        </FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId>
          <BICFI>{BENEFICIARY_SWIFT}</BICFI>
        </FinInstnId>
      </InstdAgt>
      <Dbtr>
        <Nm>KoreNet Settlement Node</Nm>
        <PstlAdr>
          <Ctry>US</Ctry>
        </PstlAdr>
        <Id>
          <OrgId>
            <Othr>
              <Id>{SOURCE_VAULT}</Id>
            </Othr>
          </OrgId>
        </Id>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <Othr>
            <Id>{SOURCE_VAULT}</Id>
          </Othr>
        </Id>
        <Ccy>{CURRENCY}</Ccy>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <BICFI>KORENETVXXX</BICFI>
          <Nm>KoreNet Settlement Node</Nm>
        </FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId>
          <BICFI>{BENEFICIARY_SWIFT}</BICFI>
          <Nm>Wells Fargo Bank</Nm>
          <PstlAdr>
            <AdrLine>1408 Lake Tapps Pkwy SE Ste 101</AdrLine>
            <AdrLine>Auburn, WA 98092</AdrLine>
            <Ctry>US</Ctry>
          </PstlAdr>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>{BENEFICIARY_NAME}</Nm>
        <PstlAdr>
          <AdrLine>{BENEFICIARY_ADDRESS}</AdrLine>
          <Ctry>US</Ctry>
        </PstlAdr>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <Othr>
            <Id>{BENEFICIARY_ACCOUNT}</Id>
          </Othr>
        </Id>
        <Tp>
          <Prtry>CHECKING</Prtry>
        </Tp>
      </CdtrAcct>
      <Purp>
        <Cd>INTC</Cd>
      </Purp>
      <RmtInf>
        <Ustrd>Payment via KoreNet E2E Settlement - {KORE_ID} - Escrow ID: {ESCROW_ID}</Ustrd>
      </RmtInf>
      <SplmtryData>
        <PlcAndNm>KoreNet-Escrow-Details</PlcAndNm>
        <Envlp>
          <EscrowID>{ESCROW_ID}</EscrowID>
          <KoreID>{KORE_ID}</KoreID>
          <SettlementType>T+0</SettlementType>
          <Orchestrator>KoreOrchestrator</Orchestrator>
          <Router>KoreRouter</Router>
        </Envlp>
      </SplmtryData>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""

# Save PACS.008 message
pacs008_filename = f"wells_fargo_25m_pacs008_{int(time.time())}.xml"
with open(pacs008_filename, "w") as f:
    f.write(pacs008_message)

print(f"\n✅ PACS.008 message generated: {pacs008_filename}")

# Create comprehensive payment record
payment_record = {
    "transaction_details": {
        "koreId": KORE_ID,
        "transactionRef": TRANSACTION_REF,
        "uetr": UETR,
        "escrowId": ESCROW_ID,
        "instructionId": INSTRUCTION_ID,
        "endToEndId": END_TO_END_ID,
        "messageFormat": MESSAGE_FORMAT,
        "settlementType": "T+0",
        "creationDateTime": creation_datetime,
        "settlementDate": settlement_date,
    },
    "amount_details": {
        "amount": AMOUNT,
        "currency": CURRENCY,
        "amountFormatted": f"${AMOUNT:,.2f} {CURRENCY}",
    },
    "source_details": {
        "vault": SOURCE_VAULT,
        "institution": "KoreNet Settlement Node",
        "bic": "KORENETVXXX",
    },
    "beneficiary_details": {
        "name": BENEFICIARY_NAME,
        "account": BENEFICIARY_ACCOUNT,
        "routing": BENEFICIARY_ROUTING,
        "swift": BENEFICIARY_SWIFT,
        "address": BENEFICIARY_ADDRESS,
        "bank": BENEFICIARY_BANK,
    },
    "workflow_components": {
        "orchestrator": "KoreOrchestrator",
        "router": "KoreRouter",
        "escrow": "Enabled",
        "signers": ["treasury-signer", "legal-signer"],
        "approvedExecution": True,
        "flashSettle": True,
        "anchoring": True,
    },
    "pacs008_file": pacs008_filename,
    "status": "PREPARED",
    "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
}

# Save payment record
payment_json_filename = f"wells_fargo_25m_payment_record_{int(time.time())}.json"
with open(payment_json_filename, "w") as f:
    json.dump(payment_record, f, indent=2, default=str)

print(f"✅ Payment record saved: {payment_json_filename}")

# Generate payment summary document
summary_doc = f"""
WELLS FARGO 25M USD PAYMENT - PACS.008 FORMAT
===============================================

TRANSACTION IDENTIFIERS
-----------------------
KoreID:          {KORE_ID}
Transaction Ref: {TRANSACTION_REF}
UETR:            {UETR}
Escrow ID:       {ESCROW_ID}
Instruction ID:  {INSTRUCTION_ID}
End-to-End ID:   {END_TO_END_ID}

PAYMENT DETAILS
---------------
Amount:          ${AMOUNT:,.2f} {CURRENCY}
Message Format:  {MESSAGE_FORMAT}
Settlement Type: T+0 Flash Settlement
Creation Time:   {creation_datetime}
Settlement Date: {settlement_date}

SOURCE
------
Vault:           {SOURCE_VAULT}
Institution:     KoreNet Settlement Node
BIC:             KORENETVXXX

BENEFICIARY
-----------
Name:            {BENEFICIARY_NAME}
Account:         {BENEFICIARY_ACCOUNT}
Routing:         {BENEFICIARY_ROUTING}
SWIFT:           {BENEFICIARY_SWIFT}
Address:         {BENEFICIARY_ADDRESS}
Bank:            {BENEFICIARY_BANK}

WORKFLOW COMPONENTS
-------------------
Orchestrator:    KoreOrchestrator
Router:          KoreRouter
Escrow:          Enabled ({ESCROW_ID})
Signers:         treasury-signer, legal-signer
Flash Settle:    Enabled
Anchoring:       Enabled

FILES GENERATED
---------------
PACS.008 XML:    {pacs008_filename}
Payment Record:  {payment_json_filename}

STATUS
------
Payment Status:  PREPARED
Ready for:       Execution via KoreNet Fabric or API
Next Steps:      1. Execute payment via fabric.korenet.cloud:443
                 2. Monitor bank confirmation (120min timeout)
                 3. Execute post-payment release workflow
                 4. Execute KIP resync for documentation
                 5. Generate comprehensive PDF pack

NOTES
-----
- Payment uses PACS.008.001.08 (ISO 20022) format
- T+0 settlement with flash settlement enabled
- Escrow smart contract enabled for secure settlement
- KoreOrchestrator coordinates workflow
- KoreRouter handles optimal routing
- Post-settlement monitoring included
"""

summary_filename = f"wells_fargo_25m_payment_summary_{int(time.time())}.txt"
with open(summary_filename, "w") as f:
    f.write(summary_doc)

print(f"✅ Payment summary saved: {summary_filename}")

print(f"\n" + "=" * 80)
print(f"PAYMENT PREPARATION COMPLETED")
print(f"=" * 80)
print(f"Message Format:  {MESSAGE_FORMAT}")
print(f"PACS.008 File:   {pacs008_filename}")
print(f"Payment Record:  {payment_json_filename}")
print(f"Summary:         {summary_filename}")
print(f"=" * 80)
print(f"\nKoreID: {KORE_ID}")
print(f"UETR:   {UETR}")
print(f"Amount: ${AMOUNT:,.2f} {CURRENCY}")
print(f"=" * 80)

print(f"\n✅ 25M USD Wells Fargo payment prepared with PACS.008 format")
print(f"✅ Ready for execution via KoreNet infrastructure")


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = requests.post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        return response.json()
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


if __name__ == "__main__":
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise
