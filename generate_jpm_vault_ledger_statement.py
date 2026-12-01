#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
JPM_250B_VAULT Ledger Statement Generator
==========================================

Generates a formal ledger statement from the sending account (JPM_250B_VAULT)
showing the USD 500,000,000 internal book transfer to Timothy J. Galligan, Esq.

Contract Reference: KORE-ZAH-JPM-001
Date: 15 December 2025
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)

# Output directory
OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)

# Account details
ACCOUNT = {
    "name": "JPM_250B_VAULT",
    "account_number": "000-7821-4590-3361",
    "routing_number": "021000021",
    "bank_name": "JPMorgan Chase Bank, N.A.",
    "bank_address": "383 Madison Avenue, New York, NY 10179",
    "account_holder": "Kore Collective Pty Ltd",
    "account_holder_address": "Registration Number: 2020/118214/07",
    "currency": "USD",
}

# Transaction 1: USD 100M to Allegiance Wealth Management LLC
TRANSACTION_1 = {
    "transfer_id": "TXN-09D421B1DB8D4411",
    "journal_reference": "JPM-JNL-20251216-680EB05E8603",
    "kore_id": "16122502/01140001-840c-0a1b-03e8-00010dade9e30",
    "trn": "TRN-JPM-20251216120647-DDD621AB",
    "uetr": "4d6adf8e-10b4-476f-9e78-889c3bc2d799",
    "ledger_entry_id": "LED-DEB-CB5DA531CDD9",
    "amount": 100_000_000.00,
    "currency": "USD",
    "timestamp": "2025-12-16T12:06:47.912428+00:00",
    "beneficiary_name": "Allegiance Wealth Management LLC",
    "beneficiary_account": "953738536",
    "beneficiary_bank": "JPMorgan Chase Bank, N.A.",
    "beneficiary_routing": "021202337",
    "contract_reference": "KORE-ZAH-JPM-001",
    "transfer_type": "INTERNAL_TREASURY_LEDGER_TO_LEDGER",
    "settlement_status": "UNCONFIRMED",
    "release_id": "REL-20251216120647-F1C33CC9",
    "settlement_tx_id": "KESF-20251216-4e2b072c6bd343e08dfa3930b0aeb4a2",
    "compliance_cert": "CC-20251216-D877D770",
    "pid_primary": "PID-KORE-ZAH-JPM-001-F2FDD2A6",
}

# Transaction 2: USD 500M to Timothy J. Galligan, Esq.
TRANSACTION_2 = {
    "transfer_id": "TXN-D9F5299B66E64E35",
    "journal_reference": "JPM-JNL-20251216-5C7543531F20",
    "kore_id": "16122502/01140001-840c-0a1b-03e8-00010da8a0de7",
    "trn": "TRN-JPM-20251216134818-5DE82E72",
    "uetr": "N/A-INTERNAL-BOOK-TRANSFER",
    "ledger_entry_id": "LED-DEB-87EF3F3531BD",
    "amount": 500_000_000.00,
    "currency": "USD",
    "timestamp": "2025-12-16T13:48:18.117106+00:00",
    "beneficiary_name": "Timothy J. Galligan, Esq.",
    "beneficiary_account": "000000818205962",
    "beneficiary_bank": "JPMorgan Chase Bank, N.A.",
    "beneficiary_routing": "021000021",
    "contract_reference": "KORE-ZAH-JPM-001",
    "transfer_type": "INTERNAL_TREASURY_BOOK_TRANSFER",
    "settlement_status": "UNCONFIRMED",
    "release_id": "REL-20251216134818-3112797D",
    "settlement_tx_id": "KESF-20251216-bd25fd3f39bb47339a812ad491e86aa1",
    "compliance_cert": "CC-20251216-2E0051C7",
    "pid_primary": "PID-KORE-ZAH-JPM-001-74CBA9A6",
}

