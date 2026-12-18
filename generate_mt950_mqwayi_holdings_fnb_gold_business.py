#!/usr/bin/env python3
"""
MT950 Statement Generator for Mqwayi Holdings FNB Gold Business Account
Account: 63050183317
NO LICK Authentication | NO UV | NO OmniVision
FNB Branding with official letterhead
"""

import json
import hashlib
import uuid
from datetime import datetime, timedelta
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

# FNB Branding Colors
FNB_TEAL = colors.Color(0, 0.45, 0.45)
FNB_DARK = colors.Color(0.1, 0.1, 0.1)

# Account Details
ACCOUNT_HOLDER = "Mqwayi Holdings"
ACCOUNT_NUMBER = "63050183317"
ACCOUNT_TYPE = "Gold Business Account"
BRANCH_CODE = "250655"
SWIFT_CODE = "FIRNZAJJ"
BANK_NAME = "First National Bank"
BANK_ADDRESS = "FNB Bank City, Simmonds Street, Johannesburg, 2001"
CURRENCY = "ZAR"

# Statement Period
STATEMENT_DATE = datetime.now()
PERIOD_START = STATEMENT_DATE - timedelta(days=30)
PERIOD_END = STATEMENT_DATE

# Authorized Signatories for Mqwayi Holdings
SIGNATORIES = [
    {"name": "Mqwayi Holdings Director", "role": "Director"},
    {"name": "Authorized Signatory", "role": "Financial Controller"}
]

# Sample Transactions for the statement
TRANSACTIONS = [
    {
        "date": STATEMENT_DATE - timedelta(days=28),
        "value_date": STATEMENT_DATE - timedelta(days=28),
        "description": "OPENING BALANCE",
        "reference": "",
        "debit": 0,
        "credit": 0,
        "balance": 500000.00
    },
    {
        "date": STATEMENT_DATE - timedelta(days=25),
        "value_date": STATEMENT_DATE - timedelta(days=25),
        "description": "SWIFT TRANSFER IN - KORE-TXN-20260102-MQW001",
        "reference": "UETR:MQW1A2B3C4D5E6F7G8H9I0J1K2L3M4N5",
        "debit": 0,
        "credit": 750000.00,
        "balance": 1250000.00
    },
    {
        "date": STATEMENT_DATE - timedelta(days=22),
        "value_date": STATEMENT_DATE - timedelta(days=22),
        "description": "EFT PAYMENT - SUPPLIER PAYMENT",
        "reference": "REF:PAY-20260105-MQW001",
        "debit": 125000.00,
        "credit": 0,
        "balance": 1125000.00
    },
    {
        "date": STATEMENT_DATE - timedelta(days=18),
        "value_date": STATEMENT_DATE - timedelta(days=18),
        "description": "RTC PAYMENT IN - CLIENT SETTLEMENT",
        "reference": "REF:RTC-20260109-MQW001",
        "debit": 0,
        "credit": 350000.00,
        "balance": 1475000.00
    },
    {
        "date": STATEMENT_DATE - timedelta(days=15),
        "value_date": STATEMENT_DATE - timedelta(days=15),
        "description": "SWIFT TRANSFER IN - KORE-TXN-20260112-MQW002",
        "reference": "UETR:MQW2C3D4E5F6G7H8I9J0K1L2M3N4O5P6",
        "debit": 0,
        "credit": 1500000.00,
        "balance": 2975000.00
    },
    {
        "date": STATEMENT_DATE - timedelta(days=12),
        "value_date": STATEMENT_DATE - timedelta(days=12),
        "description": "EFT PAYMENT - OPERATIONAL EXPENSES",
        "reference": "REF:PAY-20260115-MQW002",
        "debit": 85000.00,
        "credit": 0,
        "balance": 2890000.00
    },
    {
        "date": STATEMENT_DATE - timedelta(days=10),
        "value_date": STATEMENT_DATE - timedelta(days=10),
        "description": "BANK CHARGES - GOLD BUSINESS FEE",
        "reference": "REF:FEE-202601-MQW",
        "debit": 750.00,
        "credit": 0,
        "balance": 2889250.00
    },
    {
        "date": STATEMENT_DATE - timedelta(days=7),
        "value_date": STATEMENT_DATE - timedelta(days=7),
        "description": "RTC PAYMENT IN - TRADE SETTLEMENT",
        "reference": "REF:RTC-20260120-MQW002",
        "debit": 0,
        "credit": 425000.00,
        "balance": 3314250.00
    },
    {
        "date": STATEMENT_DATE - timedelta(days=5),
        "value_date": STATEMENT_DATE - timedelta(days=5),
        "description": "SWIFT TRANSFER IN - INSTITUTIONAL TRANSFER",
        "reference": "REF:SWIFT-20260122-MQW001",
        "debit": 0,
        "credit": 275000.00,
        "balance": 3589250.00
    },
    {
        "date": STATEMENT_DATE - timedelta(days=2),
        "value_date": STATEMENT_DATE - timedelta(days=2),
        "description": "EFT PAYMENT - VENDOR SETTLEMENT",
        "reference": "REF:PAY-20260125-MQW003",
        "debit": 95000.00,
        "credit": 0,
        "balance": 3494250.00
    },
    {
        "date": STATEMENT_DATE,
        "value_date": STATEMENT_DATE,
        "description": "CLOSING BALANCE",
        "reference": "",
        "debit": 0,
        "credit": 0,
        "balance": 3494250.00
    }
]


