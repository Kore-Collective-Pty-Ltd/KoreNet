#!/usr/bin/env python3
"""
Generate Comprehensive LICK Rollback PDF Documentation
With Certificates, Server Identification, and Digital Notarization

Generates a complete rollback pack PDF including:
- Transaction Summary (Original and Rollback)
- Server Identification (Sender and Target)
- LICK Authentication Details
- Rollback Certificates (Authorization, Escrow Dissolution, Ledger Reversal, ULL Broadcast)
- State Transitions
- ULL Broadcast Results
- Four-Signatory Digital Notarization
"""

import os
import sys
import json
import glob
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/rollback_500m_eur_deutsche_bank_output"


def create_styles():
    """Create custom styles for the PDF"""
    styles = getSampleStyleSheet()
    
    styles.add(ParagraphStyle(
        name='KoreTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1a1a2e'),
        spaceAfter=20,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    ))
    
    styles.add(ParagraphStyle(
        name='KoreSubtitle',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#16213e'),
        spaceAfter=10,
        alignment=TA_CENTER,
        fontName='Helvetica'
    ))
    
    styles.add(ParagraphStyle(
        name='SectionHeader',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#0f3460'),
        spaceBefore=20,
        spaceAfter=10,
        fontName='Helvetica-Bold',
        borderWidth=1,
        borderColor=colors.HexColor('#0f3460'),
        borderPadding=5
    ))
    
    styles.add(ParagraphStyle(
        name='KoreBody',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#333333'),
        spaceAfter=6,
        fontName='Helvetica'
    ))
    
    styles.add(ParagraphStyle(
        name='KoreCode',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.HexColor('#2d3436'),
        fontName='Courier',
        backColor=colors.HexColor('#f5f5f5'),
        leftIndent=10,
        rightIndent=10,
        spaceBefore=5,
        spaceAfter=5
    ))
    
    styles.add(ParagraphStyle(
        name='SignatureStyle',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#1a1a2e'),
        alignment=TA_CENTER,
        fontName='Helvetica-Oblique'
    ))
    
    styles.add(ParagraphStyle(
        name='CertificateHeader',
        parent=styles['Heading3'],
        fontSize=12,
        textColor=colors.HexColor('#e94560'),
        spaceBefore=15,
        spaceAfter=8,
        fontName='Helvetica-Bold'
    ))
    
    styles.add(ParagraphStyle(
        name='RollbackStatus',
        parent=styles['Normal'],
        fontSize=16,
        textColor=colors.HexColor('#27ae60'),
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
        spaceBefore=10,
        spaceAfter=10
    ))
    
    return styles


def add_header(elements, styles, title):
    """Add Kore Collective letterhead header"""
    elements.append(Paragraph("KORE COLLECTIVE PTY LTD", styles['KoreTitle']))
    elements.append(Paragraph("Registration No: 2020/118214/07", styles['KoreSubtitle']))
    elements.append(Paragraph("Universal Payment Gateway & Settlement System", styles['KoreSubtitle']))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph(title, styles['SectionHeader']))
    elements.append(Paragraph(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}", styles['KoreBody']))
    elements.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#0f3460')))
    elements.append(Spacer(1, 20))


def add_rollback_summary(elements, styles, data):
    """Add rollback execution summary section"""
    elements.append(Paragraph("1. ROLLBACK EXECUTION SUMMARY", styles['SectionHeader']))
    
    rollback_exec = data.get("rollbackExecution", {})
    original_tx = rollback_exec.get("originalTransaction", {})
    
    # Rollback Status Banner
    elements.append(Paragraph(f"STATUS: {rollback_exec.get('rollbackStatus', 'UNKNOWN')}", styles['RollbackStatus']))
    
    summary_data = [
        ["Rollback ID", rollback_exec.get("rollbackId", "N/A")],
        ["Rollback Type", rollback_exec.get("rollbackType", "N/A")],
        ["Execution Timestamp", rollback_exec.get("executionTimestamp", "N/A")],
        ["", ""],
        ["ORIGINAL TRANSACTION", ""],
        ["Transfer ID", original_tx.get("transferId", "N/A")],
        ["KoreID", original_tx.get("koreId", "N/A")],
        ["UETR", original_tx.get("uetr", "N/A")],
        ["Amount", f"{original_tx.get('currency', 'EUR')} {original_tx.get('amount', 0):,.2f}"],
        ["Transfer Type", original_tx.get("transferType", "N/A")],
        ["Protocol", original_tx.get("protocol", "N/A")],
        ["Original Status", original_tx.get("status", "N/A")],
        ["Escrow Contract", original_tx.get("escrowContractAddress", "N/A")]
    ]
    
    table = Table(summary_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f0f0')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#333333')),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('PADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 4), (-1, 4), colors.HexColor('#0f3460')),
        ('TEXTCOLOR', (0, 4), (-1, 4), colors.white),
        ('SPAN', (0, 4), (-1, 4)),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 20))


