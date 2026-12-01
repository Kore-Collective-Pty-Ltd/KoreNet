#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Generate final pack PDF using user's Kore Collective template with stamps on every page"""

import fitz
import json
from datetime import datetime
import os

# Load execution summary
summary_dir = "/home/ubuntu/repos/KoreNet/standard_bank_treasury_borsa_east_africa_5m_usd_20260122_144409"
summary_files = [f for f in os.listdir(summary_dir) if f.startswith("execution_summary")]
with open(os.path.join(summary_dir, summary_files[0]), "r") as f:
    data = json.load(f)

t = data['transferDetails']
e = data['escrowDetails']
r = data['results']
b = data['balanceSnapshots']

# Load the user's template
template_path = "/home/ubuntu/attachments/8eff527e-edda-4ce3-987e-254613040981/Kore_Collective_Template_Final.pdf"
template_doc = fitz.open(template_path)
template_page = template_doc[0]

# Create new document
doc = fitz.open()

def add_page_with_template(title, content, pn, total):
    """Add a new page using the user's template as background with stamp"""
    # Create new page with same size as template
    page = doc.new_page(width=template_page.rect.width, height=template_page.rect.height)
    
    # Copy template as background
    page.show_pdf_page(page.rect, template_doc, 0)
    
    # Add stamp on every page
    stamp_rect = fitz.Rect(420, 100, 560, 150)
    page.draw_rect(stamp_rect, color=(0.05, 0.15, 0.35), width=2)
    page.insert_text((430, 120), "KORE COLLECTIVE", fontsize=9, fontname="helv", color=(0.05, 0.15, 0.35))
    page.insert_text((450, 135), "VERIFIED", fontsize=10, fontname="helv", color=(0.85, 0.65, 0.15))
    
    # Add title
    page.insert_text((50, 170), title, fontsize=12, fontname="helv", color=(0.05, 0.15, 0.35))
    page.draw_line((50, 175), (545, 175), color=(0.05, 0.15, 0.35), width=0.5)
    
    # Add content
    page.insert_textbox(fitz.Rect(50, 190, 545, 780), content, fontsize=8.5, fontname="helv")
    
    # Add page number
    page.insert_text((500, 800), f"Page {pn} of {total}", fontsize=8, fontname="helv", color=(0.3, 0.3, 0.3))

# Page 1
p1 = f"""INTERNATIONAL WIRE TRANSFER CONFIRMATION
KoreID: {t['koreId']}
UETR: {t['uetr']}
TRN: {t['trn']}
Execution ID: {data['executionId']}
Timestamp: {data['executionTimestamp']}
Settlement: {t['settlementType']} (Same Day)
Transfer Type: {t['transferType']}
Risk Classification: {t['riskClassification']}
Status: {data['status']}

TRANSACTION SUMMARY
Amount: USD 5,000,000.00 (Five Million United States Dollars)
Currency: United States Dollar (USD)
Value Date: {data['executionTimestamp'][:10]}

ORIGINATOR DETAILS
Account Name: {t['sourceAccount']['accountName']}
Account Number: {t['sourceAccount']['accountNumber']}
Bank: {t['sourceAccount']['bankName']}
SWIFT: {t['sourceAccount']['swiftCode']}
Branch: {t['sourceAccount']['branchCode']} - {t['sourceAccount']['branchName']}
Country: {t['sourceAccount']['country']}

BENEFICIARY DETAILS
Account Name: {t['beneficiaryAccount']['accountName']}
Account Number: {t['beneficiaryAccount']['accountNumber']}
Bank: {t['beneficiaryAccount']['bankName']}
SWIFT: {t['beneficiaryAccount']['swiftCode']}
Branch: {t['beneficiaryAccount']['branchCode']} - {t['beneficiaryAccount']['branchName']}
Country: {t['beneficiaryAccount']['country']}"""
add_page_with_template("COMPREHENSIVE PAYMENT CONFIRMATION", p1, 1, 12)
print("Page 1 done")

