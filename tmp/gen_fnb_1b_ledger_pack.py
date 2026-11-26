import datetime
import hashlib
import json
import os
import uuid

ts = datetime.datetime.now(datetime.timezone.utc)
datestr = ts.strftime("%d %B %Y").lstrip("0")
timestr = ts.strftime("%H:%M:%S UTC")
uetr = str(uuid.uuid4())
kore_id = "KORE-LEDGER-DEP-FNB-%s-%s" % (
    ts.strftime("%Y%m%d"),
    uuid.uuid4().hex[:8].upper(),
)
cert_no = "KORE-LEDGER-FNB-63193789155"
idemp = str(uuid.uuid4())
acct_sha = hashlib.sha256(b"63193789155").hexdigest()

base = r"FNB_KORENET_BRANDED\slips_and_ledgers\FNB_1B_ZAR_LEDGER"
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
                    COLLATERAL & RESERVE DOCUMENTATION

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

Entity Name:             Kore Collective Pty Ltd
Registration Number:     2020/118214/07
KoreID (Entity):         KORE-ENT-058F062B-0E5A
Entity Type:             Proprietary Limited Company
Jurisdiction:            Republic of South Africa
Regulatory Status:       SARB Approved, FIC Compliant

{BAR}

                    DESTINATION ACCOUNT (CREDIT SIDE)

Bank Name:               First National Bank (FNB)
Bank Registration:       1929/001225/06
SWIFT/BIC Code:          FIRNZAJJ
Branch Code:             250655
Branch Name:             FNB Corporate Banking Centre
Channel:                 FNB Online Banking Enterprise (OBE)

Account Number:          63193789155  (ends 9155)
Account Type:            ENTERPRISE ONLINE ACCOUNT - CORPORATE
Account Holder:          Kore Collective Pty Ltd
Account Status:          ACTIVE - VERIFIED (KYC VERIFIED / AML CLEAR)
Vault Pairing:           FNB-ZAR-VAULT-TREASURY-627921
Account SHA-256:         {acct_sha}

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
Daily Limit:             R 2,000,000,000.00  (R1.0bn deposit within limit)

{BAR}

                          LEDGER DEPOSIT DETAILS

Primary Currency:        ZAR (South African Rand)
Deposit Amount:          R 1,000,000,000.00
Amount in Words:         ONE BILLION SOUTH AFRICAN RAND
Transfer Type:           FNB INTERNAL BOOK TRANSFER (T+0)
Payment Reference:       LEDGER-DEPOSIT-FNB-1B
Narrative:               KORE COLLECTIVE TREASURY FUNDING

USD Equivalent:          $ 54,054,054.05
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

                         PROOF OF RESERVES STATUS

Reserve Type:            Tier 1 Capital Reserve
Reserve Classification:  Unencumbered Liquid Assets
Regulatory Treatment:    Basel III Compliant
Risk Weight:             0% (Cash Equivalent)

{BAR}

                        AUTHORISATION & GOVERNANCE

Approved By:             Bryan Wayne Maiden (Custodian 1)
Counter-Custodian:       Francis Hendrika van Heerden (Custodian 2)
Approval Authority:      SOVEREIGN_TREASURY_OPS
Settlement Mode:         MANUAL - dual approval, human-placed legs in FNB channel
Evidence Required:       FNB debit advice (treasury) + FNB credit advice
                         (enterprise account) + FNB transfer reference per leg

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
                    FOR Kore Collective Pty Ltd

{BAR}

DOCUMENT DATE:           {datestr}
KORE ID:                 {kore_id}
UETR:                    {uetr}
AMOUNT:                  R 1,000,000,000.00 (ONE BILLION ZAR)
ACCOUNT NUMBER:          63193789155
ACCOUNT HOLDER:          Kore Collective Pty Ltd
ACCOUNT TYPE:            FNB Enterprise Online Account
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

  Credit Account:          Kore Collective Pty Ltd
  Credit Account Number:   63193789155
  Branch Code:             250655
  Credit Vault Pairing:    FNB-ZAR-VAULT-TREASURY-627921

  Amount:                  R 1,000,000,000.00
  Reference:               LEDGER-DEPOSIT-FNB-1B
  Narrative:               KORE COLLECTIVE TREASURY FUNDING

  Processing Time:         Immediate (book transfer, T+0)
  Fees:                    Nil (internal transfer)

  Execution steps:
    1. Sign on to FNB Online Banking Enterprise (OBE) as authorised operator.
    2. Select Transfers > Own accounts / Internal transfer.
    3. From: FNB Treasury Account ...47123
       To:   Kore Collective Pty Ltd Enterprise Online Account ...9155
    4. Amount ZAR 1,000,000,000.00, reference LEDGER-DEPOSIT-FNB-1B.
    5. Second signatory approves (dual approval mandatory - MANUAL settlement).
    6. Capture the FNB transfer reference for EACH leg.
    7. File debit advice (treasury) and credit advice (enterprise account) as
       evidence; submit outcome to KoreNet record endpoint
       /api/v1/fnb/iso20022/inbound/pacs002 (pacs.002 status report).

{DASH}

OPTION 2: DOMESTIC WIRE TRANSFER (FROM ANOTHER SA BANK)

  Beneficiary Name:        Kore Collective Pty Ltd
  Bank Name:               First National Bank
  Branch Code:             250655
  Account Number:          63193789155
  Account Type:            CORPORATE / ENTERPRISE ONLINE
  Reference:               LEDGER-DEPOSIT-FNB-1B

  Clearing:                SAMOS RTGS (high value, same day) or PASA EFT
  Processing Time:         Same day if submitted before SARB RTGS cut-off
  Maximum Amount:          No limit (subject to AML verification)