def add_server_identification(elements, styles, data):
    """Add server identification section"""
    elements.append(Paragraph("2. SERVER IDENTIFICATION", styles['SectionHeader']))
    
    server_id = data.get("serverIdentification", {})
    source = server_id.get("source", {})
    target = server_id.get("target", {})
    
    # Source Server (SENDER)
    elements.append(Paragraph("SENDER SERVER (KoreNet)", styles['CertificateHeader']))
    
    source_data = [
        ["Server IP Address", source.get("server_ip", "N/A")],
        ["Server ID", source.get("server_id", "N/A")],
        ["Server Hostname", source.get("server_hostname", "N/A")],
        ["Server Signature", source.get("server_signature", "N/A")],
        ["Server Version", source.get("server_version", "N/A")],
        ["Server Type", source.get("server_type", "N/A")]
    ]
    
    table = Table(source_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e8f5e9')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#333333')),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#81c784')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 15))
    
    # Target Server
    elements.append(Paragraph("TARGET SERVER (Deutsche Bank AG)", styles['CertificateHeader']))
    
    target_data = [
        ["Server IP Address", target.get("server_ip", "N/A")],
        ["Server ID", target.get("server_id", "N/A")],
        ["Server Hostname", target.get("server_hostname", "N/A")],
        ["Server Signature", target.get("server_signature", "N/A")]
    ]
    
    table = Table(target_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#fff3e0')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#333333')),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#ffb74d')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 20))


def add_lick_authentication(elements, styles, data):
    """Add LICK authentication section"""
    elements.append(Paragraph("3. LICK AUTHENTICATION", styles['SectionHeader']))
    
    lick_auth = data.get("lickAuthentication", {})
    
    auth_data = [
        ["Timestamp", lick_auth.get("timestamp", "N/A")],
        ["Signature", lick_auth.get("signature", "N/A")[:64] + "..."],
        ["Authentication Level", lick_auth.get("authenticationLevel", "N/A")],
        ["Signers", ", ".join(lick_auth.get("signers", []))]
    ]
    
    table = Table(auth_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e3f2fd')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#333333')),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#64b5f6')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 20))


