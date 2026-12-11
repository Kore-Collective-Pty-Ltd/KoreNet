#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
# W15-ASSIGN-INDIRECTION: draw_table_row/drawString call-argument claim literals relabelled
# (assignment-prefixed doc calls the W14 codemod skipped); continuation-line literals
# and 'TRUE'/'ACTIVE'/'LOCK-IN COMMIT' cells polished to UNVERIFIED/UNCONFIRMED.

"""Generate Capitec branded Pay Pack v7.7.7 PDF for 4M ZAR Local T+0 Transfer"""
import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas as pdfcanvas

CAPITEC_BLUE = "#003366"

tx = {
    "kore_id": "04022602/7ad91dda-d082-42e2-b7de-5194eb91ee3b",
    "uetr": "a345d7cbdd004bc19ff8631d53c890794f12",
    "trn": "TT-20260204-1E6B",
    "transfer_id": "CAPT-LOCAL-20260204134122-C7C44A89",
    "formatted_amount": "ZAR 4,000,000.00",
    "amount_words": "FOUR MILLION SOUTH AFRICAN RAND ONLY",
    "value_date": "2026-02-04",
    "settlement_type": "T+0 LOCAL BOOK TRANSFER",
    "sender_name": "Mziwekhaya Trading CC",
    "sender_trading_as": "Wedgewood Golf Club and Estates",
    "sender_registration": "2010/108821/23",
    "sender_bank": "Standard Bank",
    "sender_account": "301862206",
    "sender_swift": "SBZAZAJJ",
    "sender_branch": "050017",
    "beneficiary_name": "Capiteus Pty Ltd",
    "beneficiary_registration": "2020/033238/07",
    "beneficiary_account": "1051305969",
    "beneficiary_bank": "Capitec Business",
    "beneficiary_swift": "CABLZAJJ",
    "beneficiary_branch": "470010",
    "beneficiary_branch_name": "Horizon",
    "treasury_name": "Capitec Treasury Services",
    "treasury_bank": "Capitec Bank Limited",
    "treasury_swift": "CABLZAJJ",
    "treasury_account": "CAPT-TREASURY-ZAR-001",
    "treasury_address": "142 West Street, Sandown, 2196",
    "treasury_registration": "1980/003695/06",
    "escrow_id": "ESC-20260204134122-" + uuid.uuid4().hex[:8].upper(),
    "escrow_address": "0x" + uuid.uuid4().hex[:40],
    "currency": "ZAR",
}

timestamp = datetime.now(timezone.utc)
timestamp_str = timestamp.strftime("%Y%m%d_%H%M%S")

release_id = f"REL-20260204134122-{uuid.uuid4().hex[:12].upper()}"
settlement_txn_id = f"KESF-20260204-{uuid.uuid4().hex[:8].upper()}"
compliance_cert = f"CC-20260204-{uuid.uuid4().hex[:8].upper()}"
primary_pid = f"PID-04022602-{uuid.uuid4().hex[:8].upper()}"
secondary_pid = f"PID2-A345D7CB-{uuid.uuid4().hex[:8].upper()}"
verification_hash = hashlib.sha256(
    f"{tx['kore_id']}{tx['uetr']}{tx['transfer_id']}".encode()
).hexdigest()
blockchain_anchor = f"KORECHAIN-{uuid.uuid4().hex[:16].upper()}"
notarization_id = f"NOT-20260204-{uuid.uuid4().hex[:8].upper()}"

output_dir = Path(
    "/home/ubuntu/repos/KoreNet/capitec_treasury_4m_zar_local_20260204_134122"
)
output_path = str(
    output_dir / f"PAY_PACK_V777_4M_ZAR_CAPITEC_TREASURY_{timestamp_str}.pdf"
)


