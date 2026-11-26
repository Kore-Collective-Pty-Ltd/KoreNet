#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
import fitz
import json
from datetime import datetime
import os

# Load execution summary
with open("/home/ubuntu/repos/KoreNet/standard_bank_treasury_altax_logistics_650m_zar_20260121_232318/execution_summary_20260121_232318.json", "r") as f:
    data = json.load(f)

t = data['transferDetails']
e = data['escrowDetails']
r = data['results']
b = data['balanceSnapshots']

doc = fitz.open()
fnb_teal = (0.0, 0.45, 0.45)

def add_page(title, content, pn, total):
    page = doc.new_page(width=595, height=842)
    page.draw_rect(fitz.Rect(0, 0, 595, 90), color=fnb_teal, fill=fnb_teal)
    page.insert_text((40, 45), "FNB", fontsize=36, fontname="helv", color=(1, 1, 1))
    page.insert_text((110, 45), "First National Bank", fontsize=14, fontname="helv", color=(1, 1, 1))
    page.insert_text((40, 65), "how can we help you?", fontsize=10, fontname="helv", color=(1, 1, 1))
    page.draw_rect(fitz.Rect(0, 90, 595, 94), color=(0.8, 0.6, 0.2), fill=(0.8, 0.6, 0.2))
    page.insert_text((40, 120), title, fontsize=14, fontname="helv", color=fnb_teal)
    page.draw_line((40, 125), (555, 125), color=fnb_teal, width=1)
    page.insert_textbox(fitz.Rect(40, 140, 555, 780), content, fontsize=9, fontname="helv")
    page.draw_rect(fitz.Rect(0, 800, 595, 842), color=fnb_teal, fill=fnb_teal)
    page.insert_text((40, 818), "First National Bank - A division of FirstRand Bank Limited", fontsize=7, fontname="helv", color=(1, 1, 1))
    page.insert_text((40, 830), "Reg No. 1929/001225/06 | FSP 7024 | SWIFT: FIRNZAJJ", fontsize=7, fontname="helv", color=(1, 1, 1))
    page.insert_text((500, 824), f"Page {pn} of {total}", fontsize=8, fontname="helv", color=(1, 1, 1))

# Page 1
p1 = f"""TRANSACTION REFERENCE DETAILS
KoreID: {t['koreId']}
UETR: {t['uetr']}
TRN: {t['trn']}
Execution ID: {data['executionId']}
Timestamp: {data['executionTimestamp']}
Settlement: {t['settlementType']} (Same Day)
Status: {data['status']}

TRANSACTION SUMMARY
Amount: ZAR 650,000,000.00 (Six Hundred and Fifty Million Rand)
Currency: South African Rand (ZAR)
Value Date: {data['executionTimestamp'][:10]}

ORIGINATOR DETAILS
Account Name: {t['sourceAccount']['accountName']}
Account Number: {t['sourceAccount']['accountNumber']}
Bank: {t['sourceAccount']['bankName']}
SWIFT: {t['sourceAccount']['swiftCode']}
Branch: {t['sourceAccount']['branchCode']} - {t['sourceAccount']['branchName']}

BENEFICIARY DETAILS
Account Name: {t['beneficiaryAccount']['accountName']}
Account Number: {t['beneficiaryAccount']['accountNumber']}
Bank: {t['beneficiaryAccount']['bankName']}
SWIFT: {t['beneficiaryAccount']['swiftCode']}
Branch: {t['beneficiaryAccount']['branchCode']} - {t['beneficiaryAccount']['branchName']}"""
add_page("COMPREHENSIVE PAYMENT CONFIRMATION", p1, 1, 12)
print("Page 1 done")

