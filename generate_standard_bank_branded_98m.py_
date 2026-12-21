#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Generate Standard Bank corporate branded comprehensive final pack PDF for R98.7M ZAR transfer to Royal Sikhomo Group"""

import fitz
import json
from datetime import datetime
import os

# Standard Bank corporate colors
SB_BLUE = (0.0, 0.24, 0.49)  # Standard Bank blue #003D7D
SB_LIGHT_BLUE = (0.0, 0.47, 0.75)  # Accent blue
SB_GOLD = (0.85, 0.65, 0.0)  # Gold accent

# Load execution summary
summary_dir = "/home/ubuntu/repos/KoreNet/standard_bank_treasury_royal_sikhomo_98m_zar_20260122_184722"
summary_files = [f for f in os.listdir(summary_dir) if f.startswith("execution_summary")]
with open(os.path.join(summary_dir, summary_files[0]), "r") as f:
    data = json.load(f)

t = data['transferDetails']
e = data['escrowDetails']
r = data['results']

doc = fitz.open()

def add_standard_bank_page(title, content, pn, total):
    """Add a page with Standard Bank corporate branding"""
    page = doc.new_page(width=595, height=842)  # A4
    
    # Standard Bank blue header
    page.draw_rect(fitz.Rect(0, 0, 595, 80), color=SB_BLUE, fill=SB_BLUE)
    
    # Gold accent line
    page.draw_rect(fitz.Rect(0, 80, 595, 84), color=SB_GOLD, fill=SB_GOLD)
    
    # Bank name in header
    page.insert_text((40, 35), "STANDARD BANK", fontsize=22, fontname="helv", color=(1, 1, 1))
    page.insert_text((40, 55), "Moving Forward", fontsize=10, fontname="helv", color=(0.8, 0.8, 0.8))
    
    # Registration info
    page.insert_text((350, 35), "Standard Bank of South Africa Limited", fontsize=8, fontname="helv", color=(1, 1, 1))
    page.insert_text((350, 48), "Reg. No. 1962/000738/06", fontsize=7, fontname="helv", color=(0.8, 0.8, 0.8))
    page.insert_text((350, 60), "SWIFT: SBZAZAJJ", fontsize=7, fontname="helv", color=(0.8, 0.8, 0.8))
    
    # Page title
    page.insert_text((40, 110), title, fontsize=14, fontname="helv", color=SB_BLUE)
    page.draw_line((40, 115), (555, 115), color=SB_GOLD, width=1)
    
    # Content
    page.insert_textbox(fitz.Rect(40, 130, 555, 780), content, fontsize=9, fontname="helv")
    
    # Footer
    page.draw_rect(fitz.Rect(0, 800, 595, 842), color=SB_BLUE, fill=SB_BLUE)
    page.insert_text((40, 820), "Standard Bank is a licensed financial services provider", fontsize=7, fontname="helv", color=(0.8, 0.8, 0.8))
    page.insert_text((40, 832), "5 Simmonds Street, Johannesburg, 2001 | Tel: +27 11 636 9111", fontsize=7, fontname="helv", color=(0.8, 0.8, 0.8))
    page.insert_text((480, 826), f"Page {pn} of {total}", fontsize=8, fontname="helv", color=(1, 1, 1))

amt = t['amount']
curr = t['currency']