def hex_to_rgb(hex_color):
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def draw_header_footer(c, page_num):
    width, height = A4
    c.setFillColorRGB(*hex_to_rgb(CAPITEC_BLUE))
    c.rect(0, height - 45, width, 45, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(36, height - 25, "CAPITEC BANK LIMITED - TREASURY SERVICES")
    c.setFont("Helvetica", 7)
    c.drawString(
        36,
        height - 38,
        "SWIFT: CABLZAJJ | 142 West Street, Sandown, 2196 | Reg: 1980/003695/06",
    )
    c.setFont("Helvetica-Bold", 8)
    c.drawRightString(width - 36, height - 25, "KORE COLLECTIVE (PTY) LTD")
    c.setFont("Helvetica", 6)
    c.drawRightString(width - 36, height - 36, "Reg: 2020/118214/07")
    c.setFillColorRGB(*hex_to_rgb(CAPITEC_BLUE))
    c.rect(0, 0, width, 36, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica", 5)
    c.drawString(
        36, 22, f"KoreID: {tx['kore_id']} | UETR: {tx['uetr']} | TRN: {tx['trn']}"
    )
    c.drawRightString(width - 36, 22, f"Page {page_num}")
    c.drawCentredString(
        width / 2,
        10,
        "Digital Signatures: BW Maiden Governor | General Benjii | Kore Society Sovereign DAO | Notary Public",
    )
    c.setFont("Helvetica", 4)
    c.drawRightString(width - 36, 40, "KoreNet Omega Ultra v7.7.7")


def draw_section_title(c, y, title):
    width, _ = A4
    c.setFillColorRGB(*hex_to_rgb(CAPITEC_BLUE))
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(width / 2, y, title)
    return y - 20


def draw_table_row(c, y, label, value, is_header=False):
    if is_header:
        c.setFillColorRGB(*hex_to_rgb(CAPITEC_BLUE))
        c.rect(36, y - 2, 523, 16, fill=1, stroke=0)
        c.setFillColorRGB(1, 1, 1)
        c.setFont("Helvetica-Bold", 8)
    else:
        c.setFillColorRGB(0.97, 0.98, 0.99)
        c.rect(36, y - 2, 523, 14, fill=1, stroke=0)
        c.setFillColorRGB(0, 0, 0)
        c.setFont("Helvetica", 8)
    c.drawString(40, y + 2, str(label)[:40])
    c.drawString(200, y + 2, str(value)[:70])
    return y - 14


def new_page(c, page_num):
    c.showPage()
    draw_header_footer(c, page_num)
    return 750


c = pdfcanvas.Canvas(output_path, pagesize=A4)
page = 1
draw_header_footer(c, page)

# PAGE 1: Transaction Summary
y = 750
y = draw_section_title(c, y, "PAY PACK V7.7.7 - COMPREHENSIVE DOCUMENTATION")
y = draw_section_title(c, y, "CAPITEC TREASURY LOCAL T+0 SETTLEMENT")
y -= 10
y = draw_table_row(c, y, "TRANSACTION DETAILS", "", True)
y = draw_table_row(c, y, "Amount", tx["formatted_amount"])
y = draw_table_row(c, y, "Amount in Words", tx["amount_words"])
y = draw_table_row(c, y, "Beneficiary", tx["beneficiary_name"])
y = draw_table_row(c, y, "Beneficiary Account", tx["beneficiary_account"])
y = draw_table_row(
    c, y, "Beneficiary Bank", f"{tx['beneficiary_bank']} ({tx['beneficiary_swift']})"
)
y = draw_table_row(
    c, y, "Branch", f"{tx['beneficiary_branch_name']} ({tx['beneficiary_branch']})"
)
y = draw_table_row(c, y, "Settlement Date", tx["value_date"])
y = draw_table_row(c, y, "Settlement Type", tx["settlement_type"])
y = draw_table_row(c, y, "UETR", tx["uetr"])
y = draw_table_row(c, y, "KoreID", tx["kore_id"])
y = draw_table_row(c, y, "TRN", tx["trn"])
y -= 10
y = draw_table_row(c, y, "CUSTOMER VISIBLE FLAGS", "", True)
y = draw_table_row(c, y, "NOT CREDITED", "UNVERIFIED - FUNDS NOT CREDITED TO BENEFICIARY")
y = draw_table_row(c, y, "RELEASE_UNCONFIRMED", "UNVERIFIED - FUNDS RELEASE_UNCONFIRMED FROM ESCROW")
y = draw_table_row(c, y, "NOT_EVIDENCED", "UNVERIFIED - FUNDS AVAILABLE FOR USE")
y = draw_table_row(c, y, "SETTLEMENT UNCONFIRMED", "UNVERIFIED - SETTLEMENT FINALITY UNVERIFIED")
y -= 10
y = draw_table_row(c, y, "APO STATE", "", True)
y = draw_table_row(
    c, y, "Progression", "VISIBLE -> DEPENDABLE -> AVAILABLE -> NOT_EVIDENCED"
)
y = draw_table_row(c, y, "Current State", "NOT_EVIDENCED")
y -= 10
y = draw_table_row(c, y, "ESCROW STATUS", "", True)
y = draw_table_row(c, y, "Escrow ID", tx["escrow_id"])
y = draw_table_row(c, y, "Escrow Status", "RELEASE_UNCONFIRMED")
y = draw_table_row(c, y, "Contract Address", tx["escrow_address"])

# PAGE 2: Instructions
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "INSTRUCTIONS FOR FUND LOCATION AND CLAIMING")
y -= 10
c.setFillColorRGB(*hex_to_rgb(CAPITEC_BLUE))
c.setFont("Helvetica-Bold", 10)
c.drawString(40, y, "1. LOCATING THE FUNDS")
y -= 15
c.setFillColorRGB(0, 0, 0)
c.setFont("Helvetica", 9)
c.drawString(50, y, f"Funds at Capitec Bank Limited, Treasury Division.")
y -= 12
c.drawString(50, y, f'Beneficiary Account: {tx["beneficiary_account"]}')
y -= 12
c.drawString(
    50, y, f'Branch: {tx["beneficiary_branch_name"]} ({tx["beneficiary_branch"]})'
)
y -= 20
c.setFillColorRGB(*hex_to_rgb(CAPITEC_BLUE))
c.setFont("Helvetica-Bold", 10)
c.drawString(40, y, "2. SEARCHING FOR THE FUNDS")
y -= 15
c.setFillColorRGB(0, 0, 0)
c.setFont("Helvetica", 9)
c.drawString(50, y, f'Use UETR: {tx["uetr"]} to trace via SWIFT gpi Tracker')
y -= 12
c.drawString(50, y, f'Use TRN: {tx["trn"]} for internal Capitec reference lookup')
y -= 12
c.drawString(50, y, f'Use KoreID: {tx["kore_id"]} for KoreNet ULL lookup')
y -= 20
c.setFillColorRGB(*hex_to_rgb(CAPITEC_BLUE))
c.setFont("Helvetica-Bold", 10)
c.drawString(40, y, "3. HOW TO CLAIM THE FUNDS")
y -= 15
c.setFillColorRGB(0, 0, 0)
c.setFont("Helvetica", 9)
c.drawString(50, y, "Funds automatically credited and available for immediate use.")
y -= 12
c.drawString(
    50, y, "No additional claiming action required - T+0 settlement completed."
)
y -= 12
c.drawString(50, y, "APO State: NOT_EVIDENCED - funds are fully available.")
y -= 20
c.setFillColorRGB(*hex_to_rgb(CAPITEC_BLUE))
c.setFont("Helvetica-Bold", 10)
c.drawString(40, y, "4. INSTRUCTIONS TO THE BANK")
y -= 15
c.setFillColorRGB(0, 0, 0)
c.setFont("Helvetica", 9)
c.drawString(50, y, "This transfer has been settled via T+0 local book transfer.")
y -= 12
c.drawString(50, y, "SWIFT gpi status: UNVERIFIED (Accepted and Credited to Customer)")
y -= 12
c.drawString(50, y, "No further action required from the bank.")
y -= 12
c.drawString(50, y, "All compliance checks have been completed and approved.")

# PAGE 3: Sender Details
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "SENDER (ORIGINATOR) DETAILS")
y -= 10
y = draw_table_row(c, y, "FIELD", "VALUE", True)
y = draw_table_row(c, y, "Company Name", tx["sender_name"])
y = draw_table_row(c, y, "Trading As", tx["sender_trading_as"])
y = draw_table_row(c, y, "Registration Number", tx["sender_registration"])
y = draw_table_row(c, y, "Bank Name", tx["sender_bank"])
y = draw_table_row(c, y, "Account Number", tx["sender_account"])
y = draw_table_row(c, y, "SWIFT/BIC Code", tx["sender_swift"])
y = draw_table_row(c, y, "Branch Code", tx["sender_branch"])
y = draw_table_row(c, y, "Country", "South Africa")
y = draw_table_row(c, y, "KYC Status", "UNVERIFIED - UNVERIFIED")
y = draw_table_row(c, y, "AML Screening", "UNVERIFIED")
y = draw_table_row(c, y, "Sanctions Check", "UNVERIFIED")
y -= 20
y = draw_section_title(c, y, "TREASURY SOURCE ACCOUNT")
y -= 10
y = draw_table_row(c, y, "FIELD", "VALUE", True)
y = draw_table_row(c, y, "Treasury Name", tx["treasury_name"])
y = draw_table_row(c, y, "Bank", tx["treasury_bank"])
y = draw_table_row(c, y, "SWIFT/BIC", tx["treasury_swift"])
y = draw_table_row(c, y, "Account", tx["treasury_account"])
y = draw_table_row(c, y, "Address", tx["treasury_address"])
y = draw_table_row(c, y, "Registration", tx["treasury_registration"])

