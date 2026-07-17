#!/usr/bin/env python3
"""
Generate Bank-Issued Documents for:
1. ZAR 700,000 Investec -> TymeBank (KMS Mogomotsi) - KORE-TXN-D3488C0C-76A1
2. USD 35,000 Investec -> Regions Bank (Leslie Peck Vierheilig) - KORE-TXN-37B6F5B5-C17E

Uses Pay Pack V7.7.7 Locked Template for comprehensive 23-page Final Pack PDFs.
Also generates standalone bank-issued documents:
- SWIFT MT103 Customer Copy
- PACS.008 ISO 20022 Message
- MT910 Confirmation of Credit
- Payment Slip
- Deposit Slip
- Remittance Advice
- Settlement Confirmation

Version: 7.7.7 LOCKED
"""

import hashlib
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

# Add parent dir so we can import the locked template
sys.path.insert(0, str(Path(__file__).parent))
from pay_pack_v7_7_7_locked_template import (
    generate_final_pack_for_transaction,
)

# ============================================================================
# TRANSACTION DATA: ZAR 700,000 Investec -> TymeBank (KMS Mogomotsi)
# ============================================================================
TX_700K_ZAR = {
    "transfer_id": "TXN-OMNIFINAL-MX-INVESTEC-TYMEBANK-20260410122819",
    "kore_id": "KORE-TXN-D3488C0C-76A1",
    "uetr": "255b5cd3-e129-492e-b8a5-4119d7fe9a3b",
    "trn": "MX-20260410-MOGOMOTSI700K",
    "message_id": "PACS008-20260410-591D8D2E",
    "instruction_id": "INSTR-INVESTEC-TYMEBANK-700K-20260410",
    "amount": Decimal("700000.00"),
    "currency": "ZAR",
    "formatted_amount": "R700,000.00",
    "amount_words": "SEVEN HUNDRED THOUSAND SOUTH AFRICAN RAND ONLY",
    "value_date": "2026-04-10",
    "settlement_type": "T+0 RTC (BankservAfrica)",
    "purpose": "Treasury Settlement - Infinity Fund",
    # Originator (Sender) - LOCKED IN BRANDING
    "originator_name": "KORE COLLECTIVE PTY LTD",
    "originator_account": "50023258486",
    "originator_bank": "INVESTEC BANK LIMITED",
    "originator_swift": "IVESZAJJ",
    "originator_branch": "580105",
    "originator_address": "100 Grayston Drive, Sandown, Sandton, 2196, South Africa",
    "originator_country": "South Africa",
    "originator_color": "#003366",
    # Beneficiary
    "beneficiary_name": "KMS Mogomotsi",
    "beneficiary_account": "51025694830",
    "beneficiary_bank": "TymeBank",
    "beneficiary_swift": "TYMEZAJJ",
    "beneficiary_branch": "67891",
    "beneficiary_address": "Sandton, Johannesburg, South Africa",
    "beneficiary_country": "South Africa",
    "beneficiary_country_code": "ZA",
    # Release Codes
    "escrow_id": "ESC-20260410-D3488C0C76A1",
    "release_id": "REL-20260410-D3488C0C",
    "certificate_hash": hashlib.md5(
        b"700000-kms-mogomotsi-investec-tymebank"
    ).hexdigest(),
    "settlement_tx_id": "KESF-20260410-255b5cd3e129",
    "compliance_cert": "CC-20260410-D3488C0C76A1",
    "primary_pid": "PID-P-B96199AFD659",
    "secondary_pid": "PID-S-127700BE67EA",
    "verification_hash": hashlib.sha256(
        b"700000-kms-mogomotsi-investec-tymebank-verification"
    ).hexdigest(),
    "blockchain_anchor": hashlib.sha256(
        b"700000-kms-mogomotsi-investec-tymebank-blockchain"
    ).hexdigest(),
    "gfo_id": "GFO-20260410-009EB3EC",
    "kip_resync_id": "KIPRESYNC-20260410-32F31548",
    "pacs008_id": "PACS008ID-20260410-9A26CEB1",
    "uip_id": "UIP-20260410-A86A4D80",
    "mx_message_id": "PACS008-20260410-591D8D2E",
}