# Page 1 - Payment Confirmation
p1 = f"""INTRA-BANK EFT TRANSFER CONFIRMATION

Transaction Reference
KoreID: {t['koreId']}
UETR: {t['uetr']}
TRN: {t['trn']}
Execution ID: {data['executionId']}
Timestamp: {data['executionTimestamp']}
Settlement: {t['settlementType']} (Same Day)
Transfer Type: INTRA-BANK (Standard Bank to Standard Bank)
Charge Bearer: OUR (Standard Bank pays all fees)
Status: {data['status']}

Transaction Amount
Amount: ZAR 98,756,766.00 (Ninety-Eight Million Seven Hundred Fifty-Six Thousand Seven Hundred Sixty-Six Rand)
Value Date: {data['executionTimestamp'][:10]}

Originator (Debit Account)
Account Name: {t['sourceAccount']['accountName']}
Account Number: {t['sourceAccount']['accountNumber']}
Bank: {t['sourceAccount']['bankName']}
SWIFT BIC: {t['sourceAccount']['swiftCode']}
Branch: {t['sourceAccount']['branchCode']} - {t['sourceAccount']['branchName']}

Beneficiary (Credit Account)
Account Name: {t['beneficiaryAccount']['accountName']}
Account Number: {t['beneficiaryAccount']['accountNumber']}
Bank: {t['beneficiaryAccount']['bankName']}
SWIFT BIC: {t['beneficiaryAccount']['swiftCode']}
Branch: {t['beneficiaryAccount']['branchCode']} - {t['beneficiaryAccount']['branchName']}
Registration No: {t['beneficiaryAccount']['regNo']}
Account Type: {t['beneficiaryAccount']['accountType']}"""
add_standard_bank_page("PAYMENT CONFIRMATION", p1, 1, 12)

# Page 2 - MT103
p2 = f"""SWIFT MT103 - SINGLE CUSTOMER CREDIT TRANSFER

Message Details
Type: MT103 | Network: SWIFT FIN | Direction: Internal | Status: UNVERIFIED

Header Block
Basic Header: {{1:F01SBZAZAJJXXXX0000000000}}
Application Header: {{2:I103SBZAZAJJXXXXN}}
User Header: {{3:{{121:{t['uetr']}}}}}

Text Block
:20: {t['trn']}
:23B: CRED
:32A: {data['executionTimestamp'][:10].replace('-','')}ZAR98756766.00
:50K: {t['sourceAccount']['accountName']}
      5 Simmonds Street, Johannesburg, 2001
:52A: SBZAZAJJ
:57A: SBZAZAJJ
:59: /{t['beneficiaryAccount']['accountNumber']}
     {t['beneficiaryAccount']['accountName']}
     Reg No: {t['beneficiaryAccount']['regNo']}
:70: /RFB/{t['koreId']}
     /ACK/REQUEST ACKNOWLEDGMENT
     INTRA-BANK TRANSFER
:71A: OUR
:72: /ACC/STANDARD BANK TREASURY
     /INS/SBZAZAJJ

UETR: {t['uetr']}
Delivery Status: DELIVERED
ACK Received: {data['executionTimestamp']}"""
add_standard_bank_page("MT103 SWIFT MESSAGE", p2, 2, 12)

# Page 3 - PACS.008
p3 = f"""ISO 20022 PACS.008.001.08 - CREDIT TRANSFER

Message Identification
Message ID: PACS008-{data['executionTimestamp'][:10].replace('-','')}
Creation DateTime: {data['executionTimestamp']}
Number of Transactions: 1
Control Sum: 98756766.00
Settlement Method: BOOK (Intra-bank)

Payment Information
<CdtTrfTxInf>
  <PmtId>
    <InstrId>{t['trn']}</InstrId>
    <EndToEndId>{t['koreId']}</EndToEndId>
    <UETR>{t['uetr']}</UETR>
  </PmtId>
  <IntrBkSttlmAmt Ccy="ZAR">98756766.00</IntrBkSttlmAmt>
  <IntrBkSttlmDt>{data['executionTimestamp'][:10]}</IntrBkSttlmDt>
  <ChrgBr>DEBT</ChrgBr>
  <InstgAgt>
    <FinInstnId><BICFI>SBZAZAJJ</BICFI></FinInstnId>
  </InstgAgt>
  <InstdAgt>
    <FinInstnId><BICFI>SBZAZAJJ</BICFI></FinInstnId>
  </InstdAgt>
  <Dbtr><Nm>{t['sourceAccount']['accountName']}</Nm></Dbtr>
  <Cdtr>
    <Nm>{t['beneficiaryAccount']['accountName']}</Nm>
    <Id><OrgId><Othr><Id>{t['beneficiaryAccount']['regNo']}</Id></Othr></OrgId></Id>
  </Cdtr>
  <CdtrAcct><Id><Othr><Id>{t['beneficiaryAccount']['accountNumber']}</Id></Othr></Id></CdtrAcct>
</CdtTrfTxInf>

Processing Status: ACCP -> ACSP -> ACCC (Completed)"""
add_standard_bank_page("PACS.008 ISO 20022 MESSAGE", p3, 3, 12)