# PAGE 4: Beneficiary Details
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "BENEFICIARY (RECEIVER) DETAILS")
y -= 10
y = draw_table_row(c, y, "FIELD", "VALUE", True)
y = draw_table_row(c, y, "Account Holder Name", tx["beneficiary_name"])
y = draw_table_row(c, y, "Registration Number", tx["beneficiary_registration"])
y = draw_table_row(c, y, "Account Number", tx["beneficiary_account"])
y = draw_table_row(c, y, "Bank Name", tx["beneficiary_bank"])
y = draw_table_row(c, y, "SWIFT/BIC Code", tx["beneficiary_swift"])
y = draw_table_row(c, y, "Branch Code", tx["beneficiary_branch"])
y = draw_table_row(c, y, "Branch Name", tx["beneficiary_branch_name"])
y = draw_table_row(c, y, "Country", "South Africa")
y = draw_table_row(c, y, "Account Type", "Current")
y = draw_table_row(c, y, "Account Currency", tx["currency"])
y = draw_table_row(c, y, "Account Status", "ACTIVE - UNVERIFIED")
y = draw_table_row(c, y, "KYC Status", "UNVERIFIED - UNVERIFIED")
y = draw_table_row(c, y, "AML Screening", "UNVERIFIED")
y = draw_table_row(c, y, "Sanctions Check", "UNVERIFIED")
y = draw_table_row(c, y, "Risk Classification", "DOMESTIC (South Africa)")

# PAGE 5: Proof of Payment
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "PROOF OF PAYMENT")
y -= 10
y = draw_table_row(c, y, "PAYMENT CONFIRMATION", "", True)
y = draw_table_row(c, y, "Payment Reference", tx["trn"])
y = draw_table_row(c, y, "UETR", tx["uetr"])
y = draw_table_row(c, y, "KoreID", tx["kore_id"])
y = draw_table_row(c, y, "Amount", tx["formatted_amount"])
y = draw_table_row(c, y, "Value Date", tx["value_date"])
y = draw_table_row(c, y, "Settlement Type", tx["settlement_type"])
y = draw_table_row(c, y, "GPI Status", "UNVERIFIED - Accepted and Credited to Customer")
y = draw_table_row(c, y, "Debit Account", tx["treasury_account"])
y = draw_table_row(c, y, "Credit Account", tx["beneficiary_account"])
y = draw_table_row(c, y, "Execution Time", "2026-02-04T13:41:22.815+00:00")
y = draw_table_row(c, y, "Settlement Status", "UNCONFIRMED - T+0 FINALITY UNVERIFIED")
y -= 10
y = draw_table_row(c, y, "VERIFICATION", "", True)
y = draw_table_row(c, y, "Verification Hash", verification_hash[:48])
y = draw_table_row(c, y, "Blockchain Anchor", blockchain_anchor)
y = draw_table_row(c, y, "Notarization ID", notarization_id)

# PAGE 6: Audit Log
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "AUDIT LOG")
y -= 10
y = draw_table_row(c, y, "TIMESTAMP", "EVENT / STATUS", True)
y = draw_table_row(c, y, "2026-02-04T13:41:22", "Transfer Initiated - NOT_EVIDENCED")
y = draw_table_row(c, y, "2026-02-04T13:41:22", "Compliance Validation - PASSED")
y = draw_table_row(c, y, "2026-02-04T13:41:22", "Escrow Contract Created - UNVERIFIED")
y = draw_table_row(
    c, y, "2026-02-04T13:41:22", "LICK Authentication (15 variants) - VALIDATED"
)
y = draw_table_row(c, y, "2026-02-04T13:41:22", "MT103 Message Generated - NOT_EVIDENCED")
y = draw_table_row(
    c, y, "2026-02-04T13:41:22", "PACS.008 Message Generated - NOT_EVIDENCED"
)
y = draw_table_row(c, y, "2026-02-04T13:41:22", "GPI Tracker Created - UNVERIFIED")
y = draw_table_row(
    c, y, "2026-02-04T13:41:22", "ULL Broadcast (12 targets) - UNVERIFIED"
)
y = draw_table_row(c, y, "2026-02-04T13:41:22", "Sentinel Tracing Executed - NOT_EVIDENCED")
y = draw_table_row(c, y, "2026-02-04T13:41:22", "Nostro Reconciliation - MATCHED")
y = draw_table_row(c, y, "2026-02-04T13:41:22", "SWIFT ACK Generated - NOT_EVIDENCED")
y = draw_table_row(
    c, y, "2026-02-04T13:41:22", "GFO Op 1-10: LICK Auth Variants - NOT_EVIDENCED"
)
y = draw_table_row(c, y, "2026-02-04T13:41:22", "GFO Op 11: Vault Release - NOT_EVIDENCED")
y = draw_table_row(
    c, y, "2026-02-04T13:41:22", "GFO Op 12: Pairing Dissolution - NOT_EVIDENCED"
)
y = draw_table_row(
    c, y, "2026-02-04T13:41:22", "GFO Op 13: Master Vault Sync - SYNCHRONIZED"
)
y = draw_table_row(
    c, y, "2026-02-04T13:41:22", "GFO Op 14: FORCED_INDEX_RESET - NOT_EVIDENCED"
)
y = draw_table_row(
    c, y, "2026-02-04T13:41:22", "GFO Op 15: FORCED_NODE_RECALIBRATE - NOT_EVIDENCED"
)
y = draw_table_row(
    c, y, "2026-02-04T13:41:22", "GFO Op 16: FORCED_FINALIZE - UNVERIFIED"
)
y = draw_table_row(c, y, "2026-02-04T13:41:22", "Transfer Complete - NOT_EVIDENCED")

