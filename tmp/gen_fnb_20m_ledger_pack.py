import datetime
import hashlib
import json
import os
import shutil
import uuid

ts = datetime.datetime.now(datetime.timezone.utc)
datestr = ts.strftime("%d %B %Y").lstrip("0")
timestr = ts.strftime("%H:%M:%S UTC")
uetr = str(uuid.uuid4())
kore_id = "KORE-LEDGER-DEP-FNB-%s-%s" % (
    ts.strftime("%Y%m%d"),
    uuid.uuid4().hex[:8].upper(),
)
cert_no = "KORE-LEDGER-FNB-63084167189"
idemp = str(uuid.uuid4())
acct_sha = hashlib.sha256(b"63084167189").hexdigest()

base = r"FNB_KORENET_BRANDED\slips_and_ledgers\FNB_20M_ZAR_LEDGER"
os.makedirs(base, exist_ok=True)

BAR = "=" * 79
DASH = "-" * 79
BOX = "╔" + "═" * 78 + "╗"
BOXB = "╚" + "═" * 78 + "╝"


def box_line(t=""):
    return "║" + t.center(78) + "║"


cert = f"""{BOX}
{box_line()}
{box_line("FIRST NATIONAL BANK")}
{box_line("A division of FirstRand Bank Limited")}
{box_line()}
{BOXB}

                        LEDGER DEPOSIT CERTIFICATE

{BAR}

DOCUMENT TYPE:           Ledger Deposit Certificate
CERTIFICATE NUMBER:      {cert_no}
KORE ID:                 {kore_id}
UETR:                    {uetr}
ISSUE DATE:              {datestr}
ISSUE TIME:              {timestr}
VALIDITY:                Perpetual (No Expiry)

{BAR}

                            DEPOSITOR INFORMATION

Ordering Entity:         Kore Collective Pty Ltd
Registration Number:     2020/118214/07
KoreID (Entity):         KORE-ENT-058F062B-0E5A
Jurisdiction:            Republic of South Africa
Regulatory Status:       SARB Approved, FIC Compliant

{BAR}

                    DESTINATION ACCOUNT (CREDIT SIDE)

Bank Name:               First National Bank (FNB)
Bank Registration:       1929/001225/06
SWIFT/BIC Code:          FIRNZAJJ
Branch Code:             251505
Branch Name:             Pine Crest

Account Number:          63084167189  (ends 7189)
Account Type:            GOLD BUSINESS ACCOUNT
Account Holder:          Pro Hamms (Pty) Ltd
Registration Number:     2018/556889/07
Account Status:          ACTIVE (FNB confirmation letter 2026-11-04)
Beneficiary ID:          BEN-FNB-63084167189
Vault Pairing:           FNB-ZAR-VAULT-PRO-HAMMS-630841
Account SHA-256:         {acct_sha}

Onboarding Evidence:     FNB Account Confirmation Letter (electronic stamp),
                         verification reference VODSBSVBKP6Q, dated 2026-11-04,
                         verifiable for 3 months via FNB.co.za / FNB App.
                         Source: 15.79448563.090226e809f065c7.pdf (attached).

{BAR}

                      SOURCE ACCOUNT (DEBIT SIDE)

Bank Name:               First National Bank (FNB)
Account:                 FNB Treasury Account (Sovereign Treasury)
Account Number:          62890547123
Treasury Account ID:     SOV-FIRNZAJJ-62890547123
Ledger Account ID:       FNB-TREASURY-ZAR
GL Code:                 GL-FNB-CR-001
Vault / Corridor:        FIRNZAJJ_CORRIDOR
Liquidity Pool:          POOL-FIRNZAJJ
Daily Limit:             R 2,000,000,000.00  (R20m deposit within limit)

{BAR}

                          LEDGER DEPOSIT DETAILS

Primary Currency:        ZAR (South African Rand)
Deposit Amount:          R 20,000,000.00
Amount in Words:         TWENTY MILLION SOUTH AFRICAN RAND
Transfer Type:           FNB INTERNAL BOOK TRANSFER (T+0)
Payment Reference:       LEDGER-DEPOSIT-FNB-20M-PROHAMMS
Narrative:               KORE COLLECTIVE - PRO HAMMS FUNDING

USD Equivalent:          $ 1,081,081.08
Exchange Rate:           1 USD = 18.50 ZAR (Indicative)

{BAR}

                         LEDGER EFFECT (KORENET)

Reserve Model:           reserve-before-instruction
Commit Rule:             commit-on-credit-evidence
Release Rule:            release-on-failure-evidence
Ledger Sync Targets:     ULL / UBL / CoreLedger / KoreLedger / TreasuryLedger /
                         BeneficiaryLedger / ComplianceLedger
Record Endpoint:         /api/v1/fnb/iso20022/inbound/pacs002
Visibility State:        SPENDABLE (post credit-evidence commit)

{BAR}

                        AUTHORISATION & GOVERNANCE

Approved By:             Bryan Wayne Maiden
Approval Authority:      SOVEREIGN_TREASURY_OPS
Settlement Mode:         MANUAL - dual approval, human-placed legs in FNB channel
Evidence Required:       FNB debit advice (treasury) + FNB credit advice
                         (beneficiary account) + FNB transfer reference per leg

This certificate records the instruction and ledger intent only. Money movement
is executed by an authorised human in FNB's channel; KoreNet records the
outcome. KoreNet transmits no bank instruction in this mode.

{BAR}
"""