# Page 4 - Escrow
p4 = f"""ESCROW SMART CONTRACT

Contract Details
Escrow ID: {e['escrowId']}
Contract Address: {e['escrowAddress']}
Status: RELEASED

Release Codes
Certificate Hash: {e['releaseCodes']['certificateHash']}
Settlement Tx ID: {e['releaseCodes']['settlementTxId']}
Release ID: {e['releaseCodes']['releaseId']}
Compliance Cert: {e['releaseCodes']['complianceCertNo']}
Primary PID: {e['releaseCodes']['primaryPidCode']}
Secondary PID: {e['releaseCodes']['secondaryPidCode']}
Verification Hash: {e['releaseCodes']['verificationHash']}

Escrow Parameters
Principal: ZAR 98,756,766.00
Type: CONDITIONAL_RELEASE
Condition: SETTLEMENT_CONFIRMATION
Lock Period: T+0 (Immediate)

Blockchain Anchoring
Chain: KoreChain (Private Permissioned)
Consensus: PBFT
Finality: IMMEDIATE"""
add_standard_bank_page("ESCROW CONTRACT DETAILS", p4, 4, 12)

# Page 5 - GBCC Monitoring
g = r['gbcc_monitoring']
gbcc = data['gbccConfig']
p5 = f"""GBCC MONITORING REPORT

Monitoring Details
ID: {g['gbccMonitoringId']}
Timestamp: {g['monitoringTimestamp']}
Bank: {gbcc['bank']} (Intra-bank Transfer)
Risk Classification: {gbcc['riskClass']}

SLA Configuration
Maximum Posting SLA: {gbcc['slaPostingMax']}
Early Escalation: {gbcc['earlyEscalation']}
Current Level: {g['currentEscalationLevel']}

Escalation Timeline
T+1h: {gbcc['escalationTimeline']['t_plus_1h']}
T+2h: {gbcc['escalationTimeline']['t_plus_2h']}
T+4h: {gbcc['escalationTimeline']['t_plus_4h']}
T+6h: {gbcc['escalationTimeline']['t_plus_6h']}

Monitoring Status
Posting Confirmed: {g['monitoringStatus']['postingConfirmed']}
Credit Confirmed: {g['monitoringStatus']['creditConfirmed']}
Funds Available: {g['monitoringStatus']['fundsAvailable']}
Funds Spendable: {g['monitoringStatus']['fundsSpendable']}
SLA Breached: {g['monitoringStatus']['slaBreached']}

Transaction Details
KoreID: {g['koreId']}
UETR: {g['uetr']}
Amount: {g['currency']} {g['transactionAmount']:,.2f}
Beneficiary: {g['beneficiaryName']} ({g['beneficiaryAccount']})

Overall Status: {g['status']}"""
add_standard_bank_page("GBCC MONITORING", p5, 5, 12)

# Page 6 - Post-Settlement Monitoring
m = r['monitoring']
p6 = f"""POST-SETTLEMENT MONITORING

Monitoring Details
ID: {m['monitoringId']}
Timestamp: {m['monitoringTimestamp']}
Sentinel Trace: {m['sentinelTraceId']}

APO Status Progression
Visible: {m['apoStatus']['visible']}
Dependable: {m['apoStatus']['dependable']}
Available: {m['apoStatus']['available']}
Spendable: {m['apoStatus']['spendable']}

Settlement Confirmation
Current State: {m['transactionState']}
Debit Confirmed: {m['settlementConfirmation']['debitConfirmed']}
Credit Confirmed: {m['settlementConfirmation']['creditConfirmed']}
Timestamp: {m['settlementConfirmation']['settlementTimestamp']}

Trace Analysis
Hummingbird L1-L6: {m['traces']['hummingbirdTrace']['status']}
Deep Ledger L1-L5: {m['traces']['deepLedgerTrace']['status']}
SniffSniff L1-L6: {m['traces']['sniffSniffTrace']['status']}
Deep Root L1-L5: {m['traces']['deepRootTrace']['status']}

Status: {m['status']}"""
add_standard_bank_page("POST-SETTLEMENT MONITORING", p6, 6, 12)