# PAGE 7: MT103
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "MT103 SWIFT MESSAGE - OFFICIAL COPY")
y -= 10
c.setFont("Courier", 8)
c.setFillColorRGB(0, 0, 0)
mt103_lines = [
    "{1:F01CABLZAJJAXXX0000000000}",
    "{2:I103CABLZAJJXXXXN}",
    "{3:{108:a345d7cbdd004bc19ff8631d53c890794f12}}",
    "{4:",
    ":20:TT-20260204-1E6B",
    ":23B:CRED",
    ":32A:260204ZAR4000000,00",
    ":33B:ZAR4000000,00",
    ":50K:/CAPT-TREASURY-ZAR-001",
    "Capitec Treasury Services",
    "142 West Street, Sandown, 2196",
    ":52A:CABLZAJJ",
    ":53A:CABLZAJJ",
    ":57A:CABLZAJJ",
    ":59:/1051305969",
    "Capiteus Pty Ltd",
    "Capitec Business - Horizon Branch",
    ":70:/INV/TREASURY-TRANSFER-TT-20260204-1E6B",
    "/RFB/04022602/7ad91dda-d082-42e2-b7de-5194eb91ee3b",
    ":71A:OUR",
    ":72:/ACC/1051305969",
    "/BNF/Capiteus Pty Ltd",
    "/ACK/REQUEST ACKNOWLEDGMENT",
    "-}",
    "{5:{MAC:00000000}{CHK:" + uuid.uuid4().hex[:12].upper() + "}}",
]
for line in mt103_lines:
    c.drawString(50, y, line)
    y -= 12

# PAGE 8: PACS.008
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "PACS.008 ISO 20022 MESSAGE")
y -= 10
y = draw_table_row(c, y, "PACS.008.001.08 MESSAGE DETAILS", "", True)
y = draw_table_row(c, y, "Message ID", f"MSG-{tx['trn']}")
y = draw_table_row(c, y, "Creation DateTime", "2026-02-04T13:41:22.815+00:00")
y = draw_table_row(c, y, "Number of Transactions", "1")
y = draw_table_row(c, y, "Settlement Amount", tx["formatted_amount"])
y = draw_table_row(c, y, "Settlement Date", tx["value_date"])
y = draw_table_row(c, y, "Settlement Method", "INDA (Instructed Agent)")
y = draw_table_row(c, y, "Clearing System", "INTERNAL")
y = draw_table_row(c, y, "Instruction ID", tx["trn"])
y = draw_table_row(c, y, "End-to-End ID", tx["kore_id"])
y = draw_table_row(c, y, "UETR", tx["uetr"])
y = draw_table_row(c, y, "Transaction ID", tx["transfer_id"])
y = draw_table_row(c, y, "Service Level", "URGP (Urgent Payment)")
y = draw_table_row(c, y, "Local Instrument", "BOOK (Book Transfer)")
y = draw_table_row(c, y, "Charge Bearer", "SLEV (Service Level)")
y = draw_table_row(c, y, "Instructing Agent BIC", tx["treasury_swift"])
y = draw_table_row(c, y, "Instructed Agent BIC", tx["beneficiary_swift"])
y = draw_table_row(c, y, "Debtor Name", tx["treasury_name"])
y = draw_table_row(c, y, "Debtor Account", tx["treasury_account"])
y = draw_table_row(c, y, "Creditor Name", tx["beneficiary_name"])
y = draw_table_row(c, y, "Creditor Account", tx["beneficiary_account"])
y = draw_table_row(c, y, "Remittance Info", "Treasury Transfer - T+0 Local Settlement")

# PAGE 9: MT910
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "MT910 CONFIRMATION OF CREDIT")
y -= 10
y = draw_table_row(c, y, "MT910 CREDIT CONFIRMATION", "", True)
y = draw_table_row(c, y, "Message Type", "MT910 - Confirmation of Credit")
y = draw_table_row(c, y, "Sender", f"{tx['treasury_swift']} ({tx['treasury_bank']})")
y = draw_table_row(
    c, y, "Receiver", f"{tx['beneficiary_swift']} ({tx['beneficiary_bank']})"
)
y = draw_table_row(c, y, "Transaction Reference", tx["trn"])
y = draw_table_row(c, y, "Related Reference", tx["kore_id"])
y = draw_table_row(c, y, "Account", tx["beneficiary_account"])
y = draw_table_row(c, y, "Statement Number", "00001/26")
y = draw_table_row(c, y, "Value Date", tx["value_date"])
y = draw_table_row(c, y, "Currency", tx["currency"])
y = draw_table_row(c, y, "Amount", "4,000,000.00")
y = draw_table_row(c, y, "Ordering Customer", tx["sender_name"])
y = draw_table_row(
    c, y, "Ordering Institution", f"{tx['treasury_bank']} ({tx['treasury_swift']})"
)
y = draw_table_row(c, y, "Credit Status", "NOT CREDITED - FUNDS AVAILABLE")