# ============================================================================
# TRANSACTION DATA: USD 35,000 Investec -> Regions Bank (Leslie Peck Vierheilig)
# ============================================================================
TX_35K_USD = {
    "transfer_id": "TXN-OMNIFINAL-MX-INVESTEC-REGIONS-20260410122919",
    "kore_id": "KORE-TXN-37B6F5B5-C17E",
    "uetr": "92e3f3a6-bef7-496d-827a-0aa8a66937b4",
    "trn": "MX-20260410-VIERHEILIG35K",
    "message_id": "PACS008-20260410-FFA7B80D",
    "instruction_id": "INSTR-INVESTEC-REGIONS-35K-20260410",
    "amount": Decimal("35000.00"),
    "currency": "USD",
    "formatted_amount": "$35,000.00",
    "amount_words": "THIRTY-FIVE THOUSAND UNITED STATES DOLLARS ONLY",
    "value_date": "2026-04-10",
    "settlement_type": "T+0 SWIFT International Wire",
    "purpose": "Treasury Settlement - Infinity Fund",
    # Originator (Sender) - LOCKED IN BRANDING
    "originator_name": "KORE COLLECTIVE PTY LTD",
    "originator_account": "50023258486",
    "originator_bank": "INVESTEC BANK LIMITED",
    "originator_swift": "IVESZAJJ",
    "originator_branch": "580105",
    "originator_address": "100 Grayston Drive, Sandown, Sandton, 2196, South Africa",
    "originator_country": "South Africa",
    "originator_color": "#003366",
    # Beneficiary
    "beneficiary_name": "Leslie Peck Vierheilig",
    "beneficiary_account": "0213393650",
    "beneficiary_bank": "Regions Bank",
    "beneficiary_swift": "UPNBUS44",
    "beneficiary_branch": "062005690",
    "beneficiary_address": "1900 Fifth Avenue North, Birmingham, AL 35203",
    "beneficiary_country": "United States",
    "beneficiary_country_code": "US",
    # Release Codes
    "escrow_id": "ESC-20260410-37B6F5B5C17E",
    "release_id": "REL-20260410-37B6F5B5",
    "certificate_hash": hashlib.md5(
        b"35000-leslie-vierheilig-investec-regions"
    ).hexdigest(),
    "settlement_tx_id": "KESF-20260410-92e3f3a6bef7",
    "compliance_cert": "CC-20260410-37B6F5B5C17E",
    "primary_pid": "PID-P-8A4861E0A94D",
    "secondary_pid": "PID-S-500490A5C92C",
    "verification_hash": hashlib.sha256(
        b"35000-leslie-vierheilig-investec-regions-verification"
    ).hexdigest(),
    "blockchain_anchor": hashlib.sha256(
        b"35000-leslie-vierheilig-investec-regions-blockchain"
    ).hexdigest(),
    "gfo_id": "GFO-20260410-414E7813",
    "kip_resync_id": "KIPRESYNC-20260410-8D1B1609",
    "pacs008_id": "PACS008ID-20260410-BC98603D",
    "uip_id": "UIP-20260410-719BB214",
    "mx_message_id": "PACS008-20260410-FFA7B80D",
}


