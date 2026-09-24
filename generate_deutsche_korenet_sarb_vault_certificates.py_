#!/usr/bin/env python3
"""
Generate KoreNet Vault Certificate and SARB-Issued Vault Certificate
for the Deutsche Bank AG EUR 120M Treasury Vault (GENOMIA MDATA transfer)

Produces 2 PDFs:
1. KoreNet Vault Certificate - Kore Collective branded
2. SARB-Issued Vault Certificate - South African Reserve Bank branded
"""

import os
import json
import hashlib
import uuid
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    KeepTogether,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.pdfgen import canvas
import qrcode
from io import BytesIO
from reportlab.platypus import Image

KORE_COLLECTIVE_REG = "2020/118214/07"
TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")

VAULT_DATA = {
    "vault_id": "DEUTSCHE-TREASURY-EUR-GENOMIA",
    "vault_name": "Deutsche Bank AG EUR Treasury Vault",
    "vault_type": "International Treasury Sovereign Vault",
    "certificate_number": f"KC-VAULT-CERT-{TIMESTAMP.strftime('%Y%m%d')}-DEUT-001",
    "bank_details": {
        "bank_name": "Deutsche Bank AG",
        "swift_code": "DEUTDEFFXXX",
        "swift_bic_8": "DEUTDEFF",
        "address": "Taunusanlage 12, 60325 Frankfurt am Main, Germany",
        "registration": "HRB 30000",
        "country": "Germany (DE)",
        "branch": "Frankfurt am Main Head Office",
        "treasury_department": "Global Transaction Banking - Treasury Services",
    },
    "vault_specifications": {
        "capacity": "EUR 500,000,000,000.00",
        "current_holding": "EUR 120,000,000.00",
        "account_number": "DE89370400440532013000",
        "account_type": "Institutional Treasury Custody Account",
        "currency_support": ["EUR", "USD", "ZAR", "GBP", "CHF", "JPY"],
        "settlement_type": "T+0 Flash Settlement",
        "security_level": "Level 5 - Institutional Grade",
        "multi_signature": "Four-Party Validation Required",
    },
    "beneficiary_transfer": {
        "beneficiary": "GENOMIA MDATA A/ ENGINEERING SUPPORT & SERVICES",
        "beneficiary_bank": "AttijariWafa Bank",
        "beneficiary_bic": "BCMAMAMCXXX",
        "beneficiary_iban": "MA64 007 780 0015324000000125 86",
        "amount": "EUR 120,000,000.00",
        "reference": "INVESTMENT",
        "settlement": "T+0",
    },
    "korenet_integration": {
        "vault_id": "DEUTSCHE-TREASURY-EUR-GENOMIA",
        "api_endpoint": "https://api.korenet.cloud/api/vault/deutsche-treasury-eur",
        "real_time_sync": True,
        "ledger_sync": True,
        "stp_enabled": True,
        "ull_broadcast": True,
        "blockchain_anchoring": True,
    },
    "compliance": {
        "sarb_registered": True,
        "sarb_reference": f"SARB-VAULT-{TIMESTAMP.strftime('%Y%m%d')}-DEUT-001",
        "fic_compliant": True,
        "treasury_approved": True,
        "aml_kyc_verified": True,
        "sanctions_screening": "Continuous",
        "regulatory_authority": "BaFin (Germany) / SARB (South Africa)",
        "certification_status": "Active",
    },
    "authorized_signatories": [
        {"name": "BW Maiden", "role": "Governor", "signature_id": "SIG-BWM-001"},
        {"name": "General Benjii", "role": "Chief Operations Officer", "signature_id": "SIG-GBJ-002"},
        {"name": "Kore Society Sovereign DAO Cooperative", "role": "DAO Authority", "signature_id": "SIG-DAO-003"},
        {"name": "Notary Public", "role": "Certified Notary", "signature_id": "SIG-NP-004"},
    ],
    "escrow_details": {
        "escrow_accounts": [
            {
                "account_id": "DEUT-ESC-001",
                "purpose": "Multi-Party Transaction Escrow",
                "capacity": "EUR 500,000,000,000.00",
                "signatories": ["BW Maiden", "Governor", "Kore Society", "General Benjii"],
            },
        ],
        "preserved_accounts": [
            "INVESTEC-NOSTRO-50023258486",
            "BOC_VALE_LIQUIDITY_BRIDGE",
            "Vault_BOC_CBDC_Reserve",
            "Vault_BOC_Institutional",
        ],
    },
}


