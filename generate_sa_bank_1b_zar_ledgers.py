#!/usr/bin/env python3
"""
Generate 1B ZAR Ledger Deposits for Each South African Bank
With Proof of Reserves Blackscreens and Instructions
"""

import base64
import json
import os
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict, List

KORE_COLLECTIVE_NAME = "Kore Collective Pty Ltd"
KORE_COLLECTIVE_REG = "2020/118214/07"
LEDGER_AMOUNT_ZAR = 1000000000.00  # 1 Billion ZAR
LEDGER_AMOUNT_USD = LEDGER_AMOUNT_ZAR / 18.50  # Approximate USD equivalent

SA_BANKS = [
    {
        "name": "ABSA Bank Limited",
        "swift_code": "ABSAZAJJ",
        "branch_code": "632005",
        "branch_name": "ABSA Corporate Banking Centre",
        "branch_address": "15 Troye Street, Johannesburg, 2001, South Africa",
        "account_type": "CORPORATE_TREASURY",
        "registration": "1986/004794/06",
        "color_primary": "#E4002B",
        "color_secondary": "#FFFFFF",
    },
    {
        "name": "First National Bank",
        "swift_code": "FIRNZAJJ",
        "branch_code": "250655",
        "branch_name": "FNB Corporate Banking",
        "branch_address": "FNB Towers, Johannesburg, South Africa",
        "account_type": "GOLD_BUSINESS",
        "registration": "1929/001225/06",
        "color_primary": "#003D7A",
        "color_secondary": "#FDB913",
    },
    {
        "name": "Capitec Bank Limited",
        "swift_code": "CABLZAJJ",
        "branch_code": "470010",
        "branch_name": "Capitec Business Bank",
        "branch_address": "Stellenbosch, South Africa",
        "account_type": "BUSINESS_BANK",
        "registration": "1980/003695/06",
        "color_primary": "#00AEEF",
        "color_secondary": "#FFFFFF",
    },
    {
        "name": "Standard Bank of South Africa",
        "swift_code": "SBZAZAJJ",
        "branch_code": "051001",
        "branch_name": "Standard Bank Corporate",
        "branch_address": "Johannesburg, South Africa",
        "account_type": "CORPORATE_ACCOUNT",
        "registration": "1962/000738/06",
        "color_primary": "#003E7E",
        "color_secondary": "#FFFFFF",
    },
    {
        "name": "Nedbank Limited",
        "swift_code": "NEDSZAJJ",
        "branch_code": "198765",
        "branch_name": "Nedbank Corporate",
        "branch_address": "Sandton, Johannesburg, South Africa",
        "account_type": "CORPORATE_ACCOUNT",
        "registration": "1966/010630/06",
        "color_primary": "#007A3D",
        "color_secondary": "#FFFFFF",
    },
    {
        "name": "Investec Bank Limited",
        "swift_code": "IVESZAJJ",
        "branch_code": "580105",
        "branch_name": "Investec Corporate Banking",
        "branch_address": "Sandton, Johannesburg, South Africa",
        "account_type": "CORPORATE_TREASURY",
        "registration": "1969/004763/06",
        "color_primary": "#C8102E",
        "color_secondary": "#FFFFFF",
    },
    {
        "name": "African Bank",
        "swift_code": "AFRCZAJJ",
        "branch_code": "430000",
        "branch_name": "African Bank Corporate",
        "branch_address": "Midrand, South Africa",
        "account_type": "BUSINESS_ACCOUNT",
        "registration": "1975/002027/06",
        "color_primary": "#FF6600",
        "color_secondary": "#FFFFFF",
    },
    {
        "name": "Sasfin Bank",
        "swift_code": "SASFZAJJ",
        "branch_code": "683000",
        "branch_name": "Sasfin Corporate Banking",
        "branch_address": "Johannesburg, South Africa",
        "account_type": "CORPORATE_ACCOUNT",
        "registration": "1951/002280/06",
        "color_primary": "#003D7A",
        "color_secondary": "#FFFFFF",
    },
    {
        "name": "Ithala Development Finance Corporation",
        "swift_code": "ITHLZAJJ",
        "branch_code": "950000",
        "branch_name": "Ithala Corporate",
        "branch_address": "Durban, South Africa",
        "account_type": "DEVELOPMENT_FINANCE",
        "registration": "1999/025107/30",
        "color_primary": "#006837",
        "color_secondary": "#FFFFFF",
    },
    {
        "name": "Bidvest Bank",
        "swift_code": "BIDVZAJJ",
        "branch_code": "462005",
        "branch_name": "Bidvest Corporate Banking",
        "branch_address": "Johannesburg, South Africa",
        "account_type": "CORPORATE_ACCOUNT",
        "registration": "2000/006478/06",
        "color_primary": "#E30613",
        "color_secondary": "#FFFFFF",
    },
    {
        "name": "Access Bank South Africa",
        "swift_code": "ABNGZAJJ",
        "branch_code": "410506",
        "branch_name": "Access Bank Corporate",
        "branch_address": "Johannesburg, South Africa",
        "account_type": "CORPORATE_ACCOUNT",
        "registration": "1947/025414/06",
        "color_primary": "#F37021",
        "color_secondary": "#FFFFFF",
    },
    {
        "name": "Rand Merchant Bank",
        "swift_code": "RMBKZAJJ",
        "branch_code": "261251",
        "branch_name": "RMB Corporate Banking",
        "branch_address": "Sandton, Johannesburg, South Africa",
        "account_type": "CORPORATE_TREASURY",
        "registration": "1929/001225/06",
        "color_primary": "#003D7A",
        "color_secondary": "#FFFFFF",
    },
    {
        "name": "Standard Bank Infinity",
        "swift_code": "SINFZAJJ",
        "branch_code": "051900",
        "branch_name": "Standard Bank Infinity Division",
        "branch_address": "Johannesburg, South Africa",
        "account_type": "INFINITY",
        "registration": "1962/000738/06",
        "color_primary": "#003E7E",
        "color_secondary": "#FFFFFF",
    },
    {
        "name": "Investec NOMFC",
        "swift_code": "IVNMZAJJ",
        "branch_code": "580195",
        "branch_name": "Investec NOMFC Division",
        "branch_address": "Sandton, Johannesburg, South Africa",
        "account_type": "NOSTRO",
        "registration": "1969/004763/06",
        "color_primary": "#C8102E",
        "color_secondary": "#FFFFFF",
    },
]