instr = f"""{BOX}
{box_line()}
{box_line("FIRST NATIONAL BANK")}
{box_line("DEPOSIT INSTRUCTIONS GUIDE")}
{box_line()}
{BOXB}

                    LEDGER DEPOSIT INSTRUCTIONS
                    FOR Pro Hamms (Pty) Ltd

{BAR}

DOCUMENT DATE:           {datestr}
KORE ID:                 {kore_id}
UETR:                    {uetr}
AMOUNT:                  R 20,000,000.00 (TWENTY MILLION ZAR)
ACCOUNT NUMBER:          63084167189
ACCOUNT HOLDER:          Pro Hamms (Pty) Ltd
ACCOUNT TYPE:            FNB Gold Business Account
BANK:                    First National Bank (FNB)
SWIFT CODE:              FIRNZAJJ

{BAR}

                    HOW TO DEPOSIT FUNDS TO THIS LEDGER

{BAR}

OPTION 1 (PRIMARY): FNB INTERNAL BOOK TRANSFER - FROM FNB TREASURY ACCOUNT

This deposit is funded from the FNB Treasury Account. Both legs are placed by an
authorised human in FNB's channel (FNB Online Banking Enterprise / host-to-host).

  Debit Account:           FNB Treasury Account
  Debit Account Number:    62890547123
  Debit Account ID:        SOV-FIRNZAJJ-62890547123
  Debit Ledger Account:    FNB-TREASURY-ZAR (GL-FNB-CR-001)

  Credit Account:          Pro Hamms (Pty) Ltd
  Credit Account Number:   63084167189
  Branch Code:             251505 (Pine Crest)
  Credit Vault Pairing:    FNB-ZAR-VAULT-PRO-HAMMS-630841

  Amount:                  R 20,000,000.00
  Reference:               LEDGER-DEPOSIT-FNB-20M-PROHAMMS
  Narrative:               KORE COLLECTIVE - PRO HAMMS FUNDING

  Processing Time:         Same day (EFT internal / RTC high value)
  Fees:                    Per FNB schedule

  Execution steps:
    1. Sign on to FNB Online Banking Enterprise (OBE) as authorised operator.
    2. Select Transfers / Pay a beneficiary.
    3. From: FNB Treasury Account ...47123
       To:   Pro Hamms (Pty) Ltd 63084167189 (branch 251505 Pine Crest)
    4. Amount ZAR 20,000,000.00, reference LEDGER-DEPOSIT-FNB-20M-PROHAMMS.
    5. Second signatory approves (dual approval mandatory - MANUAL settlement).
    6. Capture the FNB transfer reference for EACH leg.
    7. File debit advice (treasury) and credit advice (Pro Hamms account) as
       evidence; submit outcome to KoreNet record endpoint
       /api/v1/fnb/iso20022/inbound/pacs002 (pacs.002 status report).

{DASH}

OPTION 2: DOMESTIC WIRE TRANSFER (FROM ANOTHER SA BANK)

  Beneficiary Name:        Pro Hamms (Pty) Ltd
  Bank Name:               First National Bank
  Branch Code:             251505
  Account Number:          63084167189
  Account Type:            GOLD BUSINESS ACCOUNT
  Reference:               LEDGER-DEPOSIT-FNB-20M-PROHAMMS

  Clearing:                SAMOS RTGS (high value, same day) or PASA EFT
  Processing Time:         Same day if submitted before SARB RTGS cut-off
  Maximum Amount:          No limit (subject to AML verification)

{DASH}

OPTION 3: INTERNATIONAL WIRE TRANSFER (SWIFT)

  Beneficiary Name:        Pro Hamms (Pty) Ltd
  Beneficiary Bank:        First National Bank, South Africa
  SWIFT/BIC Code:          FIRNZAJJ
  Account Number:          63084167189
  Bank Address:            Bank City, Johannesburg, South Africa

  Reference:               LEDGER-DEPOSIT-FNB-20M-PROHAMMS
  Purpose Code:            1000 (Corporate Treasury)
  SWIFT Charges:           OUR (all charges borne by sender)
  Processing Time:         1-3 business days

{BAR}

                    POSTING RULES (KORENET LEDGER)

- Reserve on the treasury ledger BEFORE the instruction is placed.
- Commit the credit to the beneficiary ledger ONLY on credit evidence
  (FNB credit advice / statement line / pacs.002).
- Release the reserve on documented failure evidence.
- Leg 2 (beneficiary credit) must NOT be recorded until Leg 1 (treasury debit)
  evidence is present.
- Idempotency key: {idemp}
- Every event LICK-signed and correlationId-tagged per AGENTS.md MACHINE LAW.

{BAR}
"""

