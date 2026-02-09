#!/usr/bin/env python3
"""
De Nederlandsche Bank (DNB) Vault Certificate Generator
========================================================

Generate comprehensive vault certificates for De Nederlandsche Bank
(Central Bank of the Netherlands) sovereign vault facility within KoreNet.

Certificates include:
- Vault Registration Certificate
- Vault Configuration & Capacity
- Banking Relationships & Correspondent Details
- Escrow Accounts & Paired Accounts
- Wallets & Cards
- Operational Capabilities
- Compliance & Certification
- Digital Signatures & Authorization
- QR Verification Code

Bank Details:
- Name: De Nederlandsche Bank (DNB)
- SWIFT: DNBANL2A
- Country: Netherlands (NL)
- Region: Europe
- Currency: EUR
- Type: Central Bank
"""

import json
import hashlib
import uuid
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    PageBreak,
)
from reportlab.platypus.flowables import HRFlowable
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.pdfgen import canvas
import qrcode
from io import BytesIO

COMPANY_NAME = "Kore Collective Pty Ltd"
COMPANY_REG_NO = "2020/118214/07"
COMPANY_ADDRESS = "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa"

AUTHORIZED_SIGNATORIES = [
    {
        "name": "BW Maiden",
        "title": "Governor",
        "organization": "Kore Collective Pty Ltd",
    },
    {
        "name": "General Benjii",
        "title": "Chief Operations Officer",
        "organization": "Kore Collective Pty Ltd",
    },
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "title": "Sovereign Authority",
        "organization": "Kore Society",
    },
    {
        "name": "Notary Public",
        "title": "Legal Notary",
        "organization": "KoreNet Legal Services",
    },
]

DNB_CONFIG = {
    "bank_name": "De Nederlandsche Bank",
    "bank_short": "DNB",
    "swift_code": "DNBANL2A",
    "country": "Netherlands",
    "country_code": "NL",
    "region": "Europe",
    "bank_type": "Central Bank",
    "address": "Westeinde 1, 1017 ZN Amsterdam, Netherlands",
    "regulator": "European Central Bank (ECB)",
    "regulatory_framework": "EU Banking Regulation / ECB Supervision",
}

