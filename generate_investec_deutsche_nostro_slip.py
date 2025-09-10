#!/usr/bin/env python3
"""
Generate Investec Deutsche nostro slip similar to existing format
"""

import os
import json
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

def generate_investec_deutsche_nostro_slip():
    """Generate Investec Deutsche nostro slip"""
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"investec_deutsche_nostro_slip_{timestamp}.pdf"
    
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch)
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        spaceAfter=20,
        alignment=TA_CENTER,
        textColor=colors.darkblue
    )
    
    header_style = ParagraphStyle(
        'CustomHeader',
        parent=styles['Heading2'],
        fontSize=12,
        spaceAfter=10,
        textColor=colors.darkblue
    )
    
    content = []
    
    content.append(Paragraph("KORENET FINANCIAL SERVICES", title_style))
    content.append(Paragraph("Investec Deutsche Bank Nostro Payment Slip", styles['Normal']))
    content.append(Spacer(1, 20))
    
    content.append(Paragraph("PAYMENT DETAILS", header_style))
    
    payment_data = [
        ['Payment Reference:', f'INVESTEC-DE-{timestamp}'],
        ['Payment Date:', datetime.now().strftime('%d %B %Y')],
        ['Value Date:', datetime.now().strftime('%d %B %Y')],
        ['Amount:', 'USD 20,009,918,998.00'],
        ['Currency:', 'USD'],
        ['Funds Source:', 'Investec Nostro'],
        ['Payment Type:', 'SWIFT Wire Transfer'],
        ['Settlement:', 'T+0 Flash Settlement']
    ]
    
    payment_table = Table(payment_data, colWidths=[2*inch, 4*inch])
    payment_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    
    content.append(payment_table)
    content.append(Spacer(1, 15))
    
    content.append(Paragraph("SWIFT ROUTING", header_style))
    
    swift_data = [
        ['Ordering Bank:', 'INVESTEC BANK LIMITED'],
        ['Ordering SWIFT:', 'IVESZAJJ'],
        ['Intermediary Bank:', 'DEUTSCHE BANK AG'],
        ['Intermediary SWIFT:', 'DEUTDEFF'],
        ['Beneficiary Bank:', 'HSBC HONG KONG'],
        ['Beneficiary SWIFT:', 'HSBCHKHH'],
        ['Correspondent:', 'Deutsche Bank Frankfurt']
    ]
    
    swift_table = Table(swift_data, colWidths=[2*inch, 4*inch])
    swift_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.lightblue),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    
    content.append(swift_table)
    content.append(Spacer(1, 15))
    
    content.append(Paragraph("ACCOUNT INFORMATION", header_style))
    
    account_data = [
        ['Beneficiary Name:', 'HSBC Hong Kong Vault'],
        ['Beneficiary Account:', 'HK-VAULT-001-USD'],
        ['Account Type:', 'Institutional Vault'],
        ['Account Holder:', 'Marjorie Bingham'],
        ['Purpose of Payment:', 'Vault Fund Release'],
        ['Reference:', f'REF-{timestamp}-NOSTRO']
    ]
    
    account_table = Table(account_data, colWidths=[2*inch, 4*inch])
    account_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.lightyellow),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    
    content.append(account_table)
    content.append(Spacer(1, 15))
    
    content.append(Paragraph("PROOF OF PAYMENT", header_style))
    content.append(Paragraph(
        "This nostro slip serves as proof of payment instruction from Investec Bank Limited "
        "to Deutsche Bank AG for onward transmission to HSBC Hong Kong. The payment has been "
        "processed through the Investec nostro account with Deutsche Bank Frankfurt.",
        styles['Normal']
    ))
    content.append(Spacer(1, 10))
    
    content.append(Paragraph("MT103 SWIFT MESSAGE", header_style))
    content.append(Paragraph(
        f"MT103 Reference: {datetime.now().strftime('%Y%m%d')}IVESZAJJFTN{timestamp[-6:]}\n"
        f"SWIFT Network: Confirmed and transmitted\n"
        f"Message Status: DELIVERED",
        styles['Normal']
    ))
    content.append(Spacer(1, 15))
    
    content.append(Paragraph("PAYMENT TRACE", header_style))
    trace_text = """
    • Sender Ledger: DEBITED - USD 20,009,918,998.00
    • Receiver Ledger: CREDITED - USD 20,009,918,998.00
    • Trace Level: COMPLETE
    • Settlement Status: CONFIRMED
    • Compliance: CLEARED
    """
    content.append(Paragraph(trace_text, styles['Normal']))
    content.append(Spacer(1, 20))
    
    footer_style = ParagraphStyle(
        'Footer',
        parent=styles['Normal'],
        fontSize=8,
        alignment=TA_CENTER,
        textColor=colors.grey
    )
    
    content.append(Paragraph(
        "Generated by KoreNet Financial Services | Investec Deutsche Nostro Operations\n"
        f"Document ID: NOSTRO-{timestamp} | Generated: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
        footer_style
    ))
    
    doc.build(content)
    
    print(f"✅ Investec Deutsche nostro slip generated: {filename}")
    return filename

if __name__ == "__main__":
    generate_investec_deutsche_nostro_slip()