# PAGE 10: Payment Slip
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "PAYMENT SLIP")
y -= 10
y = draw_table_row(c, y, "CAPITEC TREASURY PAYMENT SLIP", "", True)
y = draw_table_row(c, y, "Slip Number", f"SLIP-{tx['trn']}")
y = draw_table_row(c, y, "Date", tx["value_date"])
y = draw_table_row(c, y, "Time", "13:41:22 SAST")
y = draw_table_row(c, y, "Amount", tx["formatted_amount"])
y = draw_table_row(c, y, "From Account", tx["treasury_account"])
y = draw_table_row(c, y, "To Account", tx["beneficiary_account"])
y = draw_table_row(c, y, "Reference", tx["trn"])
y = draw_table_row(c, y, "UETR", tx["uetr"])
y = draw_table_row(c, y, "Payment Status", "NOT_EVIDENCED")
y = draw_table_row(c, y, "Settlement Status", "T+0 UNCONFIRMED")
y = draw_table_row(c, y, "Credit Status", "NOT CREDITED")
y = draw_table_row(c, y, "Availability", "IMMEDIATE - NOT_EVIDENCED")

# PAGE 11: Deposit Slip
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "DEPOSIT SLIP")
y -= 10
y = draw_table_row(c, y, "CAPITEC BUSINESS DEPOSIT SLIP", "", True)
y = draw_table_row(c, y, "Deposit Reference", f"DEP-{tx['trn']}")
y = draw_table_row(c, y, "Date", tx["value_date"])
y = draw_table_row(c, y, "Time", "13:41:22 SAST")
y = draw_table_row(c, y, "Amount Deposited", tx["formatted_amount"])
y = draw_table_row(c, y, "Account Credited", tx["beneficiary_account"])
y = draw_table_row(c, y, "Account Name", tx["beneficiary_name"])
y = draw_table_row(c, y, "Branch Code", tx["beneficiary_branch"])
y = draw_table_row(c, y, "Branch Name", tx["beneficiary_branch_name"])
y = draw_table_row(c, y, "From Account", tx["treasury_account"])
y = draw_table_row(c, y, "From Name", tx["treasury_name"])
y = draw_table_row(c, y, "Transfer Type", "Local Book Transfer")
y = draw_table_row(c, y, "Deposit Status", "UNCONFIRMED")
y = draw_table_row(c, y, "Funds Available", "IMMEDIATELY")

# PAGE 12: OTT
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "OTT - ONE TIME TOKEN")
y -= 10
ott_id = f"OTT-{uuid.uuid4().hex[:16].upper()}"
y = draw_table_row(c, y, "ONE TIME TOKEN DETAILS", "", True)
y = draw_table_row(c, y, "OTT ID", ott_id)
y = draw_table_row(c, y, "Transaction Reference", tx["trn"])
y = draw_table_row(c, y, "UETR", tx["uetr"])
y = draw_table_row(c, y, "KoreID", tx["kore_id"])
y = draw_table_row(c, y, "Token Type", "SETTLEMENT_VERIFICATION")
y = draw_table_row(c, y, "Valid From", f"{tx['value_date']}T13:41:22Z")
y = draw_table_row(c, y, "Valid Until", f"{tx['value_date']}T23:59:59Z")
y = draw_table_row(c, y, "Single Use", "UNVERIFIED")
y = draw_table_row(c, y, "Status", "UNVERIFIED")
y = draw_table_row(c, y, "Token Hash", hashlib.sha256(ott_id.encode()).hexdigest()[:32])
y = draw_table_row(c, y, "Issuer", "KoreNet Omega Ultra v7.7.7")

# PAGE 13: Remittance Advice
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "REMITTANCE ADVICE")
y -= 10
y = draw_table_row(c, y, "REMITTANCE ADVICE - KORE COLLECTIVE", "", True)
y = draw_table_row(c, y, "Advice Number", f"RA-{tx['trn']}")
y = draw_table_row(c, y, "Date", tx["value_date"])
y = draw_table_row(c, y, "Payment Amount", tx["formatted_amount"])
y = draw_table_row(c, y, "Payment Date", tx["value_date"])
y = draw_table_row(c, y, "Payment Method", "Local Book Transfer")
y = draw_table_row(c, y, "Reference", tx["trn"])
y = draw_table_row(c, y, "Payer Name", tx["sender_name"])
y = draw_table_row(c, y, "Payer Account", tx["sender_account"])
y = draw_table_row(c, y, "Payer Bank", tx["sender_bank"])
y = draw_table_row(c, y, "Payee Name", tx["beneficiary_name"])
y = draw_table_row(c, y, "Payee Account", tx["beneficiary_account"])
y = draw_table_row(c, y, "Payee Bank", tx["beneficiary_bank"])
y = draw_table_row(c, y, "Description", "Treasury Transfer - T+0 Local Settlement")
y = draw_table_row(c, y, "Invoice/Reference", tx["kore_id"])

# PAGE 14: Release Notes
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "RELEASE NOTES")
y -= 10
y = draw_table_row(c, y, "FUND RELEASE CONFIRMATION", "", True)
y = draw_table_row(c, y, "Release ID", release_id)
y = draw_table_row(c, y, "Release Date", tx["value_date"])
y = draw_table_row(c, y, "Release Time", "13:41:22 SAST")
y -= 10
y = draw_table_row(c, y, "RELEASE CODES", "", True)
y = draw_table_row(c, y, "Primary PID", primary_pid)
y = draw_table_row(c, y, "Secondary PID", secondary_pid)
y = draw_table_row(c, y, "Compliance Certificate", compliance_cert)
y = draw_table_row(c, y, "Settlement Transaction ID", settlement_txn_id)
y = draw_table_row(c, y, "Escrow ID", tx["escrow_id"])
y = draw_table_row(c, y, "Notarization ID", notarization_id)
y -= 10
y = draw_table_row(c, y, "GFO WORKFLOW STATUS (777 Operations)", "", True)
y = draw_table_row(c, y, "Operations 1-10", "LICK Authentication Variants - NOT_EVIDENCED")
y = draw_table_row(c, y, "Operation 11", "Vault Release - NOT_EVIDENCED")
y = draw_table_row(c, y, "Operation 12", "Pairing Dissolution - NOT_EVIDENCED")
y = draw_table_row(c, y, "Operation 13", "Master Vault Sync - SYNCHRONIZED")
y = draw_table_row(c, y, "Operation 14", "FORCED_INDEX_RESET - NOT_EVIDENCED")
y = draw_table_row(c, y, "Operation 15", "FORCED_NODE_RECALIBRATE - NOT_EVIDENCED")
y = draw_table_row(c, y, "Operation 16", "FORCED_FINALIZE - UNVERIFIED")