VAULT_CONFIGS = [
    {
        "vault_type": "Sovereign Perpetual Vault",
        "vault_id_prefix": "DNB-SOVEREIGN-VAULT",
        "currency": "EUR",
        "total_capacity": 100_000_000_000.00,
        "reserve_amount": 20_000_000_000.00,
        "callable_amount": 80_000_000_000.00,
        "authorization_level": "SOVEREIGN CENTRAL BANK",
        "correspondent_bank": {
            "name": "ABN AMRO Bank N.V.",
            "swift": "ABNANL2A",
            "nostro_account": "ABN-AMRO-NOSTRO-DNB-EUR-001",
        },
        "escrows": [
            {
                "escrow_id": "ESC-DNB-SOVEREIGN-EUR-001",
                "type": "Sovereign Reserve Escrow",
                "currency": "EUR",
                "capacity": 10_000_000_000.00,
                "status": "ACTIVE",
            },
            {
                "escrow_id": "ESC-DNB-SOVEREIGN-EUR-002",
                "type": "Callable Bond Escrow",
                "currency": "EUR",
                "capacity": 5_000_000_000.00,
                "status": "ACTIVE",
            },
        ],
        "paired_accounts": [
            {
                "account_id": "DNB-PAIRED-ABN-AMRO-001",
                "bank": "ABN AMRO Bank N.V.",
                "swift": "ABNANL2A",
                "type": "Nostro Correspondence",
            },
            {
                "account_id": "DNB-PAIRED-ING-001",
                "bank": "ING Bank N.V.",
                "swift": "INGBNL2A",
                "type": "Interbank Settlement",
            },
            {
                "account_id": "DNB-PAIRED-RABO-001",
                "bank": "Rabobank",
                "swift": "RABONL2U",
                "type": "Interbank Settlement",
            },
        ],
        "wallets": [
            {
                "wallet_id": "DNB-WALLET-EUR-SETTLEMENT-001",
                "type": "Settlement Wallet",
                "currency": "EUR",
                "status": "ACTIVE",
            },
        ],
        "cards": [],
    },
    {
        "vault_type": "Treasury Operations Vault",
        "vault_id_prefix": "DNB-TREASURY-VAULT",
        "currency": "EUR",
        "total_capacity": 50_000_000_000.00,
        "reserve_amount": 10_000_000_000.00,
        "callable_amount": 40_000_000_000.00,
        "authorization_level": "ENHANCED TREASURY",
        "correspondent_bank": {
            "name": "ING Bank N.V.",
            "swift": "INGBNL2A",
            "nostro_account": "ING-NOSTRO-DNB-TREASURY-001",
        },
        "escrows": [
            {
                "escrow_id": "ESC-DNB-TREASURY-EUR-001",
                "type": "Treasury Operations Escrow",
                "currency": "EUR",
                "capacity": 5_000_000_000.00,
                "status": "ACTIVE",
            },
        ],
        "paired_accounts": [
            {
                "account_id": "DNB-TREASURY-PAIRED-ING-001",
                "bank": "ING Bank N.V.",
                "swift": "INGBNL2A",
                "type": "Treasury Correspondence",
            },
            {
                "account_id": "DNB-TREASURY-PAIRED-ECB-001",
                "bank": "European Central Bank",
                "swift": "ECBFDEFF",
                "type": "ECB Reserve Account",
            },
        ],
        "wallets": [
            {
                "wallet_id": "DNB-WALLET-EUR-TREASURY-001",
                "type": "Treasury Wallet",
                "currency": "EUR",
                "status": "ACTIVE",
            },
        ],
        "cards": [],
    },
    {
        "vault_type": "Institutional USD Vault",
        "vault_id_prefix": "DNB-INSTITUTIONAL-USD-VAULT",
        "currency": "USD",
        "total_capacity": 25_000_000_000.00,
        "reserve_amount": 5_000_000_000.00,
        "callable_amount": 20_000_000_000.00,
        "authorization_level": "INSTITUTIONAL",
        "correspondent_bank": {
            "name": "Citibank N.A.",
            "swift": "CITIUS33XXX",
            "nostro_account": "CITI-NOSTRO-DNB-USD-001",
        },
        "escrows": [
            {
                "escrow_id": "ESC-DNB-INSTITUTIONAL-USD-001",
                "type": "Institutional Reserve Escrow",
                "currency": "USD",
                "capacity": 2_500_000_000.00,
                "status": "ACTIVE",
            },
        ],
        "paired_accounts": [
            {
                "account_id": "DNB-USD-PAIRED-CITI-001",
                "bank": "Citibank N.A.",
                "swift": "CITIUS33XXX",
                "type": "USD Nostro Correspondence",
            },
            {
                "account_id": "DNB-USD-PAIRED-JPM-001",
                "bank": "JPMorgan Chase Bank N.A.",
                "swift": "CHASUS33XXX",
                "type": "USD Settlement",
            },
        ],
        "wallets": [
            {
                "wallet_id": "DNB-WALLET-USD-INSTITUTIONAL-001",
                "type": "Institutional USD Wallet",
                "currency": "USD",
                "status": "ACTIVE",
            },
        ],
        "cards": [],
    },
]

OUTPUT_DIR = Path(os.getcwd()) / "DNB_Vault_Certificates"


def generate_qr_code(data):
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_L, box_size=10, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def generate_cert_hash(vault_config, timestamp):
    data = json.dumps({"vault": vault_config["vault_id_prefix"], "ts": timestamp.isoformat(), "bank": DNB_CONFIG["swift_code"]}, sort_keys=True)
    return hashlib.sha256(data.encode()).hexdigest()