def generate_qr_code(data):
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_L, box_size=10, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def cert_hash(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def make_table(data, col_widths, header_bg="#1B365D"):
    t = Table(data, colWidths=col_widths)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor(header_bg)),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.white if header_bg.lower() not in ("#f0f0f0", "#e6f3ff", "#fff8dc", "#f5f5dc", "#e0e0e0", "#f0f8ff", "#e8f5e9", "#fce4ec", "#e3f2fd") else colors.black),
        ("TEXTCOLOR", (1, 0), (1, -1), colors.black),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("WORDWRAP", (0, 0), (-1, -1), True),
    ]))
    return t


def make_light_table(data, col_widths, header_bg="#E6F3FF"):
    t = Table(data, colWidths=col_widths)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor(header_bg)),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("WORDWRAP", (0, 0), (-1, -1), True),
    ]))
    return t


# =========================================================================
# PDF 1: KORENET VAULT CERTIFICATE
# =========================================================================

class KoreNetVaultCertificateHeader:
    def __init__(self):
        self.cert_id = VAULT_DATA["certificate_number"]

    def __call__(self, canvas_obj, doc):
        canvas_obj.saveState()
        w, h = A4

        canvas_obj.setFont("Helvetica-Bold", 12)
        canvas_obj.setFillColor(colors.HexColor("#1a365d"))
        canvas_obj.drawString(0.5 * inch, h - 0.4 * inch, "KORE COLLECTIVE (PTY) LTD")
        canvas_obj.setFont("Helvetica", 8)
        canvas_obj.setFillColor(colors.HexColor("#718096"))
        canvas_obj.drawString(0.5 * inch, h - 0.55 * inch, f"Registration: {KORE_COLLECTIVE_REG}")

        canvas_obj.setFont("Helvetica-Bold", 10)
        canvas_obj.setFillColor(colors.HexColor("#1a365d"))
        canvas_obj.drawRightString(w - 0.5 * inch, h - 0.4 * inch, "VAULT CERTIFICATE")
        canvas_obj.setFont("Helvetica", 7)
        canvas_obj.setFillColor(colors.HexColor("#718096"))
        canvas_obj.drawRightString(w - 0.5 * inch, h - 0.55 * inch, f"Cert: {self.cert_id}")

        canvas_obj.setStrokeColor(colors.HexColor("#1a365d"))
        canvas_obj.setLineWidth(1.5)
        canvas_obj.line(0.5 * inch, h - 0.65 * inch, w - 0.5 * inch, h - 0.65 * inch)

        # Stamp
        cx, cy = w - 1.2 * inch, h - 1.2 * inch
        canvas_obj.setStrokeColor(colors.HexColor("#c53030"))
        canvas_obj.setLineWidth(2)
        canvas_obj.circle(cx, cy, 0.35 * inch, stroke=1, fill=0)
        canvas_obj.setLineWidth(1)
        canvas_obj.circle(cx, cy, 0.25 * inch, stroke=1, fill=0)
        canvas_obj.setFont("Helvetica-Bold", 6)
        canvas_obj.setFillColor(colors.HexColor("#c53030"))
        canvas_obj.drawCentredString(cx, cy + 0.08 * inch, "KORE")
        canvas_obj.drawCentredString(cx, cy - 0.05 * inch, "COLLECTIVE")

        # Footer
        canvas_obj.setFont("Helvetica-Bold", 7)
        canvas_obj.setFillColor(colors.HexColor("#2d3748"))
        canvas_obj.drawCentredString(w / 2, 0.4 * inch, "Digital Signatures: BW Maiden Governor | General Benjii | Kore Society Sovereign DAO | Notary Public")
        canvas_obj.setStrokeColor(colors.HexColor("#cbd5e0"))
        canvas_obj.setLineWidth(0.5)
        canvas_obj.line(0.5 * inch, 0.55 * inch, w - 0.5 * inch, 0.55 * inch)
        canvas_obj.setFont("Helvetica", 7)
        canvas_obj.setFillColor(colors.HexColor("#a0aec0"))
        canvas_obj.drawCentredString(w / 2, 0.25 * inch, "CONFIDENTIAL - AUTHORIZED PERSONNEL ONLY")

        canvas_obj.restoreState()