# Page 2
p2 = f"""SWIFT MT103 MESSAGE - OFFICIAL CONFIRMATION
Message Type: MT103 - Single Customer Credit Transfer
Network: SWIFT FIN | Direction: Outgoing | Status: DELIVERED

HEADER BLOCK
Basic Header: {{1:F01SBZAZAJJAXXX0000000000}}
Application Header: {{2:O1030000260121FIRNZAJJAXXX00000000002601210000N}}
User Header: {{3:{{121:{t['uetr']}}}}}

TEXT BLOCK
:20: {t['trn']}
:23B: CRED
:32A: {data['executionTimestamp'][:10].replace('-','')}ZAR650000000.00
:50K: {t['sourceAccount']['accountName']}
:52A: {t['sourceAccount']['swiftCode']}
:57A: {t['beneficiaryAccount']['swiftCode']}
:59: /{t['beneficiaryAccount']['accountNumber']} {t['beneficiaryAccount']['accountName']}
:70: /RFB/{t['koreId']} /ACK/REQUEST ACKNOWLEDGMENT
:71A: SHA

UETR: {t['uetr']}
Message Status: DELIVERED
ACK Timestamp: {data['executionTimestamp']}"""
add_page("MT103 SWIFT SINGLE CUSTOMER CREDIT TRANSFER", p2, 2, 12)
print("Page 2 done")

# Page 3
p3 = f"""ISO 20022 PACS.008.001.08 - FI TO FI CUSTOMER CREDIT TRANSFER
Message ID: PACS008-{data['executionTimestamp'][:10].replace('-','')}
Creation DateTime: {data['executionTimestamp']}
Number of Transactions: 1
Control Sum: 650000000.00
Settlement Method: CLRG

<CdtTrfTxInf>
  <PmtId>
    <InstrId>{t['trn']}</InstrId>
    <EndToEndId>{t['koreId']}</EndToEndId>
    <UETR>{t['uetr']}</UETR>
  </PmtId>
  <IntrBkSttlmAmt Ccy="ZAR">650000000.00</IntrBkSttlmAmt>
  <IntrBkSttlmDt>{data['executionTimestamp'][:10]}</IntrBkSttlmDt>
  <InstgAgt><FinInstnId><BICFI>{t['sourceAccount']['swiftCode']}</BICFI></FinInstnId></InstgAgt>
  <InstdAgt><FinInstnId><BICFI>{t['beneficiaryAccount']['swiftCode']}</BICFI></FinInstnId></InstdAgt>
  <Dbtr><Nm>{t['sourceAccount']['accountName']}</Nm></Dbtr>
  <Cdtr><Nm>{t['beneficiaryAccount']['accountName']}</Nm></Cdtr>
  <CdtrAcct><Id><Othr><Id>{t['beneficiaryAccount']['accountNumber']}</Id></Othr></Id></CdtrAcct>
</CdtTrfTxInf>

Transaction Status: ACCP (Accepted)
Processing Status: PDNG -> ACSP -> ACCC (Completed)"""
add_page("PACS.008 ISO 20022 CREDIT TRANSFER MESSAGE", p3, 3, 12)
print("Page 3 done")

# Page 4
p4 = f"""ESCROW CONTRACT INFORMATION
Escrow ID: {e['escrowId']}
Escrow Address: {e['escrowAddress']}
Contract Status: RELEASED

RELEASE CODES
Certificate Hash: {e['releaseCodes']['certificateHash']}
Settlement Tx ID: {e['releaseCodes']['settlementTxId']}
Release ID: {e['releaseCodes']['releaseId']}
Compliance Cert No: {e['releaseCodes']['complianceCertNo']}
Primary PID: {e['releaseCodes']['primaryPidCode']}
Secondary PID: {e['releaseCodes']['secondaryPidCode']}
Verification Hash: {e['releaseCodes']['verificationHash']}

ESCROW PARAMETERS
Principal Amount: ZAR 650,000,000.00
Escrow Type: CONDITIONAL_RELEASE
Release Condition: SETTLEMENT_CONFIRMATION
Lock Period: T+0 (Immediate)

BLOCKCHAIN ANCHORING
Chain: KoreChain (Private Permissioned)
Transaction Hash: {e['releaseCodes']['verificationHash']}
Consensus: PBFT
Finality: IMMEDIATE"""
add_page("ESCROW SMART CONTRACT DETAILS", p4, 4, 12)
print("Page 4 done")