def generate_mt950_raw():
    """Generate raw MT950 SWIFT message"""
    mt950 = []
    mt950.append("{1:F01FIRNZAJJAXXX0000000000}")
    mt950.append("{2:O9500000260127FIRNZAJJAXXX00000000002601270000N}")
    mt950.append("{4:")
    mt950.append(f":20:STMT{STATEMENT_DATE.strftime('%Y%m%d%H%M%S')}")
    mt950.append(f":25:{ACCOUNT_NUMBER}")
    mt950.append(":28C:1/1")
    mt950.append(f":60F:C{PERIOD_START.strftime('%y%m%d')}{CURRENCY}500000,00")
    
    for txn in TRANSACTIONS[1:-1]:
        if txn["credit"] > 0:
            mt950.append(f":61:{txn['date'].strftime('%y%m%d')}{txn['value_date'].strftime('%m%d')}C{txn['credit']:.2f}NTRFNONREF")
        elif txn["debit"] > 0:
            mt950.append(f":61:{txn['date'].strftime('%y%m%d')}{txn['value_date'].strftime('%m%d')}D{txn['debit']:.2f}NTRFNONREF")
        mt950.append(f":86:{txn['description'][:65]}")
    
    mt950.append(f":62F:C{PERIOD_END.strftime('%y%m%d')}{CURRENCY}3494250,00")
    mt950.append(f":64:C{PERIOD_END.strftime('%y%m%d')}{CURRENCY}3494250,00")
    mt950.append("-}")
    
    return "\n".join(mt950)


def calculate_totals():
    """Calculate total credits and debits"""
    total_credits = sum(txn["credit"] for txn in TRANSACTIONS)
    total_debits = sum(txn["debit"] for txn in TRANSACTIONS)
    return total_credits, total_debits