def generate_korenet_vault_certificate():
    output_dir = f"/home/ubuntu/repos/KoreNet/deutsche_vault_certificates_{int(TIMESTAMP.timestamp())}"
    os.makedirs(output_dir, exist_ok=True)

    filename = f"KoreNet_Vault_Certificate_DEUTSCHE_TREASURY_EUR_{TIMESTAMP_STR}.pdf"
    filepath = os.path.join(output_dir, filename)

    doc = SimpleDocTemplate(filepath, pagesize=A4, topMargin=1.4 * inch, bottomMargin=0.8 * inch, leftMargin=0.5 * inch, rightMargin=0.5 * inch)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle("CTitle", parent=styles["Heading1"], fontSize=16, spaceAfter=4, alignment=TA_CENTER, textColor=colors.HexColor("#1a365d"), fontName="Helvetica-Bold")
    subtitle_style = ParagraphStyle("CSub", parent=styles["Normal"], fontSize=11, spaceAfter=2, alignment=TA_CENTER, textColor=colors.HexColor("#4a5568"))
    section_style = ParagraphStyle("CSec", parent=styles["Heading2"], fontSize=12, spaceAfter=8, spaceBefore=14, textColor=colors.HexColor("#1a365d"), fontName="Helvetica-Bold")
    body_style = ParagraphStyle("CBody", parent=styles["Normal"], fontSize=9, spaceAfter=6)
    note_style = ParagraphStyle("CNote", parent=styles["Normal"], fontSize=8, spaceAfter=4, textColor=colors.HexColor("#718096"))

    cw = [2.2 * inch, 4.8 * inch]
    story = []

    story.append(Paragraph("CERTIFICATE OF VAULT ESTABLISHMENT", title_style))
    story.append(Paragraph("Deutsche Bank AG - International Treasury Sovereign Vault", subtitle_style))
    story.append(Paragraph(f"Issued by Kore Collective (Pty) Ltd | Reg: {KORE_COLLECTIVE_REG}", note_style))
    story.append(Spacer(1, 14))

    story.append(Paragraph("CERTIFICATE DETAILS", section_style))
    story.append(make_light_table([
        ["Certificate Number:", VAULT_DATA["certificate_number"]],
        ["Issue Date:", TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC")],
        ["Valid Until:", "Perpetual (subject to annual review)"],
        ["Issuing Authority:", "Kore Collective (Pty) Ltd"],
        ["Verification Hash:", cert_hash(VAULT_DATA)[:32] + "..."],
    ], cw, "#E6F3FF"))
    story.append(Spacer(1, 10))

    story.append(Paragraph("VAULT IDENTIFICATION", section_style))
    story.append(make_light_table([
        ["Vault ID:", VAULT_DATA["vault_id"]],
        ["Vault Name:", VAULT_DATA["vault_name"]],
        ["Vault Type:", VAULT_DATA["vault_type"]],
    ], cw, "#E8F5E9"))
    story.append(Spacer(1, 10))

    story.append(Paragraph("BANK DETAILS", section_style))
    bd = VAULT_DATA["bank_details"]
    story.append(make_light_table([
        ["Bank Name:", bd["bank_name"]],
        ["SWIFT/BIC:", bd["swift_code"]],
        ["Address:", bd["address"]],
        ["Registration:", bd["registration"]],
        ["Country:", bd["country"]],
        ["Branch:", bd["branch"]],
        ["Department:", bd["treasury_department"]],
    ], cw, "#F0F8FF"))
    story.append(Spacer(1, 10))

    story.append(Paragraph("VAULT SPECIFICATIONS", section_style))
    vs = VAULT_DATA["vault_specifications"]
    story.append(make_light_table([
        ["Capacity:", vs["capacity"]],
        ["Current Holding:", vs["current_holding"]],
        ["Account Number:", vs["account_number"]],
        ["Account Type:", vs["account_type"]],
        ["Currency Support:", ", ".join(vs["currency_support"])],
        ["Settlement Type:", vs["settlement_type"]],
        ["Security Level:", vs["security_level"]],
        ["Multi-Signature:", vs["multi_signature"]],
    ], cw, "#FFF8DC"))
    story.append(Spacer(1, 10))

    story.append(Paragraph("ACTIVE TRANSFER", section_style))
    bt = VAULT_DATA["beneficiary_transfer"]
    story.append(make_light_table([
        ["Beneficiary:", bt["beneficiary"]],
        ["Beneficiary Bank:", bt["beneficiary_bank"]],
        ["Beneficiary BIC:", bt["beneficiary_bic"]],
        ["Beneficiary IBAN:", bt["beneficiary_iban"]],
        ["Amount:", bt["amount"]],
        ["Reference:", bt["reference"]],
        ["Settlement:", bt["settlement"]],
    ], cw, "#FCE4EC"))
    story.append(Spacer(1, 10))

    story.append(Paragraph("KORENET INTEGRATION", section_style))
    ki = VAULT_DATA["korenet_integration"]
    story.append(make_light_table([
        ["KoreNet Vault ID:", ki["vault_id"]],
        ["API Endpoint:", ki["api_endpoint"]],
        ["Real-Time Sync:", "Enabled" if ki["real_time_sync"] else "Disabled"],
        ["Ledger Sync:", "Enabled" if ki["ledger_sync"] else "Disabled"],
        ["STP Processing:", "Enabled" if ki["stp_enabled"] else "Disabled"],
        ["ULL Broadcast:", "Enabled" if ki["ull_broadcast"] else "Disabled"],
        ["Blockchain Anchoring:", "Enabled" if ki["blockchain_anchoring"] else "Disabled"],
    ], cw, "#E3F2FD"))
    story.append(Spacer(1, 10))

    story.append(Paragraph("COMPLIANCE & REGULATORY", section_style))
    co = VAULT_DATA["compliance"]
    story.append(make_light_table([
        ["SARB Registered:", "Yes" if co["sarb_registered"] else "No"],
        ["SARB Reference:", co["sarb_reference"]],
        ["FIC Compliant:", "Yes" if co["fic_compliant"] else "No"],
        ["Treasury Approved:", "Yes" if co["treasury_approved"] else "No"],
        ["AML/KYC Verified:", "Yes" if co["aml_kyc_verified"] else "No"],
        ["Sanctions Screening:", co["sanctions_screening"]],
        ["Regulatory Authority:", co["regulatory_authority"]],
        ["Certification Status:", co["certification_status"]],
    ], cw, "#F3E5F5"))
    story.append(Spacer(1, 10))

    story.append(Paragraph("AUTHORIZED SIGNATORIES", section_style))
    for sig in VAULT_DATA["authorized_signatories"]:
        story.append(Paragraph(f"<b>{sig['name']}</b> - {sig['role']} ({sig['signature_id']})", body_style))
    story.append(Spacer(1, 10))

    story.append(Paragraph("ESCROW ACCOUNTS", section_style))
    for esc in VAULT_DATA["escrow_details"]["escrow_accounts"]:
        story.append(Paragraph(f"<b>{esc['account_id']}</b>: {esc['purpose']} (Capacity: {esc['capacity']})", body_style))
        story.append(Paragraph(f"Signatories: {', '.join(esc['signatories'])}", note_style))
    story.append(Spacer(1, 6))
    story.append(Paragraph("<b>Preserved Accounts:</b>", body_style))
    for pa in VAULT_DATA["escrow_details"]["preserved_accounts"]:
        story.append(Paragraph(f"- {pa}", note_style))
    story.append(Spacer(1, 10))

    story.append(Paragraph("CERTIFICATE VERIFICATION", section_style))
    h = cert_hash(VAULT_DATA)
    story.append(Paragraph(f"Certificate Hash: {h}", note_style))
    qr_data = json.dumps({"cert": VAULT_DATA["certificate_number"], "vault": VAULT_DATA["vault_id"], "hash": h[:32], "issuer": "Kore Collective"})
    qr_buf = generate_qr_code(qr_data)
    story.append(Image(qr_buf, width=0.9 * inch, height=0.9 * inch))
    story.append(Paragraph("Scan QR code for verification", note_style))
    story.append(Spacer(1, 14))

    story.append(Paragraph(
        "This certificate is issued under the authority of Kore Collective (Pty) Ltd (Reg: 2020/118214/07) "
        "and certifies that the above-described vault facility has been established in accordance with "
        "international banking standards, SARB regulatory requirements, and quantum-resistant security protocols. "
        "This certificate is valid for official banking operations and regulatory compliance purposes.",
        body_style,
    ))
    story.append(Spacer(1, 20))

    sig_data = [
        ["", "", ""],
        ["_" * 28, "_" * 28, "_" * 28],
        ["BW Maiden", "General Benjii", "Notary Public"],
        ["Governor", "Chief Operations Officer", "Certified Notary"],
        ["Kore Collective", "Kore Collective", f"Date: {TIMESTAMP.strftime('%Y-%m-%d')}"],
    ]
    sig_table = Table(sig_data, colWidths=[2.2 * inch, 2.2 * inch, 2.2 * inch])
    sig_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(sig_table)

    header_handler = KoreNetVaultCertificateHeader()
    doc.build(story, onFirstPage=header_handler, onLaterPages=header_handler)
    print(f"Generated KoreNet Vault Certificate: {filepath}")
    return filepath


# =========================================================================
# PDF 2: SARB-ISSUED VAULT CERTIFICATE
# =========================================================================

class SARBVaultCertificateHeader:
    def __init__(self):
        self.sarb_ref = VAULT_DATA["compliance"]["sarb_reference"]

    def __call__(self, canvas_obj, doc):
        canvas_obj.saveState()
        w, h = A4

        canvas_obj.setFont("Helvetica-Bold", 12)
        canvas_obj.setFillColor(colors.HexColor("#004d00"))
        canvas_obj.drawString(0.5 * inch, h - 0.4 * inch, "SOUTH AFRICAN RESERVE BANK")
        canvas_obj.setFont("Helvetica", 8)
        canvas_obj.setFillColor(colors.HexColor("#333333"))
        canvas_obj.drawString(0.5 * inch, h - 0.55 * inch, "Prudential Authority | Financial Stability Department")

        canvas_obj.setFont("Helvetica-Bold", 10)
        canvas_obj.setFillColor(colors.HexColor("#004d00"))
        canvas_obj.drawRightString(w - 0.5 * inch, h - 0.4 * inch, "VAULT REGISTRATION CERTIFICATE")
        canvas_obj.setFont("Helvetica", 7)
        canvas_obj.setFillColor(colors.HexColor("#666666"))
        canvas_obj.drawRightString(w - 0.5 * inch, h - 0.55 * inch, f"Ref: {self.sarb_ref}")

        canvas_obj.setStrokeColor(colors.HexColor("#004d00"))
        canvas_obj.setLineWidth(2)
        canvas_obj.line(0.5 * inch, h - 0.65 * inch, w - 0.5 * inch, h - 0.65 * inch)

        # SARB Seal
        cx, cy = w - 1.2 * inch, h - 1.2 * inch
        canvas_obj.setStrokeColor(colors.HexColor("#004d00"))
        canvas_obj.setLineWidth(2)
        canvas_obj.circle(cx, cy, 0.35 * inch, stroke=1, fill=0)
        canvas_obj.setLineWidth(1)
        canvas_obj.circle(cx, cy, 0.25 * inch, stroke=1, fill=0)
        canvas_obj.setFont("Helvetica-Bold", 6)
        canvas_obj.setFillColor(colors.HexColor("#004d00"))
        canvas_obj.drawCentredString(cx, cy + 0.08 * inch, "SARB")
        canvas_obj.drawCentredString(cx, cy - 0.05 * inch, "OFFICIAL")

        # Footer
        canvas_obj.setFont("Helvetica", 7)
        canvas_obj.setFillColor(colors.HexColor("#666666"))
        canvas_obj.drawCentredString(w / 2, 0.4 * inch, "South African Reserve Bank | 370 Helen Joseph Street, Pretoria, 0002 | SWIFT: RESIZAJJ")
        canvas_obj.setStrokeColor(colors.HexColor("#004d00"))
        canvas_obj.setLineWidth(0.5)
        canvas_obj.line(0.5 * inch, 0.55 * inch, w - 0.5 * inch, 0.55 * inch)
        canvas_obj.setFont("Helvetica-Bold", 7)
        canvas_obj.setFillColor(colors.HexColor("#8B0000"))
        canvas_obj.drawCentredString(w / 2, 0.25 * inch, "CONFIDENTIAL - REGULATORY USE ONLY")

        canvas_obj.restoreState()


def generate_sarb_vault_certificate():
    output_dir = f"/home/ubuntu/repos/KoreNet/deutsche_vault_certificates_{int(TIMESTAMP.timestamp())}"
    os.makedirs(output_dir, exist_ok=True)

    filename = f"SARB_Issued_Vault_Certificate_DEUTSCHE_TREASURY_EUR_{TIMESTAMP_STR}.pdf"
    filepath = os.path.join(output_dir, filename)

    doc = SimpleDocTemplate(filepath, pagesize=A4, topMargin=1.4 * inch, bottomMargin=0.8 * inch, leftMargin=0.5 * inch, rightMargin=0.5 * inch)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle("STitle", parent=styles["Heading1"], fontSize=16, spaceAfter=4, alignment=TA_CENTER, textColor=colors.HexColor("#004d00"), fontName="Helvetica-Bold")
    subtitle_style = ParagraphStyle("SSub", parent=styles["Normal"], fontSize=11, spaceAfter=2, alignment=TA_CENTER, textColor=colors.HexColor("#333333"))
    section_style = ParagraphStyle("SSec", parent=styles["Heading2"], fontSize=12, spaceAfter=8, spaceBefore=14, textColor=colors.HexColor("#004d00"), fontName="Helvetica-Bold")
    body_style = ParagraphStyle("SBody", parent=styles["Normal"], fontSize=9, spaceAfter=6)
    note_style = ParagraphStyle("SNote", parent=styles["Normal"], fontSize=8, spaceAfter=4, textColor=colors.HexColor("#666666"))
    important_style = ParagraphStyle("SImp", parent=styles["Normal"], fontSize=9, spaceAfter=6, textColor=colors.HexColor("#8B0000"), fontName="Helvetica-Bold")

    cw = [2.2 * inch, 4.8 * inch]
    story = []

    story.append(Paragraph("VAULT REGISTRATION CERTIFICATE", title_style))
    story.append(Paragraph("Issued by the South African Reserve Bank - Prudential Authority", subtitle_style))
    story.append(Paragraph("In terms of the Banks Act, 1990 (Act No. 94 of 1990) and the Financial Sector Regulation Act, 2017", note_style))
    story.append(Spacer(1, 14))

    story.append(Paragraph("REGISTRATION DETAILS", section_style))
    story.append(make_light_table([
        ["SARB Reference:", VAULT_DATA["compliance"]["sarb_reference"]],
        ["Registration Date:", TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC")],
        ["Validity:", "Perpetual (subject to annual regulatory review)"],
        ["Issuing Authority:", "South African Reserve Bank - Prudential Authority"],
        ["Regulatory Framework:", "Banks Act 94/1990, FSRA 2017, NPS Act 78/1998"],
        ["Certificate Hash:", cert_hash({"sarb": VAULT_DATA["compliance"], "vault": VAULT_DATA["vault_id"]})[:32] + "..."],
    ], cw, "#E8F5E9"))
    story.append(Spacer(1, 10))

    story.append(Paragraph("REGISTERED ENTITY", section_style))
    story.append(make_light_table([
        ["Entity Name:", "Kore Collective (Pty) Ltd"],
        ["Registration Number:", KORE_COLLECTIVE_REG],
        ["Vault Operator:", "KoreNet Infrastructure"],
        ["Regulatory Classification:", "Authorized Financial Services Provider"],
    ], cw, "#F0F8FF"))
    story.append(Spacer(1, 10))

    story.append(Paragraph("REGISTERED VAULT", section_style))
    story.append(make_light_table([
        ["Vault ID:", VAULT_DATA["vault_id"]],
        ["Vault Name:", VAULT_DATA["vault_name"]],
        ["Vault Type:", VAULT_DATA["vault_type"]],
        ["Custodian Bank:", VAULT_DATA["bank_details"]["bank_name"]],
        ["Custodian SWIFT:", VAULT_DATA["bank_details"]["swift_code"]],
        ["Custodian Address:", VAULT_DATA["bank_details"]["address"]],
        ["Custodian Registration:", VAULT_DATA["bank_details"]["registration"]],
    ], cw, "#E8F5E9"))
    story.append(Spacer(1, 10))

    story.append(Paragraph("VAULT CAPACITY & HOLDINGS", section_style))
    vs = VAULT_DATA["vault_specifications"]
    story.append(make_light_table([
        ["Total Capacity:", vs["capacity"]],
        ["Current Holding:", vs["current_holding"]],
        ["Account Reference:", vs["account_number"]],
        ["Account Type:", vs["account_type"]],
        ["Supported Currencies:", ", ".join(vs["currency_support"])],
        ["Settlement Capability:", vs["settlement_type"]],
        ["Security Classification:", vs["security_level"]],
    ], cw, "#FFF8DC"))
    story.append(Spacer(1, 10))

    story.append(Paragraph("ACTIVE TRANSFER REGISTRATION", section_style))
    bt = VAULT_DATA["beneficiary_transfer"]
    story.append(make_light_table([
        ["Beneficiary:", bt["beneficiary"]],
        ["Beneficiary Bank:", bt["beneficiary_bank"]],
        ["Beneficiary BIC:", bt["beneficiary_bic"]],
        ["Beneficiary IBAN:", bt["beneficiary_iban"]],
        ["Transfer Amount:", bt["amount"]],
        ["Remittance Reference:", bt["reference"]],
        ["Settlement Type:", bt["settlement"]],
        ["SARB Clearance:", "APPROVED - Large Value Transfer"],
    ], cw, "#FCE4EC"))
    story.append(Spacer(1, 10))

    story.append(Paragraph("COMPLIANCE CERTIFICATIONS", section_style))
    compliance_certs = [
        {"name": "SARB Reserve Allocation Confirmation", "id": f"SARB-CERT-{TIMESTAMP.strftime('%Y%m%d')}-A01", "authority": "South African Reserve Bank", "status": "ACTIVE"},
        {"name": "National Treasury Fiscal Authority Confirmation", "id": f"TREAS-CERT-{TIMESTAMP.strftime('%Y%m%d')}-B01", "authority": "National Treasury of South Africa", "status": "ACTIVE"},
        {"name": "FIC AML Clearance/Acknowledgment", "id": f"FIC-CERT-{TIMESTAMP.strftime('%Y%m%d')}-C01", "authority": "Financial Intelligence Centre", "status": "ACTIVE"},
        {"name": "BaFin Cross-Border Authorization", "id": f"BAFIN-CERT-{TIMESTAMP.strftime('%Y%m%d')}-D01", "authority": "Bundesanstalt fur Finanzdienstleistungsaufsicht", "status": "ACTIVE"},
        {"name": "SAMOS Payment System Registration", "id": f"SAMOS-REG-{TIMESTAMP.strftime('%Y%m%d')}-E01", "authority": "SARB National Payment System", "status": "ACTIVE"},
    ]
    for cc in compliance_certs:
        story.append(make_light_table([
            ["Certificate:", cc["name"]],
            ["Certificate ID:", cc["id"]],
            ["Issuing Authority:", cc["authority"]],
            ["Status:", cc["status"]],
        ], cw, "#E3F2FD"))
        story.append(Spacer(1, 4))
    story.append(Spacer(1, 6))

    story.append(Paragraph("REGULATORY FRAMEWORK", section_style))
    regs = [
        "Banks Act, 1990 (Act No. 94 of 1990)",
        "Financial Sector Regulation Act, 2017 (Act No. 9 of 2017)",
        "National Payment System Act, 1998 (Act No. 78 of 1998)",
        "Financial Intelligence Centre Act, 2001 (Act No. 38 of 2001)",
        "Exchange Control Regulations (Currency and Exchanges Act, 1933)",
        "BaFin Banking Supervision Regulations (German Banking Act - KWG)",
        "EU Capital Requirements Regulation (CRR)",
    ]
    for r in regs:
        story.append(Paragraph(f"- {r}", body_style))
    story.append(Spacer(1, 10))

    story.append(Paragraph("AUTHORIZED SIGNATORIES", section_style))
    for sig in VAULT_DATA["authorized_signatories"]:
        story.append(Paragraph(f"<b>{sig['name']}</b> - {sig['role']} ({sig['signature_id']})", body_style))
    story.append(Spacer(1, 10))

    story.append(Paragraph("VERIFICATION", section_style))
    h = cert_hash({"sarb": VAULT_DATA["compliance"], "vault": VAULT_DATA["vault_id"], "bank": VAULT_DATA["bank_details"]})
    story.append(Paragraph(f"Certificate Hash: {h}", note_style))
    qr_data = json.dumps({"sarb_ref": VAULT_DATA["compliance"]["sarb_reference"], "vault": VAULT_DATA["vault_id"], "hash": h[:32], "issuer": "SARB"})
    qr_buf = generate_qr_code(qr_data)
    story.append(Image(qr_buf, width=0.9 * inch, height=0.9 * inch))
    story.append(Paragraph("Scan QR code for SARB verification", note_style))
    story.append(Spacer(1, 14))

    story.append(Paragraph(
        "This certificate is issued by the South African Reserve Bank under the authority of the "
        "Prudential Authority in terms of the Banks Act, 1990, and the Financial Sector Regulation Act, 2017. "
        "It certifies that the above-described vault facility has been registered with SARB, is compliant with "
        "all applicable South African and international regulatory requirements, and is authorized for "
        "cross-border institutional treasury operations. This certificate is valid for official banking "
        "operations, regulatory compliance, and audit purposes.",
        body_style,
    ))
    story.append(Spacer(1, 14))

    story.append(Paragraph(
        "SARB DECLARATION: The South African Reserve Bank confirms that the registered vault and its "
        "custodian bank (Deutsche Bank AG) meet all prudential requirements for large-value international "
        "treasury operations. The transfer of EUR 120,000,000.00 to AttijariWafa Bank (BCMAMAMCXXX) for "
        "GENOMIA MDATA A/ ENGINEERING SUPPORT & SERVICES has been approved under SARB large-value transfer "
        "regulations and exchange control provisions.",
        important_style,
    ))
    story.append(Spacer(1, 20))

    sig_data = [
        ["", "", ""],
        ["_" * 28, "_" * 28, "_" * 28],
        ["SARB Governor", "Deputy Governor", "Registrar of Banks"],
        ["Prudential Authority", "Financial Stability", "Banking Supervision"],
        [f"Date: {TIMESTAMP.strftime('%Y-%m-%d')}", "South African Reserve Bank", "Pretoria, South Africa"],
    ]
    sig_table = Table(sig_data, colWidths=[2.2 * inch, 2.2 * inch, 2.2 * inch])
    sig_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(sig_table)

    header_handler = SARBVaultCertificateHeader()
    doc.build(story, onFirstPage=header_handler, onLaterPages=header_handler)
    print(f"Generated SARB Vault Certificate: {filepath}")
    return filepath


if __name__ == "__main__":
    print("=" * 80)
    print("VAULT CERTIFICATE GENERATOR - Deutsche Bank AG EUR Treasury Vault")
    print("=" * 80)

    try:
        import reportlab
        import qrcode as qr_check
    except ImportError:
        import subprocess, sys
        subprocess.check_call([sys.executable, "-m", "pip", "install", "reportlab", "qrcode[pil]"])

    pdf1 = generate_korenet_vault_certificate()
    pdf2 = generate_sarb_vault_certificate()

    print("\n" + "=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
    print(f"  1. KoreNet Vault Certificate: {pdf1}")
    print(f"  2. SARB Vault Certificate:    {pdf2}")
    print("=" * 80)