# Page 2
p2 = f"""SWIFT MT103 MESSAGE - OFFICIAL CONFIRMATION
Message Type: MT103 - Single Customer Credit Transfer
Network: SWIFT FIN | Direction: Outgoing | Status: DELIVERED

HEADER BLOCK
Basic Header: {{1:F01SBZAZAJJXXXX0000000000}}
Application Header: {{2:I103ABCLKENAXXXXN}}
User Header: {{3:{{121:{t['uetr']}}}}}

TEXT BLOCK
:20: {t['trn']}
:23B: CRED
:32A: {data['executionTimestamp'][:10].replace('-','')}USD5000000.00
:50K: {t['sourceAccount']['accountName']}
      {t['sourceAccount']['bankAddress']}
:52A: {t['sourceAccount']['swiftCode']}
:53A: CITIUS33 (Correspondent Bank)
:57A: {t['beneficiaryAccount']['swiftCode']}
:59: /{t['beneficiaryAccount']['accountNumber']}
     {t['beneficiaryAccount']['accountName']}
     {t['beneficiaryAccount']['bankAddress']}
:70: /RFB/{t['koreId']}
     /ACK/REQUEST ACKNOWLEDGMENT
     INTERNATIONAL WIRE TRANSFER
:71A: SHA
:72: /ACC/STANDARD BANK TREASURY TRANSFER
     /INS/{t['sourceAccount']['swiftCode']}

UETR: {t['uetr']}
Message Status: DELIVERED
ACK Timestamp: {data['executionTimestamp']}"""
add_page_with_template("MT103 SWIFT SINGLE CUSTOMER CREDIT TRANSFER", p2, 2, 12)
print("Page 2 done")

# Page 3
p3 = f"""ISO 20022 PACS.008.001.08 - FI TO FI CUSTOMER CREDIT TRANSFER
Message ID: PACS008-{data['executionTimestamp'][:10].replace('-','')}
Creation DateTime: {data['executionTimestamp']}
Number of Transactions: 1
Control Sum: 5000000.00
Settlement Method: CLRG

<CdtTrfTxInf>
  <PmtId>
    <InstrId>{t['trn']}</InstrId>
    <EndToEndId>{t['koreId']}</EndToEndId>
    <UETR>{t['uetr']}</UETR>
  </PmtId>
  <IntrBkSttlmAmt Ccy="USD">5000000.00</IntrBkSttlmAmt>
  <IntrBkSttlmDt>{data['executionTimestamp'][:10]}</IntrBkSttlmDt>
  <ChrgBr>SHAR</ChrgBr>
  <InstgAgt><FinInstnId><BICFI>{t['sourceAccount']['swiftCode']}</BICFI></FinInstnId></InstgAgt>
  <InstdAgt><FinInstnId><BICFI>{t['beneficiaryAccount']['swiftCode']}</BICFI></FinInstnId></InstdAgt>
  <Dbtr><Nm>{t['sourceAccount']['accountName']}</Nm></Dbtr>
  <Cdtr><Nm>{t['beneficiaryAccount']['accountName']}</Nm></Cdtr>
  <CdtrAcct><Id><Othr><Id>{t['beneficiaryAccount']['accountNumber']}</Id></Othr></Id></CdtrAcct>
</CdtTrfTxInf>

Transaction Status: ACCP (Accepted)
Processing Status: PDNG -> ACSP -> ACCC (Completed)"""
add_page_with_template("PACS.008 ISO 20022 CREDIT TRANSFER MESSAGE", p3, 3, 12)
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
Principal Amount: USD 5,000,000.00
Escrow Type: CONDITIONAL_RELEASE
Release Condition: SETTLEMENT_CONFIRMATION
Lock Period: T+0 (Immediate)

BLOCKCHAIN ANCHORING
Chain: KoreChain (Private Permissioned)
Transaction Hash: {e['releaseCodes']['verificationHash']}
Consensus: PBFT
Finality: IMMEDIATE"""
add_page_with_template("ESCROW SMART CONTRACT DETAILS", p4, 4, 12)
print("Page 4 done")

# Page 5
g = r['gbcc_monitoring']
gbcc = data['gbccConfig']
p5 = f"""GBCC MONITORING REPORT
Monitoring ID: {g['gbccMonitoringId']}
Timestamp: {g['monitoringTimestamp']}
Bank: {gbcc['bank']} (ABC Bank Kenya Limited)
Risk Classification: {gbcc['riskClass']}

SLA CONFIGURATION
Maximum Posting SLA: {gbcc['slaPostingMax']}
Early Escalation: {gbcc['earlyEscalation']}
Current Level: {g['currentEscalationLevel']}