readme = f"""FIRST NATIONAL BANK - 20 MILLION ZAR LEDGER DEPOSIT PACKAGE
{BAR}

This package contains the deposit instruction and ledger documentation for the
R 20,000,000.00 (TWENTY MILLION ZAR) ledger deposit to the newly onboarded
Pro Hamms (Pty) Ltd FNB Gold Business Account, funded from the FNB Treasury
Account.

Generated: {datestr} {timestr}
Kore ID:   {kore_id}
UETR:      {uetr}

PACKAGE CONTENTS:
{BAR}

1. FNB_Ledger_Deposit_Certificate_20M_ZAR.txt
   - Ledger deposit certificate (debit + credit sides, ledger effect,
     onboarding evidence and governance requirements)

2. FNB_Deposit_Instructions_20M_ZAR.txt
   - How to deposit the funds (primary: FNB transfer from the treasury
     account; secondary: RTGS/EFT, SWIFT)
   - KoreNet posting rules (reserve / commit / release, leg ordering)

3. deposit_instruction.json
   - Machine-readable instruction envelope (payload + record metadata)

4. FNB_Account_Confirmation_ProHamms_63084167189.pdf
   - Onboarding evidence: FNB account confirmation letter (electronic stamp),
     verification reference VODSBSVBKP6Q, dated 2026-11-04

5. onboarding_record.json
   - Onboarding record for BEN-FNB-63084167189
   - Registry entry: config/accounts/beneficiaries/fnb-63084167189-pro-hamms.yaml

TRANSACTION:
{BAR}

Debit:   FNB Treasury Account 62890547123  (SOV-FIRNZAJJ-62890547123,
         FNB-TREASURY-ZAR / GL-FNB-CR-001, vault FIRNZAJJ_CORRIDOR)
Credit:  Pro Hamms (Pty) Ltd 63084167189 (ends 7189)
         FNB Gold Business Account, branch 251505 Pine Crest, SWIFT FIRNZAJJ
         vault FNB-ZAR-VAULT-PRO-HAMMS-630841
Amount:  ZAR 20,000,000.00
Ref:     LEDGER-DEPOSIT-FNB-20M-PROHAMMS
Mode:    MANUAL settlement - human-placed legs in FNB channel, dual approval,
         KoreNet records outcome only (no bank instruction transmitted)

{BAR}
"""

onboarding = {
    "beneficiaryId": "BEN-FNB-63084167189",
    "status": "ACTIVE",
    "onboardedAt": ts.isoformat(),
    "onboardedBy": "Bryan Wayne Maiden",
    "approvalAuthority": "SOVEREIGN_TREASURY_OPS",
    "accountHolder": {
        "legalName": "Pro Hamms (Pty) Ltd",
        "registrationNumber": "2018/556889/07",
        "entityType": "CORPORATE",
    },
    "account": {
        "accountNumber": "63084167189",
        "accountNumberLast4": "7189",
        "accountNumberSha256": acct_sha,
        "accountType": "GOLD BUSINESS ACCOUNT",
        "accountClass": "BENEFICIARY_PAYOUT",
        "currency": "ZAR",
        "bankName": "First National Bank",
        "swiftCode": "FIRNZAJJ",
        "branchCode": "251505",
        "branchName": "Pine Crest",
        "dateOpened": "2024-01-08",
    },
    "evidence": {
        "documentType": "FNB_ACCOUNT_CONFIRMATION_LETTER",
        "letterDate": "2026-11-04",
        "verificationReference": "VODSBSVBKP6Q",
        "verificationChannel": "FNB.co.za / FNB App - Verify Account Confirmation Letter",
        "referenceValidMonths": 3,
        "sourceFile": "15.79448563.090226e809f065c7.pdf",
    },
    "trustProfile": {
        "trusted": True,
        "allowedRails": ["PAYSHAP", "SAMOS_RTGS", "PASA_EFT"],
    },
    "vaultMapping": {"vaultId": "FNB-ZAR-VAULT-PRO-HAMMS-630841"},
    "registryEntry": "config/accounts/beneficiaries/fnb-63084167189-pro-hamms.yaml",
}