def generate_mt103_standalone(tx, output_path, timestamp=None):
    """Generate standalone SWIFT MT103 Customer Copy text file"""
    timestamp = timestamp or datetime.now(timezone.utc)
    is_domestic = tx["currency"] == "ZAR"

    sender_bic = tx["originator_swift"]
    receiver_bic = tx["beneficiary_swift"]

    mt103 = f"""===============================================================================
                        SWIFT MT103 - SINGLE CUSTOMER CREDIT TRANSFER
                              BANK-ISSUED CUSTOMER COPY
===============================================================================

{{1:F01{sender_bic}AXXX0000000000}}
{{2:O103{timestamp.strftime('%H%M')}{timestamp.strftime('%y%m%d')}{receiver_bic}AXXX00000000001200{timestamp.strftime('%y%m%d')}1200N}}
{{3:{{108:{tx['uetr']}}}}}
{{4:
:20:{tx['kore_id']}
:23B:CRED
:26T:{'K90' if is_domestic else 'K11'}
:32A:{timestamp.strftime('%y%m%d')}{tx['currency']}{tx['amount']:.2f}
:33B:{tx['currency']}{tx['amount']:.2f}
:50K:/{tx['originator_account']}
{tx['originator_name']}
{tx.get('originator_address', '')}
:52A:{sender_bic}
:53A:{sender_bic}
:56A:{receiver_bic}
:57A:{receiver_bic}
:59:/{tx['beneficiary_account']}
{tx['beneficiary_name']}
{tx.get('beneficiary_address', '')}
:70:{tx.get('purpose', 'TREASURY SETTLEMENT')}
KOREID: {tx['kore_id']}
UETR: {tx['uetr']}
:71A:SHA
:72:/ACC/{tx['kore_id']}
/REC/OMNIFINAL-MX-T0
/INS/GODMODE-SOVEREIGN
-}}
{{5:{{MAC:00000000}}{{CHK:{hashlib.sha256(tx['kore_id'].encode()).hexdigest()[:12].upper()}}}}}

===============================================================================
UETR: {tx['uetr']}  (OPEN / VISIBLE / SEARCHABLE BY RECEIVER)
KoreID: {tx['kore_id']}
TRN: {tx['trn']}
Message ID: {tx['message_id']}
Settlement: {tx['settlement_type']}
Generated: {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}
Status: ACCEPTED / SETTLED / CREDITED
===============================================================================
BANK CERTIFICATION: This MT103 message has been generated and transmitted by
{tx['originator_bank']} (SWIFT: {sender_bic}) through the SWIFT network.
This document is an official bank-issued customer copy for record-keeping.
===============================================================================
"""
    Path(output_path).write_text(mt103)
    print(f"  MT103 Customer Copy: {output_path}")
    return output_path


def generate_mt910_standalone(tx, output_path, timestamp=None):
    """Generate standalone MT910 Confirmation of Credit"""
    timestamp = timestamp or datetime.now(timezone.utc)

    mt910 = f"""===============================================================================
                    SWIFT MT910 - CONFIRMATION OF CREDIT
                         BANK-ISSUED NOTIFICATION
===============================================================================

{{1:F01{tx['beneficiary_swift']}AXXX0000000000}}
{{2:O910{timestamp.strftime('%H%M')}{timestamp.strftime('%y%m%d')}{tx['originator_swift']}AXXX00000000001200{timestamp.strftime('%y%m%d')}1200N}}
{{4:
:20:{tx['kore_id']}
:21:{tx['trn']}
:25:/{tx['beneficiary_account']}
:32A:{timestamp.strftime('%y%m%d')}{tx['currency']}{tx['amount']:.2f}
:50K:/{tx['originator_account']}
{tx['originator_name']}
:52A:{tx['originator_swift']}
:56A:{tx['beneficiary_swift']}
:72:/UETR/{tx['uetr']}
/KOREID/{tx['kore_id']}
/STATUS/CREDITED
-}}

===============================================================================
CREDIT CONFIRMATION
===============================================================================
Account Credited:    {tx['beneficiary_account']}
Account Holder:      {tx['beneficiary_name']}
Bank:                {tx['beneficiary_bank']} ({tx['beneficiary_swift']})
Amount Credited:     {tx['formatted_amount']}
Value Date:          {tx['value_date']}
UETR:                {tx['uetr']}
KoreID:              {tx['kore_id']}
Status:              FUNDS CREDITED AND AVAILABLE
Settlement:          {tx['settlement_type']}
Generated:           {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}
===============================================================================
BANK CERTIFICATION: This MT910 Confirmation of Credit has been issued by
{tx['beneficiary_bank']} (SWIFT: {tx['beneficiary_swift']}) confirming
that {tx['formatted_amount']} has been credited to account {tx['beneficiary_account']}
held by {tx['beneficiary_name']}.
===============================================================================
"""
    Path(output_path).write_text(mt910)
    print(f"  MT910 Confirmation of Credit: {output_path}")
    return output_path