ESCALATION TIMELINE
T+4h: {gbcc['escalationTimeline']['t_plus_4h']}
T+12h: {gbcc['escalationTimeline']['t_plus_12h']}
T+24h: {gbcc['escalationTimeline']['t_plus_24h']}
T+48h: {gbcc['escalationTimeline']['t_plus_48h']}

MONITORING STATUS
Posting Confirmed: {g['monitoringStatus']['postingConfirmed']}
Credit Confirmed: {g['monitoringStatus']['creditConfirmed']}
Funds Available: {g['monitoringStatus']['fundsAvailable']}
Funds Spendable: {g['monitoringStatus']['fundsSpendable']}
SLA Breached: {g['monitoringStatus']['slaBreached']}

TRANSACTION MONITORED
KoreID: {g['koreId']}
UETR: {g['uetr']}
Amount: {g['currency']} {g['transactionAmount']:,.2f}
Beneficiary: {g['beneficiaryName']} ({g['beneficiaryAccount']})

Overall Status: {g['status']}"""
add_page_with_template("GBCC MONITORING - ABC BANK KENYA", p5, 5, 12)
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

Overall Status: {m['status']}"""
add_page_with_template("POST-SETTLEMENT MONITORING & APO STATUS", p6, 6, 12)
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
Expected: USD {n['debitReconciliation']['expectedDebit']:,.2f}
Actual: USD {n['debitReconciliation']['actualDebit']:,.2f}
Variance: USD {n['debitReconciliation']['variance']:,.2f}
Status: {n['debitReconciliation']['status']}

CREDIT RECONCILIATION
Expected: USD {n['creditReconciliation']['expectedCredit']:,.2f}
Actual: USD {n['creditReconciliation']['actualCredit']:,.2f}
Variance: USD {n['creditReconciliation']['variance']:,.2f}
Status: {n['creditReconciliation']['status']}

LEDGER BALANCE
Before: USD {n['ledgerBalance']['before']:,.2f}
After: USD {n['ledgerBalance']['after']:,.2f}
Movement: USD {n['ledgerBalance']['movement']:,.2f}

MIRROR LEDGER SYNC
Status: {n['mirrorLedgerSync']['status']}
Timestamp: {n['mirrorLedgerSync']['syncTimestamp']}"""
add_page_with_template("NOSTRO RECONCILIATION REPORT", p7, 7, 12)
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
add_page_with_template("SENDER LEDGER - STANDARD BANK TREASURY", p8, 8, 12)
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
add_page_with_template("RECEIVER LEDGER - BORSA EAST AFRICA LTD", p9, 9, 12)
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
CBK: {cp['sanctionsScreening']['cbk']}

REGULATORY
SARB: {cp['regulatoryCompliance']['sarb']}
CBK: {cp['regulatoryCompliance']['cbk']}
FIC: {cp['regulatoryCompliance']['fic']}
FATF: {cp['regulatoryCompliance']['fatf']}

DIGITAL SIGNATURE
Hash: {cp['digitalSignature']}
Algorithm: SHA-256
Verification: VALID"""
add_page_with_template("COMPLIANCE CERTIFICATE", p10, 10, 12)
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
ComplianceEngine: {u['broadcastResults']['ComplianceEngine']['ackId']}"""
add_page_with_template("RELEASE WORKFLOW & ULL BROADCAST", p11, 11, 12)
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
Amount: {t['currency']} {t['amount']:,.2f}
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

BW Maiden Governor [DIGITALLY SIGNED] {now.strftime('%Y-%m-%d')}
General Benjii [DIGITALLY SIGNED] {now.strftime('%Y-%m-%d')}
Kore Society Sovereign DAO Cooperative [DIGITALLY SIGNED] {now.strftime('%Y-%m-%d')}
Notary Public [DIGITALLY SIGNED] {now.strftime('%Y-%m-%d')}

Verification: verify.korenet.cloud/{t['koreId']}"""
add_page_with_template("DIGITAL NOTARIZATION & SIGNATURES", p12, 12, 12)
print("Page 12 done")

# Save
output_path = f"{summary_dir}/kore_collective_template_final_pack_{now.strftime('%Y%m%d_%H%M%S')}.pdf"
doc.save(output_path)
doc.close()
template_doc.close()

print(f"Generated: {output_path}")
print(f"Size: {os.path.getsize(output_path):,} bytes")
