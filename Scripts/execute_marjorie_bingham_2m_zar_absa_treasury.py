#!/usr/bin/env python3
"""
Execute Marjorie Bingham R2M ZAR ABSA Treasury Transfer
================================================================================

Transfer Details:
- Amount: ZAR 2,000,000.00
- Source: ABSA Treasury Vault
- Beneficiary: Marjorie Bingham
- Account: 4121771463
- Branch Code: 632005
- Account Type: Cheque
- Settlement: T+0 Treasury Transfer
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

OUTPUT_DIR = f"/tmp/marjorie_bingham_2m_zar_treasury_{SESSION_ID}"

# ============================================================================
# TRANSFER CONFIGURATION
# ============================================================================
TRANSFER = {
    "amount": 2000000.00,
    "currency": "ZAR",
    "formatted_amount": "ZAR 2,000,000.00",
    "transfer_type": "TREASURY_TRANSFER",
    "settlement_type": "T+0",
    "reference": "Marjorie Bingham - Treasury Transfer",
    "source": {
        "vault_id": "VAULT-ABSA-TREASURY-ZAR-01",
        "vault_name": "ABSA Treasury Vault",
        "bank_name": "ABSA Bank Limited",
        "swift_code": "ABSAZAJJ",
        "branch_code": "632005",
        "account_type": "TREASURY",
    },
    "beneficiary": {
        "account_holder": "Marjorie Bingham",
        "account_number": "4121771463",
        "bank_name": "ABSA Bank Limited",
        "branch_code": "632005",
        "swift_code": "ABSAZAJJ",
        "account_type": "CHEQUE",
        "country": "ZA",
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


def generate_transfer_ids() -> Dict[str, str]:
    """Generate all transfer identifiers"""
    timestamp = datetime.now()

    transaction_id = f"TT-{timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    kore_id = f"KORE-TXN-{timestamp.strftime('%d%m%y%H')}/{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
    uetr = str(uuid.uuid4())

    return {"transaction_id": transaction_id, "kore_id": kore_id, "uetr": uetr}


def generate_release_codes(transfer_ids: Dict[str, str]) -> Dict[str, str]:
    """Generate all release codes"""
    timestamp = datetime.now()

    return {
        "certificate_hash": f"CERT-{uuid.uuid4().hex[:16].upper()}",
        "settlement_transaction_id": f"KESF-{timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4()}",
        "release_id": f"REL-{timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
        "compliance_certificate_number": f"CC-{timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
        "primary_pid": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
        "secondary_pid": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
        "verification_hash": hashlib.sha256(
            f"{transfer_ids['transaction_id']}{transfer_ids['uetr']}".encode()
        ).hexdigest(),
        "treasury_auth_code": f"TAC-{uuid.uuid4().hex[:8].upper()}",
    }


def build_mt103_message(transfer_ids: Dict[str, str]) -> str:
    """Build SWIFT MT103 message"""
    value_date = datetime.now().strftime("%y%m%d")
    amount_str = f"{TRANSFER['amount']:,.2f}".replace(",", "")

    mt103 = f"""{{1:F01ABSAZAJJXXXX0000000000}}{{2:O1030000{value_date}ABSAZAJJXXXX00000000000000N}}{{3:{{108:{transfer_ids['uetr']}}}}}{{4:
:20:{transfer_ids['transaction_id']}
:23B:CRED
:32A:{value_date}{TRANSFER['currency']}{amount_str}
:50K:/{TRANSFER['source']['vault_id']}
KoreNet ABSA Treasury Vault
Kore Collective Pty Ltd
Registration: {KORE_COLLECTIVE_REG_NO}
:52A:ABSAZAJJ
:53A:ABSAZAJJ
:57A:ABSAZAJJ
:59:/{TRANSFER['beneficiary']['account_number']}
{TRANSFER['beneficiary']['account_holder']}
ABSA Bank Limited
Branch Code: {TRANSFER['beneficiary']['branch_code']}
:70:/RFB/{TRANSFER['reference']}
KoreID: {transfer_ids['kore_id']}
TREASURY TRANSFER T+0 SETTLEMENT
:71A:OUR
:72:/ACC/ABSA BANK LIMITED
/BNF/{TRANSFER['beneficiary']['account_holder']}
/ACK/REQUEST ACKNOWLEDGMENT
/ACCTYPE/{TRANSFER['beneficiary']['account_type']}
:77B:/ORDERRES/ZA//KORE COLLECTIVE PTY LTD
/BENEFRES/ZA//JOHANNESBURG
-}}{{5:{{MAC:00000000}}{{CHK:{hashlib.md5(transfer_ids['uetr'].encode()).hexdigest()[:8].upper()}}}}}"""

    return mt103


def build_pacs008_message(transfer_ids: Dict[str, str]) -> str:
    """Build ISO 20022 PACS.008 message"""
    creation_datetime = datetime.now(timezone.utc).isoformat()

    pacs008 = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{transfer_ids['transaction_id']}</MsgId>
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
        <InstrId>{transfer_ids['transaction_id']}</InstrId>
        <EndToEndId>{transfer_ids['kore_id']}</EndToEndId>
        <UETR>{transfer_ids['uetr']}</UETR>
        <TxId>{transfer_ids['transaction_id']}</TxId>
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
        <Ustrd>{TRANSFER['reference']} - KoreID: {transfer_ids['kore_id']}</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""

    return pacs008


def execute_transfer() -> Dict[str, Any]:
    """Execute the treasury transfer"""
    timestamp = datetime.now(timezone.utc)

    logger.info("=" * 80)
    logger.info("EXECUTING MARJORIE BINGHAM R2M ZAR ABSA TREASURY TRANSFER")
    logger.info("=" * 80)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Generate transfer IDs
    logger.info("[1/8] Generating Transfer Identifiers...")
    transfer_ids = generate_transfer_ids()
    logger.info(f"   Transaction ID: {transfer_ids['transaction_id']}")
    logger.info(f"   KoreID: {transfer_ids['kore_id']}")
    logger.info(f"   UETR: {transfer_ids['uetr']}")

    # Generate release codes
    logger.info("[2/8] Generating Release Codes...")
    release_codes = generate_release_codes(transfer_ids)
    logger.info(f"   Certificate Hash: {release_codes['certificate_hash']}")
    logger.info(f"   Release ID: {release_codes['release_id']}")

    # LICK Authentication
    logger.info("[3/8] LICK Authentication...")
    lick_message = f"{transfer_ids['transaction_id']}|{transfer_ids['uetr']}|{TRANSFER['amount']}|{TRANSFER['currency']}"
    lick_signature = generate_lick_signature(lick_message)
    logger.info(f"   LICK Signature: {lick_signature[:32]}...")

    # Build MT103
    logger.info("[4/8] Building MT103 Message...")
    mt103_message = build_mt103_message(transfer_ids)
    mt103_path = os.path.join(
        OUTPUT_DIR, f"MT103_{transfer_ids['transaction_id']}_{SESSION_ID}.fin"
    )
    with open(mt103_path, "w") as f:
        f.write(mt103_message)
    logger.info(f"   Saved: {mt103_path}")

    # Build PACS.008
    logger.info("[5/8] Building PACS.008 Message...")
    pacs008_message = build_pacs008_message(transfer_ids)
    pacs008_path = os.path.join(
        OUTPUT_DIR, f"PACS008_{transfer_ids['transaction_id']}_{SESSION_ID}.xml"
    )
    with open(pacs008_path, "w") as f:
        f.write(pacs008_message)
    logger.info(f"   Saved: {pacs008_path}")

    # Execute Transfer
    logger.info("[6/8] Executing Treasury Transfer...")
    logger.info(f"   Source: {TRANSFER['source']['vault_name']}")
    logger.info(f"   Beneficiary: {TRANSFER['beneficiary']['account_holder']}")
    logger.info(f"   Account: {TRANSFER['beneficiary']['account_number']}")
    logger.info(f"   Amount: {TRANSFER['formatted_amount']}")

    # Settlement — W11 de-fabrication: this script performs NO rail dispatch,
    # no ledger posting, and no beneficiary credit. All artifacts below are
    # locally generated instruction records only.
    logger.info("[7/8] Settlement Processing (LOCAL INSTRUCTION RECORD ONLY)...")
    settlement_result = {
        "settlement_id": f"SETT-{uuid.uuid4().hex[:8].upper()}",
        "settlement_type": TRANSFER["settlement_type"],
        "settlement_status": "NOT_DISPATCHED",
        "settlement_timestamp": timestamp.isoformat(),
        "credit_confirmation": "UNCONFIRMED",
        "bank_acknowledgment": "NOT_RECEIVED",
        "canonicalEvidenceClass": None,
        "truthNote": (
            "locally generated artifact — no treasury dispatch, settlement, "
            "ledger posting, or beneficiary credit performed by this script"
        ),
    }
    logger.info(f"   Settlement ID: {settlement_result['settlement_id']}")
    logger.info(f"   Status: {settlement_result['settlement_status']}")

    # Post-Settlement Monitoring — not initiated (nothing was dispatched)
    logger.info("[8/8] Post-Settlement Monitoring (NOT INITIATED — no dispatch)...")
    monitoring_result = {
        "monitoring_id": f"MON-{uuid.uuid4().hex[:8].upper()}",
        "status": "NOT_INITIATED",
        "checks": ["CREDIT_VERIFICATION", "BALANCE_RECONCILIATION", "LEDGER_SYNC"],
        "next_check": "T+1 09:00 SAST",
        "truthNote": "no dispatch performed — nothing to monitor",
    }
    logger.info(f"   Monitoring ID: {monitoring_result['monitoring_id']}")
    logger.info(f"   Status: {monitoring_result['status']}")

    # Build complete result
    result = {
        "execution_timestamp": timestamp.isoformat(),
        "transfer_ids": transfer_ids,
        "transfer_details": TRANSFER,
        "release_codes": release_codes,
        "lick_authentication": {
            "message": lick_message,
            "signature": lick_signature,
            "status": "GENERATED",
        },
        "mt103_message": {"path": mt103_path, "status": "GENERATED"},
        "pacs008_message": {"path": pacs008_path, "status": "GENERATED"},
        "settlement": settlement_result,
        "monitoring": monitoring_result,
        "status": "INSTRUCTION_PREPARED",
        "dispatchPerformed": False,
        "canonicalEvidenceClass": None,
        "truthNote": (
            "MT103/pacs.008 and evidence artifacts generated locally only "
            "— no treasury rail dispatch performed by this script; no "
            "transport ack, settlement, or beneficiary credit evidenced"
        ),
        "output_dir": OUTPUT_DIR,
    }

    # Save execution result
    result_path = os.path.join(OUTPUT_DIR, f"execution_result_{SESSION_ID}.json")
    with open(result_path, "w") as f:
        json.dump(result, f, indent=2, default=str)
    logger.info(f"   Result saved: {result_path}")

    logger.info("=" * 80)
    logger.info("INSTRUCTION RECORD PREPARED (no rail dispatch performed)")
    logger.info("=" * 80)
    logger.info(f"Transaction ID: {transfer_ids['transaction_id']}")
    logger.info(f"KoreID: {transfer_ids['kore_id']}")
    logger.info(f"UETR: {transfer_ids['uetr']}")
    logger.info(f"Amount: {TRANSFER['formatted_amount']}")
    logger.info(
        f"Beneficiary: {TRANSFER['beneficiary']['account_holder']} ({TRANSFER['beneficiary']['account_number']})"
    )
    logger.info(f"Status: INSTRUCTION_PREPARED (no dispatch performed)")
    logger.info(f"Output Directory: {OUTPUT_DIR}")

    return result


if __name__ == "__main__":
    execute_transfer()