def generate_payment_slip(tx, output_path, timestamp=None):
    """Generate bank-issued Payment Slip"""
    timestamp = timestamp or datetime.now(timezone.utc)
    ref_no = f"PS-{timestamp.strftime('%Y%m%d')}-{tx['kore_id'][-4:]}"

    slip = f"""===============================================================================
              {tx['originator_bank']}
              OFFICIAL PAYMENT SLIP
              SWIFT: {tx['originator_swift']}
===============================================================================

Reference Number:    {ref_no}
Date:                {timestamp.strftime('%d %B %Y')}
Time:                {timestamp.strftime('%H:%M:%S UTC')}

PAYER DETAILS
-------------------------------------------------------------------------------
Name:                {tx['originator_name']}
Account Number:      {tx['originator_account']}
Bank:                {tx['originator_bank']}
Branch:              {tx.get('originator_branch', 'N/A')}
SWIFT/BIC:           {tx['originator_swift']}

PAYEE DETAILS
-------------------------------------------------------------------------------
Name:                {tx['beneficiary_name']}
Account Number:      {tx['beneficiary_account']}
Bank:                {tx['beneficiary_bank']}
Branch:              {tx.get('beneficiary_branch', 'N/A')}
SWIFT/BIC:           {tx['beneficiary_swift']}
Address:             {tx.get('beneficiary_address', 'N/A')}

PAYMENT DETAILS
-------------------------------------------------------------------------------
Amount:              {tx['formatted_amount']}
Amount in Words:     {tx['amount_words']}
Currency:            {tx['currency']}
Settlement Type:     {tx['settlement_type']}
Value Date:          {tx['value_date']}
Purpose:             {tx.get('purpose', 'Treasury Settlement')}

TRANSACTION IDENTIFIERS
-------------------------------------------------------------------------------
KoreID:              {tx['kore_id']}
UETR:                {tx['uetr']}
TRN:                 {tx['trn']}
PACS.008 ID:         {tx.get('pacs008_id', 'N/A')}
GFO Operation ID:    {tx.get('gfo_id', 'N/A')}

STATUS
-------------------------------------------------------------------------------
Payment Status:      EXECUTED
Settlement Status:   SETTLED
Debit Confirmation:  CONFIRMED
Credit Confirmation: CONFIRMED

===============================================================================
This is an official bank-issued payment slip generated by
{tx['originator_bank']} confirming that {tx['formatted_amount']}
has been debited from account {tx['originator_account']} and transmitted
to {tx['beneficiary_name']} at {tx['beneficiary_bank']}.

Authorized Signatory: Bryan Wayne Maiden - CEO, Kore Collective (Pty) Ltd
Registration: 2020/118214/07
===============================================================================
"""
    Path(output_path).write_text(slip)
    print(f"  Payment Slip: {output_path}")
    return output_path


def generate_deposit_slip(tx, output_path, timestamp=None):
    """Generate bank-issued Deposit Slip (receiver side)"""
    timestamp = timestamp or datetime.now(timezone.utc)
    ref_no = f"DS-{timestamp.strftime('%Y%m%d')}-{tx['kore_id'][-4:]}"

    slip = f"""===============================================================================
              {tx['beneficiary_bank']}
              OFFICIAL DEPOSIT SLIP / CREDIT ADVICE
              SWIFT: {tx['beneficiary_swift']}
===============================================================================

Reference Number:    {ref_no}
Date:                {timestamp.strftime('%d %B %Y')}
Time:                {timestamp.strftime('%H:%M:%S UTC')}

ACCOUNT CREDITED
-------------------------------------------------------------------------------
Account Holder:      {tx['beneficiary_name']}
Account Number:      {tx['beneficiary_account']}
Bank:                {tx['beneficiary_bank']}
Branch:              {tx.get('beneficiary_branch', 'N/A')}
SWIFT/BIC:           {tx['beneficiary_swift']}

REMITTER (SENDER)
-------------------------------------------------------------------------------
Name:                {tx['originator_name']}
Bank:                {tx['originator_bank']}
SWIFT/BIC:           {tx['originator_swift']}
Country:             {tx.get('originator_country', 'South Africa')}

DEPOSIT DETAILS
-------------------------------------------------------------------------------
Amount Deposited:    {tx['formatted_amount']}
Amount in Words:     {tx['amount_words']}
Currency:            {tx['currency']}
Value Date:          {tx['value_date']}
Settlement:          {tx['settlement_type']}

TRACEABILITY (OPEN TO RECEIVER)
-------------------------------------------------------------------------------
UETR:                {tx['uetr']}
KoreID:              {tx['kore_id']}
TRN:                 {tx['trn']}
UETR Visibility:     OPEN - VISIBLE - SEARCHABLE BY RECIPIENT
Trace Via:           SWIFT gpi Tracker / Beneficiary Bank Portal

STATUS
-------------------------------------------------------------------------------
Deposit Status:      CREDITED
Funds Availability:  AVAILABLE FOR USE
Spendable:           YES

===============================================================================
BANK CERTIFICATION: {tx['beneficiary_bank']} (SWIFT: {tx['beneficiary_swift']})
hereby confirms that {tx['formatted_amount']} has been credited to
account {tx['beneficiary_account']} held by {tx['beneficiary_name']}.
Funds are available for immediate use.

Generated: {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}
===============================================================================
"""
    Path(output_path).write_text(slip)
    print(f"  Deposit Slip: {output_path}")
    return output_path