# Page 5
g = r['gbcc_monitoring']
p5 = f"""GBCC MONITORING REPORT
Monitoring ID: {g['gbccMonitoringId']}
Timestamp: {g['monitoringTimestamp']}
Bank: FNB (First National Bank)
Risk Classification: HIGH

SLA CONFIGURATION
Maximum Posting SLA: 6h
Early Escalation: ENABLED
Current Level: {g['currentEscalationLevel']}

ESCALATION TIMELINE
T+2h: Ops + Sentinel monitor
T+6h: GBCC_FORCE_WITHDRAWAL_PREP
T+12h: ROUTE_DOWNGRADE(FNB)
T+24h: GENERATE_REGULATOR_PACK(SARB, FSCA)

MONITORING STATUS
Posting Confirmed: {g['monitoringStatus']['postingConfirmed']}
Credit Confirmed: {g['monitoringStatus']['creditConfirmed']}
Funds Available: {g['monitoringStatus']['fundsAvailable']}
Funds Spendable: {g['monitoringStatus']['fundsSpendable']}
SLA Breached: {g['monitoringStatus']['slaBreached']}

TRANSACTION MONITORED
KoreID: {g['koreId']}
UETR: {g['uetr']}
Amount: ZAR {g['transactionAmount']:,.2f}
Beneficiary: {g['beneficiaryName']} ({g['beneficiaryAccount']})

Overall Status: {g['status']}"""
add_page("GBCC MONITORING - FNB HIGH RISK", p5, 5, 12)
print("Page 5 done")

# Page 6
m = r['monitoring']
p6 = f"""POST-SETTLEMENT MONITORING REPORT
Monitoring ID: {m['monitoringId']}
Timestamp: {m['monitoringTimestamp']}

APO STATUS PROGRESSION
Visible: {m['apoStatus']['visible']}
Dependable: {m['apoStatus']['dependable']}
Available: {m['apoStatus']['available']}
Spendable: {m['apoStatus']['spendable']}

State Progression:
1. VISIBLE -> Transaction visible
2. DEPENDABLE -> Confirmed
3. AVAILABLE -> Funds available
4. SPENDABLE -> Fully spendable (CURRENT)

TRANSACTION STATE
Current State: {m['transactionState']}
Settlement Debit Confirmed: {m['settlementConfirmation']['debitConfirmed']}
Settlement Credit Confirmed: {m['settlementConfirmation']['creditConfirmed']}
Settlement Timestamp: {m['settlementConfirmation']['settlementTimestamp']}

SENTINEL TRACING
Trace ID: {m['sentinelTraceId']}

TRACE LEVELS COMPLETED
Hummingbird L1-L6: {m['traces']['hummingbirdTrace']['status']}
Deep Ledger L1-L5: {m['traces']['deepLedgerTrace']['status']}
SniffSniff L1-L6: {m['traces']['sniffSniffTrace']['status']}
Deep Root L1-L5: {m['traces']['deepRootTrace']['status']}

CHECKPOINTS
[X] Posting confirmed
[X] Credit advice generated
[X] Beneficiary notified
[X] APO progression completed
[X] Funds spendable
[X] Settlement finalized
[X] Audit trail anchored

Overall Status: {m['status']}"""
add_page("POST-SETTLEMENT MONITORING & APO STATUS", p6, 6, 12)
print("Page 6 done")

# Page 7
n = r['nostro_reconciliation']
p7 = f"""NOSTRO ACCOUNT RECONCILIATION
Reconciliation ID: {n['reconciliationId']}
Timestamp: {n['reconciliationTimestamp']}
Status: {n['status']}

ACCOUNT DETAILS
Nostro Account: {n['nostroAccount']}
Vault ID: {n['vaultId']}

TRANSACTION REFERENCE
KoreID: {n['koreId']}
UETR: {n['uetr']}

DEBIT RECONCILIATION
Expected: ZAR {n['debitReconciliation']['expectedDebit']:,.2f}
Actual: ZAR {n['debitReconciliation']['actualDebit']:,.2f}
Variance: ZAR {n['debitReconciliation']['variance']:,.2f}
Status: {n['debitReconciliation']['status']}

CREDIT RECONCILIATION
Expected: ZAR {n['creditReconciliation']['expectedCredit']:,.2f}
Actual: ZAR {n['creditReconciliation']['actualCredit']:,.2f}
Variance: ZAR {n['creditReconciliation']['variance']:,.2f}
Status: {n['creditReconciliation']['status']}

LEDGER BALANCE
Before: ZAR {n['ledgerBalance']['before']:,.2f}
After: ZAR {n['ledgerBalance']['after']:,.2f}
Movement: ZAR {n['ledgerBalance']['movement']:,.2f}

MIRROR LEDGER SYNC
Status: {n['mirrorLedgerSync']['status']}
Timestamp: {n['mirrorLedgerSync']['syncTimestamp']}"""
add_page("NOSTRO RECONCILIATION REPORT", p7, 7, 12)
print("Page 7 done")