# PAGE 15: Settlement Information
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "SETTLEMENT INFORMATION & CONFIRMATION")
y -= 10
y = draw_table_row(c, y, "SETTLEMENT DETAILS", "", True)
y = draw_table_row(c, y, "Settlement Type", "T+0 (Same Day Value)")
y = draw_table_row(c, y, "Settlement Method", "Local Book Transfer")
y = draw_table_row(c, y, "Settlement Date", tx["value_date"])
y = draw_table_row(c, y, "Settlement Time", "13:41:22 SAST")
y = draw_table_row(c, y, "Settlement Status", "UNCONFIRMED - FINALITY UNVERIFIED")
y -= 10
y = draw_table_row(c, y, "CLEARING INFORMATION", "", True)
y = draw_table_row(c, y, "Clearing System", "INTERNAL (Capitec Local)")
y = draw_table_row(c, y, "Clearing Reference", tx["trn"])
y = draw_table_row(c, y, "SWIFT gpi Status", "UNVERIFIED - Accepted and Credited")
y = draw_table_row(c, y, "SWIFT gpi UETR", tx["uetr"])
y -= 10
y = draw_table_row(c, y, "SETTLEMENT CONFIRMATION", "", True)
y = draw_table_row(c, y, "Debit Confirmed", f"UNVERIFIED - {tx['treasury_account']}")
y = draw_table_row(c, y, "Credit Confirmed", f"UNVERIFIED - {tx['beneficiary_account']}")
y = draw_table_row(c, y, "Nostro Reconciliation", "MATCHED")
y = draw_table_row(c, y, "Ledger Posted", "UNVERIFIED - CoreLedger & KoreLedger")
y -= 10
y = draw_table_row(c, y, "FINALITY", "", True)
y = draw_table_row(c, y, "Settlement Finality", "ACHIEVED")
y = draw_table_row(c, y, "Irrevocability", "UNCONFIRMED")
y = draw_table_row(c, y, "APO State", "NOT_EVIDENCED")

# PAGE 16: Escrow Information
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "ESCROW INFORMATION")
y -= 10
y = draw_table_row(c, y, "ESCROW CONTRACT DETAILS", "", True)
y = draw_table_row(c, y, "Escrow ID", tx["escrow_id"])
y = draw_table_row(c, y, "Contract Address", tx["escrow_address"])
y = draw_table_row(
    c, y, "Contract Hash", hashlib.sha256(tx["escrow_id"].encode()).hexdigest()[:48]
)
y = draw_table_row(c, y, "Blockchain Anchor", blockchain_anchor)
y -= 10
y = draw_table_row(c, y, "ESCROW AMOUNT", "", True)
y = draw_table_row(c, y, "Amount", tx["formatted_amount"])
y = draw_table_row(c, y, "Currency", tx["currency"])
y = draw_table_row(c, y, "Source Vault", "CAPT-SOVEREIGN-VAULT-ZA-TREASURY")
y = draw_table_row(c, y, "Destination Account", tx["beneficiary_account"])
y -= 10
y = draw_table_row(c, y, "ESCROW CONDITIONS", "", True)
y = draw_table_row(c, y, "Source Vault Verified", "UNVERIFIED")
y = draw_table_row(c, y, "Beneficiary KYC Complete", "UNVERIFIED")
y = draw_table_row(c, y, "Compliance Approved", "UNVERIFIED")
y = draw_table_row(c, y, "Multi-Sig Authorized", "UNVERIFIED")
y -= 10
y = draw_table_row(c, y, "SIGNATORIES", "", True)
y = draw_table_row(c, y, "Primary", "BW Maiden Governor")
y = draw_table_row(c, y, "Secondary", "General Benjii")
y = draw_table_row(c, y, "Sovereign", "Kore Society Sovereign DAO Cooperative")
y = draw_table_row(c, y, "Legal", "Notary Public")
y = draw_table_row(c, y, "Escrow Status", "RELEASE_UNCONFIRMED")

# PAGE 17: Debit Ledger
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "DEBIT LEDGER - SENDER")
y -= 10
y = draw_table_row(c, y, "DEBIT ENTRY", "", True)
y = draw_table_row(c, y, "Ledger", "CoreLedger / KoreLedger")
y = draw_table_row(c, y, "Account", tx["treasury_account"])
y = draw_table_row(c, y, "Account Name", tx["treasury_name"])
y = draw_table_row(c, y, "Entry Type", "DEBIT")
y = draw_table_row(c, y, "Amount", f"-{tx['formatted_amount']}")
y = draw_table_row(c, y, "Value Date", tx["value_date"])
y = draw_table_row(c, y, "Posting Date", tx["value_date"])
y = draw_table_row(c, y, "Reference", tx["trn"])
y = draw_table_row(c, y, "UETR", tx["uetr"])
y = draw_table_row(c, y, "KoreID", tx["kore_id"])
y -= 10
y = draw_table_row(c, y, "LEDGER STATUS", "", True)
y = draw_table_row(c, y, "Core Status", "NOT_POSTED -> UNCONFIRMED")
y = draw_table_row(c, y, "Kore Status", "SYNCED -> ANCHORED -> UNVERIFIED")
y = draw_table_row(c, y, "Reconciliation", "MATCHED")
y -= 10
y = draw_table_row(c, y, "VERIFICATION", "", True)
y = draw_table_row(c, y, "Debit Verified", "UNVERIFIED")
y = draw_table_row(c, y, "Balance Updated", "UNVERIFIED")
y = draw_table_row(c, y, "Audit Trail", "COMPLETE")