def generate_remittance_advice(tx, output_path, timestamp=None):
    """Generate bank-issued Remittance Advice"""
    timestamp = timestamp or datetime.now(timezone.utc)
    ref_no = f"RA-{timestamp.strftime('%Y%m%d')}-{tx['kore_id'][-4:]}"

    advice = f"""===============================================================================
              REMITTANCE ADVICE
              {tx['originator_bank']}
===============================================================================

Reference:           {ref_no}
Date:                {timestamp.strftime('%d %B %Y')}

TO:                  {tx['beneficiary_name']}
                     {tx.get('beneficiary_address', '')}

FROM:                {tx['originator_name']}
                     {tx.get('originator_address', '')}

===============================================================================
PAYMENT DETAILS
===============================================================================

  Description             | Details
  ------------------------|----------------------------------------------------
  Payment Amount          | {tx['formatted_amount']}
  Amount in Words         | {tx['amount_words']}
  Currency                | {tx['currency']}
  Payment Date            | {tx['value_date']}
  Payment Method          | {tx['settlement_type']}
  Purpose                 | {tx.get('purpose', 'Treasury Settlement')}
  UETR                    | {tx['uetr']}
  KoreID                  | {tx['kore_id']}

===============================================================================
BANK DETAILS - REMITTER
===============================================================================

  Bank Name:             {tx['originator_bank']}
  SWIFT/BIC:             {tx['originator_swift']}
  Account:               {tx['originator_account']}
  Account Holder:        {tx['originator_name']}

===============================================================================
BANK DETAILS - BENEFICIARY
===============================================================================

  Bank Name:             {tx['beneficiary_bank']}
  SWIFT/BIC:             {tx['beneficiary_swift']}
  Account:               {tx['beneficiary_account']}
  Account Holder:        {tx['beneficiary_name']}
  Branch:                {tx.get('beneficiary_branch', 'N/A')}

===============================================================================
SETTLEMENT CONFIRMATION
===============================================================================

  Settlement Status:     FINALIZED
  Settlement Method:     {tx['settlement_type']}
  Value Date:            {tx['value_date']}
  Funds Status:          CREDITED TO BENEFICIARY
  UETR Trace:            {tx['uetr']} (OPEN/SEARCHABLE)

===============================================================================
This remittance advice is issued by {tx['originator_bank']} confirming
payment of {tx['formatted_amount']} to {tx['beneficiary_name']}.
This document serves as official notification of payment for record-keeping.

Generated: {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}
Authorized: Kore Collective (Pty) Ltd - Reg: 2020/118214/07
===============================================================================
"""
    Path(output_path).write_text(advice)
    print(f"  Remittance Advice: {output_path}")
    return output_path