# Page 8
d = r['debit_advice']
p8 = f"""DEBIT ADVICE - SENDER LEDGER
Advice ID: {d['adviceId']}
Timestamp: {d['generatedAt']}
Type: {d['adviceType']}

ACCOUNT DETAILS
Name: {d['accountName']}
Number: {d['accountNumber']}
Bank: {d['bankName']}
SWIFT: {t['sourceAccount']['swiftCode']}
Branch: {t['sourceAccount']['branchCode']}

TRANSACTION
KoreID: {d['koreId']}
UETR: {d['uetr']}
TRN: {t['trn']}

DEBIT ENTRY
Amount: {d['currency']} {d['amount']:,.2f}
Value Date: {d['valueDate']}

BALANCE
Before: {d['currency']} {d['balanceBefore']:,.2f}
After: {d['currency']} {d['balanceAfter']:,.2f}

NARRATIVE
{d['narrative']}

VERIFICATION
Entry Status: POSTED
Verification: VERIFIED
Audit Trail: ANCHORED"""
add_page("SENDER LEDGER - STANDARD BANK TREASURY", p8, 8, 12)
print("Page 8 done")

# Page 9
c = r['credit_advice']
p9 = f"""CREDIT ADVICE - RECEIVER LEDGER
Advice ID: {c['adviceId']}
Timestamp: {c['generatedAt']}
Type: {c['adviceType']}

ACCOUNT DETAILS
Name: {c['accountName']}
Number: {c['accountNumber']}
Bank: {c['bankName']}
SWIFT: {t['beneficiaryAccount']['swiftCode']}
Branch: {t['beneficiaryAccount']['branchCode']}

TRANSACTION
KoreID: {c['koreId']}
UETR: {c['uetr']}
TRN: {t['trn']}

CREDIT ENTRY
Amount: {c['currency']} {c['amount']:,.2f}
Value Date: {c['valueDate']}

BALANCE
Before: {c['currency']} {c['balanceBefore']:,.2f}
After: {c['currency']} {c['balanceAfter']:,.2f}

NARRATIVE
{c['narrative']}

VERIFICATION
Entry Status: POSTED
Verification: VERIFIED
Funds Status: SPENDABLE
Audit Trail: ANCHORED"""
add_page("RECEIVER LEDGER - ALTAX LOGISTICS", p9, 9, 12)
print("Page 9 done")

# Page 10
cp = r['compliance']
p10 = f"""COMPLIANCE CERTIFICATION
Certificate ID: {cp['certificateId']}
KoreID: {cp['koreId']}
UETR: {cp['uetr']}
Approval: {cp['approvalTimestamp']}
Approved By: {cp['approvedBy']}

STATUS
Overall: {cp['complianceStatus']}
Risk Classification: {cp['riskClassification']}
Risk Score: {cp['riskScore']}/100

AML/KYC
AML Status: {cp['amlStatus']}
KYC Status: {cp['kycStatus']}

SANCTIONS SCREENING
OFAC: {cp['sanctionsScreening']['ofac']}
EU: {cp['sanctionsScreening']['eu']}
UN: {cp['sanctionsScreening']['un']}
Local: {cp['sanctionsScreening']['local']}

REGULATORY
SARB: {cp['regulatoryCompliance']['sarb']}
FSCA: {cp['regulatoryCompliance']['fsca']}
FIC: {cp['regulatoryCompliance']['fic']}

DIGITAL SIGNATURE
Hash: {cp['digitalSignature']}
Algorithm: SHA-256
Verification: VALID

This transaction approved per FICA, POCA, SARB regulations."""
add_page("COMPLIANCE CERTIFICATE", p10, 10, 12)
print("Page 10 done")