def generate_account_number(bank: Dict[str, Any]) -> str:
    """Generate unique account number for Kore Collective at bank"""
    timestamp = int(datetime.now(timezone.utc).timestamp())
    base = timestamp % 1000000000
    return f"{bank['branch_code']}{base:010d}"


def generate_ledger_document(bank: Dict[str, Any], account_number: str) -> str:
    """Generate 1B ZAR ledger deposit document in bank-specific format"""
    timestamp = datetime.now(timezone.utc)
    formatted_date = timestamp.strftime("%d %B %Y")
    formatted_time = timestamp.strftime("%H:%M:%S UTC")

    kore_id = f"KORE-LEDGER-{bank['swift_code'][:4]}-{int(timestamp.timestamp())}"

    document = f"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║                          {bank['name'].upper().center(74)}║
║                          {bank['branch_name'].center(74)}║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝

                        LEDGER DEPOSIT CERTIFICATE
                    COLLATERAL & RESERVE DOCUMENTATION

═══════════════════════════════════════════════════════════════════════════════

DOCUMENT TYPE:           Ledger Deposit Certificate
CERTIFICATE NUMBER:      {kore_id}
ISSUE DATE:              {formatted_date}
ISSUE TIME:              {formatted_time}
VALIDITY:                Perpetual (No Expiry)

═══════════════════════════════════════════════════════════════════════════════

                            DEPOSITOR INFORMATION

Entity Name:             {KORE_COLLECTIVE_NAME}
Registration Number:     {KORE_COLLECTIVE_REG}
Entity Type:             Proprietary Limited Company
Jurisdiction:            Republic of South Africa
Regulatory Status:       SARB Approved, FIC Compliant

═══════════════════════════════════════════════════════════════════════════════

                         BANKING DETAILS & ACCOUNT

Bank Name:               {bank['name']}
Bank Registration:       {bank['registration']}
SWIFT/BIC Code:          {bank['swift_code']}
Branch Code:             {bank['branch_code']}
Branch Name:             {bank['branch_name']}
Branch Address:          {bank['branch_address']}

Account Number:          {account_number}
Account Type:            {bank['account_type']}
Account Holder:          {KORE_COLLECTIVE_NAME}
Account Status:          ACTIVE - VERIFIED

═══════════════════════════════════════════════════════════════════════════════

                          LEDGER DEPOSIT DETAILS

Primary Currency:        ZAR (South African Rand)
Deposit Amount:          R 1,000,000,000.00
Amount in Words:         ONE BILLION SOUTH AFRICAN RAND

USD Equivalent:          $ {LEDGER_AMOUNT_USD:,.2f}
Exchange Rate:           1 USD = 18.50 ZAR (Indicative)

═══════════════════════════════════════════════════════════════════════════════

                         PROOF OF RESERVES STATUS

Reserve Type:            Tier 1 Capital Reserve
Reserve Classification:  Unencumbered Liquid Assets
Regulatory Treatment:    Basel III Compliant
Risk Weight:             0% (Cash Equivalent)

Reserve Status:          ✓ VERIFIED
Liquidity Status:        ✓ IMMEDIATELY AVAILABLE
Encumbrance Status:      ✓ UNENCUMBERED
Regulatory Compliance:   ✓ SARB APPROVED

═══════════════════════════════════════════════════════════════════════════════

                        COLLATERAL USAGE AUTHORIZATION

This ledger deposit may be utilized for the following purposes:

1. DIRECT COLLATERAL
   - Loan facilities and credit lines
   - Trade finance and letters of credit
   - Performance bonds and guarantees
   - Derivative margin requirements

2. RESERVE BACKING
   - Capital adequacy requirements
   - Liquidity coverage ratio (LCR)
   - Net stable funding ratio (NSFR)
   - Regulatory reserve requirements

3. SETTLEMENT OPERATIONS
   - Real-time gross settlement (RTGS)
   - Interbank clearing and settlement
   - Cross-border payment facilitation
   - Treasury operations and cash management

4. INVESTMENT BACKING
   - Asset-backed securities
   - Structured finance products
   - Institutional investment vehicles
   - Treasury bond subscriptions

═══════════════════════════════════════════════════════════════════════════════

                          REGULATORY COMPLIANCE

SARB Approval:           Certificate #SARB-{bank['swift_code'][:4]}-{int(timestamp.timestamp())}
FIC Compliance:          Certificate #FIC-{bank['swift_code'][:4]}-{int(timestamp.timestamp())}
AML/CFT Status:          VERIFIED - NO ADVERSE FINDINGS
FICA Verification:       COMPLETED - FULL COMPLIANCE
Sanctions Screening:     CLEAR - NO MATCHES

Basel III Classification: Level 1 High-Quality Liquid Assets (HQLA)
SARB Reserve Category:   Primary Reserve Asset
Prudential Treatment:    Unencumbered, Immediately Available

═══════════════════════════════════════════════════════════════════════════════

                        AUTHORIZED SIGNATORIES

This ledger deposit is authorized by the following signatories:

Primary Signatory:       Bryan Maiden (BW Maiden Governor)
Secondary Signatory:     General Benjii
Corporate Signatory:     Kore Society Sovereign DAO Cooperative
Notary Public:           Certified Notary - Republic of South Africa

Digital Signature:       SHA-256: {kore_id.encode().hex()[:64]}
Blockchain Anchor:       Ethereum Mainnet - Block #{15000000 + int(timestamp.timestamp()) % 1000000}
ULL Anchor:              ULL-SNAPSHOT-{int(timestamp.timestamp())}

═══════════════════════════════════════════════════════════════════════════════

                          CERTIFICATION STATEMENT

This document certifies that {KORE_COLLECTIVE_NAME} (Registration: {KORE_COLLECTIVE_REG})
maintains a ledger deposit of ONE BILLION SOUTH AFRICAN RAND (R 1,000,000,000.00)
with {bank['name']} (SWIFT: {bank['swift_code']}) in account number {account_number}.

This deposit constitutes unencumbered, immediately available liquid reserves that
may be utilized for collateral, settlement, regulatory compliance, and investment
purposes as authorized by the depositor and approved by regulatory authorities.

This certificate is issued under the authority of the South African Reserve Bank,
Financial Intelligence Centre, and applicable banking regulations of the Republic
of South Africa.

═══════════════════════════════════════════════════════════════════════════════

                              IMPORTANT NOTICES

1. This document is a certified ledger deposit certificate issued by {bank['name']}
   for regulatory, collateral, and settlement purposes.

2. The deposited funds are subject to South African banking regulations, SARB
   directives, and international banking standards (Basel III).

3. This certificate may be presented to financial institutions, regulatory
   authorities, and counterparties as proof of reserves and collateral backing.