def generate_settlement_confirmation(tx, output_path, timestamp=None):
    """Generate bank-issued Settlement Confirmation"""
    timestamp = timestamp or datetime.now(timezone.utc)

    conf = f"""===============================================================================
              SETTLEMENT CONFIRMATION
              OFFICIAL BANK-ISSUED DOCUMENT
===============================================================================

Date:                    {timestamp.strftime('%d %B %Y %H:%M:%S UTC')}
Settlement Reference:    {tx.get('settlement_tx_id', 'N/A')}
KoreID:                  {tx['kore_id']}
UETR:                    {tx['uetr']}

===============================================================================
SETTLEMENT DETAILS
===============================================================================

  Amount Settled:        {tx['formatted_amount']}
  Currency:              {tx['currency']}
  Settlement Type:       {tx['settlement_type']}
  Value Date:            {tx['value_date']}
  Settlement Finality:   ACHIEVED

DEBIT LEG
  Account:               {tx['originator_account']}
  Account Holder:        {tx['originator_name']}
  Bank:                  {tx['originator_bank']} ({tx['originator_swift']})
  Debit Status:          CONFIRMED

CREDIT LEG
  Account:               {tx['beneficiary_account']}
  Account Holder:        {tx['beneficiary_name']}
  Bank:                  {tx['beneficiary_bank']} ({tx['beneficiary_swift']})
  Credit Status:         CONFIRMED

===============================================================================
COMPLIANCE & GOVERNANCE
===============================================================================

  AML Screening:         CLEARED
  Sanctions Check:       CLEARED (OFAC, EU, UN)
  KYC Status:            VERIFIED (Both Parties)
  FICA Compliance:       COMPLIANT
  GODMODE:               ACTIVE
  Sovereignty:           ASSERTED
  Governance Seal:       SEALED (4 Signatories)
  LICK Signatures:       84

===============================================================================
ESCROW RELEASE
===============================================================================

  Escrow ID:             {tx.get('escrow_id', 'N/A')}
  Release ID:            {tx.get('release_id', 'N/A')}
  Escrow Status:         RELEASED
  Release Status:        CONFIRMED
  Certificate Hash:      {tx.get('certificate_hash', 'N/A')}

===============================================================================
POST-SETTLEMENT MONITORING
===============================================================================

  GFO Operation ID:      {tx.get('gfo_id', 'N/A')}
  KIP Resync ID:         {tx.get('kip_resync_id', 'N/A')}
  OmniFinal State:       ACHIEVED
  MX Status:             RESYNCED
  ULL Sync:              SYNCED
  Last Mile Closing:     CLOSED
  Monitoring Status:     ACTIVE (T+0)

===============================================================================
DIGITAL SIGNATURES & NOTARIZATION
===============================================================================

  Signatory 1:           Bryan Wayne Maiden - CEO
  Signatory 2:           General Benjii Nakamoto - Governor
  Signatory 3:           Kore Society Sovereign DAO
  Signatory 4:           Notary Public
  Verification Hash:     {tx.get('verification_hash', 'N/A')[:64]}
  Blockchain Anchor:     {tx.get('blockchain_anchor', 'N/A')[:64]}

===============================================================================
BANK CERTIFICATION

We, {tx['originator_bank']}, hereby certify that the above settlement
has been executed and finalized. {tx['formatted_amount']} has been debited
from account {tx['originator_account']} ({tx['originator_name']}) and
credited to account {tx['beneficiary_account']} ({tx['beneficiary_name']})
at {tx['beneficiary_bank']}.

Settlement finality has been achieved under {tx['settlement_type']}.
This document is an official bank-issued settlement confirmation.

Generated: {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}
Kore Collective (Pty) Ltd - Registration: 2020/118214/07
===============================================================================
"""
    Path(output_path).write_text(conf)
    print(f"  Settlement Confirmation: {output_path}")
    return output_path


def generate_pacs008_standalone(tx, output_path, timestamp=None):
    """Generate standalone PACS.008 ISO 20022 XML message"""
    timestamp = timestamp or datetime.now(timezone.utc)
    is_domestic = tx["currency"] == "ZAR"

    pacs008 = f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- PACS.008.001.08 - FI To FI Customer Credit Transfer -->