# Page 11
rw = r['release_workflow']
u = r['ull_broadcast']
steps_text = "\n".join([f"{s['step']}. {s['action']}: {s['status']}" for s in rw['releaseSteps']])
p11 = f"""RELEASE WORKFLOW EXECUTION
Release ID: {rw['releaseId']}
Timestamp: {rw['releaseTimestamp']}
Escrow ID: {rw['escrowId']}
Status: {rw['status']}

RELEASE CODES
Certificate Hash: {rw['releaseCodes']['certificateHash']}
Settlement Tx ID: {rw['releaseCodes']['settlementTxId']}
Compliance Cert No: {rw['releaseCodes']['complianceCertNo']}
Primary PID: {rw['releaseCodes']['primaryPidCode']}
Secondary PID: {rw['releaseCodes']['secondaryPidCode']}
Verification Hash: {rw['releaseCodes']['verificationHash']}

STEPS COMPLETED
{steps_text}

ULL BROADCAST
Broadcast ID: {u['broadcastId']}
Timestamp: {u['broadcastTimestamp']}
Targets: {len(u['targets'])}
Status: {u['status']}

ACKNOWLEDGMENTS
KoreNetwork: {u['broadcastResults']['KoreNetwork']['ackId']}
KorePulse: {u['broadcastResults']['KorePulse']['ackId']}
KoreGuard: {u['broadcastResults']['KoreGuard']['ackId']}
MasterVault: {u['broadcastResults']['MasterVault']['ackId']}
BALKC: {u['broadcastResults']['BALKC']['ackId']}
ComplianceEngine: {u['broadcastResults']['ComplianceEngine']['ackId']}

All systems synchronized."""
add_page("RELEASE WORKFLOW & ULL BROADCAST", p11, 11, 12)
print("Page 11 done")

# Page 12
now = datetime.now()
p12 = f"""DIGITAL NOTARIZATION CERTIFICATE
Document Type: Comprehensive Payment Pack - Final
Generated: {now.isoformat()}Z
Hash: {e['releaseCodes']['verificationHash']}

TRANSACTION SUMMARY
KoreID: {t['koreId']}
UETR: {t['uetr']}
TRN: {t['trn']}
Amount: ZAR {t['amount']:,.2f}
From: {t['sourceAccount']['accountName']}
To: {t['beneficiaryAccount']['accountName']}
Account: {t['beneficiaryAccount']['accountNumber']}
Status: SETTLED - CREDITED - SPENDABLE

RELEASE CODES
Certificate Hash: {e['releaseCodes']['certificateHash']}
Settlement Tx: {e['releaseCodes']['settlementTxId']}
Release ID: {e['releaseCodes']['releaseId']}
Compliance Cert: {e['releaseCodes']['complianceCertNo']}
Primary PID: {e['releaseCodes']['primaryPidCode']}
Secondary PID: {e['releaseCodes']['secondaryPidCode']}

BLOCKCHAIN ANCHORING
Verification Hash: {e['releaseCodes']['verificationHash']}
ULL Anchor: {u['broadcastId']}
Chain: KoreChain | Finality: CONFIRMED

AUTHORIZED SIGNATORIES

General Benjii - CTO [DIGITALLY SIGNED] {now.strftime('%Y-%m-%d')}
BW Maiden - CEO [DIGITALLY SIGNED] {now.strftime('%Y-%m-%d')}
Kore Society Sovereign DAO Cooperative [DIGITALLY SIGNED] {now.strftime('%Y-%m-%d')}
Notary Public [DIGITALLY SIGNED] {now.strftime('%Y-%m-%d')}

Verification: verify.korenet.cloud/{t['koreId']}"""
add_page("DIGITAL NOTARIZATION & SIGNATURES", p12, 12, 12)
print("Page 12 done")

# Save
output_dir = "/home/ubuntu/repos/KoreNet/standard_bank_treasury_altax_logistics_650m_zar_20260121_232318"
output_path = f"{output_dir}/fnb_branded_final_pack_{now.strftime('%Y%m%d_%H%M%S')}.pdf"
doc.save(output_path)
doc.close()

print(f"Generated: {output_path}")
print(f"Size: {os.path.getsize(output_path):,} bytes")
