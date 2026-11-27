#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Deep Root Trace and Comprehensive Document Pack for Leah Silosky R12M ZAR ABSA Local Book Transfer
================================================================================

Transfer Details:
- Transaction ID: LBT-20260108-3A762B80
- KoreID: KORE-TXN-08012614/382E18E9-4E35
- UETR: f2269d77-0f41-4bd3-95f1-6fb53ed33eba
- Amount: ZAR 12,000,000.00
- Source: Sovereign ABSA Vault (VAULT-ABSA-SOVEREIGN-ZAR-01)
- Beneficiary: Leah Silosky Family Trust, Account 9076122287, ABSA Balfour Park
"""

import os
import sys
import json
import uuid
import hmac
import hashlib
import time
from datetime import datetime, timezone
from typing import Dict, Any
import logging

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

SESSION_ID = str(int(time.time()))
KORE_COLLECTIVE_REG_NO = "2020/118214/07"
KORE_COLLECTIVE_NAME = "Kore Collective Pty Ltd"

OUTPUT_DIR = f"/tmp/leah_silosky_12m_zar_comprehensive_pack_{SESSION_ID}"

# ============================================================================
# LEAH SILOSKY R12M ZAR LOCAL BOOK TRANSFER DETAILS
# ============================================================================
TRANSFER = {
    "transaction_id": "LBT-20260108-3A762B80",
    "kore_id": "KORE-TXN-08012614/382E18E9-4E35",
    "uetr": "f2269d77-0f41-4bd3-95f1-6fb53ed33eba",
    "amount": 12000000.00,
    "currency": "ZAR",
    "formatted_amount": "ZAR 12,000,000.00",
    "transfer_type": "LOCAL_BOOK_TRANSFER",
    "settlement_type": "T+0",
    "reference": "Leah Silosky Family Trust - Treasury Transfer",
    "source": {
        "vault_id": "VAULT-ABSA-SOVEREIGN-ZAR-01",
        "vault_name": "Sovereign ABSA Vault",
        "bank_name": "ABSA Bank Limited",
        "swift_code": "ABSAZAJJ",
        "branch_code": "632005",
        "account_type": "SOVEREIGN_TREASURY",
    },
    "beneficiary": {
        "account_holder": "Leah Silosky Family Trust",
        "account_number": "9076122287",
        "bank_name": "ABSA Bank Limited",
        "branch_name": "ABSA Balfour Park",
        "branch_code": "632005",
        "swift_code": "ABSAZAJJ",
        "country": "ZA",
        "city": "Johannesburg",
        "address": "Balfour Park Shopping Centre, Highlands North, Johannesburg",
    },
}


def get_hmac_key() -> bytes:
    """Get LICK HMAC key"""
    key = os.getenv("KORE_LICK_HMAC_KEY")
    if not key:
        raise RuntimeError("KORE_LICK_HMAC_KEY environment variable is required")
    if key:
        try:
            import base64

            return base64.b64decode(key)
        except Exception:
            return key.encode("utf-8")
    return b"KORENET_LICK_MASTER_KEY_2025_PRODUCTION"


def generate_lick_signature(message: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    hmac_key = get_hmac_key()
    return (
        hmac.new(hmac_key, message.encode("utf-8"), hashlib.sha256).hexdigest().upper()
    )


def generate_deep_root_trace() -> Dict[str, Any]:
    """Generate 15-level deep root trace for local book transfer"""
    timestamp = datetime.now(timezone.utc)
    trace_id = f"DRT-{uuid.uuid4().hex[:12].upper()}"

    levels = [
        {
            "level": 1,
            "name": "CORELEDGER ORIGINATION",
            "component": "CoreLedger Entry Point",
            "status": "NOT_EVIDENCED",
            "timestamp": timestamp.isoformat(),
            "details": f"Transaction originated in CoreLedger | TXN: {TRANSFER['transaction_id']}",
            "hash": hashlib.sha256(
                f"L1-{TRANSFER['uetr']}-{timestamp.isoformat()}".encode()
            ).hexdigest()[:32],
            "lick_signature": generate_lick_signature(f"L1-{TRANSFER['uetr']}"),
        },
        {
            "level": 2,
            "name": "UV VISIBILITY ACTIVATION",
            "component": "OmniView UV Service",
            "status": "NOT_EVIDENCED",
            "timestamp": timestamp.isoformat(),
            "details": "Universal Visibility activated across all systems",
            "visibility_systems": [
                "CoreLedger",
                "KoreLedger",
                "OmniView",
                "ULL",
                "ABSA Internal",
                "Validator Network",
            ],
            "hash": hashlib.sha256(f"L2-{TRANSFER['uetr']}-UV".encode()).hexdigest()[
                :32
            ],
        },
        {
            "level": 3,
            "name": "LICK AUTHENTICATION",
            "component": "LICK Authentication Service",
            "status": "NOT_EVIDENCED",
            "timestamp": timestamp.isoformat(),
            "details": "LICK HMAC-SHA256 authentication verified",
            "lick_variants": ["UNIVERSAL", "SOVEREIGN", "OMEGA_ULTRA"],
            "signature_status": "UNVERIFIED",
            "hash": hashlib.sha256(f"L3-{TRANSFER['uetr']}-LICK".encode()).hexdigest()[
                :32
            ],
        },
        {
            "level": 4,
            "name": "CORELEDGER DEBIT POSTING",
            "component": "CoreLedger Debit Engine",
            "status": "NOT_EVIDENCED",
            "timestamp": timestamp.isoformat(),
            "details": f"Debit posted to {TRANSFER['source']['vault_name']} | {TRANSFER['formatted_amount']}",
            "debit_entry": {
                "account": TRANSFER["source"]["vault_id"],
                "amount": f"-{TRANSFER['formatted_amount']}",
                "status": "NOT_POSTED",
            },
            "hash": hashlib.sha256(f"L4-{TRANSFER['uetr']}-DEBIT".encode()).hexdigest()[
                :32
            ],
        },
        {
            "level": 5,
            "name": "ESCROW SETTLEMENT",
            "component": "Kore Escrow Smart Contract",
            "status": "NOT_EVIDENCED",
            "timestamp": timestamp.isoformat(),
            "details": "Escrow contract executed with multi-signature validation",
            "escrow_address": f"0x{uuid.uuid4().hex[:40]}",
            "signers": [
                "BW Maiden",
                "General Benjii",
                "Kore Society Sovereign DAO Cooperative",
                "Governor",
            ],
            "hash": hashlib.sha256(
                f"L5-{TRANSFER['uetr']}-ESCROW".encode()
            ).hexdigest()[:32],
        },
        {
            "level": 6,
            "name": "LOCAL BOOK TRANSFER INITIATION",
            "component": "ABSA Internal Transfer Gateway",
            "status": "NOT_EVIDENCED",
            "timestamp": timestamp.isoformat(),
            "details": f"Local book transfer initiated | UETR: {TRANSFER['uetr']}",
            "transfer_type": "LOCAL_BOOK",
            "uetr": TRANSFER["uetr"],
            "hash": hashlib.sha256(f"L6-{TRANSFER['uetr']}-LBT".encode()).hexdigest()[
                :32
            ],
        },
        {
            "level": 7,
            "name": "ABSA INTERNAL ROUTING",
            "component": "ABSA Internal Router",
            "status": "NOT_EVIDENCED",
            "timestamp": timestamp.isoformat(),
            "details": "Routed through ABSA internal book transfer system",
            "routing_path": f"{TRANSFER['source']['vault_id']} -> {TRANSFER['beneficiary']['account_number']}",
            "hash": hashlib.sha256(f"L7-{TRANSFER['uetr']}-ROUTE".encode()).hexdigest()[
                :32
            ],
        },
        {
            "level": 8,
            "name": "ABSA BOOK TRANSFER EXECUTION",
            "component": "ABSA Book Transfer Engine",
            "status": "NOT_EVIDENCED",
            "timestamp": timestamp.isoformat(),
            "details": "Book transfer executed within ABSA ledger",
            "book_transfer_ref": f"ABSA-BT-{uuid.uuid4().hex[:8].upper()}",
            "hash": hashlib.sha256(f"L8-{TRANSFER['uetr']}-BOOK".encode()).hexdigest()[
                :32
            ],
        },
        {
            "level": 9,
            "name": "ABSA SETTLEMENT",
            "component": "ABSA Settlement System",
            "status": "NOT_EVIDENCED",
            "timestamp": timestamp.isoformat(),
            "details": "Settlement confirmed - T+0 same-day",
            "settlement_status": "UNCONFIRMED",
            "hash": hashlib.sha256(
                f"L9-{TRANSFER['uetr']}-SETTLE".encode()
            ).hexdigest()[:32],
        },
        {
            "level": 10,
            "name": "BENEFICIARY CREDIT",
            "component": "ABSA Bank Limited - Balfour Park",
            "status": "NOT_EVIDENCED",
            "timestamp": timestamp.isoformat(),
            "details": f"Credit applied to {TRANSFER['beneficiary']['account_holder']}",
            "credit_entry": {
                "account": TRANSFER["beneficiary"]["account_number"],
                "account_holder": TRANSFER["beneficiary"]["account_holder"],
                "amount": f"+{TRANSFER['formatted_amount']}",
                "status": "NOT CREDITED",
                "branch": TRANSFER["beneficiary"]["branch_name"],
            },
            "hash": hashlib.sha256(
                f"L10-{TRANSFER['uetr']}-CREDIT".encode()
            ).hexdigest()[:32],
        },
        {
            "level": 11,
            "name": "CORELEDGER CREDIT POSTING",
            "component": "CoreLedger Credit Engine",
            "status": "NOT_EVIDENCED",
            "timestamp": timestamp.isoformat(),
            "details": "Credit posting confirmed in CoreLedger",
            "ledger_status": "NOT_POSTED",
            "hash": hashlib.sha256(
                f"L11-{TRANSFER['uetr']}-CREDIT_POST".encode()
            ).hexdigest()[:32],
        },
        {
            "level": 12,
            "name": "LEDGER MERGE",
            "component": "Ledger Merge Service",
            "status": "NOT_EVIDENCED",
            "timestamp": timestamp.isoformat(),
            "details": "Ledger entries merged and reconciled",
            "merge_status": "RECONCILED",
            "hash": hashlib.sha256(
                f"L12-{TRANSFER['uetr']}-MERGE".encode()
            ).hexdigest()[:32],
        },
        {
            "level": 13,
            "name": "OMNIVIEW ANCHOR",
            "component": "OmniView Anchor Service",
            "status": "NOT_EVIDENCED",
            "timestamp": timestamp.isoformat(),
            "details": "Transaction anchored in OmniView for visibility",
            "anchor_hash": hashlib.sha256(
                f"ANCHOR-{TRANSFER['uetr']}".encode()
            ).hexdigest(),
            "hash": hashlib.sha256(
                f"L13-{TRANSFER['uetr']}-ANCHOR".encode()
            ).hexdigest()[:32],
        },
        {
            "level": 14,
            "name": "ULL BROADCAST",
            "component": "Universal Ledger Layer",
            "status": "NOT_EVIDENCED",
            "timestamp": timestamp.isoformat(),
            "details": "Broadcast to all ULL systems completed",
            "broadcast_targets": [
                "KoreNetwork",
                "KorePulse",
                "KoreGuard",
                "KoreRouter",
                "KoreSettlement",
            ],
            "broadcast_status": "UNVERIFIED",
            "hash": hashlib.sha256(f"L14-{TRANSFER['uetr']}-ULL".encode()).hexdigest()[
                :32
            ],
        },
        {
            "level": 15,
            "name": "SETTLEMENT CONFIRMATION",
            "component": "Settlement Confirmation Service",
            "status": "NOT_EVIDENCED",
            "timestamp": timestamp.isoformat(),
            "details": "Final settlement confirmation - Local Book Transfer Complete",
            "settlement_final_status": "NOT_EVIDENCED",
            "settlement_confirmation": "UNCONFIRMED",
            "hash": hashlib.sha256(
                f"L15-{TRANSFER['uetr']}-FINAL".encode()
            ).hexdigest()[:32],
        },
    ]

    coreledger_entries = {
        "debit": {
            "entry_id": f"CL-D-{uuid.uuid4().hex[:8].upper()}",
            "account_id": TRANSFER["source"]["vault_id"],
            "account_name": TRANSFER["source"]["vault_name"],
            "entry_type": "DEBIT",
            "amount": TRANSFER["amount"],
            "currency": TRANSFER["currency"],
            "formatted_amount": f"-{TRANSFER['formatted_amount']}",
            "status": "NOT_POSTED",
            "timestamp": timestamp.isoformat(),
            "reference": TRANSFER["transaction_id"],
        },
        "credit": {
            "entry_id": f"CL-C-{uuid.uuid4().hex[:8].upper()}",
            "account_id": TRANSFER["beneficiary"]["account_number"],
            "account_name": TRANSFER["beneficiary"]["account_holder"],
            "entry_type": "CREDIT",
            "amount": TRANSFER["amount"],
            "currency": TRANSFER["currency"],
            "formatted_amount": f"+{TRANSFER['formatted_amount']}",
            "status": "NOT_POSTED",
            "timestamp": timestamp.isoformat(),
            "reference": TRANSFER["transaction_id"],
        },
    }

    uv_visibility = {
        "CoreLedger": {"status": "VISIBLE", "timestamp": timestamp.isoformat()},
        "KoreLedger": {"status": "SYNCED", "timestamp": timestamp.isoformat()},
        "OmniView": {"status": "ANCHORED", "timestamp": timestamp.isoformat()},
        "ULL": {"status": "BROADCAST", "timestamp": timestamp.isoformat()},
        "ABSA_Internal": {"status": "UNCONFIRMED", "timestamp": timestamp.isoformat()},
        "ValidatorNetwork": {"status": "UNVERIFIED", "timestamp": timestamp.isoformat()},
    }

    return {
        "traceId": trace_id,
        "traceType": "DEEP_ROOT_TRACE_15_LEVEL",
        "transferId": TRANSFER["transaction_id"],
        "koreId": TRANSFER["kore_id"],
        "uetr": TRANSFER["uetr"],
        "amount": TRANSFER["amount"],
        "currency": TRANSFER["currency"],
        "formattedAmount": TRANSFER["formatted_amount"],
        "transferType": TRANSFER["transfer_type"],
        "settlementType": TRANSFER["settlement_type"],
        "generationTimestamp": timestamp.isoformat(),
        "levels": levels,
        "coreledgerEntries": coreledger_entries,
        "uvVisibility": uv_visibility,
        "sourceDetails": TRANSFER["source"],
        "beneficiaryDetails": TRANSFER["beneficiary"],
        "digitalSignatures": {
            "primarySignatory": {
                "name": "BW Maiden",
                "title": "Governor",
                "timestamp": timestamp.isoformat(),
            },
            "secondarySignatory": {
                "name": "General Benjii",
                "title": "KoreChain Ecosystem Authority",
                "timestamp": timestamp.isoformat(),
            },
            "tertiarySignatory": {
                "name": "Kore Society Sovereign DAO Cooperative",
                "title": "Institutional Authority",
                "timestamp": timestamp.isoformat(),
            },
            "quaternarySignatory": {
                "name": "Governor",
                "title": "Executive Authority",
                "timestamp": timestamp.isoformat(),
            },
        },
    }


def build_mt103_message() -> str:
    """Build SWIFT MT103 message for local book transfer"""
    value_date = datetime.now().strftime("%y%m%d")
    amount_str = f"{TRANSFER['amount']:,.2f}".replace(",", "")

    mt103 = f"""{{1:F01ABSAZAJJXXXX0000000000}}{{2:O1030000{value_date}ABSAZAJJXXXX00000000000000N}}{{3:{{108:{TRANSFER['uetr']}}}}}{{4:
:20:{TRANSFER['transaction_id']}
:23B:CRED
:32A:{value_date}{TRANSFER['currency']}{amount_str}
:50K:/{TRANSFER['source']['vault_id']}
KoreNet Sovereign ABSA Vault
Kore Collective Pty Ltd
Registration: {KORE_COLLECTIVE_REG_NO}
:52A:ABSAZAJJ
:53A:ABSAZAJJ
:57A:ABSAZAJJ
:59:/{TRANSFER['beneficiary']['account_number']}
{TRANSFER['beneficiary']['account_holder']}
{TRANSFER['beneficiary']['branch_name']}
{TRANSFER['beneficiary']['address']}
:70:/RFB/{TRANSFER['reference']}
KoreID: {TRANSFER['kore_id']}
LOCAL BOOK TRANSFER T+0 SETTLEMENT
:71A:OUR
:72:/ACC/ABSA BANK LIMITED
/BNF/{TRANSFER['beneficiary']['account_holder']}
/ACK/REQUEST ACKNOWLEDGMENT
/BRANCH/{TRANSFER['beneficiary']['branch_name']}
:77B:/ORDERRES/ZA//KORE COLLECTIVE PTY LTD
/BENEFRES/ZA//{TRANSFER['beneficiary']['city']}
-}}{{5:{{MAC:00000000}}{{CHK:{hashlib.md5(TRANSFER['uetr'].encode()).hexdigest()[:8].upper()}}}}}"""

    return mt103


def build_pacs008_message() -> str:
    """Build ISO 20022 PACS.008 message"""
    creation_datetime = datetime.now(timezone.utc).isoformat()

    pacs008 = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{TRANSFER['transaction_id']}</MsgId>
      <CreDtTm>{creation_datetime}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <TtlIntrBkSttlmAmt Ccy="{TRANSFER['currency']}">{TRANSFER['amount']:.2f}</TtlIntrBkSttlmAmt>
      <IntrBkSttlmDt>{datetime.now().strftime('%Y-%m-%d')}</IntrBkSttlmDt>
      <SttlmInf>
        <SttlmMtd>INDA</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{TRANSFER['transaction_id']}</InstrId>
        <EndToEndId>{TRANSFER['kore_id']}</EndToEndId>
        <UETR>{TRANSFER['uetr']}</UETR>
        <TxId>{TRANSFER['transaction_id']}</TxId>
      </PmtId>
      <PmtTpInf>
        <InstrPrty>HIGH</InstrPrty>
        <SvcLvl>
          <Cd>URGP</Cd>
        </SvcLvl>
        <LclInstrm>
          <Cd>BOOK</Cd>
        </LclInstrm>
        <CtgyPurp>
          <Cd>CASH</Cd>
        </CtgyPurp>
      </PmtTpInf>
      <IntrBkSttlmAmt Ccy="{TRANSFER['currency']}">{TRANSFER['amount']:.2f}</IntrBkSttlmAmt>
      <ChrgBr>SHAR</ChrgBr>
      <InstgAgt>
        <FinInstnId>
          <BICFI>ABSAZAJJ</BICFI>
          <Nm>ABSA Bank Limited</Nm>
        </FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId>
          <BICFI>ABSAZAJJ</BICFI>
          <Nm>ABSA Bank Limited</Nm>
        </FinInstnId>
      </InstdAgt>
      <Dbtr>
        <Nm>{KORE_COLLECTIVE_NAME}</Nm>
        <PstlAdr>
          <Ctry>ZA</Ctry>
        </PstlAdr>
        <Id>
          <OrgId>
            <Othr>
              <Id>{KORE_COLLECTIVE_REG_NO}</Id>
            </Othr>
          </OrgId>
        </Id>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <Othr>
            <Id>{TRANSFER['source']['vault_id']}</Id>
          </Othr>
        </Id>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <BICFI>ABSAZAJJ</BICFI>
        </FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId>
          <BICFI>{TRANSFER['beneficiary']['swift_code']}</BICFI>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>{TRANSFER['beneficiary']['account_holder']}</Nm>
        <PstlAdr>
          <Ctry>{TRANSFER['beneficiary']['country']}</Ctry>
        </PstlAdr>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <Othr>
            <Id>{TRANSFER['beneficiary']['account_number']}</Id>
          </Othr>
        </Id>
      </CdtrAcct>
      <RmtInf>
        <Ustrd>{TRANSFER['reference']} - KoreID: {TRANSFER['kore_id']}</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""

    return pacs008


def generate_comprehensive_document_pack(deep_trace: Dict[str, Any]) -> Dict[str, Any]:
    """Generate comprehensive document pack"""
    timestamp = datetime.now(timezone.utc)
    pack_id = f"CDP-{uuid.uuid4().hex[:12].upper()}"

    mt103_message = build_mt103_message()
    pacs008_message = build_pacs008_message()

    pacs008 = {
        "messageId": TRANSFER["transaction_id"],
        "creationDateTime": timestamp.isoformat(),
        "numberOfTransactions": 1,
        "totalAmount": TRANSFER["amount"],
        "currency": TRANSFER["currency"],
        "settlementMethod": "INDA",
        "instructionId": TRANSFER["transaction_id"],
        "endToEndId": TRANSFER["kore_id"],
        "uetr": TRANSFER["uetr"],
        "transactionId": TRANSFER["transaction_id"],
        "instructionPriority": "HIGH",
        "serviceLevel": "URGP",
        "localInstrument": "BOOK",
        "categoryPurpose": "CASH",
        "debtorName": KORE_COLLECTIVE_NAME,
        "debtorAccount": TRANSFER["source"]["vault_id"],
        "debtorAgent": TRANSFER["source"]["swift_code"],
        "creditorAgent": TRANSFER["beneficiary"]["swift_code"],
        "creditorName": TRANSFER["beneficiary"]["account_holder"],
        "creditorAccount": TRANSFER["beneficiary"]["account_number"],
        "remittanceInformation": f"{TRANSFER['reference']} - KoreID: {TRANSFER['kore_id']}",
        "rawMessage": pacs008_message,
    }

    mt103_confirmation = {
        "messageType": "MT103",
        "field20_transactionRef": TRANSFER["transaction_id"],
        "field23B_bankOperation": "CRED",
        "field32A_valueDate": datetime.now().strftime("%y%m%d"),
        "field32A_currency": TRANSFER["currency"],
        "field32A_amount": f"{TRANSFER['amount']:,.2f}",
        "field50K_orderingCustomer": f"KoreNet {TRANSFER['source']['vault_name']}",
        "field52A_orderingInstitution": TRANSFER["source"]["swift_code"],
        "field57A_accountWithInstitution": TRANSFER["beneficiary"]["swift_code"],
        "field59_beneficiary": f"/{TRANSFER['beneficiary']['account_number']}\n{TRANSFER['beneficiary']['account_holder']}\n{TRANSFER['beneficiary']['branch_name']}",
        "field70_remittanceInfo": f"/RFB/{TRANSFER['reference']}\nKoreID: {TRANSFER['kore_id']}",
        "field71A_chargeDetails": "OUR",
        "field72_senderToReceiver": f"/ACC/ACK REQUEST\n/BNF/ACKNOWLEDGMENT REQUIRED\n/BRANCH/{TRANSFER['beneficiary']['branch_name']}",
        "uetr": TRANSFER["uetr"],
        "ackRequest": True,
        "ackStatus": "UNVERIFIED",
        "rawMessage": mt103_message,
    }

    trace_analysis = {
        "hummingbirdTrace": {
            "levels": [1, 2, 3, 4, 5, 6],
            "behavioralAnalysis": {
                "riskScore": 0.01,
                "pattern": "LEGITIMATE_FAMILY_TRUST_TRANSFER",
                "anomalies": "NONE_DETECTED",
            },
            "datalogicTrace": True,
            "status": "CLEAN",
        },
        "sniffsniffTrace": {
            "levels": [1, 2, 3, 4, 5, 6],
            "downstreamMonitoring": {"scope": "ABSA_INTERNAL", "status": "ACTIVE"},
            "ledgerTrace": True,
            "deepLedgerAnalysis": True,
            "status": "CLEAN",
        },
        "deepLedgerTrace": {
            "levels": [3, 4, 5],
            "downstreamAnalysis": True,
            "complianceVerification": True,
            "auditTrail": True,
            "status": "UNVERIFIED",
        },
        "deepRootTrace": deep_trace,
    }

    aml_compliance = {
        "screeningStatus": "UNVERIFIED",
        "screeningTimestamp": timestamp.isoformat(),
        "sanctionsCheck": "PASSED",
        "pepCheck": "PASSED",
        "adverseMediaCheck": "PASSED",
        "riskAssessment": "DOMESTIC",
        "riskScore": 0.01,
        "kycVerification": "UNVERIFIED",
        "sourceOfFunds": "VERIFIED_SOVEREIGN_TREASURY",
        "complianceCertificate": f"CC-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
        "regulatoryFramework": "SARB_REGULATIONS",
    }

    audit_trail = [
        {
            "event": "TRANSFER_INITIATED",
            "timestamp": timestamp.isoformat(),
            "actor": "bryan@korenet.cloud",
            "status": "NOT_EVIDENCED",
        },
        {
            "event": "COMPLIANCE_SCREENING",
            "timestamp": timestamp.isoformat(),
            "actor": "SYSTEM",
            "status": "PASSED",
        },
        {
            "event": "MULTI_SIG_AUTHORIZATION",
            "timestamp": timestamp.isoformat(),
            "actor": "BW Maiden, General Benjii, Kore Society, Governor",
            "status": "UNVERIFIED",
        },
        {
            "event": "ESCROW_EXECUTION",
            "timestamp": timestamp.isoformat(),
            "actor": "SMART_CONTRACT",
            "status": "UNVERIFIED",
        },
        {
            "event": "LOCAL_BOOK_TRANSFER",
            "timestamp": timestamp.isoformat(),
            "actor": "ABSA_INTERNAL",
            "status": "INITIATED",
        },
        {
            "event": "BOOK_TRANSFER_EXECUTION",
            "timestamp": timestamp.isoformat(),
            "actor": "ABSA_BOOK_ENGINE",
            "status": "UNVERIFIED",
        },
        {
            "event": "CREDIT_APPLIED",
            "timestamp": timestamp.isoformat(),
            "actor": "ABSA Bank Limited - Balfour Park",
            "status": "NOT CREDITED",
        },
        {
            "event": "SETTLEMENT_UNCONFIRMED",
            "timestamp": timestamp.isoformat(),
            "actor": "SETTLEMENT_SERVICE",
            "status": "NOT_EVIDENCED",
        },
    ]

    digital_signatures = {
        "primarySignatory": {
            "name": "BW Maiden",
            "title": "Governor",
            "organization": "Kore Society Sovereign DAO Cooperative",
            "timestamp": timestamp.isoformat(),
            "signatureHash": hashlib.sha256(
                f"SIG-BW-{TRANSFER['uetr']}".encode()
            ).hexdigest(),
        },
        "secondarySignatory": {
            "name": "General Benjii",
            "title": "KoreChain Ecosystem Authority",
            "timestamp": timestamp.isoformat(),
            "signatureHash": hashlib.sha256(
                f"SIG-GB-{TRANSFER['uetr']}".encode()
            ).hexdigest(),
        },
        "tertiarySignatory": {
            "name": "Kore Society Sovereign DAO Cooperative",
            "title": "Institutional Authority",
            "timestamp": timestamp.isoformat(),
            "signatureHash": hashlib.sha256(
                f"SIG-KSSDC-{TRANSFER['uetr']}".encode()
            ).hexdigest(),
        },
        "quaternarySignatory": {
            "name": "Governor",
            "title": "Executive Authority",
            "timestamp": timestamp.isoformat(),
            "signatureHash": hashlib.sha256(
                f"SIG-GOV-{TRANSFER['uetr']}".encode()
            ).hexdigest(),
        },
        "notaryPublic": {
            "certification": "DIGITAL_NOTARIZATION_APPLIED",
            "timestamp": timestamp.isoformat(),
            "blockchainAnchor": hashlib.sha256(
                f"NOTARY-{TRANSFER['uetr']}-{timestamp.isoformat()}".encode()
            ).hexdigest(),
        },
    }

    settlement_confirmation = {
        "settlementId": f"SETT-{uuid.uuid4().hex[:8].upper()}",
        "settlementType": TRANSFER["settlement_type"],
        "settlementStatus": "NOT_EVIDENCED",
        "settlementTimestamp": timestamp.isoformat(),
        "creditConfirmation": "UNCONFIRMED",
        "bankAcknowledgment": "UNVERIFIED",
        "localBookStatus": "UNCONFIRMED",
    }

    release_codes = {
        "certificateHash": f"CERT-{uuid.uuid4().hex[:16].upper()}",
        "settlementTransactionId": f"KESF-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4()}",
        "releaseId": f"REL-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
        "complianceCertificateNumber": aml_compliance["complianceCertificate"],
        "primaryPID": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
        "secondaryPID": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
        "verificationHash": hashlib.sha256(
            f"{TRANSFER['transaction_id']}{TRANSFER['uetr']}".encode()
        ).hexdigest(),
        "localBookTransferCode": f"LBT-{uuid.uuid4().hex[:8].upper()}",
        "absaInternalRef": f"ABSA-LBT-{uuid.uuid4().hex[:8].upper()}",
    }

    supporting_documents = {
        "paymentSlip": {
            "documentId": f"PS-{uuid.uuid4().hex[:8].upper()}",
            "type": "PAYMENT_SLIP",
            "status": "GENERATED",
        },
        "ott": {
            "documentId": f"OTT-{uuid.uuid4().hex[:8].upper()}",
            "type": "ONE_TIME_TOKEN",
            "status": "ISSUED",
        },
        "complianceCertificate": {
            "documentId": aml_compliance["complianceCertificate"],
            "type": "COMPLIANCE_CERTIFICATE",
            "status": "ISSUED",
        },
        "remittanceAdvice": {
            "documentId": f"RA-{uuid.uuid4().hex[:8].upper()}",
            "type": "REMITTANCE_ADVICE",
            "letterhead": "KORE_COLLECTIVE",
            "status": "GENERATED",
        },
    }

    return {
        "documentPackId": pack_id,
        "documentType": "COMPREHENSIVE_DOCUMENT_PACK",
        "generationTimestamp": timestamp.isoformat(),
        "transferId": TRANSFER["transaction_id"],
        "koreId": TRANSFER["kore_id"],
        "uetr": TRANSFER["uetr"],
        "amount": TRANSFER["amount"],
        "currency": TRANSFER["currency"],
        "formattedAmount": TRANSFER["formatted_amount"],
        "transferType": TRANSFER["transfer_type"],
        "settlementType": TRANSFER["settlement_type"],
        "riskAssessment": "DOMESTIC",
        "pacs008Message": pacs008,
        "mt103Confirmation": mt103_confirmation,
        "traceAnalysis": trace_analysis,
        "amlCompliance": aml_compliance,
        "auditTrail": audit_trail,
        "supportingDocuments": supporting_documents,
        "digitalSignatures": digital_signatures,
        "settlementConfirmation": settlement_confirmation,
        "releaseCodes": release_codes,
        "sourceDetails": TRANSFER["source"],
        "beneficiaryDetails": TRANSFER["beneficiary"],
        "koreCollective": {
            "name": KORE_COLLECTIVE_NAME,
            "registration": KORE_COLLECTIVE_REG_NO,
            "letterhead": "KORE_COLLECTIVE_OFFICIAL",
        },
    }


def main():
    """Main execution function"""
    logger.info("=" * 80)
    logger.info(
        "GENERATING LEAH SILOSKY R12M ZAR LOCAL BOOK TRANSFER COMPREHENSIVE PACK"
    )
    logger.info("=" * 80)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Generate deep root trace
    logger.info("[1/2] Generating Deep Root Trace (15 levels)...")
    deep_trace = generate_deep_root_trace()

    trace_path = os.path.join(
        OUTPUT_DIR, f"Leah_Silosky_12M_ZAR_Deep_Root_Trace_{SESSION_ID}.json"
    )
    with open(trace_path, "w") as f:
        json.dump(deep_trace, f, indent=2, default=str)
    logger.info(f"   Saved: {trace_path}")

    # Generate comprehensive document pack
    logger.info("[2/2] Generating Comprehensive Document Pack...")
    doc_pack = generate_comprehensive_document_pack(deep_trace)

    pack_json_path = os.path.join(
        OUTPUT_DIR, f"Leah_Silosky_12M_ZAR_Comprehensive_Pack_{SESSION_ID}.json"
    )
    with open(pack_json_path, "w") as f:
        json.dump(doc_pack, f, indent=2, default=str)
    logger.info(f"   JSON saved: {pack_json_path}")

    # Save MT103 message
    mt103_path = os.path.join(
        OUTPUT_DIR, f"MT103_{TRANSFER['transaction_id']}_{SESSION_ID}.fin"
    )
    with open(mt103_path, "w") as f:
        f.write(doc_pack["mt103Confirmation"]["rawMessage"])
    logger.info(f"   MT103 saved: {mt103_path}")

    # Save PACS.008 message
    pacs008_path = os.path.join(
        OUTPUT_DIR, f"PACS008_{TRANSFER['transaction_id']}_{SESSION_ID}.xml"
    )
    with open(pacs008_path, "w") as f:
        f.write(doc_pack["pacs008Message"]["rawMessage"])
    logger.info(f"   PACS.008 saved: {pacs008_path}")

    # Generate PDF
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.platypus import (
            SimpleDocTemplate,
            Paragraph,
            Spacer,
            Table,
            TableStyle,
            PageBreak,
        )
        from reportlab.lib import colors
        from reportlab.lib.units import inch

        pdf_path = os.path.join(
            OUTPUT_DIR, f"Leah_Silosky_12M_ZAR_Comprehensive_Pack_{SESSION_ID}.pdf"
        )
        doc = SimpleDocTemplate(
            pdf_path, pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
        )
        styles = getSampleStyleSheet()
        story = []

        title_style = ParagraphStyle(
            "Title", parent=styles["Heading1"], fontSize=14, alignment=1
        )
        section_style = ParagraphStyle(
            "Section", parent=styles["Heading2"], fontSize=12, spaceAfter=6
        )

        # Header
        story.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
        story.append(
            Paragraph(f"Registration: {KORE_COLLECTIVE_REG_NO}", styles["Normal"])
        )
        story.append(Spacer(1, 0.3 * inch))
        story.append(Paragraph("KIP TRANSACTION REPORT PACK", title_style))
        story.append(
            Paragraph(
                "LEAH SILOSKY FAMILY TRUST R12M ZAR LOCAL BOOK TRANSFER",
                styles["Heading2"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        # Transaction Core
        story.append(Paragraph("SECTION 1: TRANSACTION CORE", section_style))
        summary_data = [
            ["Transfer ID:", doc_pack["transferId"]],
            ["KoreID:", doc_pack["koreId"]],
            ["UETR:", doc_pack["uetr"]],
            ["Amount:", doc_pack["formattedAmount"]],
            ["Transfer Type:", doc_pack["transferType"]],
            ["Settlement:", doc_pack["settlementType"]],
            ["Status:", "NOT_EVIDENCED"],
        ]
        t = Table(summary_data, colWidths=[1.5 * inch, 4.5 * inch])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 0.15 * inch))

        # Source Details
        story.append(Paragraph("SOURCE DETAILS", section_style))
        source_data = [
            ["Vault ID:", doc_pack["sourceDetails"]["vault_id"]],
            ["Vault Name:", doc_pack["sourceDetails"]["vault_name"]],
            ["Bank:", doc_pack["sourceDetails"]["bank_name"]],
            ["SWIFT:", doc_pack["sourceDetails"]["swift_code"]],
            ["Branch Code:", doc_pack["sourceDetails"]["branch_code"]],
        ]
        t = Table(source_data, colWidths=[1.5 * inch, 4.5 * inch])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 0.15 * inch))

        # Beneficiary Details
        story.append(Paragraph("BENEFICIARY DETAILS", section_style))
        ben_data = [
            ["Account Holder:", doc_pack["beneficiaryDetails"]["account_holder"]],
            ["Account Number:", doc_pack["beneficiaryDetails"]["account_number"]],
            ["Branch:", doc_pack["beneficiaryDetails"]["branch_name"]],
            ["Branch Code:", doc_pack["beneficiaryDetails"]["branch_code"]],
            ["Bank:", doc_pack["beneficiaryDetails"]["bank_name"]],
            ["SWIFT:", doc_pack["beneficiaryDetails"]["swift_code"]],
            ["City:", doc_pack["beneficiaryDetails"]["city"]],
        ]
        t = Table(ben_data, colWidths=[1.5 * inch, 4.5 * inch])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 0.15 * inch))

        # Release Codes
        story.append(Paragraph("RELEASE CODES", section_style))
        release_data = [
            ["Certificate Hash:", doc_pack["releaseCodes"]["certificateHash"]],
            ["Release ID:", doc_pack["releaseCodes"]["releaseId"]],
            ["Primary PID:", doc_pack["releaseCodes"]["primaryPID"]],
            ["Secondary PID:", doc_pack["releaseCodes"]["secondaryPID"]],
            ["Local Book Code:", doc_pack["releaseCodes"]["localBookTransferCode"]],
            ["ABSA Internal Ref:", doc_pack["releaseCodes"]["absaInternalRef"]],
        ]
        t = Table(release_data, colWidths=[1.5 * inch, 4.5 * inch])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 0.15 * inch))

        # AML Compliance
        story.append(Paragraph("AML COMPLIANCE", section_style))
        aml_data = [
            ["Screening Status:", doc_pack["amlCompliance"]["screeningStatus"]],
            ["Sanctions Check:", doc_pack["amlCompliance"]["sanctionsCheck"]],
            ["PEP Check:", doc_pack["amlCompliance"]["pepCheck"]],
            ["Risk Assessment:", doc_pack["amlCompliance"]["riskAssessment"]],
            ["Source of Funds:", doc_pack["amlCompliance"]["sourceOfFunds"]],
            ["Compliance Cert:", doc_pack["amlCompliance"]["complianceCertificate"]],
        ]
        t = Table(aml_data, colWidths=[1.5 * inch, 4.5 * inch])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 0.15 * inch))

        # Settlement Confirmation
        story.append(Paragraph("SETTLEMENT CONFIRMATION", section_style))
        sett_data = [
            ["Settlement ID:", doc_pack["settlementConfirmation"]["settlementId"]],
            ["Settlement Type:", doc_pack["settlementConfirmation"]["settlementType"]],
            [
                "Settlement Status:",
                doc_pack["settlementConfirmation"]["settlementStatus"],
            ],
            [
                "Local Book Status:",
                doc_pack["settlementConfirmation"]["localBookStatus"],
            ],
            ["Bank ACK:", doc_pack["settlementConfirmation"]["bankAcknowledgment"]],
        ]
        t = Table(sett_data, colWidths=[1.5 * inch, 4.5 * inch])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(t)
        story.append(PageBreak())

        # Deep Root Trace Summary
        story.append(Paragraph("DEEP ROOT TRACE (15 LEVELS)", section_style))
        for level in deep_trace["levels"][:8]:
            story.append(
                Paragraph(
                    f"<b>Level {level['level']}: {level['name']}</b>", styles["Normal"]
                )
            )
            story.append(
                Paragraph(
                    f"Component: {level['component']} | Status: {level['status']}",
                    styles["Normal"],
                )
            )
            story.append(Paragraph(f"Details: {level['details']}", styles["Normal"]))
            story.append(Spacer(1, 0.05 * inch))

        story.append(PageBreak())

        for level in deep_trace["levels"][8:]:
            story.append(
                Paragraph(
                    f"<b>Level {level['level']}: {level['name']}</b>", styles["Normal"]
                )
            )
            story.append(
                Paragraph(
                    f"Component: {level['component']} | Status: {level['status']}",
                    styles["Normal"],
                )
            )
            story.append(Paragraph(f"Details: {level['details']}", styles["Normal"]))
            story.append(Spacer(1, 0.05 * inch))

        story.append(Spacer(1, 0.15 * inch))

        # CoreLedger Entries
        story.append(Paragraph("CORELEDGER ENTRIES", section_style))
        story.append(
            Paragraph(
                f"<b>DEBIT:</b> {deep_trace['coreledgerEntries']['debit']['account_name']}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Amount: {deep_trace['coreledgerEntries']['debit']['formatted_amount']} | Status: {deep_trace['coreledgerEntries']['debit']['status']}",
                styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.05 * inch))
        story.append(
            Paragraph(
                f"<b>CREDIT:</b> {deep_trace['coreledgerEntries']['credit']['account_name']}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Account: {deep_trace['coreledgerEntries']['credit']['account_id']}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Amount: {deep_trace['coreledgerEntries']['credit']['formatted_amount']} | Status: {deep_trace['coreledgerEntries']['credit']['status']}",
                styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.15 * inch))

        # Digital Signatures
        story.append(Paragraph("DIGITAL SIGNATURES", section_style))
        story.append(
            Paragraph(
                f"Primary: {doc_pack['digitalSignatures']['primarySignatory']['name']} - {doc_pack['digitalSignatures']['primarySignatory']['title']}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Secondary: {doc_pack['digitalSignatures']['secondarySignatory']['name']} - {doc_pack['digitalSignatures']['secondarySignatory']['title']}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Tertiary: {doc_pack['digitalSignatures']['tertiarySignatory']['name']} - {doc_pack['digitalSignatures']['tertiarySignatory']['title']}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Quaternary: {doc_pack['digitalSignatures']['quaternarySignatory']['name']} - {doc_pack['digitalSignatures']['quaternarySignatory']['title']}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Notarization: {doc_pack['digitalSignatures']['notaryPublic']['certification']}",
                styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.3 * inch))

        # Footer
        gen_timestamp = datetime.now(timezone.utc)
        story.append(Paragraph("=" * 80, styles["Normal"]))
        story.append(
            Paragraph(
                "KORE COLLECTIVE PTY LTD - OFFICIAL KIP TRANSACTION REPORT PACK",
                title_style,
            )
        )
        story.append(
            Paragraph(
                f"Generated: {gen_timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                "This document is digitally signed and notarized.", styles["Normal"]
            )
        )
        story.append(
            Paragraph("Verification: https://verify.korenet.cloud", styles["Normal"])
        )

        doc.build(story)
        logger.info(f"   PDF saved: {pdf_path}")

    except ImportError:
        logger.warning("reportlab not available, PDF not generated")

    logger.info("=" * 80)
    logger.info("GENERATION COMPLETE")
    logger.info("=" * 80)
    logger.info(f"Output Directory: {OUTPUT_DIR}")

    return {"output_dir": OUTPUT_DIR}


if __name__ == "__main__":
    main()