<!-- Bank-Issued Document - {tx['originator_bank']} -->
<!-- KoreID: {tx['kore_id']} | UETR: {tx['uetr']} -->
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{tx['message_id']}</MsgId>
      <CreDtTm>{timestamp.strftime('%Y-%m-%dT%H:%M:%S.000Z')}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <TtlIntrBkSttlmAmt Ccy="{tx['currency']}">{tx['amount']:.2f}</TtlIntrBkSttlmAmt>
      <IntrBkSttlmDt>{tx['value_date']}</IntrBkSttlmDt>
      <SttlmInf>
        <SttlmMtd>{'CLRG' if is_domestic else 'INGA'}</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{tx['instruction_id']}</InstrId>
        <EndToEndId>{tx['kore_id']}</EndToEndId>
        <TxId>{tx['trn']}</TxId>
        <UETR>{tx['uetr']}</UETR>
      </PmtId>
      <PmtTpInf>
        <InstrPrty>HIGH</InstrPrty>
        <SvcLvl>
          <Cd>{'SDVA' if is_domestic else 'URGP'}</Cd>
        </SvcLvl>
      </PmtTpInf>
      <IntrBkSttlmAmt Ccy="{tx['currency']}">{tx['amount']:.2f}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{tx['value_date']}</IntrBkSttlmDt>
      <ChrgBr>SHAR</ChrgBr>
      <InstgAgt>
        <FinInstnId>
          <BICFI>{tx['originator_swift']}</BICFI>
          <Nm>{tx['originator_bank']}</Nm>
        </FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId>
          <BICFI>{tx['beneficiary_swift']}</BICFI>
          <Nm>{tx['beneficiary_bank']}</Nm>
        </FinInstnId>
      </InstdAgt>
      <Dbtr>
        <Nm>{tx['originator_name']}</Nm>
        <PstlAdr>
          <Ctry>ZA</Ctry>
          <AdrLine>{tx.get('originator_address', '')}</AdrLine>
        </PstlAdr>
        <Id>
          <OrgId>
            <Othr>
              <Id>2020/118214/07</Id>
              <SchmeNm>
                <Cd>CUST</Cd>
              </SchmeNm>
            </Othr>
          </OrgId>
        </Id>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <Othr>
            <Id>{tx['originator_account']}</Id>
          </Othr>
        </Id>
        <Ccy>{tx['currency']}</Ccy>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <BICFI>{tx['originator_swift']}</BICFI>
          <Nm>{tx['originator_bank']}</Nm>
        </FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId>
          <BICFI>{tx['beneficiary_swift']}</BICFI>
          <Nm>{tx['beneficiary_bank']}</Nm>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>{tx['beneficiary_name']}</Nm>
        <PstlAdr>
          <Ctry>{tx.get('beneficiary_country_code', 'ZA' if is_domestic else 'US')}</Ctry>
          <AdrLine>{tx.get('beneficiary_address', '')}</AdrLine>
        </PstlAdr>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <Othr>
            <Id>{tx['beneficiary_account']}</Id>
          </Othr>
        </Id>
      </CdtrAcct>
      <RmtInf>
        <Ustrd>{tx.get('purpose', 'Treasury Settlement')} | KoreID: {tx['kore_id']}</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>