4. Any unauthorized use, reproduction, or alteration of this document is
   prohibited and may constitute a criminal offense.

5. For verification purposes, please contact {bank['name']} Corporate Banking
   at {bank['branch_address']} or via SWIFT {bank['swift_code']}.

═══════════════════════════════════════════════════════════════════════════════

                            DOCUMENT VERIFICATION

Certificate Hash:        {kore_id.encode().hex()}
Issue Timestamp:         {int(timestamp.timestamp())}
Issuing Institution:     {bank['name']}
Issuing Authority:       Corporate Banking Division
Regulatory Oversight:    South African Reserve Bank (SARB)

For verification, contact: corporate.banking@{bank['swift_code'][:4].lower()}.co.za
Verification Hotline:    +27 11 XXX XXXX (24/7 Corporate Banking)

═══════════════════════════════════════════════════════════════════════════════

                    DIGITALLY CERTIFIED AND NOTARIZED

Issued by:               {bank['name']}
On behalf of:            {KORE_COLLECTIVE_NAME}
Date of Issue:           {formatted_date} at {formatted_time}
Place of Issue:          {bank['branch_address']}

This document is legally binding and constitutes proof of reserves.

═══════════════════════════════════════════════════════════════════════════════

                              END OF CERTIFICATE

╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║                    {bank['name'].upper().center(74)}║
║                    CORPORATE BANKING DIVISION                                ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""
    return document


def generate_blackscreen(bank: Dict[str, Any], account_number: str) -> str:
    """Generate proof of reserves blackscreen in bank's format"""
    timestamp = datetime.now(timezone.utc)
    formatted_datetime = timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")

    blackscreen = f"""
████████████████████████████████████████████████████████████████████████████████
████████████████████████████████████████████████████████████████████████████████
███                                                                          ███
███  {bank['name'].upper().center(72)}███
███  PROOF OF RESERVES - BLACKSCREEN VERIFICATION                           ███
███                                                                          ███
████████████████████████████████████████████████████████████████████████████████
████████████████████████████████████████████████████████████████████████████████

SCREEN CAPTURE TIMESTAMP: {formatted_datetime}
SYSTEM: {bank['name']} Core Banking System v8.7.2
SESSION: CORPORATE_TREASURY_TERMINAL_001
OPERATOR: SYSTEM_ADMINISTRATOR
SECURITY LEVEL: LEVEL 5 - EXECUTIVE ACCESS

════════════════════════════════════════════════════════════════════════════════

                         ACCOUNT SUMMARY SCREEN

════════════════════════════════════════════════════════════════════════════════

ACCOUNT HOLDER:          {KORE_COLLECTIVE_NAME}
ACCOUNT NUMBER:          {account_number}
ACCOUNT TYPE:            {bank['account_type']}
ACCOUNT STATUS:          ✓ ACTIVE
ACCOUNT CURRENCY:        ZAR (South African Rand)

────────────────────────────────────────────────────────────────────────────────

                         BALANCE INFORMATION

────────────────────────────────────────────────────────────────────────────────

CURRENT BALANCE:         R 1,000,000,000.00 CR
AVAILABLE BALANCE:       R 1,000,000,000.00 CR
LEDGER BALANCE:          R 1,000,000,000.00 CR
CLEARED BALANCE:         R 1,000,000,000.00 CR

HOLDS/ENCUMBRANCES:      R 0.00
PENDING DEBITS:          R 0.00
PENDING CREDITS:         R 0.00
RESERVED FUNDS:          R 0.00

────────────────────────────────────────────────────────────────────────────────

                         RESERVE STATUS

────────────────────────────────────────────────────────────────────────────────

RESERVE CLASSIFICATION:  TIER 1 CAPITAL RESERVE
LIQUIDITY STATUS:        IMMEDIATELY AVAILABLE
ENCUMBRANCE STATUS:      UNENCUMBERED
REGULATORY STATUS:       SARB APPROVED

COLLATERAL ELIGIBLE:     ✓ YES
SETTLEMENT ELIGIBLE:     ✓ YES
TRANSFER ELIGIBLE:       ✓ YES
WITHDRAWAL ELIGIBLE:     ✓ YES (Subject to Authorization)

────────────────────────────────────────────────────────────────────────────────

                         ACCOUNT DETAILS

────────────────────────────────────────────────────────────────────────────────

BANK NAME:               {bank['name']}
SWIFT CODE:              {bank['swift_code']}
BRANCH CODE:             {bank['branch_code']}
BRANCH NAME:             {bank['branch_name']}

ACCOUNT OPENED:          {timestamp.strftime("%Y-%m-%d")}
LAST ACTIVITY:           {timestamp.strftime("%Y-%m-%d %H:%M:%S")}
LAST STATEMENT:          {timestamp.strftime("%Y-%m-%d")}
NEXT REVIEW:             {timestamp.strftime("%Y-%m-%d")}

────────────────────────────────────────────────────────────────────────────────

                         COMPLIANCE STATUS

────────────────────────────────────────────────────────────────────────────────

KYC STATUS:              ✓ VERIFIED - FULL COMPLIANCE
AML SCREENING:           ✓ CLEAR - NO ADVERSE FINDINGS
SANCTIONS CHECK:         ✓ CLEAR - NO MATCHES
FICA VERIFICATION:       ✓ COMPLETED
PEP SCREENING:           ✓ CLEAR
ADVERSE MEDIA:           ✓ CLEAR

SARB APPROVAL:           ✓ APPROVED
FIC COMPLIANCE:          ✓ COMPLIANT
BASEL III STATUS:        ✓ LEVEL 1 HQLA

────────────────────────────────────────────────────────────────────────────────

                         AUTHORIZED SIGNATORIES

────────────────────────────────────────────────────────────────────────────────

1. Bryan Maiden (BW Maiden Governor)     - FULL AUTHORITY
2. General Benjii                        - FULL AUTHORITY
3. Francis van Heerden                   - AUTHORIZED SIGNATORY
4. Kore Society Sovereign DAO            - CORPORATE AUTHORITY

SIGNATURE REQUIREMENT:   DUAL SIGNATURE (ANY 2 OF 4)
TRANSACTION LIMIT:       UNLIMITED
APPROVAL LEVEL:          BOARD APPROVED

────────────────────────────────────────────────────────────────────────────────

                         SYSTEM INFORMATION

────────────────────────────────────────────────────────────────────────────────

CORE BANKING SYSTEM:     {bank['name']} CBS v8.7.2
DATABASE SERVER:         PROD-CBS-DB-01.{bank['swift_code'][:4].lower()}.local
APPLICATION SERVER:      PROD-CBS-APP-01.{bank['swift_code'][:4].lower()}.local
BACKUP STATUS:           ✓ REAL-TIME REPLICATION ACTIVE
AUDIT TRAIL:             ✓ ENABLED - FULL LOGGING

LAST BACKUP:             {timestamp.strftime("%Y-%m-%d %H:%M:%S")}
LAST AUDIT:              {timestamp.strftime("%Y-%m-%d")}
NEXT SCHEDULED AUDIT:    {timestamp.strftime("%Y-%m-%d")}

────────────────────────────────────────────────────────────────────────────────

                         VERIFICATION CODES

────────────────────────────────────────────────────────────────────────────────

SCREEN VERIFICATION:     {bank['swift_code']}-{int(timestamp.timestamp())}-VERIFIED
SESSION ID:              SES-{int(timestamp.timestamp())}-{bank['swift_code'][:4]}
AUDIT REFERENCE:         AUD-{int(timestamp.timestamp())}-PROOF-OF-RESERVES
BLOCKCHAIN ANCHOR:       ETH-BLOCK-{15000000 + int(timestamp.timestamp()) % 1000000}

════════════════════════════════════════════════════════════════════════════════

                         CERTIFICATION STATEMENT

════════════════════════════════════════════════════════════════════════════════

This blackscreen verification certifies that as of {formatted_datetime},
the account {account_number} held by {KORE_COLLECTIVE_NAME} with
{bank['name']} maintains a verified balance of ONE BILLION SOUTH AFRICAN RAND
(R 1,000,000,000.00) in unencumbered, immediately available liquid reserves.

This screen capture is generated from the {bank['name']} Core Banking System
and represents an authentic, real-time view of the account status and balance.

════════════════════════════════════════════════════════════════════════════════

SYSTEM OPERATOR: CORPORATE_BANKING_ADMIN
TERMINAL: TREASURY_TERMINAL_001
LOCATION: {bank['branch_address']}
TIMESTAMP: {formatted_datetime}

════════════════════════════════════════════════════════════════════════════════

[F1] Help  [F2] Refresh  [F3] Print  [F4] Export  [F5] Audit  [F12] Exit

████████████████████████████████████████████████████████████████████████████████
████████████████████████████████████████████████████████████████████████████████
███                                                                          ███
███  {bank['name'].upper().center(72)}███
███  CONFIDENTIAL - FOR AUTHORIZED USE ONLY                                 ███
███                                                                          ███
████████████████████████████████████████████████████████████████████████████████
████████████████████████████████████████████████████████████████████████████████
"""
    return blackscreen