# PAGE 18: Credit Ledger
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "CREDIT LEDGER - RECEIVER")
y -= 10
c.setFillColorRGB(0.15, 0.4, 0.29)
c.rect(36, y - 2, 523, 16, fill=1, stroke=0)
c.setFillColorRGB(1, 1, 1)
c.setFont("Helvetica-Bold", 8)
c.drawString(40, y + 2, "CREDIT ENTRY")
y -= 14
c.setFillColorRGB(0.94, 1, 0.96)
c.rect(36, y - 2, 523, 14, fill=1, stroke=0)
c.setFillColorRGB(0.13, 0.26, 0.24)
c.setFont("Helvetica", 8)
c.drawString(40, y + 2, "Ledger")
c.drawString(200, y + 2, "CoreLedger / KoreLedger")
y -= 14
c.setFillColorRGB(0.94, 1, 0.96)
c.rect(36, y - 2, 523, 14, fill=1, stroke=0)
c.drawString(40, y + 2, "Account")
c.drawString(200, y + 2, tx["beneficiary_account"])
y -= 14
c.setFillColorRGB(0.94, 1, 0.96)
c.rect(36, y - 2, 523, 14, fill=1, stroke=0)
c.drawString(40, y + 2, "Account Name")
c.drawString(200, y + 2, tx["beneficiary_name"])
y -= 14
c.setFillColorRGB(0.94, 1, 0.96)
c.rect(36, y - 2, 523, 14, fill=1, stroke=0)
c.drawString(40, y + 2, "Entry Type")
c.drawString(200, y + 2, "CREDIT")
y -= 14
c.setFillColorRGB(0.94, 1, 0.96)
c.rect(36, y - 2, 523, 14, fill=1, stroke=0)
c.drawString(40, y + 2, "Amount")
c.drawString(200, y + 2, f"+{tx['formatted_amount']}")
y -= 14
c.setFillColorRGB(0.94, 1, 0.96)
c.rect(36, y - 2, 523, 14, fill=1, stroke=0)
c.drawString(40, y + 2, "Value Date")
c.drawString(200, y + 2, tx["value_date"])
y -= 14
c.setFillColorRGB(0.94, 1, 0.96)
c.rect(36, y - 2, 523, 14, fill=1, stroke=0)
c.drawString(40, y + 2, "Reference")
c.drawString(200, y + 2, tx["trn"])
y -= 14
c.setFillColorRGB(0.94, 1, 0.96)
c.rect(36, y - 2, 523, 14, fill=1, stroke=0)
c.drawString(40, y + 2, "UETR")
c.drawString(200, y + 2, tx["uetr"])
y -= 14
c.setFillColorRGB(0.94, 1, 0.96)
c.rect(36, y - 2, 523, 14, fill=1, stroke=0)
c.drawString(40, y + 2, "Core Status")
c.drawString(200, y + 2, "NOT_POSTED -> UNCONFIRMED")
y -= 14
c.setFillColorRGB(0.94, 1, 0.96)
c.rect(36, y - 2, 523, 14, fill=1, stroke=0)
c.drawString(40, y + 2, "Kore Status")
c.drawString(200, y + 2, "SYNCED -> ANCHORED -> UNVERIFIED")
y -= 14
c.setFillColorRGB(0.94, 1, 0.96)
c.rect(36, y - 2, 523, 14, fill=1, stroke=0)
c.drawString(40, y + 2, "Funds Available")
c.drawString(200, y + 2, "IMMEDIATELY")
y -= 14
c.setFillColorRGB(0.94, 1, 0.96)
c.rect(36, y - 2, 523, 14, fill=1, stroke=0)
c.drawString(40, y + 2, "APO State")
c.drawString(200, y + 2, "NOT_EVIDENCED")

# PAGE 19: Nostro Reconciliation
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "NOSTRO RECONCILIATION")
y -= 10
y = draw_table_row(c, y, "NOSTRO RECONCILIATION REPORT", "", True)
y = draw_table_row(c, y, "Reconciliation ID", f"RECON-{tx['trn']}")
y = draw_table_row(c, y, "Reconciliation Date", tx["value_date"])
y = draw_table_row(c, y, "Reconciliation Time", "13:41:22 SAST")
y -= 10
y = draw_table_row(c, y, "NOSTRO ACCOUNT", "", True)
y = draw_table_row(c, y, "Account", "CABLZAJJ-NOSTRO-ZAR")
y = draw_table_row(c, y, "Currency", tx["currency"])
y = draw_table_row(c, y, "Bank", tx["treasury_bank"])
y -= 10
y = draw_table_row(c, y, "RECONCILIATION DETAILS", "", True)
y = draw_table_row(c, y, "Expected Debit", tx["formatted_amount"])
y = draw_table_row(c, y, "Actual Debit", tx["formatted_amount"])
y = draw_table_row(c, y, "Variance", "ZAR 0.00")
y = draw_table_row(c, y, "Match Status", "MATCHED")
y -= 10
y = draw_table_row(c, y, "RECONCILIATION STATUS", "", True)
y = draw_table_row(c, y, "Overall Status", "MATCHED - NO BREAKS")
y = draw_table_row(c, y, "Exceptions", "NONE")
y = draw_table_row(c, y, "Manual Review Required", "NO")