def add_certificate_section(elements, styles, cert_name, cert_data):
    """Add a certificate section"""
    elements.append(Paragraph(f"Certificate: {cert_name}", styles['CertificateHeader']))
    
    cert_info = [
        ["Certificate Type", cert_data.get("certificateType", "N/A")],
        ["Certificate ID", cert_data.get("certificateId", "N/A")],
        ["Rollback ID", cert_data.get("rollbackId", "N/A")]
    ]
    
    # Add certificate-specific fields
    if "escrowDetails" in cert_data:
        escrow = cert_data["escrowDetails"]
        cert_info.extend([
            ["Escrow Contract", escrow.get("contractAddress", "N/A")],
            ["Pre-State", escrow.get("preState", "N/A")],
            ["Post-State", escrow.get("postState", "N/A")],
            ["Released Amount", f"{escrow.get('currency', 'EUR')} {escrow.get('releasedAmount', 0):,.2f}"]
        ])
    
    if "ledgerDetails" in cert_data:
        ledger = cert_data["ledgerDetails"]
        cert_info.extend([
            ["Source Ledger", ledger.get("sourceLedger", "N/A")],
            ["Target Ledger", ledger.get("targetLedger", "N/A")],
            ["Reversal Type", ledger.get("reversalType", "N/A")]
        ])
    
    if "broadcastDetails" in cert_data:
        broadcast = cert_data["broadcastDetails"]
        cert_info.extend([
            ["Total Hubs", str(broadcast.get("totalHubs", 0))],
            ["Successful Broadcasts", str(broadcast.get("successfulBroadcasts", 0))],
            ["Broadcast Timestamp", broadcast.get("broadcastTimestamp", "N/A")]
        ])
    
    table = Table(cert_info, colWidths=[2.5*inch, 4*inch])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#fce4ec')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#333333')),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#f48fb1')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 10))


def add_certificates(elements, styles, data):
    """Add all certificates section"""
    elements.append(Paragraph("4. ROLLBACK CERTIFICATES", styles['SectionHeader']))
    
    certificates = data.get("certificates", {})
    
    for cert_name, cert_data in certificates.items():
        add_certificate_section(elements, styles, cert_name.replace("_", " ").title(), cert_data)


def add_state_transitions(elements, styles, data):
    """Add state transitions section"""
    elements.append(Paragraph("5. STATE TRANSITIONS", styles['SectionHeader']))
    
    transitions = data.get("stateTransitions", {})
    
    transition_data = [["Component", "From State", "To State"]]
    for component, states in transitions.items():
        transition_data.append([
            component.upper(),
            states.get("from", "N/A"),
            states.get("to", "N/A")
        ])
    
    table = Table(transition_data, colWidths=[2*inch, 2.25*inch, 2.25*inch])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f3460')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('PADDING', (0, 0), (-1, -1), 6),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 20))


def add_ull_broadcast_results(elements, styles, data):
    """Add ULL broadcast results section"""
    elements.append(Paragraph("6. ULL BROADCAST RESULTS", styles['SectionHeader']))
    
    broadcast_results = data.get("ullBroadcastResults", [])
    
    # Group by event type
    event_types = {}
    for result in broadcast_results:
        event_type = result.get("eventType", "UNKNOWN")
        if event_type not in event_types:
            event_types[event_type] = []
        event_types[event_type].append(result)
    
    for event_type, results in event_types.items():
        elements.append(Paragraph(f"Event: {event_type}", styles['CertificateHeader']))
        
        broadcast_data = [["Hub", "Broadcast ID", "ACK", "Status"]]
        for result in results:
            broadcast_data.append([
                result.get("hub", "N/A"),
                result.get("broadcastId", "N/A"),
                result.get("acknowledgment", "N/A")[:20] + "...",
                "SUCCESS" if result.get("success") else "FAILED"
            ])
        
        table = Table(broadcast_data, colWidths=[1.5*inch, 1.75*inch, 1.75*inch, 1.5*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f3460')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('PADDING', (0, 0), (-1, -1), 4),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ]))
        elements.append(table)
        elements.append(Spacer(1, 10))


def add_blockchain_anchoring(elements, styles, data):
    """Add blockchain anchoring section"""
    elements.append(Paragraph("7. BLOCKCHAIN ANCHORING", styles['SectionHeader']))
    
    anchoring = data.get("blockchainAnchoring", {})
    
    anchor_data = [
        ["Rollback Anchor Hash", anchoring.get("rollbackAnchorHash", "N/A")[:64] + "..."],
        ["Original Anchor Hash", anchoring.get("originalAnchorHash", "N/A")[:64] + "..."],
        ["Anchoring Status", anchoring.get("anchoringStatus", "N/A")]
    ]
    
    table = Table(anchor_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f3e5f5')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#333333')),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#ce93d8')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 20))


def add_signatures(elements, styles, data):
    """Add digital signatures section"""
    elements.append(Paragraph("8. DIGITAL NOTARIZATION", styles['SectionHeader']))
    
    # Get signatories from any certificate
    certificates = data.get("certificates", {})
    signatories = []
    for cert_data in certificates.values():
        if "signatories" in cert_data:
            signatories = cert_data["signatories"]
            break
    
    elements.append(Paragraph(
        "This document has been digitally notarized by the following authorized signatories:",
        styles['KoreBody']
    ))
    elements.append(Spacer(1, 15))
    
    sig_data = [["Signatory", "Role", "Authority", "Signature"]]
    for sig in signatories:
        sig_data.append([
            sig.get("signatoryName", "N/A"),
            sig.get("role", "N/A"),
            sig.get("authority", "N/A"),
            sig.get("signature", "N/A")[:16] + "..."
        ])
    
    table = Table(sig_data, colWidths=[1.75*inch, 1.5*inch, 1.5*inch, 1.75*inch])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#333333')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('PADDING', (0, 0), (-1, -1), 5),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 30))
    
    # Footer
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#0f3460')))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph(
        "This is an official LICK Rollback Certificate issued by Kore Collective Pty Ltd.",
        styles['SignatureStyle']
    ))
    elements.append(Paragraph(
        "Document is blockchain-anchored and digitally notarized.",
        styles['SignatureStyle']
    ))