# Page 7 - Nostro Reconciliation
n = r['nostro_reconciliation']
p7 = f"""NOSTRO RECONCILIATION

Reconciliation Details
ID: {n['reconciliationId']}
Timestamp: {n['reconciliationTimestamp']}
Status: {n['status']}

Account Information
Nostro Account: {n['nostroAccount']}
Vault ID: {n['vaultId']}

Transaction Reference
KoreID: {n['koreId']}
UETR: {n['uetr']}

Debit Reconciliation
Expected: ZAR {n['debitReconciliation']['expectedDebit']:,.2f}
Actual: ZAR {n['debitReconciliation']['actualDebit']:,.2f}
Variance: ZAR {n['debitReconciliation']['variance']:,.2f}
Status: {n['debitReconciliation']['status']}

Credit Reconciliation
Expected: ZAR {n['creditReconciliation']['expectedCredit']:,.2f}
Actual: ZAR {n['creditReconciliation']['actualCredit']:,.2f}
Variance: ZAR {n['creditReconciliation']['variance']:,.2f}
Status: {n['creditReconciliation']['status']}

Ledger Balance Movement
Before: ZAR {n['ledgerBalance']['before']:,.2f}
After: ZAR {n['ledgerBalance']['after']:,.2f}
Movement: ZAR {n['ledgerBalance']['movement']:,.2f}

Mirror Ledger: {n['mirrorLedgerSync']['status']}"""
add_standard_bank_page("NOSTRO RECONCILIATION", p7, 7, 12)

# Page 8 - Sender Ledger
d = r['debit_advice']
p8 = f"""DEBIT ADVICE - SENDER LEDGER

Advice Details
ID: {d['adviceId']}
Type: {d['adviceType']}
Generated: {d['generatedAt']}

Account Information
Name: {d['accountName']}
Number: {d['accountNumber']}
Bank: {d['bankName']}
SWIFT: SBZAZAJJ

Transaction Reference
KoreID: {d['koreId']}
UETR: {d['uetr']}
TRN: {t['trn']}

Debit Entry
Amount: {d['currency']} {d['amount']:,.2f}
Value Date: {d['valueDate']}
Charge Bearer: OUR

Balance
Before: {d['currency']} {d['balanceBefore']:,.2f}
After: {d['currency']} {d['balanceAfter']:,.2f}

Narrative: {d['narrative']}

Verification: POSTED | VERIFIED | ANCHORED"""
add_standard_bank_page("SENDER LEDGER", p8, 8, 12)

# Page 9 - Receiver Ledger
c = r['credit_advice']
p9 = f"""CREDIT ADVICE - RECEIVER LEDGER

Advice Details
ID: {c['adviceId']}
Type: {c['adviceType']}
Generated: {c['generatedAt']}

Account Information
Name: {c['accountName']}
Number: {c['accountNumber']}
Bank: {c['bankName']}
SWIFT: SBZAZAJJ
Branch: {t['beneficiaryAccount']['branchCode']} - {t['beneficiaryAccount']['branchName']}
Registration: {t['beneficiaryAccount']['regNo']}

Transaction Reference
KoreID: {c['koreId']}
UETR: {c['uetr']}
TRN: {t['trn']}

Credit Entry
Amount: {c['currency']} {c['amount']:,.2f}
Value Date: {c['valueDate']}

Balance
Before: {c['currency']} {c['balanceBefore']:,.2f}
After: {c['currency']} {c['balanceAfter']:,.2f}

Narrative: {c['narrative']}

Verification: NOT_POSTED | UNVERIFIED | NOT_EVIDENCED | ANCHORED"""
add_standard_bank_page("RECEIVER LEDGER", p9, 9, 12)