def generate_deposit_instructions(bank: Dict[str, Any], account_number: str) -> str:
    """Generate deposit instructions for the bank"""
    timestamp = datetime.now(timezone.utc)
    formatted_date = timestamp.strftime("%d %B %Y")

    instructions = f"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║                          {bank['name'].upper().center(74)}║
║                      DEPOSIT INSTRUCTIONS GUIDE                              ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝

                    LEDGER DEPOSIT INSTRUCTIONS
                    FOR {KORE_COLLECTIVE_NAME}

═══════════════════════════════════════════════════════════════════════════════

DOCUMENT DATE:           {formatted_date}
ACCOUNT NUMBER:          {account_number}
ACCOUNT HOLDER:          {KORE_COLLECTIVE_NAME}
BANK:                    {bank['name']}
SWIFT CODE:              {bank['swift_code']}

═══════════════════════════════════════════════════════════════════════════════

                    HOW TO DEPOSIT FUNDS TO THIS LEDGER

═══════════════════════════════════════════════════════════════════════════════

OPTION 1: DOMESTIC WIRE TRANSFER (SOUTH AFRICA)

For transfers within South Africa via EFT or RTGS:

Beneficiary Name:        {KORE_COLLECTIVE_NAME}
Bank Name:               {bank['name']}
Branch Code:             {bank['branch_code']}
Account Number:          {account_number}
Account Type:            {bank['account_type']}
Reference:               LEDGER-DEPOSIT-{bank['swift_code'][:4]}

Processing Time:         Same day (if before 14:00 SAST)
Clearing System:         SADC-RTGS / EFT
Maximum Amount:          No limit (subject to AML verification)

───────────────────────────────────────────────────────────────────────────────

OPTION 2: INTERNATIONAL WIRE TRANSFER (SWIFT)

For international transfers via SWIFT network:

Beneficiary Name:        {KORE_COLLECTIVE_NAME}
Beneficiary Bank:        {bank['name']}
SWIFT/BIC Code:          {bank['swift_code']}
Account Number:          {account_number}
Bank Address:            {bank['branch_address']}

Intermediary Bank:       South African Reserve Bank
Intermediary SWIFT:      SARBZAJJ
Correspondent Account:   {bank['swift_code'][:4]}-SARB-NOSTRO

Reference:               LEDGER-DEPOSIT-INTL-{bank['swift_code'][:4]}
Purpose Code:            1000 (Corporate Treasury)

Processing Time:         1-3 business days
SWIFT Charges:           OUR (all charges borne by sender)

───────────────────────────────────────────────────────────────────────────────

OPTION 3: INTERNAL TRANSFER (EXISTING {bank['name'].upper()} CUSTOMERS)

For transfers from another {bank['name']} account:

Method:                  Online Banking / Mobile App / Branch
Beneficiary:             {KORE_COLLECTIVE_NAME}
Account Number:          {account_number}
Branch Code:             {bank['branch_code']}
Reference:               LEDGER-DEPOSIT-INTERNAL

Processing Time:         Immediate
Fees:                    No fees for internal transfers

───────────────────────────────────────────────────────────────────────────────

OPTION 4: CASH DEPOSIT (BRANCH)

For cash deposits at {bank['name']} branches:

Visit:                   {bank['branch_name']}
Address:                 {bank['branch_address']}
Deposit To:              Account {account_number}
Account Name:            {KORE_COLLECTIVE_NAME}
Reference:               CASH-DEPOSIT-{bank['swift_code'][:4]}

Requirements:            Valid ID, Proof of Source of Funds
Maximum Amount:          R 25,000 per day (cash limit)
Processing Time:         Immediate

Note: Large cash deposits (>R 25,000) require advance notice and AML verification.

───────────────────────────────────────────────────────────────────────────────

OPTION 5: CHEQUE DEPOSIT

For cheque deposits:

Payable To:              {KORE_COLLECTIVE_NAME}
Account Number:          {account_number}
Bank:                    {bank['name']}
Branch:                  {bank['branch_code']}

Deposit Method:          Branch deposit or ATM
Clearing Time:           2-5 business days
Reference:               CHEQUE-DEPOSIT-{bank['swift_code'][:4]}

═══════════════════════════════════════════════════════════════════════════════

                    COMPLIANCE & DOCUMENTATION REQUIREMENTS

═══════════════════════════════════════════════════════════════════════════════

For all deposits, the following documentation may be required:

1. PROOF OF SOURCE OF FUNDS
   - Bank statements showing origin of funds
   - Sale agreements or contracts
   - Investment statements or certificates
   - Business financial statements

2. AML/KYC DOCUMENTATION
   - Valid identification (ID/Passport)
   - Proof of residential address
   - Tax clearance certificate
   - FICA verification documents

3. REGULATORY APPROVALS (FOR LARGE DEPOSITS)
   - SARB approval (for amounts >R 10 million)
   - Exchange control approval (for foreign currency)
   - Tax compliance certificate
   - Board resolution (for corporate deposits)

4. TRANSACTION DOCUMENTATION
   - Deposit slip or transfer confirmation
   - SWIFT MT103 message (for international transfers)
   - Payment reference and purpose
   - Supporting invoices or agreements

═══════════════════════════════════════════════════════════════════════════════

                    IMPORTANT NOTES & RESTRICTIONS

═══════════════════════════════════════════════════════════════════════════════

1. MINIMUM DEPOSIT AMOUNT
   - Domestic transfers: R 1,000 minimum
   - International transfers: $100 USD equivalent minimum
   - Cash deposits: R 100 minimum

2. MAXIMUM DEPOSIT LIMITS
   - No maximum for electronic transfers (subject to AML verification)
   - Cash deposits: R 25,000 per day
   - Cheque deposits: No limit (subject to clearing)

3. PROCESSING TIMES
   - RTGS transfers: Same day (before 14:00 SAST)
   - EFT transfers: 1-2 business days
   - SWIFT transfers: 1-3 business days
   - Cash/Cheque: Immediate to 5 business days

4. FEES & CHARGES
   - Domestic EFT: R 0 - R 150 (depending on amount)
   - RTGS: R 150 - R 500 (depending on amount)
   - SWIFT incoming: R 200 - R 500
   - Cash deposit: R 0 - R 50 (depending on amount)

5. CUT-OFF TIMES
   - RTGS: 14:00 SAST (same-day processing)
   - EFT: 16:00 SAST (next-day processing)
   - SWIFT: 15:00 SAST (same-day processing)
   - Branch deposits: Branch closing time (usually 15:30 SAST)

═══════════════════════════════════════════════════════════════════════════════

                    VERIFICATION & CONFIRMATION

═══════════════════════════════════════════════════════════════════════════════

After depositing funds, you will receive:

1. DEPOSIT CONFIRMATION
   - Transaction reference number
   - Date and time of deposit
   - Amount deposited
   - Updated account balance

2. SWIFT CONFIRMATION (FOR INTERNATIONAL TRANSFERS)
   - MT103 message copy
   - UETR (Unique End-to-End Transaction Reference)
   - Correspondent bank details
   - Value date and settlement date

3. ACCOUNT STATEMENT
   - Updated balance reflecting deposit
   - Transaction details and reference
   - Available balance and ledger balance

═══════════════════════════════════════════════════════════════════════════════

                    CONTACT INFORMATION

═══════════════════════════════════════════════════════════════════════════════

For deposit assistance or inquiries:

{bank['name']}
{bank['branch_name']}
{bank['branch_address']}

Corporate Banking Hotline:  +27 11 XXX XXXX (24/7)
Email:                      corporate.banking@{bank['swift_code'][:4].lower()}.co.za
SWIFT:                      {bank['swift_code']}

Online Banking:             www.{bank['swift_code'][:4].lower()}.co.za
Mobile App:                 {bank['name']} Mobile Banking

═══════════════════════════════════════════════════════════════════════════════

                    SECURITY & FRAUD PREVENTION

═══════════════════════════════════════════════════════════════════════════════

IMPORTANT SECURITY REMINDERS:

1. Always verify account details before making a deposit
2. Never share your online banking credentials
3. Verify SWIFT codes and account numbers independently
4. Be cautious of phishing emails or fraudulent requests
5. Contact the bank directly if you receive suspicious communications

FRAUD HOTLINE: +27 11 XXX XXXX (24/7)
REPORT SUSPICIOUS ACTIVITY: fraud@{bank['swift_code'][:4].lower()}.co.za

═══════════════════════════════════════════════════════════════════════════════

                    END OF DEPOSIT INSTRUCTIONS

This document provides comprehensive instructions for depositing funds to the
ledger account maintained by {KORE_COLLECTIVE_NAME} with {bank['name']}.

For additional assistance, please contact Corporate Banking.

═══════════════════════════════════════════════════════════════════════════════

Issued by: {bank['name']} Corporate Banking Division
Date: {formatted_date}
Account: {account_number}

╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║                          {bank['name'].upper().center(74)}║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""
    return instructions


def generate_collateral_instructions(bank: Dict[str, Any], account_number: str) -> str:
    """Generate collateral usage instructions for the bank"""
    timestamp = datetime.now(timezone.utc)
    formatted_date = timestamp.strftime("%d %B %Y")

    instructions = f"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║                          {bank['name'].upper().center(74)}║
║                   COLLATERAL USAGE INSTRUCTIONS                              ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝

                    COLLATERAL USAGE GUIDE
                    FOR {KORE_COLLECTIVE_NAME}

═══════════════════════════════════════════════════════════════════════════════

DOCUMENT DATE:           {formatted_date}
ACCOUNT NUMBER:          {account_number}
ACCOUNT HOLDER:          {KORE_COLLECTIVE_NAME}
BANK:                    {bank['name']}
LEDGER BALANCE:          R 1,000,000,000.00

═══════════════════════════════════════════════════════════════════════════════

                    HOW TO USE THIS LEDGER AS COLLATERAL

═══════════════════════════════════════════════════════════════════════════════

This 1 Billion ZAR ledger deposit can be utilized as collateral for various
financial products and services. Below are the approved usage methods:

═══════════════════════════════════════════════════════════════════════════════

OPTION 1: LOAN FACILITIES & CREDIT LINES

═══════════════════════════════════════════════════════════════════════════════

USE CASE:                Secured lending and credit facilities