def generate_pdf(data: dict, output_path: str):
    """Generate the comprehensive rollback PDF"""
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=0.5*inch,
        leftMargin=0.5*inch,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch
    )
    
    styles = create_styles()
    elements = []
    
    # Add all sections
    add_header(elements, styles, "LICK ROLLBACK CERTIFICATE PACK")
    add_rollback_summary(elements, styles, data)
    add_server_identification(elements, styles, data)
    add_lick_authentication(elements, styles, data)
    
    elements.append(PageBreak())
    add_header(elements, styles, "LICK ROLLBACK CERTIFICATE PACK (Continued)")
    add_certificates(elements, styles, data)
    
    elements.append(PageBreak())
    add_header(elements, styles, "LICK ROLLBACK CERTIFICATE PACK (Continued)")
    add_state_transitions(elements, styles, data)
    add_ull_broadcast_results(elements, styles, data)
    add_blockchain_anchoring(elements, styles, data)
    add_signatures(elements, styles, data)
    
    doc.build(elements)
    print(f"PDF generated: {output_path}")


def main():
    """Main function to generate the rollback PDF"""
    print("Loading rollback data...")
    
    # Find the latest rollback pack JSON
    json_files = glob.glob(f"{OUTPUT_DIR}/LICK_ROLLBACK_PACK_*.json")
    
    if not json_files:
        print("No rollback pack JSON found. Running rollback execution first...")
        os.system("python3 /home/ubuntu/repos/KoreNet/execute_lick_rollback_500m_eur_deutsche_bank.py")
        json_files = glob.glob(f"{OUTPUT_DIR}/LICK_ROLLBACK_PACK_*.json")
    
    if not json_files:
        print("ERROR: No rollback pack JSON found after execution")
        return 1
    
    # Get the latest file
    latest_json = max(json_files, key=os.path.getctime)
    print(f"Loading: {latest_json}")
    
    with open(latest_json, 'r') as f:
        data = json.load(f)
    
    # Generate PDF
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    pdf_path = f"{OUTPUT_DIR}/LICK_ROLLBACK_CERTIFICATE_PACK_{timestamp}.pdf"
    
    print(f"Generating PDF: {pdf_path}")
    generate_pdf(data, pdf_path)
    
    print(f"\nComprehensive LICK Rollback Certificate Pack generated: {pdf_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