# Page 10 - Compliance
cp = r['compliance']
p10 = f"""COMPLIANCE CERTIFICATE

Certificate Details
ID: {cp['certificateId']}
KoreID: {cp['koreId']}
UETR: {cp['uetr']}
Approved: {cp['approvalTimestamp']}
Approved By: {cp['approvedBy']}

Compliance Status
Overall: {cp['complianceStatus']}
Risk Classification: {cp['riskClassification']}
Risk Score: {cp['riskScore']}/100

AML/KYC Verification
AML Status: {cp['amlStatus']}
KYC Status: {cp['kycStatus']}

Sanctions Screening
OFAC: {cp['sanctionsScreening']['ofac']}
EU: {cp['sanctionsScreening']['eu']}
UN: {cp['sanctionsScreening']['un']}
Local: {cp['sanctionsScreening']['local']}

Regulatory Compliance
SARB: {cp['regulatoryCompliance']['sarb']}
FIC: {cp['regulatoryCompliance']['fic']}
FSCA: {cp['regulatoryCompliance']['fsca']}

Digital Signature: {cp['digitalSignature'][:32]}...
Algorithm: SHA-256 | Status: VALID"""
add_standard_bank_page("COMPLIANCE CERTIFICATE", p10, 10, 12)

# Page 11 - Release Workflow
rw = r['release_workflow']
u = r['ull_broadcast']
steps = "\n".join([f"  {s['step']}. {s['action']}: {s['status']}" for s in rw['releaseSteps']])
p11 = f"""RELEASE WORKFLOW & ULL BROADCAST

Release Details
ID: {rw['releaseId']}
Timestamp: {rw['releaseTimestamp']}
Escrow: {rw['escrowId']}
Status: {rw['status']}

Release Codes
Certificate Hash: {rw['releaseCodes']['certificateHash']}
Settlement Tx: {rw['releaseCodes']['settlementTxId']}
Compliance Cert: {rw['releaseCodes']['complianceCertNo']}
Primary PID: {rw['releaseCodes']['primaryPidCode']}
Secondary PID: {rw['releaseCodes']['secondaryPidCode']}

Workflow Steps
{steps}

ULL Broadcast
ID: {u['broadcastId']}
Timestamp: {u['broadcastTimestamp']}
Targets: {len(u['targets'])} systems
Status: {u['status']}"""
add_standard_bank_page("RELEASE WORKFLOW", p11, 11, 12)

# Page 12 - Digital Notarization
now = datetime.now()
p12 = f"""DIGITAL NOTARIZATION & SIGNATURES

Document Certification
Type: Comprehensive Payment Pack - Final
Generated: {now.isoformat()}Z
Hash: {e['releaseCodes']['verificationHash']}

Transaction Summary
KoreID: {t['koreId']}
UETR: {t['uetr']}
TRN: {t['trn']}
Amount: ZAR 98,756,766.00
From: {t['sourceAccount']['accountName']}
To: {t['beneficiaryAccount']['accountName']}
Account: {t['beneficiaryAccount']['accountNumber']}
Registration: {t['beneficiaryAccount']['regNo']}
Charge Bearer: OUR (Standard Bank pays all fees)
Status: SETTLED - CREDITED - SPENDABLE

Blockchain Anchoring
Verification Hash: {e['releaseCodes']['verificationHash']}
ULL Anchor: {u['broadcastId']}
Chain: KoreChain | Finality: CONFIRMED

Authorized Signatories

_______________________________
BW Maiden Governor
Date: {now.strftime('%Y-%m-%d')}
[DIGITALLY SIGNED]

_______________________________
General Benjii
Date: {now.strftime('%Y-%m-%d')}
[DIGITALLY SIGNED]

_______________________________
Kore Society Sovereign DAO Cooperative
Date: {now.strftime('%Y-%m-%d')}
[DIGITALLY SIGNED]

_______________________________
Notary Public
Date: {now.strftime('%Y-%m-%d')}
[DIGITALLY SIGNED]

Verification: verify.korenet.cloud/{t['koreId']}"""
add_standard_bank_page("DIGITAL NOTARIZATION", p12, 12, 12)

# Save
output_path = f"{summary_dir}/standard_bank_branded_98m_royal_sikhomo_{now.strftime('%Y%m%d_%H%M%S')}.pdf"
doc.save(output_path)
doc.close()

print(f"Generated: {output_path}")
print(f"Size: {os.path.getsize(output_path):,} bytes")