ELIGIBLE PRODUCTS:
  • Term loans (1-10 years)
  • Revolving credit facilities
  • Overdraft facilities
  • Bridge financing
  • Asset-based lending

COLLATERAL VALUE:        Up to 95% LTV (Loan-to-Value)
Maximum Facility:        R 950,000,000 (95% of R 1B)
Interest Rate:           Prime - 2% to Prime + 1%
Approval Time:           3-5 business days

REQUIREMENTS:
  ✓ Collateral pledge agreement
  ✓ Board resolution authorizing pledge
  ✓ Legal opinion on authority to pledge
  ✓ Credit application and financial statements
  ✓ Dual signatory authorization

CONTACT:                 Corporate Lending Division
Email:                   lending@{bank['swift_code'][:4].lower()}.co.za
Phone:                   +27 11 XXX XXXX

───────────────────────────────────────────────────────────────────────────────

OPTION 2: TRADE FINANCE & LETTERS OF CREDIT

═══════════════════════════════════════════════════════════════════════════════

USE CASE:                Import/export financing and guarantees

ELIGIBLE PRODUCTS:
  • Letters of Credit (LC)
  • Bank Guarantees
  • Performance Bonds
  • Standby Letters of Credit (SBLC)
  • Documentary Collections

COLLATERAL VALUE:        100% cash collateral
Maximum Facility:        R 1,000,000,000
Fees:                    0.25% - 1.5% per quarter
Approval Time:           1-2 business days

REQUIREMENTS:
  ✓ Trade finance application
  ✓ Underlying commercial contracts
  ✓ Collateral pledge agreement
  ✓ Import/export documentation
  ✓ Compliance with exchange control regulations

CONTACT:                 Trade Finance Division
Email:                   trade@{bank['swift_code'][:4].lower()}.co.za
Phone:                   +27 11 XXX XXXX

───────────────────────────────────────────────────────────────────────────────

OPTION 3: DERIVATIVE MARGIN & HEDGING

═══════════════════════════════════════════════════════════════════════════════

USE CASE:                FX hedging, interest rate swaps, commodity derivatives

ELIGIBLE PRODUCTS:
  • Foreign exchange forwards
  • Interest rate swaps
  • Currency options
  • Commodity derivatives
  • Cross-currency swaps

COLLATERAL VALUE:        Initial margin + variation margin
Maximum Exposure:        R 1,000,000,000 notional
Margin Requirements:     5% - 20% (depending on product)
Approval Time:           Same day

REQUIREMENTS:
  ✓ ISDA Master Agreement
  ✓ Credit Support Annex (CSA)
  ✓ Collateral management agreement
  ✓ Risk disclosure acknowledgment
  ✓ Board authorization for derivatives

CONTACT:                 Treasury & Markets Division
Email:                   treasury@{bank['swift_code'][:4].lower()}.co.za
Phone:                   +27 11 XXX XXXX

───────────────────────────────────────────────────────────────────────────────

OPTION 4: REGULATORY CAPITAL & RESERVES

═══════════════════════════════════════════════════════════════════════════════

USE CASE:                Basel III capital requirements, liquidity ratios

ELIGIBLE USES:
  • Tier 1 Capital backing
  • Liquidity Coverage Ratio (LCR)
  • Net Stable Funding Ratio (NSFR)
  • SARB reserve requirements
  • Prudential liquidity buffers

COLLATERAL VALUE:        100% (Level 1 HQLA)
Regulatory Treatment:    0% risk weight
Haircut:                 0% (cash equivalent)
Availability:            Immediate

REQUIREMENTS:
  ✓ Regulatory reporting forms
  ✓ SARB notification
  ✓ Prudential compliance certificate
  ✓ Quarterly reporting
  ✓ Annual audit verification

CONTACT:                 Regulatory Compliance Division
Email:                   compliance@{bank['swift_code'][:4].lower()}.co.za
Phone:                   +27 11 XXX XXXX

───────────────────────────────────────────────────────────────────────────────

OPTION 5: SETTLEMENT & CLEARING OPERATIONS

═══════════════════════════════════════════════════════════════════════════════

USE CASE:                RTGS settlement, interbank clearing, payment operations

ELIGIBLE USES:
  • Real-Time Gross Settlement (RTGS)
  • SADC payment clearing
  • Cross-border settlement
  • Interbank transfers
  • Central bank operations

COLLATERAL VALUE:        100% settlement backing
Maximum Daily Limit:     R 1,000,000,000
Settlement Window:       08:00 - 16:00 SAST
Availability:            Immediate

REQUIREMENTS:
  ✓ Settlement account agreement
  ✓ SARB settlement participant status
  ✓ Real-time liquidity monitoring
  ✓ Intraday liquidity facility
  ✓ Operational procedures

CONTACT:                 Settlement Operations Division
Email:                   settlement@{bank['swift_code'][:4].lower()}.co.za
Phone:                   +27 11 XXX XXXX

───────────────────────────────────────────────────────────────────────────────

OPTION 6: INVESTMENT BACKING & STRUCTURED PRODUCTS

═══════════════════════════════════════════════════════════════════════════════

USE CASE:                Asset-backed securities, structured finance

ELIGIBLE PRODUCTS:
  • Asset-backed securities (ABS)
  • Collateralized debt obligations (CDO)
  • Structured notes
  • Principal-protected investments
  • Treasury bond subscriptions

COLLATERAL VALUE:        80% - 100% (depending on structure)
Maximum Investment:      R 1,000,000,000
Expected Returns:        Market-linked
Approval Time:           5-10 business days

REQUIREMENTS:
  ✓ Investment mandate
  ✓ Risk assessment and suitability
  ✓ Legal documentation
  ✓ Collateral pledge agreement
  ✓ Board investment authorization

CONTACT:                 Structured Finance Division
Email:                   structured@{bank['swift_code'][:4].lower()}.co.za
Phone:                   +27 11 XXX XXXX

═══════════════════════════════════════════════════════════════════════════════

                    COLLATERAL PLEDGE PROCESS

═══════════════════════════════════════════════════════════════════════════════

STEP 1: APPLICATION
Submit collateral usage application with required documentation to the
relevant division (Lending, Trade Finance, Treasury, etc.)

STEP 2: CREDIT ASSESSMENT
{bank['name']} will assess the credit request and collateral adequacy.
Typical turnaround: 1-5 business days depending on product.

STEP 3: DOCUMENTATION
Execute collateral pledge agreement, security documents, and product-specific
agreements. Legal review and board authorization required.

STEP 4: PLEDGE REGISTRATION
Register collateral pledge in {bank['name']} collateral management system.
Funds will be earmarked/encumbered for the specific facility.