payload = {
    "payload": {
        "depositId": "FNB-LEDGER-DEP-%s-%s"
        % (ts.strftime("%Y%m%d"), uuid.uuid4().hex[:8].upper()),
        "koreId": kore_id,
        "uetr": uetr,
        "instructionType": "LEDGER_DEPOSIT_INTERNAL_BOOK_TRANSFER",
        "settlementMode": "MANUAL",
        "transmitsBankInstruction": False,
        "requiresDualApproval": True,
        "debit": {
            "accountHolder": "FNB Treasury Account",
            "accountNumber": "62890547123",
            "accountId": "SOV-FIRNZAJJ-62890547123",
            "ledgerAccountId": "FNB-TREASURY-ZAR",
            "glCode": "GL-FNB-CR-001",
            "vaultId": "FIRNZAJJ_CORRIDOR",
            "liquidityPool": "POOL-FIRNZAJJ",
            "bankName": "First National Bank",
            "swiftCode": "FIRNZAJJ",
        },
        "credit": {
            "accountHolder": "Pro Hamms (Pty) Ltd",
            "registrationNumber": "2018/556889/07",
            "accountNumber": "63084167189",
            "accountNumberLast4": "7189",
            "accountType": "GOLD_BUSINESS_ACCOUNT",
            "branchCode": "251505",
            "branchName": "Pine Crest",
            "bankName": "First National Bank",
            "swiftCode": "FIRNZAJJ",
            "vaultId": "FNB-ZAR-VAULT-PRO-HAMMS-630841",
            "beneficiaryId": "BEN-FNB-63084167189",
            "accountNumberSha256": acct_sha,
        },
        "amount": 20000000.00,
        "currency": "ZAR",
        "reference": "LEDGER-DEPOSIT-FNB-20M-PROHAMMS",
        "narrative": "KORE COLLECTIVE - PRO HAMMS FUNDING",
        "valueDate": ts.strftime("%Y-%m-%d"),
        "ledgerEffect": {
            "reserveBeforeInstruction": True,
            "commitOnCreditEvidence": True,
            "releaseOnFailureEvidence": True,
            "recordEndpoint": "/api/v1/fnb/iso20022/inbound/pacs002",
            "syncTargets": [
                "ULL",
                "UBL",
                "CoreLedger",
                "KoreLedger",
                "TreasuryLedger",
                "BeneficiaryLedger",
                "ComplianceLedger",
            ],
        },
        "requiredEvidence": [
            "FNB debit advice or statement line on the treasury account",
            "FNB credit advice or statement line on the Pro Hamms account",
            "FNB transfer reference for each leg",
        ],
        "legs": [
            {"leg": 1, "side": "DEBIT_TREASURY", "evidenceRequired": True},
            {
                "leg": 2,
                "side": "CREDIT_BENEFICIARY",
                "evidenceRequired": True,
                "blockedUntilPriorLegConfirmed": True,
            },
        ],
        "note": "Instruction pack only. Human executes both legs in FNB channel; KoreNet records outcome.",
        "timestamp": ts.isoformat(),
    },
    "record": {
        "certificateNumber": cert_no,
        "idempotencyKey": idemp,
        "approvalAuthority": "SOVEREIGN_TREASURY_OPS",
        "approvedBy": "Bryan Wayne Maiden",
        "correlationId": str(uuid.uuid4()),
    },
}

files = {
    "FNB_Ledger_Deposit_Certificate_20M_ZAR.txt": cert,
    "FNB_Deposit_Instructions_20M_ZAR.txt": instr,
    "README.txt": readme,
    "deposit_instruction.json": json.dumps(payload, indent=2),
    "onboarding_record.json": json.dumps(onboarding, indent=2),
}
for name, content in files.items():
    path = os.path.join(base, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print("wrote", path)

src_pdf = r"C:\Users\BryanMaiden\Downloads\15.79448563.090226e809f065c7.pdf"
dst_pdf = os.path.join(base, "FNB_Account_Confirmation_ProHamms_63084167189.pdf")
if os.path.exists(src_pdf):
    shutil.copy2(src_pdf, dst_pdf)
    print("copied", dst_pdf)
else:
    print("WARN: source PDF not found:", src_pdf)

print("KORE_ID:", kore_id)
print("UETR:", uetr)