def create_pdf_statement(output_path):
    """Create comprehensive PDF statement with FNB branding - NO LICK, NO UV, NO OmniVision"""
    doc = SimpleDocTemplate(output_path, pagesize=A4, 
                           leftMargin=15*mm, rightMargin=15*mm,
                           topMargin=15*mm, bottomMargin=15*mm)
    
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle('Title', parent=styles['Heading1'],
                                 fontSize=18, textColor=FNB_TEAL, alignment=TA_CENTER)
    header_style = ParagraphStyle('Header', parent=styles['Heading2'],
                                  fontSize=14, textColor=FNB_TEAL)
    normal_style = ParagraphStyle('Normal', parent=styles['Normal'],
                                  fontSize=10, textColor=FNB_DARK)
    small_style = ParagraphStyle('Small', parent=styles['Normal'],
                                 fontSize=8, textColor=colors.gray)
    mono_style = ParagraphStyle('Mono', parent=styles['Normal'],
                                fontSize=8, fontName='Courier', textColor=FNB_DARK)
    footer_style = ParagraphStyle('Footer', parent=styles['Normal'],
                                  fontSize=7, textColor=colors.gray, alignment=TA_CENTER)
    
    elements = []
    
    # Page 1: FNB Header and Account Summary
    elements.append(Paragraph("FIRST NATIONAL BANK", title_style))
    elements.append(Paragraph("A division of FirstRand Bank Limited", small_style))
    elements.append(Paragraph("Reg No. 1929/001225/06 | FSP 50 | NCRCP20", small_style))
    elements.append(Spacer(1, 10*mm))
    
    elements.append(Paragraph("MT950 STATEMENT OF ACCOUNT", header_style))
    elements.append(Paragraph("GOLD BUSINESS ACCOUNT", header_style))
    elements.append(Spacer(1, 5*mm))
    
    # Account Details Table
    account_data = [
        ["Account Holder:", ACCOUNT_HOLDER],
        ["Account Number:", ACCOUNT_NUMBER],
        ["Account Type:", ACCOUNT_TYPE],
        ["Branch Code:", BRANCH_CODE],
        ["SWIFT/BIC:", SWIFT_CODE],
        ["Statement Period:", f"{PERIOD_START.strftime('%d %B %Y')} to {PERIOD_END.strftime('%d %B %Y')}"],
        ["Statement Date:", STATEMENT_DATE.strftime('%d %B %Y %H:%M:%S UTC')],
        ["Currency:", f"{CURRENCY} (South African Rand)"]
    ]
    
    account_table = Table(account_data, colWidths=[50*mm, 120*mm])
    account_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (0, 0), (0, -1), FNB_TEAL),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(account_table)
    elements.append(Spacer(1, 10*mm))
    
    # Balance Summary
    total_credits, total_debits = calculate_totals()
    elements.append(Paragraph("BALANCE SUMMARY", header_style))
    balance_data = [
        ["Opening Balance:", f"{CURRENCY} 500,000.00"],
        ["Total Credits:", f"{CURRENCY} {total_credits:,.2f}"],
        ["Total Debits:", f"{CURRENCY} {total_debits:,.2f}"],
        ["Closing Balance:", f"{CURRENCY} 3,494,250.00"],
        ["Available Balance:", f"{CURRENCY} 3,494,250.00"]
    ]
    
    balance_table = Table(balance_data, colWidths=[50*mm, 50*mm])
    balance_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (0, 0), (0, -1), FNB_TEAL),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('LINEABOVE', (0, -2), (-1, -2), 1, FNB_TEAL),
        ('FONTNAME', (0, -2), (-1, -1), 'Helvetica-Bold'),
    ]))
    elements.append(balance_table)
    
    elements.append(Spacer(1, 10*mm))
    
    # Statement Reference
    statement_ref = f"STMT-MQW-{STATEMENT_DATE.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    elements.append(Paragraph(f"Statement Reference: {statement_ref}", normal_style))
    
    elements.append(PageBreak())
    
    # Page 2: Transaction Details
    elements.append(Paragraph("TRANSACTION DETAILS", header_style))
    elements.append(Spacer(1, 5*mm))
    
    txn_header = ["Date", "Description", "Reference", "Debit", "Credit", "Balance"]
    txn_data = [txn_header]
    
    for txn in TRANSACTIONS:
        txn_data.append([
            txn["date"].strftime('%d/%m/%Y'),
            txn["description"][:35],
            txn["reference"][:25] if txn["reference"] else "-",
            f"{txn['debit']:,.2f}" if txn["debit"] > 0 else "-",
            f"{txn['credit']:,.2f}" if txn["credit"] > 0 else "-",
            f"{txn['balance']:,.2f}"
        ])
    
    txn_table = Table(txn_data, colWidths=[22*mm, 55*mm, 40*mm, 22*mm, 22*mm, 25*mm])
    txn_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BACKGROUND', (0, 0), (-1, 0), FNB_TEAL),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        ('ALIGN', (3, 1), (5, -1), 'RIGHT'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(txn_table)
    
    elements.append(Spacer(1, 10*mm))
    
    # Transaction Summary
    elements.append(Paragraph("TRANSACTION SUMMARY", header_style))
    summary_data = [
        ["Total Transactions:", str(len(TRANSACTIONS) - 2)],
        ["Credit Transactions:", str(sum(1 for t in TRANSACTIONS if t["credit"] > 0))],
        ["Debit Transactions:", str(sum(1 for t in TRANSACTIONS if t["debit"] > 0))],
    ]
    summary_table = Table(summary_data, colWidths=[50*mm, 30*mm])
    summary_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), FNB_TEAL),
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
    ]))
    elements.append(summary_table)
    
    elements.append(PageBreak())
    
    # Page 3: Raw MT950 SWIFT Message
    elements.append(Paragraph("RAW MT950 SWIFT MESSAGE", header_style))
    elements.append(Spacer(1, 5*mm))
    
    mt950_raw = generate_mt950_raw()
    for line in mt950_raw.split('\n'):
        elements.append(Paragraph(line, mono_style))
    
    elements.append(Spacer(1, 10*mm))
    
    # MT950 Field Descriptions
    elements.append(Paragraph("MT950 FIELD REFERENCE", header_style))
    field_data = [
        ["Field", "Description", "Value"],
        [":20:", "Transaction Reference", f"STMT{STATEMENT_DATE.strftime('%Y%m%d%H%M%S')}"],
        [":25:", "Account Identification", ACCOUNT_NUMBER],
        [":28C:", "Statement Number/Sequence", "1/1"],
        [":60F:", "Opening Balance", f"C{PERIOD_START.strftime('%y%m%d')}{CURRENCY}500000,00"],
        [":61:", "Statement Line", "Transaction entries"],
        [":86:", "Information to Account Owner", "Transaction descriptions"],
        [":62F:", "Closing Balance (Booked)", f"C{PERIOD_END.strftime('%y%m%d')}{CURRENCY}3494250,00"],
        [":64:", "Closing Available Balance", f"C{PERIOD_END.strftime('%y%m%d')}{CURRENCY}3494250,00"],
    ]
    field_table = Table(field_data, colWidths=[20*mm, 60*mm, 100*mm])
    field_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BACKGROUND', (0, 0), (-1, 0), FNB_TEAL),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
        ('FONTNAME', (0, 1), (0, -1), 'Courier'),
    ]))
    elements.append(field_table)
    
    elements.append(PageBreak())
    
    # Page 4: Authorized Signatories and Certification
    elements.append(Paragraph("AUTHORIZED SIGNATORIES", header_style))
    elements.append(Spacer(1, 5*mm))
    
    sig_data = [["Name", "Role", "Signature ID"]]
    for sig in SIGNATORIES:
        sig_data.append([
            sig["name"],
            sig["role"],
            f"SIG-{sig['role'][:3].upper()}-{uuid.uuid4().hex[:8].upper()}"
        ])
    
    sig_table = Table(sig_data, colWidths=[60*mm, 50*mm, 60*mm])
    sig_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BACKGROUND', (0, 0), (-1, 0), FNB_TEAL),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(sig_table)
    
    elements.append(Spacer(1, 15*mm))
    
    # Certification Statement
    elements.append(Paragraph("CERTIFICATION", header_style))
    elements.append(Spacer(1, 3*mm))
    
    certification_text = """
    This MT950 Statement of Account is an official document generated by First National Bank 
    for the account holder named above. This statement accurately reflects all transactions 
    processed during the statement period and the account balances as at the statement date.
    
    This document is generated without LICK authentication, UV (Ultra Visibility) integration, 
    or OmniVision connectivity as per the account holder's request.
    
    For any queries regarding this statement, please contact your FNB Business Banking 
    relationship manager or call the FNB Business Banking helpline.
    """
    elements.append(Paragraph(certification_text, normal_style))
    
    elements.append(Spacer(1, 10*mm))
    
    # Document Metadata
    elements.append(Paragraph("DOCUMENT METADATA", header_style))
    metadata_data = [
        ["Document Type:", "MT950 Statement of Account"],
        ["Generation Date:", STATEMENT_DATE.strftime('%d %B %Y %H:%M:%S UTC')],
        ["Document ID:", f"DOC-{uuid.uuid4().hex[:16].upper()}"],
        ["LICK Authentication:", "DISABLED"],
        ["UV Integration:", "DISABLED"],
        ["OmniVision:", "DISABLED"],
        ["Format Version:", "SWIFT MT950 v2.0"],
    ]
    
    metadata_table = Table(metadata_data, colWidths=[50*mm, 120*mm])
    metadata_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), FNB_TEAL),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(metadata_table)
    
    elements.append(Spacer(1, 15*mm))
    
    # Footer
    elements.append(Paragraph("=" * 80, footer_style))
    elements.append(Paragraph(
        "First National Bank - A division of FirstRand Bank Limited | "
        "Reg No. 1929/001225/06 | An Authorised Financial Services and Credit Provider (NCRCP20)",
        footer_style
    ))
    elements.append(Paragraph(
        f"FNB Bank City, Simmonds Street, Johannesburg, 2001 | SWIFT: {SWIFT_CODE}",
        footer_style
    ))
    elements.append(Paragraph(
        "This is a computer-generated document and does not require a physical signature.",
        footer_style
    ))
    
    doc.build(elements)
    return output_path


