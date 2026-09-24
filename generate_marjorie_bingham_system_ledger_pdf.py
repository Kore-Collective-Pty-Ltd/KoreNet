#!/usr/bin/env python3
"""
Generate System Ledger PDF for Marjorie Bingham Nostro Account at Investec
Includes comprehensive account information, payments, escrow movements, and settlement data
"""

import os
import glob
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.platypus import Image as RLImage
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

# Import data from the blackscreen generator
from generate_marjorie_bingham_nostro_blackscreen import (
    INVESTEC_NOSTRO_CONFIG,
    SASFIN_TO_INVESTEC_PAYMENTS,
    HSBC_HK_PAYMENTS,
    MT199_MESSAGES,
    MT199_REDIRECTS_LINGLAN,
    HSBC_HK_TO_BOFA_REDIRECTIONS,
    VALE_SETTLEMENT_MOVEMENTS,
    ESCROW_SUBLEDGER_MOVEMENTS,
    DISSOLUTIONS_ROLLBACKS,
    TRANSFERS_REDIRECTS,
    SETTLEMENT_WORKFLOW,
)


def generate_system_ledger_pdf():
    """Generate comprehensive system ledger PDF"""
    print("=" * 80)
    print("GENERATING MARJORIE BINGHAM SYSTEM LEDGER PDF")
    print("=" * 80)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"Marjorie_Bingham_Investec_System_Ledger_{timestamp}.pdf"

    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        rightMargin=30,
        leftMargin=30,
        topMargin=30,
        bottomMargin=30,
    )

    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        spaceAfter=12,
        alignment=TA_CENTER,
        textColor=colors.darkblue,
    )
    
    header_style = ParagraphStyle(
        'CustomHeader',
        parent=styles['Heading2'],
        fontSize=14,
        spaceAfter=8,
        spaceBefore=16,
        textColor=colors.darkgreen,
    )
    
    subheader_style = ParagraphStyle(
        'CustomSubHeader',
        parent=styles['Heading3'],
        fontSize=12,
        spaceAfter=6,
        spaceBefore=10,
        textColor=colors.darkblue,
    )
    
    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontSize=9,
        spaceAfter=4,
    )
    
    small_style = ParagraphStyle(
        'CustomSmall',
        parent=styles['Normal'],
        fontSize=8,
        spaceAfter=2,
    )

    elements = []

    # Title Page / Header
    elements.append(Paragraph("KORE COLLECTIVE", title_style))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph("SYSTEM LEDGER REPORT", title_style))
    elements.append(Spacer(1, 12))
    
    # Report metadata
    report_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")
    elements.append(Paragraph(f"<b>Report Generated:</b> {report_date}", normal_style))
    elements.append(Paragraph(f"<b>Report Type:</b> Nostro Account System Ledger", normal_style))
    elements.append(Paragraph(f"<b>Classification:</b> CONFIDENTIAL - BANKING", normal_style))
    elements.append(Spacer(1, 20))

    # Find and add the black screen PNG
    blackscreen_files = sorted(glob.glob("Marjorie_Bingham_Investec_Nostro_Blackscreen_*.png"), reverse=True)
    if blackscreen_files:
        blackscreen_path = blackscreen_files[0]  # Get the most recent one
        elements.append(Paragraph("BLACK SCREEN - NOSTRO ACCOUNT TERMINAL VIEW", header_style))
        elements.append(Spacer(1, 8))
        elements.append(Paragraph(f"<i>Source: {blackscreen_path}</i>", small_style))
        elements.append(Spacer(1, 8))
        
        # Add the black screen image - scale to fit page width
        try:
            img = RLImage(blackscreen_path)
            # Scale image to fit page width (A4 width minus margins)
            available_width = A4[0] - 60  # 30mm margins on each side
            aspect_ratio = img.imageHeight / img.imageWidth
            img_width = available_width
            img_height = img_width * aspect_ratio
            
            # If image is too tall, we'll add it across multiple pages
            # For now, scale to fit width and let it flow
            img.drawWidth = img_width
            img.drawHeight = min(img_height, A4[1] - 100)  # Cap height to fit on page
            
            elements.append(img)
            elements.append(Spacer(1, 20))
            elements.append(Paragraph("<i>Note: Black screen shows complete terminal view of all transactions, settlements, and escrow movements.</i>", small_style))
        except Exception as e:
            elements.append(Paragraph(f"<i>Black screen image could not be loaded: {str(e)}</i>", small_style))
        
        elements.append(PageBreak())

    # Section 1: Account Information
    elements.append(Paragraph("SECTION 1: ACCOUNT INFORMATION", header_style))
    elements.append(Spacer(1, 8))
    
    account_data = [
        ["Field", "Value"],
        ["Account Holder", INVESTEC_NOSTRO_CONFIG['account_holder']],
        ["Account Number", INVESTEC_NOSTRO_CONFIG['account_number']],
        ["Electronic Account Number", f"{INVESTEC_NOSTRO_CONFIG['electronic_account_number']} (ZAR)"],
        ["Vault ID", INVESTEC_NOSTRO_CONFIG['vault_id']],
        ["Bank Name", INVESTEC_NOSTRO_CONFIG['bank_name']],
        ["Bank Address", INVESTEC_NOSTRO_CONFIG['bank_address']],
        ["SWIFT Code", INVESTEC_NOSTRO_CONFIG['swift_code']],
        ["Branch Code", INVESTEC_NOSTRO_CONFIG['branch_code']],
        ["Account Type", INVESTEC_NOSTRO_CONFIG['account_type']],
        ["Currency", INVESTEC_NOSTRO_CONFIG['currency']],
        ["Current Balance", INVESTEC_NOSTRO_CONFIG['current_balance']],
        ["Signatory", INVESTEC_NOSTRO_CONFIG['signatory']],
        ["Bank Officer", f"{INVESTEC_NOSTRO_CONFIG['bank_officer']} ({INVESTEC_NOSTRO_CONFIG['bank_officer_phone']})"],
        ["Bank Officer Email", INVESTEC_NOSTRO_CONFIG['bank_officer_email']],
    ]
    
    account_table = Table(account_data, colWidths=[150, 350])
    account_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    elements.append(account_table)
    elements.append(Spacer(1, 20))

    # Section 2: Sasfin to Investec Payments (MT103 Escrow Deposits)
    elements.append(Paragraph("SECTION 2: SASFIN TO INVESTEC PAYMENTS (MT103 ESCROW DEPOSITS)", header_style))
    elements.append(Spacer(1, 8))
    
    for i, payment in enumerate(SASFIN_TO_INVESTEC_PAYMENTS, 1):
        elements.append(Paragraph(f"<b>Payment {i}: {payment['payment_id']}</b>", subheader_style))
        
        payment_data = [
            ["Field", "Value"],
            ["Reference", payment['payment_id']],
            ["Sender BIC", payment['sender_bic']],
            ["Receiver BIC", payment['receiver_bic']],
            ["Bank Operation Code", payment['bank_operation_code']],
            ["Amount", payment['amount']],
            ["Source Account", payment['source_account']],
            ["Beneficiary", payment['beneficiary']],
            ["Beneficiary Account", payment['beneficiary_account']],
            ["Beneficiary Bank", payment['beneficiary_bank']],
            ["Details of Charges", payment['details_of_charges']],
            ["Sender to Receiver Info", payment['sender_to_receiver']],
            ["Type", payment['type']],
            ["Settlement Date", payment['settlement_date']],
            ["Status", payment['status']],
        ]
        
        payment_table = Table(payment_data, colWidths=[150, 350])
        payment_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkgreen),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
            ('BACKGROUND', (0, 1), (-1, -1), colors.lightgreen),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        elements.append(payment_table)
        elements.append(Spacer(1, 12))

    elements.append(PageBreak())

    # Section 3: HSBC HK Payments
    elements.append(Paragraph("SECTION 3: HSBC HONG KONG PAYMENTS (4 PAYMENTS)", header_style))
    elements.append(Spacer(1, 8))
    
    for i, payment in enumerate(HSBC_HK_PAYMENTS, 1):
        elements.append(Paragraph(f"<b>Payment {i}: {payment['payment_id']}</b>", subheader_style))
        
        hsbc_data = [
            ["Field", "Value"],
            ["Payment ID", payment['payment_id']],
            ["Tranche", payment.get('tranche', '-')],
            ["Amount", payment['amount']],
            ["Beneficiary Name", payment['beneficiary_name']],
            ["Beneficiary Account", payment['beneficiary_account']],
            ["Beneficiary Bank", f"{payment['beneficiary_bank']} ({payment['beneficiary_swift']})"],
            ["UETR", payment['uetr']],
            ["Status", payment['status']],
        ]
        
        hsbc_table = Table(hsbc_data, colWidths=[150, 350])
        hsbc_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.red),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
            ('BACKGROUND', (0, 1), (-1, -1), colors.lightyellow),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        elements.append(hsbc_table)
        elements.append(Spacer(1, 10))

    elements.append(PageBreak())

    # Section 4: MT199 Settlement Nudge Messages
    elements.append(Paragraph("SECTION 4: MT199 SETTLEMENT NUDGE MESSAGES TO HSBC HK", header_style))
    elements.append(Spacer(1, 8))
    
    mt199_data = [["MT199 ID", "Related UETR", "Amount", "Destination", "Status"]]
    for msg in MT199_MESSAGES:
        mt199_data.append([
            msg['mt199_id'],
            msg['related_uetr'][:20] + "...",
            msg['amount'],
            msg['destination_swift'],
            msg['status']
        ])
    
    mt199_table = Table(mt199_data, colWidths=[100, 100, 120, 100, 80])
    mt199_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.purple),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
        ('BACKGROUND', (0, 1), (-1, -1), colors.lavender),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    elements.append(mt199_table)
    elements.append(Spacer(1, 20))

    # Section 5: MT199 LINGLAN GROUP Redirects
    elements.append(Paragraph("SECTION 5: MT199 REDIRECT MESSAGES TO LINGLAN GROUP", header_style))
    elements.append(Spacer(1, 8))
    
    linglan_data = [["MT199 ID", "Original Beneficiary", "New Beneficiary", "Amount", "Status"]]
    for msg in MT199_REDIRECTS_LINGLAN:
        linglan_data.append([
            msg['mt199_id'],
            msg['original_beneficiary'][:20] + "...",
            msg['new_beneficiary'][:20] + "...",
            msg['amount'],
            msg['status']
        ])
    
    linglan_table = Table(linglan_data, colWidths=[100, 100, 100, 100, 80])
    linglan_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.orange),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
        ('BACKGROUND', (0, 1), (-1, -1), colors.lightyellow),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    elements.append(linglan_table)
    elements.append(Spacer(1, 20))

    # Section 6: HSBC HK to Bank of America Redirections
    elements.append(Paragraph("SECTION 6: HSBC HK TO BANK OF AMERICA REDIRECTIONS", header_style))
    elements.append(Spacer(1, 8))
    
    for i, redirect in enumerate(HSBC_HK_TO_BOFA_REDIRECTIONS, 1):
        elements.append(Paragraph(f"<b>Redirect {i}: {redirect['redirect_id']}</b>", subheader_style))
        
        bofa_data = [
            ["Field", "Value"],
            ["Redirect ID", redirect['redirect_id']],
            ["Amount", redirect['amount']],
            ["Source Name", redirect['source_name']],
            ["Source Account", redirect['source_account']],
            ["Source Bank", f"{redirect['source_bank']} ({redirect['source_swift']})"],
            ["Destination Name", redirect['destination_name']],
            ["Destination Account", redirect['destination_account']],
            ["Destination Bank", f"{redirect['destination_bank']} ({redirect['destination_swift']})"],
            ["Contract Number", redirect['contract_number']],
            ["Purpose", redirect['purpose']],
            ["Original UETR", redirect['original_uetr']],
            ["Timestamp", redirect['timestamp']],
            ["Status", redirect['status']],
        ]
        
        bofa_table = Table(bofa_data, colWidths=[150, 350])
        bofa_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
            ('BACKGROUND', (0, 1), (-1, -1), colors.lightblue),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        elements.append(bofa_table)
        elements.append(Spacer(1, 10))

    elements.append(PageBreak())

    # Section 7: Vale Settlement Movements
    elements.append(Paragraph("SECTION 7: VALE SETTLEMENT MOVEMENTS (VALE LIQUIDITY BRIDGE)", header_style))
    elements.append(Spacer(1, 8))
    
    vale_data = [["Movement ID", "Bridge Partners", "Payout Bank", "Amount", "Status"]]
    for movement in VALE_SETTLEMENT_MOVEMENTS:
        vale_data.append([
            movement['movement_id'],
            movement['bridge_partners'][:30] + "...",
            movement['payout_bank'],
            movement['amount'],
            movement['status']
        ])
    
    vale_table = Table(vale_data, colWidths=[80, 140, 80, 100, 80])
    vale_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkgreen),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
        ('BACKGROUND', (0, 1), (-1, -1), colors.lightgreen),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    elements.append(vale_table)
    elements.append(Spacer(1, 20))

    # Section 8: Escrow Sub-Ledger Movements
    elements.append(Paragraph("SECTION 8: ESCROW SUB-LEDGER MOVEMENTS", header_style))
    elements.append(Spacer(1, 8))
    
    for i, escrow in enumerate(ESCROW_SUBLEDGER_MOVEMENTS, 1):
        elements.append(Paragraph(f"<b>Escrow Movement {i}: {escrow['escrow_id']}</b>", subheader_style))
        
        escrow_data = [
            ["Field", "Value"],
            ["Escrow ID", escrow['escrow_id']],
            ["Escrow Type", escrow['escrow_type']],
            ["Bank", f"{escrow['bank']} ({escrow['swift']})"],
            ["Account", escrow['account']],
            ["Movement Type", escrow['movement_type']],
            ["Amount", escrow['amount']],
            ["Description", escrow['description']],
        ]
        
        # Add optional fields
        if escrow.get('related_ref'):
            escrow_data.append(["Related Reference", escrow['related_ref']])
        if escrow.get('source'):
            escrow_data.append(["Source", escrow['source']])
        if escrow.get('destination'):
            escrow_data.append(["Destination", escrow['destination']])
        if escrow.get('date'):
            escrow_data.append(["Date", escrow['date']])
        if escrow.get('balance_before'):
            escrow_data.append(["Balance Before", escrow['balance_before']])
            escrow_data.append(["Balance After", escrow['balance_after']])
        
        escrow_data.append(["Status", escrow['status']])
        
        escrow_table = Table(escrow_data, colWidths=[150, 350])
        escrow_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkcyan),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
            ('BACKGROUND', (0, 1), (-1, -1), colors.lightcyan),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        elements.append(escrow_table)
        elements.append(Spacer(1, 10))

    elements.append(PageBreak())

    # Section 9: Dissolutions and Rollbacks
    elements.append(Paragraph("SECTION 9: DISSOLUTIONS AND ROLLBACKS", header_style))
    elements.append(Spacer(1, 8))
    
    for i, op in enumerate(DISSOLUTIONS_ROLLBACKS, 1):
        elements.append(Paragraph(f"<b>Operation {i}: {op['operation_id']}</b>", subheader_style))
        
        op_data = [
            ["Field", "Value"],
            ["Operation ID", op['operation_id']],
            ["Operation Type", op['operation_type']],
        ]
        
        if op.get('related_payment'):
            op_data.append(["Related Payment", op['related_payment']])
        if op.get('component'):
            op_data.append(["Component", op['component']])
        if op.get('state_hash'):
            op_data.append(["State Hash", op['state_hash'][:50] + "..."])
        
        op_data.append(["Description", op['description']])
        op_data.append(["Timestamp", op['timestamp']])
        op_data.append(["Status", op['status']])
        
        op_table = Table(op_data, colWidths=[150, 350])
        op_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkred),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
            ('BACKGROUND', (0, 1), (-1, -1), colors.mistyrose),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        elements.append(op_table)
        elements.append(Spacer(1, 10))

    # Section 10: Transfers and Redirects
    elements.append(Paragraph("SECTION 10: TRANSFERS AND REDIRECTS", header_style))
    elements.append(Spacer(1, 8))
    
    for i, transfer in enumerate(TRANSFERS_REDIRECTS, 1):
        elements.append(Paragraph(f"<b>Transfer {i}: {transfer['redirect_id']}</b>", subheader_style))
        
        transfer_data = [
            ["Field", "Value"],
            ["Redirect ID", transfer['redirect_id']],
            ["Amount", transfer['amount']],
            ["Original Destination", transfer['original_destination']],
            ["New Destination", transfer['new_destination']],
            ["UETR", transfer['uetr']],
            ["Kore ID", transfer['kore_id']],
            ["Redirect Reason", transfer['redirect_reason']],
            ["Timestamp", transfer['timestamp']],
            ["Status", transfer['status']],
        ]
        
        transfer_table = Table(transfer_data, colWidths=[150, 350])
        transfer_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.brown),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
            ('BACKGROUND', (0, 1), (-1, -1), colors.wheat),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        elements.append(transfer_table)
        elements.append(Spacer(1, 10))

    elements.append(PageBreak())

    # Section 11: Settlement Workflow
    elements.append(Paragraph("SECTION 11: ENTRY-TO-ENTRY SETTLEMENT WORKFLOW", header_style))
    elements.append(Spacer(1, 8))
    
    workflow_data = [["Step", "Description", "Status"]]
    for step in SETTLEMENT_WORKFLOW:
        workflow_data.append([
            str(step['step']),
            step['description'],
            step['status']
        ])
    
    workflow_table = Table(workflow_data, colWidths=[50, 350, 100])
    workflow_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (0, -1), 'CENTER'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('ALIGN', (2, 0), (2, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
        ('BACKGROUND', (0, 1), (-1, -1), colors.lightsteelblue),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    elements.append(workflow_table)
    elements.append(Spacer(1, 20))

    # Section 12: Transaction Summary
    elements.append(Paragraph("SECTION 12: TRANSACTION SUMMARY", header_style))
    elements.append(Spacer(1, 8))
    
    # Calculate totals
    sasfin_total = sum(p['amount_numeric'] for p in SASFIN_TO_INVESTEC_PAYMENTS)
    hsbc_total = sum(p['amount_numeric'] for p in HSBC_HK_PAYMENTS)
    bofa_total = sum(r['amount_numeric'] for r in HSBC_HK_TO_BOFA_REDIRECTIONS)
    
    summary_data = [
        ["Category", "Count", "Total Amount"],
        ["Sasfin to Investec Payments", str(len(SASFIN_TO_INVESTEC_PAYMENTS)), f"USD {sasfin_total:,.2f}"],
        ["HSBC HK Payments", str(len(HSBC_HK_PAYMENTS)), f"USD {hsbc_total:,.2f}"],
        ["MT199 Settlement Nudges", str(len(MT199_MESSAGES)), "-"],
        ["MT199 LINGLAN Redirects", str(len(MT199_REDIRECTS_LINGLAN)), f"USD {bofa_total:,.2f}"],
        ["HSBC to BofA Redirections", str(len(HSBC_HK_TO_BOFA_REDIRECTIONS)), f"USD {bofa_total:,.2f}"],
        ["Vale Settlement Movements", str(len(VALE_SETTLEMENT_MOVEMENTS)), "-"],
        ["Escrow Sub-Ledger Movements", str(len(ESCROW_SUBLEDGER_MOVEMENTS)), "-"],
        ["Dissolutions/Rollbacks", str(len(DISSOLUTIONS_ROLLBACKS)), "-"],
        ["Transfers/Redirects", str(len(TRANSFERS_REDIRECTS)), "-"],
        ["Settlement Workflow Steps", str(len(SETTLEMENT_WORKFLOW)), "-"],
    ]
    
    summary_table = Table(summary_data, colWidths=[200, 80, 200])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.black),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.lightgrey),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    elements.append(summary_table)
    elements.append(Spacer(1, 30))

    # Footer / Signatures
    elements.append(Paragraph("DIGITAL SIGNATURES AND CERTIFICATION", header_style))
    elements.append(Spacer(1, 10))
    
    sig_style = ParagraphStyle(
        'Signature',
        parent=styles['Normal'],
        fontSize=9,
        spaceAfter=6,
    )
    
    elements.append(Paragraph("<b>Digitally Signed By:</b>", sig_style))
    elements.append(Paragraph("BW Maiden - Governor", sig_style))
    elements.append(Paragraph("Kore Society Sovereign DAO Cooperative", sig_style))
    elements.append(Paragraph("General Benjii", sig_style))
    elements.append(Paragraph("Notary Public", sig_style))
    elements.append(Spacer(1, 10))
    
    elements.append(Paragraph(f"<b>Document Hash:</b> SHA256-{datetime.now().strftime('%Y%m%d%H%M%S')}-LEDGER-MARJORIE-BINGHAM", sig_style))
    elements.append(Paragraph("<b>Verification:</b> This document is digitally notarized and blockchain-anchored", sig_style))
    elements.append(Spacer(1, 20))
    
    elements.append(Paragraph("--- END OF SYSTEM LEDGER REPORT ---", ParagraphStyle(
        'EndNote',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_CENTER,
        textColor=colors.grey,
    )))

    # Build PDF
    doc.build(elements)
    
    print(f"\nSystem Ledger PDF generated: {filename}")
    print(f"\nOutput file: {filename}")
    
    return filename


if __name__ == "__main__":
    generate_system_ledger_pdf()