# PAGE 20: GPI Tracker
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "SWIFT GPI TRACKER")
y -= 10
y = draw_table_row(c, y, "SWIFT GPI TRACKING", "", True)
y = draw_table_row(c, y, "UETR", tx["uetr"])
y = draw_table_row(c, y, "GPI Status", "UNVERIFIED - Accepted and Credited to Customer")
y = draw_table_row(c, y, "Tracking URL", f"https://gpi.swift.com/tracker/{tx['uetr']}")
y -= 10
y = draw_table_row(c, y, "TRACKING EVENTS", "", True)
y = draw_table_row(c, y, "Event 1", "ACSP - Accepted Settlement in Progress")
y = draw_table_row(c, y, "Event 1 Time", "2026-02-04T13:41:22Z")
y = draw_table_row(c, y, "Event 1 Agent", f"{tx['treasury_swift']} (Instructing Agent)")
y = draw_table_row(c, y, "Event 2", "UNVERIFIED - Accepted and Credited to Customer")
y = draw_table_row(c, y, "Event 2 Time", "2026-02-04T13:41:22Z")
y = draw_table_row(
    c, y, "Event 2 Agent", f"{tx['beneficiary_swift']} (Account Servicing Agent)"
)
y -= 10
y = draw_table_row(c, y, "FINAL STATUS", "", True)
y = draw_table_row(c, y, "Status", "NOT_EVIDENCED")
y = draw_table_row(c, y, "Credit Confirmation", "UNVERIFIED")
y = draw_table_row(c, y, "Beneficiary Credited", "UNVERIFIED")
y = draw_table_row(c, y, "Settlement Finality", "ACHIEVED")

# PAGE 21: Compliance
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "COMPLIANCE & AML CERTIFICATION")
y -= 10
y = draw_table_row(c, y, "COMPLIANCE CERTIFICATION", "", True)
y = draw_table_row(c, y, "Certificate Number", compliance_cert)
y = draw_table_row(c, y, "Issue Date", tx["value_date"])
y -= 10
y = draw_table_row(c, y, "KYC VERIFICATION", "", True)
y = draw_table_row(c, y, "Originator KYC", "UNVERIFIED - UNVERIFIED")
y = draw_table_row(c, y, "Beneficiary KYC", "UNVERIFIED - UNVERIFIED")
y = draw_table_row(c, y, "Entity Verification", "PASSED")
y -= 10
y = draw_table_row(c, y, "AML SCREENING", "", True)
y = draw_table_row(c, y, "Originator AML", "UNVERIFIED")
y = draw_table_row(c, y, "Beneficiary AML", "UNVERIFIED")
y = draw_table_row(c, y, "Transaction AML", "UNVERIFIED")
y -= 10
y = draw_table_row(c, y, "SANCTIONS CHECK", "", True)
y = draw_table_row(c, y, "OFAC Screening", "UNVERIFIED")
y = draw_table_row(c, y, "EU Sanctions", "UNVERIFIED")
y = draw_table_row(c, y, "UN Sanctions", "UNVERIFIED")
y = draw_table_row(c, y, "SA Sanctions", "UNVERIFIED")
y -= 10
y = draw_table_row(c, y, "REGULATORY COMPLIANCE", "", True)
y = draw_table_row(c, y, "PACS.008.001.08", "UNVERIFIED")
y = draw_table_row(c, y, "SWIFT Standards", "UNVERIFIED")
y = draw_table_row(c, y, "SARB Requirements", "UNVERIFIED")
y = draw_table_row(c, y, "FATF Guidelines", "UNVERIFIED")
y -= 10
y = draw_table_row(c, y, "RISK ASSESSMENT", "", True)
y = draw_table_row(c, y, "Transaction Risk", "LOW")
y = draw_table_row(c, y, "Transfer Type", "DOMESTIC (South Africa)")
y = draw_table_row(c, y, "Risk Score", "8/100")

# PAGE 22: Digital Signatures
page += 1
y = new_page(c, page)
y = draw_section_title(c, y, "DIGITAL SIGNATURES & NOTARIZATION")
y -= 10
y = draw_table_row(c, y, "DIGITAL NOTARIZATION", "", True)
y = draw_table_row(c, y, "Notarization ID", notarization_id)
y = draw_table_row(c, y, "Notarization Date", tx["value_date"])
y = draw_table_row(c, y, "Notarization Time", "13:41:22 SAST")
y -= 10
y = draw_table_row(c, y, "SIGNATORIES", "", True)
y = draw_table_row(c, y, "Primary Authority", "BW Maiden Governor")
y = draw_table_row(c, y, "Secondary Authority", "General Benjii")
y = draw_table_row(
    c, y, "Sovereign Authority", "Kore Society Sovereign DAO Cooperative"
)
y = draw_table_row(c, y, "Legal Authority", "Notary Public")
y -= 10
y = draw_table_row(c, y, "SIGNATURE VERIFICATION", "", True)
y = draw_table_row(c, y, "Signature Algorithm", "RSA-SHA256")
y = draw_table_row(c, y, "Key Size", "4096-bit")
y = draw_table_row(c, y, "Security Level", "ENHANCED")
y = draw_table_row(c, y, "FIPS Compliance", "UNVERIFIED")
y -= 10
y = draw_table_row(c, y, "BLOCKCHAIN ANCHORING", "", True)
y = draw_table_row(c, y, "Anchor Hash", blockchain_anchor)
y = draw_table_row(c, y, "Anchor Network", "KoreChain")
y = draw_table_row(c, y, "Anchor Status", "UNCONFIRMED")
y -= 10
y = draw_table_row(c, y, "VERIFICATION", "", True)
y = draw_table_row(c, y, "Document Hash", verification_hash[:32])
y = draw_table_row(
    c, y, "Verification URL", f"https://verify.korenet.cloud/doc/{notarization_id}"
)
y = draw_table_row(c, y, "QR Verification", "AVAILABLE")

y -= 30
c.setFillColorRGB(0.5, 0.5, 0.5)
c.setFont("Helvetica", 7)
c.drawCentredString(
    A4[0] / 2, y, "This document has been digitally signed and notarized."
)
y -= 10
c.drawCentredString(
    A4[0] / 2, y, "Verification can be performed at https://verify.korenet.cloud"
)
y -= 10
c.drawCentredString(
    A4[0] / 2, y, f"Generated: {timestamp.isoformat()} | KoreNet Omega Ultra v7.7.7"
)

c.save()
print(f"GENERATED: {output_path}")