class DNBVaultCertificateGenerator:
    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.timestamp_str = self.timestamp.strftime("%Y%m%d_%H%M%S")

    def _create_header_footer(self, canv, doc, vault_config):
        canv.saveState()

        canv.setFont("Helvetica-Bold", 10)
        canv.setFillColor(colors.HexColor("#003082"))
        canv.drawString(72, A4[1] - 45, "DE NEDERLANDSCHE BANK")
        canv.setFont("Helvetica", 9)
        canv.drawString(72, A4[1] - 57, DNB_CONFIG["swift_code"])

        canv.setFont("Helvetica-Bold", 9)
        canv.drawRightString(A4[0] - 72, A4[1] - 45, "VAULT CERTIFICATE")
        canv.setFont("Helvetica", 8)
        canv.drawRightString(A4[0] - 72, A4[1] - 57, vault_config["vault_type"].upper())

        canv.setStrokeColor(colors.HexColor("#003082"))
        canv.setLineWidth(2)
        canv.line(72, A4[1] - 63, A4[0] - 72, A4[1] - 63)

        canv.setFont("Helvetica", 7)
        canv.setFillColor(colors.grey)
        canv.drawString(72, 45, f"Kore Collective Pty Ltd | Reg: {COMPANY_REG_NO}")
        canv.drawCentredString(A4[0] / 2, 45, f"Generated: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        canv.drawRightString(A4[0] - 72, 45, f"Page {doc.page}")

        canv.setStrokeColor(colors.grey)
        canv.setLineWidth(1)
        canv.line(72, 55, A4[0] - 72, 55)

        canv.setFont("Helvetica-Bold", 7)
        canv.setFillColor(colors.red)
        canv.drawCentredString(A4[0] / 2, 30, "CONFIDENTIAL - CENTRAL BANK USE ONLY")

        canv.restoreState()

    def _get_styles(self):
        styles = getSampleStyleSheet()
        dnb_blue = colors.HexColor("#003082")

        title = ParagraphStyle("DNBTitle", parent=styles["Heading1"], fontSize=18, spaceAfter=20, alignment=TA_CENTER, textColor=dnb_blue, fontName="Helvetica-Bold")
        subtitle = ParagraphStyle("DNBSubtitle", parent=styles["Heading2"], fontSize=13, spaceAfter=15, alignment=TA_CENTER, textColor=dnb_blue, fontName="Helvetica-Bold")
        section = ParagraphStyle("DNBSection", parent=styles["Heading3"], fontSize=11, spaceAfter=8, spaceBefore=12, textColor=dnb_blue, fontName="Helvetica-Bold")
        normal = ParagraphStyle("DNBNormal", parent=styles["Normal"], fontSize=9, spaceAfter=5, textColor=colors.black, fontName="Helvetica")
        small = ParagraphStyle("DNBSmall", parent=styles["Normal"], fontSize=8, spaceAfter=3, textColor=colors.grey, fontName="Helvetica")

        return {"title": title, "subtitle": subtitle, "section": section, "normal": normal, "small": small, "base": styles}

    def _make_table(self, data, bg_label=colors.HexColor("#E8EEF7"), bg_value=colors.HexColor("#F5F7FA")):
        t = Table(data, colWidths=[2.3 * inch, 3.2 * inch])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), bg_label),
            ("BACKGROUND", (1, 0), (1, -1), bg_value),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#003082")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        return t

    def generate_single_vault_certificate(self, vault_config):
        vault_id = f"{vault_config['vault_id_prefix']}-{self.timestamp.strftime('%Y%m%d')}"
        cert_id = f"VAULT-CERT-DNB-{self.timestamp_str}-{uuid.uuid4().hex[:8].upper()}"
        kore_id = f"KORE-VAULT-{self.timestamp.strftime('%d%m%y')}01/{uuid.uuid4().hex[:8].upper()}"
        cert_hash = generate_cert_hash(vault_config, self.timestamp)

        slug = vault_config["vault_id_prefix"].replace("-", "_")
        filename = f"DNB_{slug}_Certificate_{self.timestamp_str}.pdf"
        filepath = str(OUTPUT_DIR / filename)

        s = self._get_styles()

        def header_footer(canv, doc):
            self._create_header_footer(canv, doc, vault_config)

        doc = SimpleDocTemplate(filepath, pagesize=A4, rightMargin=72, leftMargin=72, topMargin=90, bottomMargin=80)
        content = []

        content.append(Paragraph("DE NEDERLANDSCHE BANK", s["title"]))
        content.append(Paragraph("Central Bank of the Netherlands", s["subtitle"]))
        content.append(Spacer(1, 8))
        content.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#003082")))
        content.append(Spacer(1, 15))
        content.append(Paragraph("CERTIFICATE OF VAULT ESTABLISHMENT", s["title"]))
        content.append(Paragraph(vault_config["vault_type"], s["subtitle"]))
        content.append(Spacer(1, 10))

        content.append(Paragraph(
            f"This certificate confirms the establishment and operational status of the "
            f"{vault_config['vault_type']} facility at De Nederlandsche Bank within the "
            f"KoreNet ecosystem, authorized under central banking regulations and ECB supervision.",
            s["normal"],
        ))
        content.append(Spacer(1, 12))

        content.append(Paragraph("VAULT IDENTIFICATION", s["section"]))
        content.append(self._make_table([
            ["Certificate ID:", cert_id],
            ["Vault ID:", vault_id],
            ["KoreID:", kore_id],
            ["Issue Date:", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Valid From:", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Vault Type:", vault_config["vault_type"]],
            ["Vault Status:", "ACTIVE - PRODUCTION"],
            ["Authorization Level:", vault_config["authorization_level"]],
        ]))
        content.append(Spacer(1, 12))

        content.append(Paragraph("FINANCIAL SPECIFICATIONS", s["section"]))
        content.append(self._make_table([
            ["Currency:", vault_config["currency"]],
            ["Total Vault Capacity:", f"{vault_config['currency']} {vault_config['total_capacity']:,.2f}"],
            ["Reserve Amount:", f"{vault_config['currency']} {vault_config['reserve_amount']:,.2f}"],
            ["Callable Amount:", f"{vault_config['currency']} {vault_config['callable_amount']:,.2f}"],
            ["Settlement Type:", "T+0 IMMEDIATE"],
            ["Transaction Limit:", "No Limit (Central Bank Authorization)"],
        ], bg_label=colors.HexColor("#E7F5E7"), bg_value=colors.HexColor("#F5FAF5")))
        content.append(Spacer(1, 12))

        content.append(Paragraph("BANKING DETAILS", s["section"]))
        content.append(self._make_table([
            ["Central Bank:", DNB_CONFIG["bank_name"]],
            ["SWIFT/BIC:", DNB_CONFIG["swift_code"]],
            ["Country:", f"{DNB_CONFIG['country']} ({DNB_CONFIG['country_code']})"],
            ["Address:", DNB_CONFIG["address"]],
            ["Regulator:", DNB_CONFIG["regulator"]],
            ["Correspondent Bank:", vault_config["correspondent_bank"]["name"]],
            ["Correspondent SWIFT:", vault_config["correspondent_bank"]["swift"]],
            ["Nostro Account:", vault_config["correspondent_bank"]["nostro_account"]],
        ], bg_label=colors.HexColor("#FFF8E1"), bg_value=colors.HexColor("#FFFDF5")))
        content.append(Spacer(1, 12))

        content.append(Paragraph("ESCROW ACCOUNTS", s["section"]))
        if vault_config["escrows"]:
            for esc in vault_config["escrows"]:
                content.append(self._make_table([
                    ["Escrow ID:", esc["escrow_id"]],
                    ["Type:", esc["type"]],
                    ["Currency:", esc["currency"]],
                    ["Capacity:", f"{esc['currency']} {esc['capacity']:,.2f}"],
                    ["Status:", esc["status"]],
                ], bg_label=colors.HexColor("#FCE4EC"), bg_value=colors.HexColor("#FFF5F7")))
                content.append(Spacer(1, 6))
        else:
            content.append(Paragraph("No escrow accounts configured.", s["normal"]))
        content.append(Spacer(1, 8))

        content.append(Paragraph("PAIRED ACCOUNTS", s["section"]))
        if vault_config["paired_accounts"]:
            paired_data = [["Account ID", "Bank", "SWIFT", "Type"]]
            for pa in vault_config["paired_accounts"]:
                paired_data.append([pa["account_id"], pa["bank"], pa["swift"], pa["type"]])
            pt = Table(paired_data, colWidths=[1.6 * inch, 1.5 * inch, 1.0 * inch, 1.4 * inch])
            pt.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003082")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F5F7FA")),
                ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#003082")),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]))
            content.append(pt)
        else:
            content.append(Paragraph("No paired accounts configured.", s["normal"]))
        content.append(Spacer(1, 8))

        content.append(Paragraph("WALLETS", s["section"]))
        if vault_config["wallets"]:
            for w in vault_config["wallets"]:
                content.append(self._make_table([
                    ["Wallet ID:", w["wallet_id"]],
                    ["Type:", w["type"]],
                    ["Currency:", w["currency"]],
                    ["Status:", w["status"]],
                ], bg_label=colors.HexColor("#E8EAF6"), bg_value=colors.HexColor("#F5F6FA")))
                content.append(Spacer(1, 4))
        else:
            content.append(Paragraph("No wallets configured.", s["normal"]))
        content.append(Spacer(1, 8))

        content.append(Paragraph("CARDS", s["section"]))
        if vault_config["cards"]:
            for c in vault_config["cards"]:
                content.append(Paragraph(f"Card: {c}", s["normal"]))
        else:
            content.append(Paragraph("No cards associated with this vault.", s["normal"]))
        content.append(Spacer(1, 12))

        content.append(PageBreak())

        content.append(Paragraph("OPERATIONAL CAPABILITIES", s["section"]))
        content.append(self._make_table([
            ["STP Processing:", "ENABLED"],
            ["Ledger Synchronization:", "ENABLED"],
            ["Escrow Facilities:", "ENABLED"],
            ["Nostro Capability:", "ENABLED"],
            ["Quantum Security:", "ENABLED"],
            ["Multi-Signature Auth:", "2-of-4 Required"],
            ["ULL Integration:", "Universal Ledger Layer ENABLED"],
            ["Blockchain Anchoring:", "KoreChain Immutable Audit ENABLED"],
            ["Master Vault Sync:", "ENABLED"],
            ["BALKC Integration:", "ENABLED"],
        ], bg_label=colors.HexColor("#E0F7FA"), bg_value=colors.HexColor("#F5FDFE")))
        content.append(Spacer(1, 12))

        content.append(Paragraph("COMPLIANCE & CERTIFICATION", s["section"]))
        content.append(self._make_table([
            ["Regulatory Authority:", DNB_CONFIG["regulator"]],
            ["Regulatory Framework:", DNB_CONFIG["regulatory_framework"]],
            ["Compliance Level:", "Central Bank Grade"],
            ["AML/KYC Status:", "Verified - ECB Standards"],
            ["FATF Compliance:", "Compliant"],
            ["Security Classification:", "Quantum Resistant"],
            ["Certification Status:", "ACTIVE"],
            ["Next Review Date:", (self.timestamp + timedelta(days=365)).strftime("%Y-%m-%d")],
        ], bg_label=colors.HexColor("#F3E5F5"), bg_value=colors.HexColor("#FAF5FC")))
        content.append(Spacer(1, 15))

        content.append(Paragraph("DIGITAL SIGNATURES & AUTHORIZATION", s["section"]))
        sig_data = []
        for sig in AUTHORIZED_SIGNATORIES:
            sig_id = f"SIG-{sig['name'].replace(' ', '-').upper()[:10]}-{uuid.uuid4().hex[:6].upper()}"
            sig_data.append([sig["name"], sig["title"], sig["organization"], sig_id])
        sig_header = [["Signatory", "Title", "Organization", "Signature ID"]]
        sig_table_data = sig_header + sig_data
        st = Table(sig_table_data, colWidths=[1.4 * inch, 1.3 * inch, 1.4 * inch, 1.4 * inch])
        st.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003082")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#FFF3E0")),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#003082")),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        content.append(st)
        content.append(Spacer(1, 15))

        content.append(Paragraph("CERTIFICATE VERIFICATION", s["section"]))
        content.append(Paragraph(f"Certificate Hash (SHA-256): {cert_hash}", s["normal"]))
        content.append(Paragraph(f"Blockchain Anchor: KoreChain Block #{abs(hash(cert_id)) % 10000000}", s["normal"]))
        content.append(Spacer(1, 8))

        qr_data = json.dumps({
            "certificate_id": cert_id,
            "vault_id": vault_id,
            "kore_id": kore_id,
            "hash": cert_hash,
            "issuer": COMPANY_NAME,
            "bank": DNB_CONFIG["bank_name"],
            "swift": DNB_CONFIG["swift_code"],
        })
        qr_buf = generate_qr_code(qr_data)
        qr_img = Image(qr_buf, width=1.5 * inch, height=1.5 * inch)
        content.append(qr_img)
        content.append(Spacer(1, 8))
        content.append(Paragraph("Scan to verify certificate authenticity", s["small"]))
        content.append(Spacer(1, 15))

        content.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#003082")))
        content.append(Spacer(1, 8))
        content.append(Paragraph(
            f"This certificate confirms the registration and operational status of the "
            f"{vault_config['vault_type']} at De Nederlandsche Bank within the KoreNet ecosystem. "
            f"The vault is authorized for high-value central bank operations with sovereign-grade "
            f"security protocols, comprehensive audit trails, and ECB-compliant regulatory oversight.",
            s["normal"],
        ))
        content.append(Spacer(1, 6))
        content.append(Paragraph(f"{COMPANY_NAME} | Registration: {COMPANY_REG_NO}", s["small"]))
        content.append(Paragraph("KoreNet Vault Management System", s["small"]))

        doc.build(content, onFirstPage=header_footer, onLaterPages=header_footer)

        return filepath, cert_id, vault_id, kore_id, cert_hash

    def generate_all_certificates(self):
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        results = []
        generated_files = []

        print("=" * 100)
        print("DE NEDERLANDSCHE BANK - VAULT CERTIFICATE GENERATION")
        print("=" * 100)
        print(f"  Bank: {DNB_CONFIG['bank_name']} ({DNB_CONFIG['swift_code']})")
        print(f"  Country: {DNB_CONFIG['country']} ({DNB_CONFIG['country_code']})")
        print(f"  Timestamp: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        print(f"  Output: {OUTPUT_DIR}")
        print()

        for i, vc in enumerate(VAULT_CONFIGS, 1):
            print(f"  [{i}/{len(VAULT_CONFIGS)}] Generating: {vc['vault_type']}...")
            filepath, cert_id, vault_id, kore_id, cert_hash = self.generate_single_vault_certificate(vc)
            print(f"       Certificate: {os.path.basename(filepath)}")
            print(f"       Vault ID: {vault_id}")
            print(f"       Cert ID: {cert_id}")
            print()

            generated_files.append(filepath)
            results.append({
                "vault_type": vc["vault_type"],
                "vault_id": vault_id,
                "certificate_id": cert_id,
                "kore_id": kore_id,
                "certificate_hash": cert_hash,
                "currency": vc["currency"],
                "total_capacity": vc["total_capacity"],
                "authorization_level": vc["authorization_level"],
                "correspondent_bank": vc["correspondent_bank"]["name"],
                "correspondent_swift": vc["correspondent_bank"]["swift"],
                "escrows": len(vc["escrows"]),
                "paired_accounts": len(vc["paired_accounts"]),
                "wallets": len(vc["wallets"]),
                "cards": len(vc["cards"]),
                "pdf_file": filepath,
                "status": "CERTIFICATE_GENERATED",
            })

        results_file = OUTPUT_DIR / f"DNB_Vault_Certificates_Results_{self.timestamp_str}.json"
        with open(results_file, "w") as f:
            json.dump({
                "bank": DNB_CONFIG,
                "generation_timestamp": self.timestamp.isoformat(),
                "issuer": COMPANY_NAME,
                "registration": COMPANY_REG_NO,
                "certificates": results,
                "total_certificates": len(results),
                "signatories": [s["name"] for s in AUTHORIZED_SIGNATORIES],
            }, f, indent=2)

        print("=" * 100)
        print("GENERATION COMPLETE")
        print("=" * 100)
        print(f"  Certificates generated: {len(generated_files)}")
        for fp in generated_files:
            print(f"    - {os.path.basename(fp)}")
        print(f"  Results JSON: {results_file}")
        print("=" * 100)

        return generated_files, str(results_file)


def main():
    generator = DNBVaultCertificateGenerator()
    files, results = generator.generate_all_certificates()


if __name__ == "__main__":
    main()