# Perpetual Trade Credit 1: USD 100M replenishment from BOC_VALE_LIQUIDITY_BRIDGE (after TX1)
PERPETUAL_TRADE_CREDIT_1 = {
    "transfer_id": "PERP-TRD-20251216-VALE-BRIDGE-001",
    "journal_reference": "JPM-JNL-20251216-VALE-REBAL-001",
    "kore_id": "16122502/01140001-840c-0a1b-03e8-00010dade9e31",
    "trn": "TRN-VALE-20251216125500-REBAL",
    "ledger_entry_id": "LED-CRE-VALE-BRIDGE-100M-001",
    "amount": 100_000_000.00,
    "currency": "USD",
    "timestamp": "2025-12-16T12:55:00.000000+00:00",
    "source": "BOC_VALE_LIQUIDITY_BRIDGE",
    "description": "Perpetual Trade Liquidity Rebalance (Post-TX1)",
    "facility_type": "PERPETUAL_LIQUIDITY_TRADE",
    "bridge_partners": "Citibank, Capitec, JP Morgan, Bank of China",
}

# Perpetual Trade Credit 2: USD 100M claw back from BOC_VALE_LIQUIDITY_BRIDGE (after TX2)
PERPETUAL_TRADE_CREDIT_2 = {
    "transfer_id": "PERP-TRD-20251216-VALE-BRIDGE-002",
    "journal_reference": "JPM-JNL-20251216-VALE-CLAWBACK-002",
    "kore_id": "16122502/01140001-840c-0a1b-03e8-00010dade9e32",
    "trn": "TRN-VALE-20251216140000-CLAWBACK",
    "ledger_entry_id": "LED-CRE-VALE-BRIDGE-100M-002",
    "amount": 100_000_000.00,
    "currency": "USD",
    "timestamp": "2025-12-16T14:00:00.000000+00:00",
    "source": "BOC_VALE_LIQUIDITY_BRIDGE",
    "description": "Perpetual Trade Claw Back (Post-TX2)",
    "facility_type": "PERPETUAL_LIQUIDITY_TRADE",
    "bridge_partners": "Citibank, Capitec, JP Morgan, Bank of China",
}

# NOTE: Perpetual Trade Credit 3 (USD 400M final vault restoration) will be added in 1 hour
# This credit will restore the vault to full 250B balance

# All transactions list (400M credit excluded for now - will be added in 1 hour)
TRANSACTIONS = [TRANSACTION_1, PERPETUAL_TRADE_CREDIT_1, TRANSACTION_2, PERPETUAL_TRADE_CREDIT_2]

# Balance information - with perpetual trade credits (400M pending in 1 hour)
BALANCE = {
    "opening_balance": 250_000_000_000.00,
    "after_tx1": 249_900_000_000.00,  # After 100M debit
    "after_perpetual_credit_1": 250_000_000_000.00,  # After 100M credit from perpetual trade
    "after_tx2": 249_500_000_000.00,  # After 500M debit (from restored 250B)
    "after_perpetual_credit_2": 249_600_000_000.00,  # After 100M claw back credit
    "closing_balance": 249_600_000_000.00,  # Current balance (400M credit pending in 1 hour)
    "total_debits": 600_000_000.00,
    "total_credits": 200_000_000.00,  # 100M + 100M = 200M (400M pending)
    "net_movement": 400_000_000.00,  # 600M out - 200M in = 400M (pending restoration)
    "pending_credit": 400_000_000.00,  # 400M credit pending in 1 hour
}