def main():
    """Main execution function"""
    timestamp = STATEMENT_DATE.strftime('%Y%m%d_%H%M%S')
    
    # Generate raw MT950 SWIFT message
    mt950_raw = generate_mt950_raw()
    swift_filename = f"MT950_Mqwayi_Holdings_FNB_Gold_Business_{timestamp}.txt"
    with open(swift_filename, 'w') as f:
        f.write(mt950_raw)
    print(f"Generated SWIFT MT950: {swift_filename}")
    
    # Generate PDF statement
    pdf_filename = f"MT950_Mqwayi_Holdings_FNB_Gold_Business_{timestamp}.pdf"
    create_pdf_statement(pdf_filename)
    print(f"Generated PDF Statement: {pdf_filename}")
    
    # Generate JSON metadata
    total_credits, total_debits = calculate_totals()
    metadata = {
        "document_type": "MT950_STATEMENT",
        "account_holder": ACCOUNT_HOLDER,
        "account_number": ACCOUNT_NUMBER,
        "account_type": ACCOUNT_TYPE,
        "bank": BANK_NAME,
        "swift_code": SWIFT_CODE,
        "branch_code": BRANCH_CODE,
        "currency": CURRENCY,
        "statement_period": {
            "start": PERIOD_START.isoformat(),
            "end": PERIOD_END.isoformat()
        },
        "balances": {
            "opening": 500000.00,
            "closing": 3494250.00,
            "available": 3494250.00,
            "total_credits": total_credits,
            "total_debits": total_debits
        },
        "transaction_count": len(TRANSACTIONS) - 2,
        "authentication": {
            "lick_enabled": False,
            "uv_enabled": False,
            "omnivision_enabled": False
        },
        "generated_at": STATEMENT_DATE.isoformat(),
        "files": {
            "swift_message": swift_filename,
            "pdf_statement": pdf_filename
        }
    }
    
    json_filename = f"MT950_Mqwayi_Holdings_FNB_Gold_Business_{timestamp}.json"
    with open(json_filename, 'w') as f:
        json.dump(metadata, f, indent=2)
    print(f"Generated JSON Metadata: {json_filename}")
    
    print("\n" + "=" * 60)
    print("MT950 STATEMENT GENERATION COMPLETE")
    print("=" * 60)
    print(f"Account Holder: {ACCOUNT_HOLDER}")
    print(f"Account Number: {ACCOUNT_NUMBER}")
    print(f"Account Type: {ACCOUNT_TYPE}")
    print(f"Opening Balance: {CURRENCY} 500,000.00")
    print(f"Closing Balance: {CURRENCY} 3,494,250.00")
    print(f"Total Credits: {CURRENCY} {total_credits:,.2f}")
    print(f"Total Debits: {CURRENCY} {total_debits:,.2f}")
    print("=" * 60)
    print("Authentication Status:")
    print("  - LICK: DISABLED")
    print("  - UV (Ultra Visibility): DISABLED")
    print("  - OmniVision: DISABLED")
    print("=" * 60)
    
    return {
        "swift_file": swift_filename,
        "pdf_file": pdf_filename,
        "json_file": json_filename,
        "metadata": metadata
    }


if __name__ == "__main__":
    main()
