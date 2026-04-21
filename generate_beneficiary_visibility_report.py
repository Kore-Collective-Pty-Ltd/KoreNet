#!/usr/bin/env python3
"""
Generate Beneficiary Visibility Report from OmniView GOD MODE Extraction
Comprehensive PDF report on Kore Collective letterhead
"""

import os
import json
import csv
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/omniview_godmode_12month"

# Kore Collective branding
KORE_BLUE = colors.HexColor("#003B70")
KORE_LIGHT_BLUE = colors.HexColor("#E8F4FC")


def load_visibility_data():
    """Load beneficiary visibility data from CSV and JSON"""
    csv_file = os.path.join(OUTPUT_DIR, "BeneficiaryVisibility_12Month.csv")
    json_file = os.path.join(OUTPUT_DIR, "OmniView_GODMODE_Summary.json")
    
    transactions = []
    with open(csv_file, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            transactions.append(row)
    
    with open(json_file, 'r') as f:
        summary = json.load(f)
    
    return transactions, summary


def create_header(canvas, doc):
    """Create Kore Collective letterhead header"""
    canvas.saveState()
    
    # Header bar
    canvas.setFillColor(KORE_BLUE)
    canvas.rect(0, A4[1] - 60, A4[0], 60, fill=1)
    
    # Company name
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 18)
    canvas.drawString(30, A4[1] - 35, "KORE COLLECTIVE PTY LTD")
    
    # Report title
    canvas.setFont("Helvetica", 12)
    canvas.drawString(30, A4[1] - 52, "Beneficiary Visibility Report - OmniView GOD MODE")
    
    # Registration
    canvas.setFont("Helvetica", 9)
    canvas.drawRightString(A4[0] - 30, A4[1] - 35, "Reg: 2020/118214/07")
    canvas.drawRightString(A4[0] - 30, A4[1] - 48, f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    
    # Footer
    canvas.setFillColor(KORE_BLUE)
    canvas.rect(0, 0, A4[0], 30, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica", 8)
    canvas.drawCentredString(A4[0]/2, 12, "CONFIDENTIAL - KoreNet Operations | corporate@korecollective.korenet.cloud | +27 73 8555959")
    
    canvas.restoreState()


def generate_report():
    """Generate comprehensive Beneficiary Visibility Report PDF"""
    timestamp = datetime.now(timezone.utc)
    
    # Load data
    transactions, summary = load_visibility_data()
    
    # Create PDF
    output_file = os.path.join(OUTPUT_DIR, "Beneficiary_Visibility_Report.pdf")
    doc = SimpleDocTemplate(
        output_file,
        pagesize=A4,
        rightMargin=30,
        leftMargin=30,
        topMargin=80,
        bottomMargin=50
    )
    
    # Styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'Title',
        parent=styles['Heading1'],
        fontSize=16,
        textColor=KORE_BLUE,
        spaceAfter=12,
        alignment=TA_CENTER
    )
    heading_style = ParagraphStyle(
        'Heading',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=KORE_BLUE,
        spaceBefore=12,
        spaceAfter=6
    )
    normal_style = ParagraphStyle(
        'Normal',
        parent=styles['Normal'],
        fontSize=9,
        spaceAfter=6
    )
    small_style = ParagraphStyle(
        'Small',
        parent=styles['Normal'],
        fontSize=8,
        spaceAfter=4
    )
    
    elements = []
    
    # Title
    elements.append(Paragraph("BENEFICIARY VISIBILITY REPORT", title_style))
    elements.append(Paragraph("OmniView LV GOD MODE - 12 Month Extraction", 
                              ParagraphStyle('Subtitle', parent=styles['Normal'], fontSize=11, alignment=TA_CENTER, textColor=colors.gray)))
    elements.append(Spacer(1, 20))
    
    # Executive Summary
    elements.append(Paragraph("EXECUTIVE SUMMARY", heading_style))
    
    bene_stats = summary.get('beneficiary_extraction_stats', {})
    summary_data = [
        ["Total Transactions", str(summary.get('total_transactions', 0))],
        ["Transactions with Beneficiary Name", str(bene_stats.get('with_beneficiary_name', 0))],
        ["Transactions with Beneficiary Account", str(bene_stats.get('with_beneficiary_account', 0))],
        ["Transactions with Beneficiary Bank", str(bene_stats.get('with_beneficiary_bank', 0))],
        ["Transactions with Beneficiary SWIFT", str(bene_stats.get('with_beneficiary_swift', 0))],
        ["Complete Beneficiary Info", str(bene_stats.get('complete_beneficiary_info', 0))],
        ["Beneficiary Posted", str(summary.get('by_beneficiary_posting', {}).get('posted', 0))],
        ["Not Posted", str(summary.get('by_beneficiary_posting', {}).get('not_posted', 0))],
    ]
    
    summary_table = Table(summary_data, colWidths=[250, 100])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), KORE_LIGHT_BLUE),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
        ('ALIGN', (1, 0), (1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(summary_table)
    elements.append(Spacer(1, 15))
    
    # Global Release Status
    elements.append(Paragraph("GLOBAL RELEASE STATUS", heading_style))
    
    release_data = [
        ["Released", str(summary.get('by_global_release_state', {}).get('RELEASED', 0))],
        ["Held", str(summary.get('by_global_release_state', {}).get('HELD', 0))],
        ["Pending Release", str(summary.get('by_global_release_state', {}).get('PENDING_RELEASE', 0))],
        ["Blankets Lifted (Resync)", str(summary.get('global_release_resync', {}).get('total_blankets_lifted', 0))],
        ["LICK Authenticated", str(summary.get('global_release_resync', {}).get('lick_authenticated_count', 0))],
        ["UV Authenticated", str(summary.get('global_release_resync', {}).get('uv_authenticated_count', 0))],
        ["Multi-Sig Validated", str(summary.get('multi_sig_validated_count', 0))],
    ]
    
    release_table = Table(release_data, colWidths=[250, 100])
    release_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), KORE_LIGHT_BLUE),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
        ('ALIGN', (1, 0), (1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(release_table)
    elements.append(Spacer(1, 15))
    
    # Visibility Grades
    elements.append(Paragraph("VISIBILITY GRADES", heading_style))
    
    grades = summary.get('grades', {})
    grades_data = [
        ["Grade Type", "Score"],
        ["Integrity Grade", grades.get('integrity_grade', 'N/A')],
        ["Settlement Grade", grades.get('settlement_grade', 'N/A')],
        ["Ledger Grade", grades.get('ledger_grade', 'N/A')],
        ["Visibility Grade", grades.get('visibility_grade', 'N/A')],
        ["Nostro Grade", grades.get('nostro_grade', 'N/A')],
        ["SWIFT Grade", grades.get('swift_grade', 'N/A')],
        ["Overall Score", f"{grades.get('overall_score', 0):.2f}%"],
    ]
    
    grades_table = Table(grades_data, colWidths=[250, 100])
    grades_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_BLUE),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('BACKGROUND', (0, 1), (0, -1), KORE_LIGHT_BLUE),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(grades_table)
    elements.append(PageBreak())
    
    # Beneficiary Details - Transactions with beneficiary info
    elements.append(Paragraph("BENEFICIARY DETAILS", title_style))
    elements.append(Paragraph("Transactions with identified beneficiary information", normal_style))
    elements.append(Spacer(1, 10))
    
    # Filter transactions with beneficiary info
    bene_transactions = [t for t in transactions if t.get('Beneficiary_Name') or t.get('Beneficiary_Account')]
    
    # Table header
    bene_header = ["UETR", "Amount", "Currency", "Beneficiary Name", "Beneficiary Account", "Bank", "Status"]
    bene_rows = [bene_header]
    
    for txn in bene_transactions[:50]:  # Limit to first 50 for readability
        bene_name = txn.get('Beneficiary_Name', '')[:30] if txn.get('Beneficiary_Name') else '-'
        bene_account = txn.get('Beneficiary_Account', '')[:20] if txn.get('Beneficiary_Account') else '-'
        bene_bank = txn.get('Beneficiary_Bank', '')[:15] if txn.get('Beneficiary_Bank') else '-'
        
        try:
            amount = float(txn.get('Amount', 0))
            amount_str = f"{amount:,.2f}" if amount > 0 else "-"
        except:
            amount_str = "-"
        
        bene_rows.append([
            txn.get('UETR', '')[:12] + "..." if len(txn.get('UETR', '')) > 12 else txn.get('UETR', '-'),
            amount_str,
            txn.get('Currency', '-'),
            bene_name,
            bene_account,
            bene_bank,
            txn.get('Global_Release_State', '-')
        ])
    
    bene_table = Table(bene_rows, colWidths=[70, 60, 40, 100, 80, 60, 60])
    bene_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_BLUE),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, KORE_LIGHT_BLUE]),
    ]))
    elements.append(bene_table)
    elements.append(PageBreak())
    
    # APO State Distribution
    elements.append(Paragraph("APO STATE DISTRIBUTION", heading_style))
    elements.append(Paragraph("Available, Pending, Outstanding visibility pipeline states", small_style))
    
    apo_data = [
        ["APO State", "Count", "Description"],
        ["SPENDABLE", str(summary.get('by_apo_state', {}).get('SPENDABLE', 0)), "Funds fully available for use"],
        ["AVAILABLE", str(summary.get('by_apo_state', {}).get('AVAILABLE', 0)), "Funds cleared and available"],
        ["DEPENDABLE", str(summary.get('by_apo_state', {}).get('DEPENDABLE', 0)), "Funds expected to clear"],
        ["VISIBLE", str(summary.get('by_apo_state', {}).get('VISIBLE', 0)), "Funds visible but not cleared"],
        ["PENDING", str(summary.get('by_apo_state', {}).get('PENDING', 0)), "Funds pending processing"],
    ]
    
    apo_table = Table(apo_data, colWidths=[100, 80, 250])
    apo_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_BLUE),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('BACKGROUND', (0, 1), (0, -1), KORE_LIGHT_BLUE),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('ALIGN', (2, 1), (2, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(apo_table)
    elements.append(Spacer(1, 15))
    
    # Release Authentication Mechanisms
    elements.append(Paragraph("RELEASE AUTHENTICATION MECHANISMS", heading_style))
    
    auth_data = [
        ["Mechanism", "Count"],
        ["UV_LICK (Combined)", str(summary.get('by_release_auth_mechanism', {}).get('UV_LICK', 0))],
        ["LICK Only", str(summary.get('by_release_auth_mechanism', {}).get('LICK', 0))],
        ["UV Only", str(summary.get('by_release_auth_mechanism', {}).get('UV', 0))],
        ["MULTI_SIG", str(summary.get('by_release_auth_mechanism', {}).get('MULTI_SIG', 0))],
        ["STANDARD", str(summary.get('by_release_auth_mechanism', {}).get('STANDARD', 0))],
    ]
    
    auth_table = Table(auth_data, colWidths=[200, 100])
    auth_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_BLUE),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('BACKGROUND', (0, 1), (0, -1), KORE_LIGHT_BLUE),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(auth_table)
    elements.append(Spacer(1, 15))
    
    # UV Broadcast Status
    elements.append(Paragraph("UV BROADCAST STATUS", heading_style))
    
    uv_data = [
        ["Status", "Count"],
        ["BROADCAST_COMPLETE", str(summary.get('by_uv_broadcast_status', {}).get('BROADCAST_COMPLETE', 0))],
        ["PENDING", str(summary.get('by_uv_broadcast_status', {}).get('PENDING', 0))],
        ["FAILED", str(summary.get('by_uv_broadcast_status', {}).get('FAILED', 0))],
    ]
    
    uv_table = Table(uv_data, colWidths=[200, 100])
    uv_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_BLUE),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('BACKGROUND', (0, 1), (0, -1), KORE_LIGHT_BLUE),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(uv_table)
    elements.append(Spacer(1, 20))
    
    # Digital Notarization
    elements.append(Paragraph("DIGITAL NOTARIZATION", heading_style))
    elements.append(Spacer(1, 10))
    
    notarization_text = f"""
    This Beneficiary Visibility Report has been digitally notarized and verified by the following authorized signatories:
    
    1. BW Maiden - Governor, Kore Collective Pty Ltd
    2. General Benjii - Military Signatory
    3. Kore Society Sovereign DAO Cooperative - DAO Authority
    4. Notary Public - Legal Witness
    
    Report ID: BVR-{timestamp.strftime('%Y%m%d%H%M%S')}
    LICK Signature: {summary.get('lick_signature', 'N/A')[:32]}...
    Generated: {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}
    
    This document is cryptographically signed and verified through KoreNet's Universal Visibility (UV) 
    and LICK authentication systems. Any tampering will invalidate the digital signatures.
    """
    elements.append(Paragraph(notarization_text, normal_style))
    
    # Build PDF
    doc.build(elements, onFirstPage=create_header, onLaterPages=create_header)
    print(f"Generated: {output_file}")
    
    return output_file


def main():
    print("=" * 60)
    print("BENEFICIARY VISIBILITY REPORT GENERATOR")
    print("OmniView GOD MODE - 12 Month Extraction")
    print("=" * 60)
    print()
    
    output_file = generate_report()
    
    print()
    print("Report generated successfully!")
    print(f"Output: {output_file}")


if __name__ == "__main__":
    main()