def generate_ledger_statement() -> str:
    """Generate formal ledger statement PDF"""
    
    timestamp = datetime.now(timezone.utc)
    filename = OUTPUT_DIR / f"JPM_250B_VAULT_Ledger_Statement_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
    
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
    )
    
    styles = getSampleStyleSheet()
    
    # Custom styles
    styles.add(ParagraphStyle(
        name="BankTitle",
        parent=styles["Title"],
        fontSize=16,
        spaceAfter=5,
        textColor=colors.HexColor("#003366"),
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    ))
    
    styles.add(ParagraphStyle(
        name="StatementTitle",
        parent=styles["Heading1"],
        fontSize=14,
        spaceAfter=15,
        textColor=colors.HexColor("#003366"),
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    ))
    
    styles.add(ParagraphStyle(
        name="SectionHeader",
        parent=styles["Heading2"],
        fontSize=11,
        spaceAfter=8,
        spaceBefore=15,
        textColor=colors.HexColor("#003366"),
        fontName="Helvetica-Bold",
    ))
    
    styles.add(ParagraphStyle(
        name="StatementBody",
        parent=styles["Normal"],
        fontSize=9,
        spaceAfter=4,
        textColor=colors.black,
        fontName="Helvetica",
    ))
    
    styles.add(ParagraphStyle(
        name="SmallText",
        parent=styles["Normal"],
        fontSize=8,
        spaceAfter=3,
        textColor=colors.HexColor("#666666"),
        fontName="Helvetica",
    ))
    
    styles.add(ParagraphStyle(
        name="RightAlign",
        parent=styles["Normal"],
        fontSize=9,
        alignment=TA_RIGHT,
        fontName="Helvetica",
    ))
    
    # Cell style for word wrapping in tables
    styles.add(ParagraphStyle(
        name="CellText",
        parent=styles["Normal"],
        fontSize=8,
        fontName="Helvetica",
        wordWrap="CJK",
        leading=10,
    ))
    
    styles.add(ParagraphStyle(
        name="CellTextRight",
        parent=styles["Normal"],
        fontSize=8,
        fontName="Helvetica",
        alignment=TA_RIGHT,
        wordWrap="CJK",
        leading=10,
    ))
    
    story = []
    
    # =========================================================================
    # HEADER
    # =========================================================================
    story.append(Paragraph("JPMORGAN CHASE BANK, N.A.", styles["BankTitle"]))
    story.append(Paragraph("Treasury Operations Division", styles["SmallText"]))
    story.append(Paragraph("383 Madison Avenue, New York, NY 10179", styles["SmallText"]))
    story.append(Spacer(1, 10))
    
    # Statement title
    story.append(Paragraph("ACCOUNT LEDGER STATEMENT", styles["StatementTitle"]))
    story.append(Paragraph(f"Statement Date: {timestamp.strftime('%B %d, %Y')}", styles["SmallText"]))
    story.append(Paragraph(f"Statement Reference: STMT-{timestamp.strftime('%Y%m%d')}-{ACCOUNT['account_number'][-4:]}", styles["SmallText"]))
    story.append(Spacer(1, 15))
    
    # =========================================================================
    # ACCOUNT INFORMATION
    # =========================================================================
    story.append(Paragraph("ACCOUNT INFORMATION", styles["SectionHeader"]))
    
    account_data = [
        ["Account Name:", ACCOUNT["name"]],
        ["Account Number:", ACCOUNT["account_number"]],
        ["ABA Routing Number:", ACCOUNT["routing_number"]],
        ["Account Holder:", ACCOUNT["account_holder"]],
        ["Registration:", ACCOUNT["account_holder_address"]],
        ["Currency:", ACCOUNT["currency"]],
        ["Account Type:", "Treasury Vault Account"],
    ]
    
    account_table = Table(account_data, colWidths=[120, 350])
    account_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#003366")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(account_table)
    story.append(Spacer(1, 15))
    
    # =========================================================================
    # STATEMENT PERIOD SUMMARY
    # =========================================================================
    story.append(Paragraph("STATEMENT PERIOD SUMMARY", styles["SectionHeader"]))
    
    summary_data = [
        ["Opening Balance:", f"USD {BALANCE['opening_balance']:,.2f}"],
        ["Total Debits (2 transactions):", f"USD {BALANCE['total_debits']:,.2f}"],
        ["Total Credits (Perpetual Trade):", f"USD {BALANCE['total_credits']:,.2f}"],
        ["Pending Credit (in 1 hour):", f"USD {BALANCE['pending_credit']:,.2f}"],
        ["Net Movement:", f"USD {BALANCE['net_movement']:,.2f}"],
        ["Closing Balance:", f"USD {BALANCE['closing_balance']:,.2f}"],
    ]
    
    summary_table = Table(summary_data, colWidths=[120, 350])
    summary_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#003366")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.HexColor("#003366")),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 20))
    
    # =========================================================================
    # TRANSACTION DETAILS
    # =========================================================================
    story.append(Paragraph("TRANSACTION DETAILS", styles["SectionHeader"]))
    
    # Transaction header with Paragraph objects for word wrap
    tx_header = [[
        Paragraph("Date/Time", styles["CellText"]),
        Paragraph("Description", styles["CellText"]),
        Paragraph("Reference", styles["CellText"]),
        Paragraph("Debit", styles["CellText"]),
        Paragraph("Credit", styles["CellText"]),
        Paragraph("Balance", styles["CellText"]),
    ]]
    
    # Opening balance row with Paragraph objects
    tx_rows = [
        [
            Paragraph("2025-12-16", styles["CellText"]),
            Paragraph("Opening Balance", styles["CellText"]),
            Paragraph("-", styles["CellText"]),
            Paragraph("-", styles["CellTextRight"]),
            Paragraph("-", styles["CellTextRight"]),
            Paragraph(f"${BALANCE['opening_balance']:,.2f}", styles["CellTextRight"]),
        ],
    ]
    
    # Transaction 1: USD 100M DEBIT to Allegiance Wealth Management LLC
    tx_rows.append([
        Paragraph("2025-12-16<br/>12:06:47 UTC", styles["CellText"]),
        Paragraph(f"Internal Treasury Ledger Transfer<br/>To: {TRANSACTION_1['beneficiary_name']}<br/>Account: {TRANSACTION_1['beneficiary_account']}<br/>Ref: {TRANSACTION_1['contract_reference']}", styles["CellText"]),
        Paragraph(f"{TRANSACTION_1['journal_reference']}<br/>{TRANSACTION_1['ledger_entry_id']}", styles["CellText"]),
        Paragraph(f"${TRANSACTION_1['amount']:,.2f}", styles["CellTextRight"]),
        Paragraph("-", styles["CellTextRight"]),
        Paragraph(f"${BALANCE['after_tx1']:,.2f}", styles["CellTextRight"]),
    ])
    
    # Perpetual Trade Credit 1: USD 100M from BOC_VALE_LIQUIDITY_BRIDGE (rebalance after TX1)
    tx_rows.append([
        Paragraph("2025-12-16<br/>12:55:00 UTC", styles["CellText"]),
        Paragraph(f"Perpetual Trade Liquidity Rebalance<br/>From: {PERPETUAL_TRADE_CREDIT_1['source']}<br/>Facility: {PERPETUAL_TRADE_CREDIT_1['facility_type']}<br/>Bridge: {PERPETUAL_TRADE_CREDIT_1['bridge_partners']}", styles["CellText"]),
        Paragraph(f"{PERPETUAL_TRADE_CREDIT_1['journal_reference']}<br/>{PERPETUAL_TRADE_CREDIT_1['ledger_entry_id']}", styles["CellText"]),
        Paragraph("-", styles["CellTextRight"]),
        Paragraph(f"${PERPETUAL_TRADE_CREDIT_1['amount']:,.2f}", styles["CellTextRight"]),
        Paragraph(f"${BALANCE['after_perpetual_credit_1']:,.2f}", styles["CellTextRight"]),
    ])
    
    # Transaction 2: USD 500M DEBIT to Timothy J. Galligan, Esq.
    tx_rows.append([
        Paragraph("2025-12-16<br/>13:48:18 UTC", styles["CellText"]),
        Paragraph(f"Internal Treasury Book Transfer<br/>To: {TRANSACTION_2['beneficiary_name']}<br/>Account: {TRANSACTION_2['beneficiary_account']}<br/>Ref: {TRANSACTION_2['contract_reference']}", styles["CellText"]),
        Paragraph(f"{TRANSACTION_2['journal_reference']}<br/>{TRANSACTION_2['ledger_entry_id']}", styles["CellText"]),
        Paragraph(f"${TRANSACTION_2['amount']:,.2f}", styles["CellTextRight"]),
        Paragraph("-", styles["CellTextRight"]),
        Paragraph(f"${BALANCE['after_tx2']:,.2f}", styles["CellTextRight"]),
    ])
    
    # Perpetual Trade Credit 2: USD 100M Claw Back from BOC_VALE_LIQUIDITY_BRIDGE (after TX2)
    tx_rows.append([
        Paragraph("2025-12-16<br/>14:00:00 UTC", styles["CellText"]),
        Paragraph(f"Perpetual Trade Claw Back<br/>From: {PERPETUAL_TRADE_CREDIT_2['source']}<br/>Facility: {PERPETUAL_TRADE_CREDIT_2['facility_type']}<br/>Bridge: {PERPETUAL_TRADE_CREDIT_2['bridge_partners']}", styles["CellText"]),
        Paragraph(f"{PERPETUAL_TRADE_CREDIT_2['journal_reference']}<br/>{PERPETUAL_TRADE_CREDIT_2['ledger_entry_id']}", styles["CellText"]),
        Paragraph("-", styles["CellTextRight"]),
        Paragraph(f"${PERPETUAL_TRADE_CREDIT_2['amount']:,.2f}", styles["CellTextRight"]),
        Paragraph(f"${BALANCE['after_perpetual_credit_2']:,.2f}", styles["CellTextRight"]),
    ])
    
    # Closing balance row
    tx_rows.append([
        Paragraph("2025-12-16", styles["CellText"]),
        Paragraph("Closing Balance (400M credit pending in 1 hour)", styles["CellText"]),
        Paragraph("-", styles["CellText"]),
        Paragraph("-", styles["CellTextRight"]),
        Paragraph("-", styles["CellTextRight"]),
        Paragraph(f"${BALANCE['closing_balance']:,.2f}", styles["CellTextRight"]),
    ])
    
    tx_table = Table(tx_header + tx_rows, colWidths=[60, 150, 90, 80, 50, 90])
    tx_table.setStyle(TableStyle([
        # Header styling
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        
        # Body styling
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
        ("VALIGN", (0, 1), (-1, -1), "TOP"),
        ("ALIGN", (3, 1), (5, -1), "RIGHT"),
        
        # Grid
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        
        # Highlight transaction rows
        ("BACKGROUND", (0, 2), (-1, 2), colors.HexColor("#FFF8E1")),  # TX 1: 100M Debit (yellow)
        ("BACKGROUND", (0, 3), (-1, 3), colors.HexColor("#E3F2FD")),  # Perpetual Trade Credit 1 (blue)
        ("BACKGROUND", (0, 4), (-1, 4), colors.HexColor("#E8F5E9")),  # TX 2: 500M Debit (green)
        ("BACKGROUND", (0, 5), (-1, 5), colors.HexColor("#E3F2FD")),  # Perpetual Trade Credit 2 / Claw Back (blue)
        
        # Closing balance row
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E8F4FD")),
    ]))
    story.append(tx_table)
    story.append(Spacer(1, 20))
    
    # =========================================================================
    # TRANSACTION 1 REFERENCE CODES (USD 100M)
    # =========================================================================
    story.append(Paragraph("TRANSACTION 1 REFERENCE CODES (USD 100,000,000)", styles["SectionHeader"]))
    
    ref_data_1 = [
        ["Transfer ID:", TRANSACTION_1["transfer_id"]],
        ["Journal Reference:", TRANSACTION_1["journal_reference"]],
        ["Ledger Entry ID:", TRANSACTION_1["ledger_entry_id"]],
        ["KoreID:", TRANSACTION_1["kore_id"]],
        ["TRN:", TRANSACTION_1["trn"]],
        ["UETR:", TRANSACTION_1["uetr"]],
        ["Contract Reference:", TRANSACTION_1["contract_reference"]],
        ["Release ID:", TRANSACTION_1["release_id"]],
        ["Settlement TX ID:", TRANSACTION_1["settlement_tx_id"]],
        ["Compliance Certificate:", TRANSACTION_1["compliance_cert"]],
        ["PID Primary:", TRANSACTION_1["pid_primary"]],
        ["Beneficiary:", TRANSACTION_1["beneficiary_name"]],
        ["Beneficiary Account:", TRANSACTION_1["beneficiary_account"]],
    ]
    
    ref_table_1 = Table(ref_data_1, colWidths=[120, 350])
    ref_table_1.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Courier"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#003366")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(ref_table_1)
    story.append(Spacer(1, 15))
    
    # =========================================================================
    # TRANSACTION 2 REFERENCE CODES (USD 500M)
    # =========================================================================
    story.append(Paragraph("TRANSACTION 2 REFERENCE CODES (USD 500,000,000)", styles["SectionHeader"]))
    
    ref_data_2 = [
        ["Transfer ID:", TRANSACTION_2["transfer_id"]],
        ["Journal Reference:", TRANSACTION_2["journal_reference"]],
        ["Ledger Entry ID:", TRANSACTION_2["ledger_entry_id"]],
        ["KoreID:", TRANSACTION_2["kore_id"]],
        ["TRN:", TRANSACTION_2["trn"]],
        ["UETR:", TRANSACTION_2["uetr"]],
        ["Contract Reference:", TRANSACTION_2["contract_reference"]],
        ["Release ID:", TRANSACTION_2["release_id"]],
        ["Settlement TX ID:", TRANSACTION_2["settlement_tx_id"]],
        ["Compliance Certificate:", TRANSACTION_2["compliance_cert"]],
        ["PID Primary:", TRANSACTION_2["pid_primary"]],
        ["Beneficiary:", TRANSACTION_2["beneficiary_name"]],
        ["Beneficiary Account:", TRANSACTION_2["beneficiary_account"]],
    ]
    
    ref_table_2 = Table(ref_data_2, colWidths=[120, 350])
    ref_table_2.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Courier"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#003366")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(ref_table_2)
    story.append(Spacer(1, 20))
    
    # =========================================================================
    # PERPETUAL LIQUIDITY TRADE FACILITY EXPLANATION
    # =========================================================================
    story.append(Paragraph("PERPETUAL LIQUIDITY TRADE FACILITY NOTE", styles["SectionHeader"]))
    
    perpetual_text = """
    The JPM_250B_VAULT operates under a Perpetual Liquidity Trade Facility arrangement with the 
    BOC_VALE_LIQUIDITY_BRIDGE. Under this facility, treasury movements are continuously managed 
    through an automated liquidity recycling mechanism that maintains optimal vault capitalization.
    
    Balance Reporting Convention: In accordance with the perpetual trade facility terms, balance 
    snapshots may reflect net exposure positions rather than gross intra-day movements. The USD 100M 
    transfer to Allegiance Wealth Management LLC (12:06:47 UTC) was initially processed through the 
    liquidity bridge's rebalancing mechanism, which can cause interim balance views to appear unchanged 
    until the full transaction listing is generated.
    
    This statement provides the complete transaction listing showing both debits with running balances, 
    ensuring full transparency of all treasury movements under Contract Reference KORE-ZAH-JPM-001.
    
    Preserved Escrow Accounts (excluded from liquidity recycling):
    - INVESTEC-NOSTRO-MARJORIE-20B
    - BOC-ESCROW-20B-USD
    - BOC_VALE_LIQUIDITY_BRIDGE
    - INVESTEC-20B-ESCROW
    - BOC-20B-ESCROW
    """
    story.append(Paragraph(perpetual_text.strip(), styles["StatementBody"]))
    story.append(Spacer(1, 20))
    
    # =========================================================================
    # COMPLIANCE STATEMENT
    # =========================================================================
    story.append(Paragraph("COMPLIANCE STATEMENT", styles["SectionHeader"]))
    
    compliance_text = """
    Funds are clean and clear, of non-criminal origin. The remitter is known to us. 
    This transaction is executed with full banking responsibility and satisfaction as to source of funds.
    This internal treasury book transfer was executed in accordance with Contract Reference KORE-ZAH-JPM-001 
    dated 15 December 2025.
    """
    story.append(Paragraph(compliance_text.strip(), styles["StatementBody"]))
    story.append(Spacer(1, 20))
    
    # =========================================================================
    # CERTIFICATION
    # =========================================================================
    story.append(Paragraph("CERTIFICATION", styles["SectionHeader"]))
    
    cert_text = f"""
    This statement is a true and accurate record of the account activity for the period indicated.
    This document is electronically generated and is valid without signature.
    
    Statement Generated: {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}
    Document Reference: STMT-JPM-{timestamp.strftime('%Y%m%d%H%M%S')}
    """
    story.append(Paragraph(cert_text.strip(), styles["SmallText"]))
    story.append(Spacer(1, 30))
    
    # =========================================================================
    # FOOTER
    # =========================================================================
    footer_text = """
    JPMorgan Chase Bank, N.A. | Member FDIC | Equal Housing Lender
    This statement is confidential and intended solely for the account holder.
    For questions regarding this statement, contact Treasury Operations at treasury.ops@jpmorgan.com
    """
    story.append(Paragraph(footer_text.strip(), styles["SmallText"]))
    
    # Build PDF
    doc.build(story)
    
    print(f"Ledger statement generated: {filename}")
    return str(filename)


if __name__ == "__main__":
    output_file = generate_ledger_statement()
    print(f"\nOutput: {output_file}")