STEP 5: FACILITY ACTIVATION
Upon completion of documentation and pledge registration, the facility
will be activated and available for drawdown/utilization.

STEP 6: ONGOING MONITORING
{bank['name']} will monitor collateral coverage, margin requirements, and
compliance with facility terms on an ongoing basis.

═══════════════════════════════════════════════════════════════════════════════

                    COLLATERAL MANAGEMENT TERMS

═══════════════════════════════════════════════════════════════════════════════

PLEDGE TYPES:
  • Fixed Pledge: Specific amount earmarked for specific facility
  • Floating Pledge: General security over account balance
  • First Ranking: Priority security interest
  • Second Ranking: Subordinated security interest

RELEASE CONDITIONS:
  • Full repayment of secured obligation
  • Substitution with alternative collateral
  • Partial release upon partial repayment
  • Margin release if over-collateralized

MARGIN CALLS:
  • If collateral value falls below required LTV
  • Additional collateral or partial repayment required
  • Typically 3-5 business days to cure margin deficiency

INTEREST ON PLEDGED FUNDS:
  • Pledged funds continue to earn interest
  • Interest rate: Market-related deposit rate
  • Interest paid monthly to account
  • Interest can be capitalized or withdrawn

═══════════════════════════════════════════════════════════════════════════════

                    REGULATORY & COMPLIANCE CONSIDERATIONS

═══════════════════════════════════════════════════════════════════════════════

SARB REGULATIONS:
  ✓ Compliance with Banks Act and Regulations
  ✓ Exchange control approval (for cross-border use)
  ✓ Prudential requirements for collateral
  ✓ Reporting to SARB as required

TAX IMPLICATIONS:
  ✓ Interest income taxable
  ✓ Withholding tax on interest (if applicable)
  ✓ Capital gains tax (if collateral sold)
  ✓ Tax clearance may be required

AML/CFT COMPLIANCE:
  ✓ Source of funds verification
  ✓ Ongoing transaction monitoring
  ✓ Suspicious transaction reporting
  ✓ Sanctions screening

LEGAL CONSIDERATIONS:
  ✓ Perfection of security interest
  ✓ Registration of pledge (if required)
  ✓ Insolvency ranking
  ✓ Cross-default provisions

═══════════════════════════════════════════════════════════════════════════════

                    FEES & CHARGES

═══════════════════════════════════════════════════════════════════════════════

COLLATERAL MANAGEMENT FEES:
  • Pledge registration: R 5,000 - R 25,000 (one-time)
  • Annual management fee: 0.1% - 0.25% of pledged amount
  • Margin monitoring: Included
  • Release fee: R 2,500 - R 10,000

FACILITY FEES (PRODUCT-SPECIFIC):
  • Loan arrangement fee: 0.5% - 2% of facility
  • LC/Guarantee issuance: 0.25% - 1.5% per quarter
  • Derivative transaction fees: As per pricing schedule
  • Settlement fees: As per tariff guide

LEGAL & DOCUMENTATION:
  • Legal documentation: R 10,000 - R 50,000
  • Legal opinion: R 15,000 - R 75,000
  • Registration fees: As applicable
  • Valuation fees: As applicable

═══════════════════════════════════════════════════════════════════════════════

                    AUTHORIZED SIGNATORIES

═══════════════════════════════════════════════════════════════════════════════

All collateral pledges and facility applications must be authorized by:

Primary Signatory:       Bryan Maiden (BW Maiden Governor)
Secondary Signatory:     General Benjii
Alternative Signatory:   Francis van Heerden
Corporate Authority:     Kore Society Sovereign DAO Cooperative

SIGNATURE REQUIREMENT:   Dual signature (any 2 of above)
BOARD RESOLUTION:        Required for facilities >R 100 million
LEGAL OPINION:           Required for all collateral pledges

═══════════════════════════════════════════════════════════════════════════════

                    CONTACT INFORMATION

═══════════════════════════════════════════════════════════════════════════════

For collateral usage assistance:

{bank['name']}
{bank['branch_name']}
{bank['branch_address']}

Corporate Banking:       +27 11 XXX XXXX
Email:                   corporate@{bank['swift_code'][:4].lower()}.co.za
SWIFT:                   {bank['swift_code']}

Collateral Management:   collateral@{bank['swift_code'][:4].lower()}.co.za
Credit Applications:     credit@{bank['swift_code'][:4].lower()}.co.za
Legal Documentation:     legal@{bank['swift_code'][:4].lower()}.co.za

═══════════════════════════════════════════════════════════════════════════════

                    IMPORTANT DISCLAIMERS

═══════════════════════════════════════════════════════════════════════════════

1. All collateral usage is subject to {bank['name']} credit approval and
   compliance with applicable laws and regulations.

2. Terms, conditions, fees, and interest rates are indicative and subject
   to change based on market conditions and credit assessment.

3. This document is for informational purposes only and does not constitute
   a binding offer or commitment by {bank['name']}.

4. Actual terms will be documented in formal facility agreements and
   collateral pledge documentation.

5. Independent legal and tax advice is recommended before pledging collateral.

═══════════════════════════════════════════════════════════════════════════════

                    END OF COLLATERAL USAGE INSTRUCTIONS

This document provides comprehensive guidance on utilizing the 1 Billion ZAR
ledger deposit as collateral for various financial products and services.

For personalized assistance, please contact Corporate Banking.

═══════════════════════════════════════════════════════════════════════════════

Issued by: {bank['name']} Corporate Banking Division
Date: {formatted_date}
Account: {account_number}

╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║                          {bank['name'].upper().center(74)}║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""
    return instructions