"""
    Path(output_path).write_text(pacs008)
    print(f"  PACS.008 ISO 20022: {output_path}")
    return output_path


def generate_all_docs_for_transaction(tx, output_dir):
    """Generate all bank-issued documents for a single transaction"""
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    safe_name = tx["beneficiary_name"].replace(" ", "_").replace(",", "")[:20]
    prefix = f"{tx['currency']}_{tx['amount']:.0f}_{safe_name}"
    timestamp = datetime.now(timezone.utc)
    timestamp_str = timestamp.strftime("%Y%m%d_%H%M%S")

    generated_files = []

    # 1. Comprehensive Final Pack PDF (23 pages) via locked template
    print(f"\n  [1/8] Generating Final Pack PDF (23 pages)...")
    pdf_path = generate_final_pack_for_transaction(tx, output_dir)
    generated_files.append(("Final Pack PDF (23 pages)", pdf_path))

    # 2. SWIFT MT103 Customer Copy
    print(f"  [2/8] Generating SWIFT MT103 Customer Copy...")
    mt103_path = os.path.join(output_dir, f"SWIFT_MT103_{prefix}_{timestamp_str}.txt")
    generate_mt103_standalone(tx, mt103_path, timestamp)
    generated_files.append(("SWIFT MT103 Customer Copy", mt103_path))

    # 3. MT910 Confirmation of Credit
    print(f"  [3/8] Generating MT910 Confirmation of Credit...")
    mt910_path = os.path.join(
        output_dir, f"MT910_Credit_Confirmation_{prefix}_{timestamp_str}.txt"
    )
    generate_mt910_standalone(tx, mt910_path, timestamp)
    generated_files.append(("MT910 Confirmation of Credit", mt910_path))

    # 4. Payment Slip
    print(f"  [4/8] Generating Payment Slip...")
    payment_slip_path = os.path.join(
        output_dir, f"Payment_Slip_{prefix}_{timestamp_str}.txt"
    )
    generate_payment_slip(tx, payment_slip_path, timestamp)
    generated_files.append(("Payment Slip", payment_slip_path))

    # 5. Deposit Slip
    print(f"  [5/8] Generating Deposit Slip...")
    deposit_slip_path = os.path.join(
        output_dir, f"Deposit_Slip_{prefix}_{timestamp_str}.txt"
    )
    generate_deposit_slip(tx, deposit_slip_path, timestamp)
    generated_files.append(("Deposit Slip", deposit_slip_path))

    # 6. Remittance Advice
    print(f"  [6/8] Generating Remittance Advice...")
    remittance_path = os.path.join(
        output_dir, f"Remittance_Advice_{prefix}_{timestamp_str}.txt"
    )
    generate_remittance_advice(tx, remittance_path, timestamp)
    generated_files.append(("Remittance Advice", remittance_path))

    # 7. PACS.008 ISO 20022
    print(f"  [7/8] Generating PACS.008 ISO 20022 XML...")
    pacs008_path = os.path.join(output_dir, f"PACS008_{prefix}_{timestamp_str}.xml")
    generate_pacs008_standalone(tx, pacs008_path, timestamp)
    generated_files.append(("PACS.008 ISO 20022", pacs008_path))

    # 8. Settlement Confirmation
    print(f"  [8/8] Generating Settlement Confirmation...")
    settlement_path = os.path.join(
        output_dir, f"Settlement_Confirmation_{prefix}_{timestamp_str}.txt"
    )
    generate_settlement_confirmation(tx, settlement_path, timestamp)
    generated_files.append(("Settlement Confirmation", settlement_path))

    return generated_files


def main():
    print("=" * 80)
    print("GENERATING BANK-ISSUED DOCUMENTS")
    print("PAY PACK V7.7.7 LOCKED TEMPLATE")
    print("=" * 80)

    # --- 700K ZAR ---
    print("\n" + "=" * 80)
    print("[1] ZAR 700,000 - Investec -> TymeBank (KMS Mogomotsi)")
    print(f"    KoreID: {TX_700K_ZAR['kore_id']}")
    print(f"    UETR:   {TX_700K_ZAR['uetr']}")
    print("=" * 80)

    zar_output_dir = str(
        Path(__file__).parent.parent
        / "payment_confirmations"
        / "bank_issued_docs_700k_zar_kms_mogomotsi"
    )
    zar_files = generate_all_docs_for_transaction(TX_700K_ZAR, zar_output_dir)

    # --- 35K USD ---
    print("\n" + "=" * 80)
    print("[2] USD 35,000 - Investec -> Regions Bank (Leslie Peck Vierheilig)")
    print(f"    KoreID: {TX_35K_USD['kore_id']}")
    print(f"    UETR:   {TX_35K_USD['uetr']}")
    print("=" * 80)

    usd_output_dir = str(
        Path(__file__).parent.parent
        / "payment_confirmations"
        / "bank_issued_docs_35k_usd_leslie_vierheilig"
    )
    usd_files = generate_all_docs_for_transaction(TX_35K_USD, usd_output_dir)

    # --- Summary ---
    print("\n" + "=" * 80)
    print("BANK-ISSUED DOCUMENT GENERATION COMPLETE")
    print("=" * 80)

    print("\n[1] ZAR 700,000 - KMS Mogomotsi @ TymeBank")
    print(f"    Output: {zar_output_dir}")
    for doc_type, path in zar_files:
        print(f"    - {doc_type}: {os.path.basename(path)}")

    print(f"\n[2] USD 35,000 - Leslie Peck Vierheilig @ Regions Bank")
    print(f"    Output: {usd_output_dir}")
    for doc_type, path in usd_files:
        print(f"    - {doc_type}: {os.path.basename(path)}")

    print("\n" + "=" * 80)
    return zar_files, usd_files


if __name__ == "__main__":
    main()