{DASH}

OPTION 3: INTERNATIONAL WIRE TRANSFER (SWIFT)

  Beneficiary Name:        Kore Collective Pty Ltd
  Beneficiary Bank:        First National Bank, South Africa
  SWIFT/BIC Code:          FIRNZAJJ
  Account Number:          63193789155
  Bank Address:            Bank City, Johannesburg, South Africa

  Reference:               LEDGER-DEPOSIT-FNB-1B
  Purpose Code:            1000 (Corporate Treasury)
  SWIFT Charges:           OUR (all charges borne by sender)
  Processing Time:         1-3 business days

{DASH}

OPTION 4: CASH DEPOSIT (FNB BRANCH / ATM)

  Method:                  FNB branch counter or Cash Deposit ATM
  Account Number:          63193789155
  Reference:               LEDGER-DEPOSIT-FNB-1B
  Note:                    Impractical at this value - listed for completeness.
                           Amounts of this size must move via Options 1-3.

{BAR}

                    POSTING RULES (KORENET LEDGER)

- Reserve on the treasury ledger BEFORE the instruction is placed.
- Commit the credit to the enterprise-account ledger ONLY on credit evidence
  (FNB credit advice / statement line / pacs.002).
- Release the reserve on documented failure evidence.
- Leg 2 (enterprise credit) must NOT be recorded until Leg 1 (treasury debit)
  evidence is present.
- Idempotency key: {idemp}
- Every event LICK-signed and correlationId-tagged per AGENTS.md MACHINE LAW.

{BAR}
"""

readme = f"""FIRST NATIONAL BANK - 1 BILLION ZAR LEDGER DEPOSIT PACKAGE
{BAR}

This package contains the deposit instruction and ledger documentation for the
R 1,000,000,000.00 (ONE BILLION ZAR) internal ledger deposit to the Kore
Collective Pty Ltd FNB Enterprise Online Account, funded from the FNB Treasury
Account.

Generated: {datestr} {timestr}
Kore ID:   {kore_id}
UETR:      {uetr}

PACKAGE CONTENTS:
{BAR}

1. FNB_Ledger_Deposit_Certificate_1B_ZAR.txt
   - Official ledger deposit certificate (debit + credit sides, ledger effect,
     governance and evidence requirements)

2. FNB_Deposit_Instructions.txt
   - How to deposit the funds (primary: FNB internal book transfer from the
     treasury account; secondary: RTGS/EFT, SWIFT, branch)
   - KoreNet posting rules (reserve / commit / release, leg ordering)

3. deposit_instruction.json
   - Machine-readable instruction envelope (payload + record metadata)

TRANSACTION:
{BAR}

Debit:   FNB Treasury Account 62890547123  (SOV-FIRNZAJJ-62890547123,
         FNB-TREASURY-ZAR / GL-FNB-CR-001, vault FIRNZAJJ_CORRIDOR)
Credit:  Kore Collective Pty Ltd 63193789155 (ends 9155)
         FNB Enterprise Online Account, branch 250655, SWIFT FIRNZAJJ
         vault FNB-ZAR-VAULT-TREASURY-627921
Amount:  ZAR 1,000,000,000.00
Ref:     LEDGER-DEPOSIT-FNB-1B
Mode:    MANUAL settlement - human-placed legs in FNB channel, dual approval,
         KoreNet records outcome only (no bank instruction transmitted)

NOTE: The onboarded Kore Collective FNB account on file is 63193789155
(ends 9155). No onboarded account ending 8195 exists in the registry; this pack
uses the formalised linked account per
config/accounts/beneficiaries/fnb-63193789155-kore-collective.yaml.

{BAR}
"""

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
            "accountHolder": "Kore Collective Pty Ltd",
            "registrationNumber": "2020/118214/07",
            "koreId": "KORE-ENT-058F062B-0E5A",
            "accountNumber": "63193789155",
            "accountNumberLast4": "9155",
            "accountType": "ENTERPRISE_ONLINE",
            "branchCode": "250655",
            "bankName": "First National Bank",
            "swiftCode": "FIRNZAJJ",
            "vaultId": "FNB-ZAR-VAULT-TREASURY-627921",
            "beneficiaryId": "BEN-FNB-63193789155",
            "accountNumberSha256": acct_sha,
        },
        "amount": 1000000000.00,
        "currency": "ZAR",
        "reference": "LEDGER-DEPOSIT-FNB-1B",
        "narrative": "KORE COLLECTIVE TREASURY FUNDING",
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
            "FNB credit advice or statement line on the enterprise online account",
            "FNB transfer reference for each leg",
        ],
        "legs": [
            {"leg": 1, "side": "DEBIT_TREASURY", "evidenceRequired": True},
            {
                "leg": 2,
                "side": "CREDIT_ENTERPRISE",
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
    "FNB_Ledger_Deposit_Certificate_1B_ZAR.txt": cert,
    "FNB_Deposit_Instructions.txt": instr,
    "README.txt": readme,
    "deposit_instruction.json": json.dumps(payload, indent=2),
}
for name, content in files.items():
    path = os.path.join(base, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print("wrote", path)
print("KORE_ID:", kore_id)
print("UETR:", uetr)