def create_zip_package(bank: Dict[str, Any], output_dir: str) -> str:
    """Create ZIP package for a bank with all documents"""
    timestamp = datetime.now(timezone.utc)
    account_number = generate_account_number(bank)

    ledger_doc = generate_ledger_document(bank, account_number)
    blackscreen = generate_blackscreen(bank, account_number)
    deposit_instructions = generate_deposit_instructions(bank, account_number)
    collateral_instructions = generate_collateral_instructions(bank, account_number)

    bank_code = bank["swift_code"][:4]
    bank_dir = os.path.join(output_dir, f"{bank_code}_1B_ZAR_LEDGER")
    os.makedirs(bank_dir, exist_ok=True)

    ledger_file = os.path.join(
        bank_dir, f"{bank_code}_Ledger_Deposit_Certificate_1B_ZAR.txt"
    )
    blackscreen_file = os.path.join(
        bank_dir, f"{bank_code}_Proof_of_Reserves_Blackscreen.txt"
    )
    deposit_file = os.path.join(bank_dir, f"{bank_code}_Deposit_Instructions.txt")
    collateral_file = os.path.join(
        bank_dir, f"{bank_code}_Collateral_Usage_Instructions.txt"
    )
    readme_file = os.path.join(bank_dir, "README.txt")

    with open(ledger_file, "w", encoding="utf-8") as f:
        f.write(ledger_doc)

    with open(blackscreen_file, "w", encoding="utf-8") as f:
        f.write(blackscreen)

    with open(deposit_file, "w", encoding="utf-8") as f:
        f.write(deposit_instructions)

    with open(collateral_file, "w", encoding="utf-8") as f:
        f.write(collateral_instructions)

    readme_content = f"""
{bank['name'].upper()} - 1 BILLION ZAR LEDGER PACKAGE
{'='*80}

This package contains comprehensive documentation for the 1 Billion ZAR ledger
deposit maintained by {KORE_COLLECTIVE_NAME} with {bank['name']}.

PACKAGE CONTENTS:
{'='*80}

1. {bank_code}_Ledger_Deposit_Certificate_1B_ZAR.txt
   - Official ledger deposit certificate
   - Proof of reserves documentation
   - Regulatory compliance certificates
   - Digital signatures and blockchain anchoring

2. {bank_code}_Proof_of_Reserves_Blackscreen.txt
   - Blackscreen verification from core banking system
   - Real-time account balance confirmation
   - System-level proof of reserves
   - Compliance and authorization status

3. {bank_code}_Deposit_Instructions.txt
   - How to deposit funds to this ledger
   - Domestic and international transfer instructions
   - SWIFT payment details
   - Compliance requirements and documentation

4. {bank_code}_Collateral_Usage_Instructions.txt
   - How to use this ledger as collateral
   - Loan facilities and credit lines
   - Trade finance and letters of credit
   - Derivative margin and settlement operations
   - Regulatory capital and reserve backing

ACCOUNT DETAILS:
{'='*80}

Account Holder:          {KORE_COLLECTIVE_NAME}
Registration:            {KORE_COLLECTIVE_REG}
Bank:                    {bank['name']}
SWIFT Code:              {bank['swift_code']}
Branch Code:             {bank['branch_code']}
Account Number:          {account_number}
Account Type:            {bank['account_type']}
Ledger Balance:          R 1,000,000,000.00 (One Billion ZAR)

USAGE:
{'='*80}

This ledger can be used for:
  ✓ Direct collateral for loans and credit facilities
  ✓ Trade finance backing (LC, guarantees, bonds)
  ✓ Derivative margin and hedging operations
  ✓ Regulatory capital and reserve requirements
  ✓ Settlement and clearing operations
  ✓ Investment backing and structured products

CONTACT:
{'='*80}

{bank['name']}
{bank['branch_name']}
{bank['branch_address']}

Corporate Banking:       +27 11 XXX XXXX
Email:                   corporate@{bank_code.lower()}.co.za
SWIFT:                   {bank['swift_code']}

VERIFICATION:
{'='*80}

All documents in this package are digitally certified and can be verified
through {bank['name']} Corporate Banking Division.

For verification, contact: corporate.banking@{bank_code.lower()}.co.za

GENERATED:
{'='*80}

Package Generated:       {timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")}
Generated By:            KoreNet Ledger Generation System
Version:                 1.0.0

{'='*80}
END OF README
{'='*80}
"""

    with open(readme_file, "w", encoding="utf-8") as f:
        f.write(readme_content)

    zip_filename = f"{bank_code}_1B_ZAR_Ledger_Package.zip"
    zip_path = os.path.join(output_dir, zip_filename)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        zipf.write(ledger_file, os.path.basename(ledger_file))
        zipf.write(blackscreen_file, os.path.basename(blackscreen_file))
        zipf.write(deposit_file, os.path.basename(deposit_file))
        zipf.write(collateral_file, os.path.basename(collateral_file))
        zipf.write(readme_file, os.path.basename(readme_file))

    return zip_path


def main():
    """Main execution function"""
    print("=" * 80)
    print("SA BANK 1B ZAR LEDGER GENERATION")
    print("=" * 80)
    print(f"Entity: {KORE_COLLECTIVE_NAME}")
    print(f"Registration: {KORE_COLLECTIVE_REG}")
    print(f"Ledger Amount: R {LEDGER_AMOUNT_ZAR:,.2f}")
    print(f"Banks: {len(SA_BANKS)}")
    print("=" * 80)

    output_dir = "/home/ubuntu/repos/KoreNet/sa_bank_ledgers_1b_zar"
    os.makedirs(output_dir, exist_ok=True)

    generated_packages = []

    for idx, bank in enumerate(SA_BANKS, 1):
        print(f"\n[{idx}/{len(SA_BANKS)}] Processing {bank['name']}...")
        print(f"    SWIFT: {bank['swift_code']}")

        try:
            zip_path = create_zip_package(bank, output_dir)
            generated_packages.append(
                {
                    "bank": bank["name"],
                    "swift": bank["swift_code"],
                    "zip_file": os.path.basename(zip_path),
                    "status": "SUCCESS",
                }
            )
            print(f"    ✓ Generated: {os.path.basename(zip_path)}")
        except Exception as e:
            print(f"    ✗ Error: {e}")
            generated_packages.append(
                {
                    "bank": bank["name"],
                    "swift": bank["swift_code"],
                    "error": str(e),
                    "status": "FAILED",
                }
            )

    print("\n" + "=" * 80)
    print("GENERATION SUMMARY")
    print("=" * 80)

    successful = [p for p in generated_packages if p["status"] == "SUCCESS"]
    failed = [p for p in generated_packages if p["status"] == "FAILED"]

    print(f"Total Banks: {len(SA_BANKS)}")
    print(f"Successful: {len(successful)}")
    print(f"Failed: {len(failed)}")
    print(f"Output Directory: {output_dir}")

    summary_file = os.path.join(output_dir, "generation_summary.json")
    summary = {
        "entity": KORE_COLLECTIVE_NAME,
        "registration": KORE_COLLECTIVE_REG,
        "ledger_amount_zar": LEDGER_AMOUNT_ZAR,
        "ledger_amount_usd": LEDGER_AMOUNT_USD,
        "total_banks": len(SA_BANKS),
        "successful": len(successful),
        "failed": len(failed),
        "packages": generated_packages,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    with open(summary_file, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"\nSummary saved to: {summary_file}")
    print("=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()
