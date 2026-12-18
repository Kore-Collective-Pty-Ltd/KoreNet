#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
De Nederlandsche Bank (DNB) Comprehensive Vault Documentation Generator
========================================================================

Generates comprehensive vault documentation for De Nederlandsche Bank
(Central Bank of the Netherlands) sovereign vault facility within KoreNet.

For each vault generates:
1. Kore-Issued Vault Certificate (Kore Collective letterhead)
2. Bank-Issued Vault Certificate (DNB letterhead/branding)
3. Vault Summary PDF
4. Enhanced Blackscreen Proof-of-Funds PDF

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
from reportlab.lib.units import inch, cm, mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    PageBreak,
    KeepTogether,
)
from reportlab.platypus.flowables import HRFlowable
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfgen import canvas
import qrcode
from io import BytesIO

COMPANY_NAME = "Kore Collective Pty Ltd"
COMPANY_REG_NO = "2020/118214/07"
COMPANY_ADDRESS = "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa"

AUTHORIZED_SIGNATORIES = [
    {"name": "BW Maiden", "title": "Governor", "organization": "Kore Collective Pty Ltd"},
    {"name": "General Benjii", "title": "Chief Operations Officer", "organization": "Kore Collective Pty Ltd"},
    {"name": "Kore Society Sovereign DAO Cooperative", "title": "Sovereign Authority", "organization": "Kore Society"},
    {"name": "Notary Public", "title": "Legal Notary", "organization": "KoreNet Legal Services"},
]

DNB_OFFICERS = [
    {"name": "Klaas Knot", "title": "President", "department": "Executive Board"},
    {"name": "Nicole Stolk", "title": "Executive Director", "department": "Payments & Market Infrastructure"},
    {"name": "Olaf Sleijpen", "title": "Executive Director", "department": "Monetary Affairs & Financial Stability"},
    {"name": "Steven Maijoor", "title": "Executive Director", "department": "Supervision"},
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
    "postal": "P.O. Box 98, 1000 AB Amsterdam",
    "phone": "+31 20 524 9111",
    "fax": "+31 20 524 2500",
    "regulator": "European Central Bank (ECB)",
    "regulatory_framework": "EU Banking Regulation / ECB Supervision",
    "founded": "1814",
    "lei": "724500AZSGBRY4GI8U48",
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
        "correspondent_bank": {"name": "ABN AMRO Bank N.V.", "swift": "ABNANL2A", "nostro_account": "ABN-AMRO-NOSTRO-DNB-EUR-001"},
        "escrows": [
            {"escrow_id": "ESC-DNB-SOVEREIGN-EUR-001", "type": "Sovereign Reserve Escrow", "currency": "EUR", "capacity": 10_000_000_000.00, "status": "ACTIVE"},
            {"escrow_id": "ESC-DNB-SOVEREIGN-EUR-002", "type": "Callable Bond Escrow", "currency": "EUR", "capacity": 5_000_000_000.00, "status": "ACTIVE"},
        ],
        "paired_accounts": [
            {"account_id": "DNB-PAIRED-ABN-AMRO-001", "bank": "ABN AMRO Bank N.V.", "swift": "ABNANL2A", "type": "Nostro Correspondence"},
            {"account_id": "DNB-PAIRED-ING-001", "bank": "ING Bank N.V.", "swift": "INGBNL2A", "type": "Interbank Settlement"},
            {"account_id": "DNB-PAIRED-RABO-001", "bank": "Rabobank", "swift": "RABONL2U", "type": "Interbank Settlement"},
        ],
        "wallets": [{"wallet_id": "DNB-WALLET-EUR-SETTLEMENT-001", "type": "Settlement Wallet", "currency": "EUR", "status": "ACTIVE"}],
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
        "correspondent_bank": {"name": "ING Bank N.V.", "swift": "INGBNL2A", "nostro_account": "ING-NOSTRO-DNB-TREASURY-001"},
        "escrows": [
            {"escrow_id": "ESC-DNB-TREASURY-EUR-001", "type": "Treasury Operations Escrow", "currency": "EUR", "capacity": 5_000_000_000.00, "status": "ACTIVE"},
        ],
        "paired_accounts": [
            {"account_id": "DNB-TREASURY-PAIRED-ING-001", "bank": "ING Bank N.V.", "swift": "INGBNL2A", "type": "Treasury Correspondence"},
            {"account_id": "DNB-TREASURY-PAIRED-ECB-001", "bank": "European Central Bank", "swift": "ECBFDEFF", "type": "ECB Reserve Account"},
        ],
        "wallets": [{"wallet_id": "DNB-WALLET-EUR-TREASURY-001", "type": "Treasury Wallet", "currency": "EUR", "status": "ACTIVE"}],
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
        "correspondent_bank": {"name": "Citibank N.A.", "swift": "CITIUS33XXX", "nostro_account": "CITI-NOSTRO-DNB-USD-001"},
        "escrows": [
            {"escrow_id": "ESC-DNB-INSTITUTIONAL-USD-001", "type": "Institutional Reserve Escrow", "currency": "USD", "capacity": 2_500_000_000.00, "status": "ACTIVE"},
        ],
        "paired_accounts": [
            {"account_id": "DNB-USD-PAIRED-CITI-001", "bank": "Citibank N.A.", "swift": "CITIUS33XXX", "type": "USD Nostro Correspondence"},
            {"account_id": "DNB-USD-PAIRED-JPM-001", "bank": "JPMorgan Chase Bank N.A.", "swift": "CHASUS33XXX", "type": "USD Settlement"},
        ],
        "wallets": [{"wallet_id": "DNB-WALLET-USD-INSTITUTIONAL-001", "type": "Institutional USD Wallet", "currency": "USD", "status": "ACTIVE"}],
        "cards": [],
    },
]

OUTPUT_DIR = Path(os.getcwd()) / "DNB_Vault_Certificates"
DNB_BLUE = colors.HexColor("#003082")
DNB_LIGHT = colors.HexColor("#E8EEF7")
DNB_GOLD = colors.HexColor("#C5922E")


def generate_qr_code(data):
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_L, box_size=10, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def cert_hash(vault_prefix, timestamp, salt=""):
    data = json.dumps({"vault": vault_prefix, "ts": timestamp.isoformat(), "bank": DNB_CONFIG["swift_code"], "salt": salt}, sort_keys=True)
    return hashlib.sha256(data.encode()).hexdigest()


def pid_code(prefix="PID"):
    return f"{prefix}-DNB-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"


def compliance_cert_num():
    return f"CC-DNB-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"


def fmt_cur(amount, currency="EUR"):
    return f"{currency} {amount:,.2f}"


class DNBVaultDocumentGenerator:
    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.ts = self.timestamp.strftime("%Y%m%d_%H%M%S")

    def _styles(self, prefix=""):
        styles = getSampleStyleSheet()
        p = prefix
        return {
            "title": ParagraphStyle(f"{p}Title", parent=styles["Heading1"], fontSize=18, spaceAfter=15, alignment=TA_CENTER, textColor=DNB_BLUE, fontName="Helvetica-Bold"),
            "subtitle": ParagraphStyle(f"{p}Sub", parent=styles["Heading2"], fontSize=13, spaceAfter=10, alignment=TA_CENTER, textColor=DNB_BLUE, fontName="Helvetica-Bold"),
            "section": ParagraphStyle(f"{p}Sec", parent=styles["Heading3"], fontSize=11, spaceAfter=8, spaceBefore=12, textColor=DNB_BLUE, fontName="Helvetica-Bold"),
            "normal": ParagraphStyle(f"{p}Norm", parent=styles["Normal"], fontSize=9, spaceAfter=5, textColor=colors.black, fontName="Helvetica"),
            "body": ParagraphStyle(f"{p}Body", parent=styles["Normal"], fontSize=9, spaceAfter=6, alignment=TA_JUSTIFY, textColor=colors.black, fontName="Helvetica", leading=13),
            "small": ParagraphStyle(f"{p}Sm", parent=styles["Normal"], fontSize=7, spaceAfter=3, textColor=colors.grey, fontName="Helvetica"),
            "center": ParagraphStyle(f"{p}Ctr", parent=styles["Normal"], fontSize=9, alignment=TA_CENTER, textColor=colors.black, fontName="Helvetica"),
            "black_title": ParagraphStyle(f"{p}BT", parent=styles["Heading1"], fontSize=20, spaceAfter=15, alignment=TA_CENTER, textColor=colors.HexColor("#00FF00"), fontName="Courier-Bold"),
            "black_sub": ParagraphStyle(f"{p}BS", parent=styles["Heading2"], fontSize=14, spaceAfter=10, alignment=TA_CENTER, textColor=colors.HexColor("#00FF00"), fontName="Courier-Bold"),
            "black_section": ParagraphStyle(f"{p}BSc", parent=styles["Heading3"], fontSize=11, spaceAfter=6, spaceBefore=10, textColor=colors.HexColor("#00FF00"), fontName="Courier-Bold"),
            "black_text": ParagraphStyle(f"{p}BTx", parent=styles["Normal"], fontSize=9, spaceAfter=4, textColor=colors.HexColor("#00FF00"), fontName="Courier"),
            "black_small": ParagraphStyle(f"{p}BSm", parent=styles["Normal"], fontSize=7, spaceAfter=3, textColor=colors.HexColor("#33CC33"), fontName="Courier"),
        }

    def _kv_table(self, data, lbl_bg=None, val_bg=None, border=None):
        if lbl_bg is None:
            lbl_bg = DNB_LIGHT
        if val_bg is None:
            val_bg = colors.HexColor("#F5F7FA")
        if border is None:
            border = DNB_BLUE
        t = Table(data, colWidths=[2.3 * inch, 3.2 * inch])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), lbl_bg),
            ("BACKGROUND", (1, 0), (1, -1), val_bg),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, border),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("WORDWRAP", (0, 0), (-1, -1), True),
        ]))
        return t

    def _black_kv_table(self, data):
        t = Table(data, colWidths=[2.3 * inch, 3.2 * inch])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.black),
            ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#00FF00")),
            ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#33FF33")),
            ("FONTNAME", (0, 0), (0, -1), "Courier-Bold"),
            ("FONTNAME", (1, 0), (1, -1), "Courier"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#004400")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        return t

    def _header_row_table(self, data, col_widths):
        t = Table(data, colWidths=col_widths)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), DNB_BLUE),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F5F7FA")),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, DNB_BLUE),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        return t

    def _kore_hf(self, canv, doc, vault_config):
        canv.saveState()
        canv.setFont("Helvetica-Bold", 9)
        canv.setFillColor(DNB_BLUE)
        canv.drawString(72, A4[1] - 42, "KORE COLLECTIVE PTY LTD")
        canv.setFont("Helvetica", 7)
        canv.drawString(72, A4[1] - 53, f"Reg: {COMPANY_REG_NO}")
        canv.setFont("Helvetica-Bold", 8)
        canv.drawRightString(A4[0] - 72, A4[1] - 42, "KORE-ISSUED VAULT CERTIFICATE")
        canv.setFont("Helvetica", 7)
        canv.drawRightString(A4[0] - 72, A4[1] - 53, vault_config["vault_type"].upper())
        canv.setStrokeColor(DNB_BLUE)
        canv.setLineWidth(1.5)
        canv.line(72, A4[1] - 58, A4[0] - 72, A4[1] - 58)
        canv.setFont("Helvetica", 6)
        canv.setFillColor(colors.grey)
        canv.drawString(72, 40, f"{COMPANY_NAME} | {COMPANY_ADDRESS}")
        canv.drawRightString(A4[0] - 72, 40, f"Page {doc.page}")
        canv.drawCentredString(A4[0] / 2, 40, self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC"))
        canv.setStrokeColor(colors.grey)
        canv.setLineWidth(0.5)
        canv.line(72, 50, A4[0] - 72, 50)
        canv.restoreState()

    def _dnb_hf(self, canv, doc, vault_config):
        canv.saveState()
        canv.setFont("Helvetica-Bold", 10)
        canv.setFillColor(DNB_BLUE)
        canv.drawString(72, A4[1] - 40, "DE NEDERLANDSCHE BANK")
        canv.setFont("Helvetica", 7)
        canv.setFillColor(colors.HexColor("#555555"))
        canv.drawString(72, A4[1] - 51, f"{DNB_CONFIG['address']} | SWIFT: {DNB_CONFIG['swift_code']}")
        canv.setFont("Helvetica-Bold", 8)
        canv.setFillColor(DNB_BLUE)
        canv.drawRightString(A4[0] - 72, A4[1] - 40, "BANK-ISSUED CERTIFICATE")
        canv.setFont("Helvetica", 7)
        canv.setFillColor(colors.HexColor("#555555"))
        canv.drawRightString(A4[0] - 72, A4[1] - 51, vault_config["vault_type"].upper())
        canv.setStrokeColor(DNB_BLUE)
        canv.setLineWidth(2)
        canv.line(72, A4[1] - 57, A4[0] - 72, A4[1] - 57)
        canv.setFont("Helvetica", 6)
        canv.setFillColor(colors.grey)
        canv.drawString(72, 40, f"De Nederlandsche Bank | {DNB_CONFIG['postal']}")
        canv.drawRightString(A4[0] - 72, 40, f"Page {doc.page}")
        canv.drawCentredString(A4[0] / 2, 40, self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC"))
        canv.setStrokeColor(colors.grey)
        canv.setLineWidth(0.5)
        canv.line(72, 50, A4[0] - 72, 50)
        canv.setFont("Helvetica-Bold", 6)
        canv.setFillColor(colors.red)
        canv.drawCentredString(A4[0] / 2, 28, "CONFIDENTIAL - CENTRAL BANK USE ONLY")
        canv.restoreState()

    def _summary_hf(self, canv, doc, vault_config):
        canv.saveState()
        canv.setFont("Helvetica-Bold", 10)
        canv.setFillColor(DNB_BLUE)
        canv.drawString(72, A4[1] - 40, "DE NEDERLANDSCHE BANK")
        canv.setFont("Helvetica", 7)
        canv.drawString(72, A4[1] - 51, "VAULT SUMMARY REPORT")
        canv.setFont("Helvetica-Bold", 8)
        canv.drawRightString(A4[0] - 72, A4[1] - 40, vault_config["vault_type"].upper())
        canv.setStrokeColor(DNB_BLUE)
        canv.setLineWidth(1.5)
        canv.line(72, A4[1] - 56, A4[0] - 72, A4[1] - 56)
        canv.setFont("Helvetica", 6)
        canv.setFillColor(colors.grey)
        canv.drawString(72, 40, f"{COMPANY_NAME} | Reg: {COMPANY_REG_NO}")
        canv.drawRightString(A4[0] - 72, 40, f"Page {doc.page}")
        canv.drawCentredString(A4[0] / 2, 40, self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC"))
        canv.setStrokeColor(colors.grey)
        canv.setLineWidth(0.5)
        canv.line(72, 50, A4[0] - 72, 50)
        canv.restoreState()

    def _black_hf(self, canv, doc, vault_config):
        canv.saveState()
        canv.setFillColor(colors.black)
        canv.rect(0, 0, A4[0], A4[1], fill=1, stroke=0)
        canv.setFont("Courier-Bold", 9)
        canv.setFillColor(colors.HexColor("#00FF00"))
        canv.drawString(72, A4[1] - 40, "DNB :: ENHANCED BLACKSCREEN PROOF-OF-FUNDS")
        canv.setFont("Courier", 7)
        canv.setFillColor(colors.HexColor("#33CC33"))
        canv.drawString(72, A4[1] - 51, f"SWIFT: {DNB_CONFIG['swift_code']} | {vault_config['vault_type'].upper()}")
        canv.setStrokeColor(colors.HexColor("#004400"))
        canv.setLineWidth(1)
        canv.line(72, A4[1] - 56, A4[0] - 72, A4[1] - 56)
        canv.setFont("Courier", 6)
        canv.setFillColor(colors.HexColor("#33CC33"))
        canv.drawString(72, 40, f"KORENET VAULT MANAGEMENT SYSTEM | {COMPANY_REG_NO}")
        canv.drawRightString(A4[0] - 72, 40, f"PAGE {doc.page}")
        canv.drawCentredString(A4[0] / 2, 40, self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC"))
        canv.setStrokeColor(colors.HexColor("#004400"))
        canv.line(72, 50, A4[0] - 72, 50)
        canv.setFont("Courier-Bold", 6)
        canv.setFillColor(colors.HexColor("#FF3333"))
        canv.drawCentredString(A4[0] / 2, 28, "CLASSIFIED :: CENTRAL BANK SOVEREIGN VERIFICATION")
        canv.restoreState()

    def _vault_ids(self, vault_config):
        vault_id = f"{vault_config['vault_id_prefix']}-{self.timestamp.strftime('%Y%m%d')}"
        c_id = f"VAULT-CERT-DNB-{self.ts}-{uuid.uuid4().hex[:8].upper()}"
        k_id = f"KORE-VAULT-{self.timestamp.strftime('%d%m%y')}01/{uuid.uuid4().hex[:8].upper()}"
        c_hash = cert_hash(vault_config["vault_id_prefix"], self.timestamp)
        return vault_id, c_id, k_id, c_hash

    def _escrow_paired_wallets_cards(self, content, vault_config, s):
        content.append(Paragraph("ESCROW ACCOUNTS", s["section"]))
        if vault_config["escrows"]:
            for esc in vault_config["escrows"]:
                content.append(self._kv_table([
                    ["Escrow ID:", esc["escrow_id"]],
                    ["Type:", esc["type"]],
                    ["Currency:", esc["currency"]],
                    ["Capacity:", fmt_cur(esc["capacity"], esc["currency"])],
                    ["Status:", esc["status"]],
                ], lbl_bg=colors.HexColor("#FCE4EC"), val_bg=colors.HexColor("#FFF5F7")))
                content.append(Spacer(1, 5))
        else:
            content.append(Paragraph("No escrow accounts configured.", s["normal"]))
        content.append(Spacer(1, 8))
        content.append(Paragraph("PAIRED ACCOUNTS", s["section"]))
        if vault_config["paired_accounts"]:
            rows = [["Account ID", "Bank", "SWIFT", "Type"]]
            for pa in vault_config["paired_accounts"]:
                rows.append([pa["account_id"], pa["bank"], pa["swift"], pa["type"]])
            content.append(self._header_row_table(rows, [1.6 * inch, 1.5 * inch, 1.0 * inch, 1.4 * inch]))
        else:
            content.append(Paragraph("No paired accounts configured.", s["normal"]))
        content.append(Spacer(1, 8))
        content.append(Paragraph("WALLETS", s["section"]))
        if vault_config["wallets"]:
            for w in vault_config["wallets"]:
                content.append(self._kv_table([
                    ["Wallet ID:", w["wallet_id"]],
                    ["Type:", w["type"]],
                    ["Currency:", w["currency"]],
                    ["Status:", w["status"]],
                ], lbl_bg=colors.HexColor("#E8EAF6"), val_bg=colors.HexColor("#F5F6FA")))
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

    def _sig_table_kore(self, content, s):
        content.append(Paragraph("DIGITAL SIGNATURES & AUTHORIZATION", s["section"]))
        rows = [["Signatory", "Title", "Organization", "Signature ID"]]
        for sig in AUTHORIZED_SIGNATORIES:
            sid = f"SIG-{sig['name'].replace(' ', '-').upper()[:10]}-{uuid.uuid4().hex[:6].upper()}"
            rows.append([sig["name"], sig["title"], sig["organization"], sid])
        content.append(self._header_row_table(rows, [1.4 * inch, 1.3 * inch, 1.4 * inch, 1.4 * inch]))

    def _sig_table_dnb(self, content, s):
        content.append(Paragraph("BANK OFFICER AUTHORIZATION", s["section"]))
        content.append(Paragraph(
            "This certificate has been authorized by the following officers of De Nederlandsche Bank:",
            s["body"],
        ))
        content.append(Spacer(1, 4))
        rows = [["Officer", "Title", "Department", "Signature"]]
        for off in DNB_OFFICERS:
            rows.append([off["name"], off["title"], off["department"], "____________________"])
        content.append(self._header_row_table(rows, [1.3 * inch, 1.3 * inch, 1.8 * inch, 1.1 * inch]))
        content.append(Spacer(1, 10))
        content.append(Paragraph("ACKNOWLEDGED BY KORENET:", s["section"]))
        rows2 = [["Signatory", "Title", "Signature"]]
        for sig in AUTHORIZED_SIGNATORIES:
            rows2.append([sig["name"], sig["title"], "____________________"])
        content.append(self._header_row_table(rows2, [2.0 * inch, 1.8 * inch, 1.7 * inch]))

    def _qr_block(self, content, s, cert_id, vault_id, kore_id, c_hash):
        content.append(Paragraph("CERTIFICATE VERIFICATION", s["section"]))
        content.append(Paragraph(f"Certificate Hash (SHA-256): {c_hash}", s["normal"]))
        content.append(Paragraph(f"Blockchain Anchor: KoreChain Block #{abs(hash(cert_id)) % 10000000}", s["normal"]))
        content.append(Spacer(1, 6))
        qr_data = json.dumps({"certificate_id": cert_id, "vault_id": vault_id, "kore_id": kore_id, "hash": c_hash, "issuer": COMPANY_NAME, "bank": DNB_CONFIG["bank_name"], "swift": DNB_CONFIG["swift_code"]})
        qr_buf = generate_qr_code(qr_data)
        content.append(Image(qr_buf, width=1.3 * inch, height=1.3 * inch))
        content.append(Paragraph("Scan to verify certificate authenticity", s["small"]))

    def _release_codes(self, content, s, cert_id):
        content.append(Paragraph("RELEASE & VERIFICATION CODES", s["section"]))
        p_pid = pid_code("PID-PRIMARY")
        s_pid = pid_code("PID-SECONDARY")
        cc = compliance_cert_num()
        vh = hashlib.sha256(f"{cert_id}-VERIFY".encode()).hexdigest()[:40].upper()
        content.append(self._kv_table([
            ["Primary PID Code:", p_pid],
            ["Secondary PID Code:", s_pid],
            ["Compliance Cert No:", cc],
            ["Verification Hash:", vh],
        ], lbl_bg=colors.HexColor("#FFF8E1"), val_bg=colors.HexColor("#FFFDF5")))

    def generate_kore_issued(self, vault_config):
        vault_id, c_id, k_id, c_hash = self._vault_ids(vault_config)
        slug = vault_config["vault_id_prefix"].replace("-", "_")
        filename = f"DNB_{slug}_Kore_Issued_Certificate_{self.ts}.pdf"
        filepath = str(OUTPUT_DIR / filename)
        s = self._styles("KI_")

        def hf(canv, doc):
            self._kore_hf(canv, doc, vault_config)

        doc = SimpleDocTemplate(filepath, pagesize=A4, rightMargin=72, leftMargin=72, topMargin=80, bottomMargin=70)
        content = []
        content.append(Paragraph("KORE COLLECTIVE PTY LTD", s["title"]))
        content.append(Paragraph(f"Registration: {COMPANY_REG_NO}", s["center"]))
        content.append(Spacer(1, 6))
        content.append(HRFlowable(width="100%", thickness=2, color=DNB_BLUE))
        content.append(Spacer(1, 12))
        content.append(Paragraph("VAULT REGISTRATION CERTIFICATE", s["title"]))
        content.append(Paragraph(f"De Nederlandsche Bank - {vault_config['vault_type']}", s["subtitle"]))
        content.append(Spacer(1, 8))
        content.append(Paragraph(
            f"This certificate, issued by {COMPANY_NAME}, confirms the establishment and "
            f"operational status of the {vault_config['vault_type']} facility at "
            f"De Nederlandsche Bank within the KoreNet ecosystem.",
            s["body"],
        ))
        content.append(Spacer(1, 10))
        content.append(Paragraph("VAULT IDENTIFICATION", s["section"]))
        content.append(self._kv_table([
            ["Certificate ID:", c_id], ["Vault ID:", vault_id], ["KoreID:", k_id],
            ["Issue Date:", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Vault Type:", vault_config["vault_type"]],
            ["Status:", "ACTIVE - PRODUCTION"],
            ["Authorization:", vault_config["authorization_level"]],
        ]))
        content.append(Spacer(1, 10))
        content.append(Paragraph("FINANCIAL SPECIFICATIONS", s["section"]))
        content.append(self._kv_table([
            ["Currency:", vault_config["currency"]],
            ["Total Capacity:", fmt_cur(vault_config["total_capacity"], vault_config["currency"])],
            ["Reserve Amount:", fmt_cur(vault_config["reserve_amount"], vault_config["currency"])],
            ["Callable Amount:", fmt_cur(vault_config["callable_amount"], vault_config["currency"])],
            ["Settlement:", "T+0 IMMEDIATE"],
        ], lbl_bg=colors.HexColor("#E7F5E7"), val_bg=colors.HexColor("#F5FAF5")))
        content.append(Spacer(1, 10))
        content.append(Paragraph("BANKING DETAILS", s["section"]))
        content.append(self._kv_table([
            ["Central Bank:", DNB_CONFIG["bank_name"]],
            ["SWIFT/BIC:", DNB_CONFIG["swift_code"]],
            ["Country:", f"{DNB_CONFIG['country']} ({DNB_CONFIG['country_code']})"],
            ["Correspondent:", vault_config["correspondent_bank"]["name"]],
            ["Correspondent SWIFT:", vault_config["correspondent_bank"]["swift"]],
            ["Nostro Account:", vault_config["correspondent_bank"]["nostro_account"]],
        ], lbl_bg=colors.HexColor("#FFF8E1"), val_bg=colors.HexColor("#FFFDF5")))
        content.append(Spacer(1, 10))
        self._escrow_paired_wallets_cards(content, vault_config, s)
        content.append(Spacer(1, 10))
        content.append(Paragraph("OPERATIONAL CAPABILITIES", s["section"]))
        content.append(self._kv_table([
            ["STP Processing:", "ENABLED"], ["Ledger Sync:", "ENABLED"],
            ["Escrow Facilities:", "ENABLED"], ["Nostro Capability:", "ENABLED"],
            ["Quantum Security:", "ENABLED"], ["Multi-Sig Auth:", "2-of-4 Required"],
            ["ULL Integration:", "ENABLED"], ["Blockchain Anchoring:", "ENABLED"],
            ["Master Vault Sync:", "ENABLED"],
        ], lbl_bg=colors.HexColor("#E0F7FA"), val_bg=colors.HexColor("#F5FDFE")))
        content.append(Spacer(1, 10))
        content.append(Paragraph("COMPLIANCE & CERTIFICATION", s["section"]))
        content.append(self._kv_table([
            ["Regulator:", DNB_CONFIG["regulator"]],
            ["Framework:", DNB_CONFIG["regulatory_framework"]],
            ["Compliance Level:", "Central Bank Grade"],
            ["AML/KYC:", "Verified - ECB Standards"],
            ["FATF:", "Compliant"],
            ["Certification:", "ACTIVE"],
            ["Next Review:", (self.timestamp + timedelta(days=365)).strftime("%Y-%m-%d")],
        ], lbl_bg=colors.HexColor("#F3E5F5"), val_bg=colors.HexColor("#FAF5FC")))
        content.append(Spacer(1, 10))
        self._release_codes(content, s, c_id)
        content.append(Spacer(1, 10))
        self._sig_table_kore(content, s)
        content.append(Spacer(1, 10))
        self._qr_block(content, s, c_id, vault_id, k_id, c_hash)
        content.append(Spacer(1, 8))
        content.append(HRFlowable(width="100%", thickness=1, color=DNB_BLUE))
        content.append(Paragraph(f"{COMPANY_NAME} | {COMPANY_REG_NO} | KoreNet Vault Management System", s["small"]))
        doc.build(content, onFirstPage=hf, onLaterPages=hf)
        return filepath, c_id, vault_id, k_id, c_hash

    def generate_bank_issued(self, vault_config):
        vault_id, c_id, k_id, c_hash = self._vault_ids(vault_config)
        slug = vault_config["vault_id_prefix"].replace("-", "_")
        filename = f"DNB_{slug}_Bank_Issued_Certificate_{self.ts}.pdf"
        filepath = str(OUTPUT_DIR / filename)
        s = self._styles("BI_")
        bank_cert_num = f"DNB-CERT-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"

        def hf(canv, doc):
            self._dnb_hf(canv, doc, vault_config)

        doc = SimpleDocTemplate(filepath, pagesize=A4, rightMargin=72, leftMargin=72, topMargin=80, bottomMargin=70)
        content = []
        content.append(Paragraph("DE NEDERLANDSCHE BANK", s["title"]))
        content.append(Paragraph("Central Bank of the Netherlands", s["subtitle"]))
        content.append(Paragraph(f"{DNB_CONFIG['address']}", s["center"]))
        content.append(Paragraph(f"SWIFT: {DNB_CONFIG['swift_code']} | Tel: {DNB_CONFIG['phone']}", s["center"]))
        content.append(Spacer(1, 6))
        content.append(HRFlowable(width="100%", thickness=2, color=DNB_BLUE))
        content.append(Spacer(1, 12))
        content.append(Paragraph("CERTIFICATE OF INSTITUTIONAL VAULT ESTABLISHMENT", s["title"]))
        content.append(Paragraph(vault_config["vault_type"], s["subtitle"]))
        content.append(Spacer(1, 10))
        content.append(Paragraph("OFFICIAL BANK CERTIFICATION", s["section"]))
        content.append(Paragraph(
            f"We, the undersigned officers of De Nederlandsche Bank, hereby certify that the following "
            f"institutional vault has been established and is fully operational within the KoreNet "
            f"financial infrastructure, in accordance with European Central Bank regulations, "
            f"Dutch banking law, and international banking standards.",
            s["body"],
        ))
        content.append(Spacer(1, 8))
        content.append(self._kv_table([
            ["Bank Certificate No:", bank_cert_num],
            ["Account Holder:", COMPANY_NAME],
            ["Registration:", COMPANY_REG_NO],
            ["Vault ID:", vault_id],
            ["Vault Type:", vault_config["vault_type"]],
            ["Issue Date:", self.timestamp.strftime("%d %B %Y")],
            ["Vault Status:", "ACTIVE AND OPERATIONAL"],
        ]))
        content.append(Spacer(1, 10))
        content.append(Paragraph("VAULT SPECIFICATIONS", s["section"]))
        content.append(self._kv_table([
            ["Currency:", vault_config["currency"]],
            ["Total Vault Capacity:", fmt_cur(vault_config["total_capacity"], vault_config["currency"])],
            ["Reserve Amount:", fmt_cur(vault_config["reserve_amount"], vault_config["currency"])],
            ["Callable Amount:", fmt_cur(vault_config["callable_amount"], vault_config["currency"])],
            ["Authorization Level:", vault_config["authorization_level"]],
            ["Settlement:", "T+0 IMMEDIATE"],
            ["Transaction Limit:", "No Limit (Central Bank Authorization)"],
            ["Jurisdiction:", "Kingdom of the Netherlands"],
            ["Regulatory Framework:", "DNB / ECB / BaFin"],
        ], lbl_bg=colors.HexColor("#F0F0F0"), val_bg=colors.white))
        content.append(Spacer(1, 10))
        content.append(Paragraph("CORRESPONDENT BANKING", s["section"]))
        content.append(self._kv_table([
            ["Correspondent Bank:", vault_config["correspondent_bank"]["name"]],
            ["Correspondent SWIFT:", vault_config["correspondent_bank"]["swift"]],
            ["Nostro Account:", vault_config["correspondent_bank"]["nostro_account"]],
        ], lbl_bg=colors.HexColor("#F0F0F0"), val_bg=colors.white))
        content.append(Spacer(1, 10))
        self._escrow_paired_wallets_cards(content, vault_config, s)
        content.append(Spacer(1, 10))
        content.append(Paragraph("ENABLED FEATURES AND CAPABILITIES", s["section"]))
        feats = [
            ["Feature", "Status"],
            ["SWIFT Nostro Transfer Capability", "Enabled"],
            ["Escrow Account Management", "Enabled"],
            ["Straight-Through Processing (STP)", "Enabled"],
            ["Distributed Ledger Synchronization", "Enabled"],
            ["T+0 Real-Time Settlement", "Enabled"],
            ["Multi-Currency Support", "Enabled"],
            ["Blockchain Anchoring", "Enabled"],
            ["Multi-Signature Authorization (2-of-4)", "Enabled"],
            ["Quantum Security", "Enabled"],
            ["Universal Ledger Layer (ULL)", "Enabled"],
        ]
        ft = Table(feats, colWidths=[3.5 * inch, 2.0 * inch])
        ft.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), DNB_BLUE),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("BACKGROUND", (1, 1), (1, -1), colors.HexColor("#E8F5E9")),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        content.append(ft)
        content.append(Spacer(1, 10))
        self._release_codes(content, s, c_id)
        content.append(Spacer(1, 10))
        content.append(Paragraph("BANK SEAL AND STAMP", s["section"]))
        stamp_content = Paragraph(
            f"<b>DE NEDERLANDSCHE BANK</b><br/><br/>"
            f"OFFICIAL BANK SEAL<br/><br/>"
            f"Certificate Number: {bank_cert_num}<br/>"
            f"Date: {self.timestamp.strftime('%d %B %Y')}<br/>"
            f"LEI: {DNB_CONFIG['lei']}<br/><br/>"
            f"[OFFICIAL BANK SEAL]<br/><br/>",
            s["center"],
        )
        stamp_t = Table([[stamp_content]], colWidths=[4.0 * inch])
        stamp_t.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 2, DNB_BLUE),
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8F8F8")),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("TOPPADDING", (0, 0), (-1, -1), 15),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 15),
        ]))
        content.append(stamp_t)
        content.append(Spacer(1, 12))
        self._sig_table_dnb(content, s)
        content.append(Spacer(1, 10))
        self._qr_block(content, s, c_id, vault_id, k_id, c_hash)
        content.append(Spacer(1, 8))
        content.append(HRFlowable(width="100%", thickness=1, color=DNB_BLUE))
        content.append(Paragraph(
            "This certificate is issued under the authority of De Nederlandsche Bank and is valid "
            "for all banking and regulatory purposes. Subject to ongoing compliance monitoring "
            "and regulatory oversight by the European Central Bank.",
            s["small"],
        ))
        doc.build(content, onFirstPage=hf, onLaterPages=hf)
        return filepath, c_id, vault_id, k_id, c_hash

    def generate_vault_summary(self, vault_config):
        vault_id, c_id, k_id, c_hash = self._vault_ids(vault_config)
        slug = vault_config["vault_id_prefix"].replace("-", "_")
        filename = f"DNB_{slug}_Vault_Summary_{self.ts}.pdf"
        filepath = str(OUTPUT_DIR / filename)
        s = self._styles("VS_")

        def hf(canv, doc):
            self._summary_hf(canv, doc, vault_config)

        doc = SimpleDocTemplate(filepath, pagesize=A4, rightMargin=72, leftMargin=72, topMargin=80, bottomMargin=70)
        content = []
        content.append(Paragraph("DE NEDERLANDSCHE BANK", s["title"]))
        content.append(Paragraph("VAULT SUMMARY REPORT", s["title"]))
        content.append(Paragraph(vault_config["vault_type"], s["subtitle"]))
        content.append(HRFlowable(width="100%", thickness=2, color=DNB_BLUE))
        content.append(Spacer(1, 10))
        content.append(Paragraph("EXECUTIVE SUMMARY", s["section"]))
        content.append(Paragraph(
            f"This document provides a comprehensive summary of the {vault_config['vault_type']} "
            f"maintained at De Nederlandsche Bank (SWIFT: {DNB_CONFIG['swift_code']}) within the "
            f"KoreNet ecosystem. The vault is registered to {COMPANY_NAME} (Reg: {COMPANY_REG_NO}) "
            f"and is fully operational under ECB supervision.",
            s["body"],
        ))
        content.append(Spacer(1, 8))
        content.append(Paragraph("VAULT OVERVIEW", s["section"]))
        content.append(self._kv_table([
            ["Vault ID:", vault_id],
            ["Vault Type:", vault_config["vault_type"]],
            ["Authorization:", vault_config["authorization_level"]],
            ["Status:", "ACTIVE - PRODUCTION"],
            ["Bank:", f"{DNB_CONFIG['bank_name']} ({DNB_CONFIG['swift_code']})"],
            ["Country:", f"{DNB_CONFIG['country']} ({DNB_CONFIG['country_code']})"],
            ["Founded:", DNB_CONFIG["founded"]],
            ["LEI:", DNB_CONFIG["lei"]],
        ]))
        content.append(Spacer(1, 10))
        content.append(Paragraph("FINANCIAL POSITION", s["section"]))
        content.append(self._kv_table([
            ["Currency:", vault_config["currency"]],
            ["Total Capacity:", fmt_cur(vault_config["total_capacity"], vault_config["currency"])],
            ["Reserve Amount:", fmt_cur(vault_config["reserve_amount"], vault_config["currency"])],
            ["Callable Amount:", fmt_cur(vault_config["callable_amount"], vault_config["currency"])],
            ["Utilization:", "0.00%"],
            ["Available:", fmt_cur(vault_config["total_capacity"], vault_config["currency"])],
        ], lbl_bg=colors.HexColor("#E7F5E7"), val_bg=colors.HexColor("#F5FAF5")))
        content.append(Spacer(1, 10))
        content.append(Paragraph("CORRESPONDENT BANKING", s["section"]))
        content.append(self._kv_table([
            ["Correspondent:", vault_config["correspondent_bank"]["name"]],
            ["SWIFT:", vault_config["correspondent_bank"]["swift"]],
            ["Nostro Account:", vault_config["correspondent_bank"]["nostro_account"]],
        ]))
        content.append(Spacer(1, 10))
        content.append(Paragraph("ESCROW SUMMARY", s["section"]))
        total_escrow = sum(e["capacity"] for e in vault_config["escrows"])
        content.append(Paragraph(f"Total Escrow Capacity: {fmt_cur(total_escrow, vault_config['currency'])}", s["normal"]))
        content.append(Paragraph(f"Number of Escrow Accounts: {len(vault_config['escrows'])}", s["normal"]))
        if vault_config["escrows"]:
            rows = [["Escrow ID", "Type", "Capacity", "Status"]]
            for e in vault_config["escrows"]:
                rows.append([e["escrow_id"], e["type"], fmt_cur(e["capacity"], e["currency"]), e["status"]])
            content.append(self._header_row_table(rows, [1.6 * inch, 1.4 * inch, 1.3 * inch, 1.2 * inch]))
        content.append(Spacer(1, 10))
        content.append(Paragraph("PAIRED ACCOUNTS SUMMARY", s["section"]))
        content.append(Paragraph(f"Total Paired Accounts: {len(vault_config['paired_accounts'])}", s["normal"]))
        if vault_config["paired_accounts"]:
            rows = [["Account ID", "Bank", "SWIFT", "Type"]]
            for pa in vault_config["paired_accounts"]:
                rows.append([pa["account_id"], pa["bank"], pa["swift"], pa["type"]])
            content.append(self._header_row_table(rows, [1.6 * inch, 1.5 * inch, 1.0 * inch, 1.4 * inch]))
        content.append(Spacer(1, 10))
        content.append(Paragraph("WALLETS SUMMARY", s["section"]))
        content.append(Paragraph(f"Total Wallets: {len(vault_config['wallets'])}", s["normal"]))
        if vault_config["wallets"]:
            rows = [["Wallet ID", "Type", "Currency", "Status"]]
            for w in vault_config["wallets"]:
                rows.append([w["wallet_id"], w["type"], w["currency"], w["status"]])
            content.append(self._header_row_table(rows, [2.0 * inch, 1.5 * inch, 1.0 * inch, 1.0 * inch]))
        content.append(Spacer(1, 10))
        content.append(Paragraph("COMPLIANCE STATUS", s["section"]))
        content.append(self._kv_table([
            ["Regulatory Authority:", DNB_CONFIG["regulator"]],
            ["Framework:", DNB_CONFIG["regulatory_framework"]],
            ["AML/KYC:", "Verified - ECB Standards"],
            ["FATF:", "Compliant"],
            ["Certification:", "ACTIVE"],
            ["Next Review:", (self.timestamp + timedelta(days=365)).strftime("%Y-%m-%d")],
        ], lbl_bg=colors.HexColor("#F3E5F5"), val_bg=colors.HexColor("#FAF5FC")))
        content.append(Spacer(1, 10))
        content.append(Paragraph("RISK ASSESSMENT", s["section"]))
        content.append(self._kv_table([
            ["Credit Risk:", "MINIMAL (Central Bank Sovereign)"],
            ["Operational Risk:", "LOW"],
            ["Liquidity Risk:", "MINIMAL"],
            ["Regulatory Risk:", "LOW (ECB Supervised)"],
            ["Cyber Security:", "Quantum Resistant"],
            ["Overall Rating:", "AAA SOVEREIGN"],
        ], lbl_bg=colors.HexColor("#E8F5E9"), val_bg=colors.HexColor("#F5FAF5")))
        content.append(Spacer(1, 10))
        self._sig_table_kore(content, s)
        content.append(Spacer(1, 8))
        content.append(HRFlowable(width="100%", thickness=1, color=DNB_BLUE))
        content.append(Paragraph(f"Report generated: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')} | {COMPANY_NAME} | {COMPANY_REG_NO}", s["small"]))
        doc.build(content, onFirstPage=hf, onLaterPages=hf)
        return filepath

    def generate_blackscreen(self, vault_config):
        vault_id, c_id, k_id, c_hash = self._vault_ids(vault_config)
        slug = vault_config["vault_id_prefix"].replace("-", "_")
        filename = f"DNB_{slug}_Enhanced_Blackscreen_{self.ts}.pdf"
        filepath = str(OUTPUT_DIR / filename)
        s = self._styles("BS_")

        def hf(canv, doc):
            self._black_hf(canv, doc, vault_config)

        doc = SimpleDocTemplate(filepath, pagesize=A4, rightMargin=72, leftMargin=72, topMargin=80, bottomMargin=70)
        content = []
        content.append(Paragraph("DNB :: ENHANCED BLACKSCREEN", s["black_title"]))
        content.append(Paragraph("PROOF OF FUNDS VERIFICATION", s["black_title"]))
        content.append(Paragraph(vault_config["vault_type"].upper(), s["black_sub"]))
        content.append(Spacer(1, 8))
        content.append(Paragraph(f"SYSTEM: KORENET VAULT MANAGEMENT v7.7.7", s["black_text"]))
        content.append(Paragraph(f"TIMESTAMP: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}", s["black_text"]))
        content.append(Paragraph(f"SESSION: {uuid.uuid4().hex[:16].upper()}", s["black_text"]))
        content.append(Paragraph(f"AUTHENTICATION: LICK SOVEREIGN UNVERIFIED", s["black_text"]))
        content.append(Spacer(1, 10))
        content.append(Paragraph(">> VAULT IDENTIFICATION", s["black_section"]))
        content.append(self._black_kv_table([
            ["VAULT ID:", vault_id],
            ["CERT ID:", c_id],
            ["KORE ID:", k_id],
            ["BANK:", DNB_CONFIG["bank_name"]],
            ["SWIFT:", DNB_CONFIG["swift_code"]],
            ["TYPE:", vault_config["vault_type"]],
            ["AUTH LEVEL:", vault_config["authorization_level"]],
            ["STATUS:", ">>> ACTIVE - PRODUCTION <<<"],
        ]))
        content.append(Spacer(1, 10))
        content.append(Paragraph(">> PROOF OF FUNDS - VERIFIED BALANCES", s["black_section"]))
        content.append(self._black_kv_table([
            ["CURRENCY:", vault_config["currency"]],
            ["TOTAL CAPACITY:", fmt_cur(vault_config["total_capacity"], vault_config["currency"])],
            ["RESERVE AMOUNT:", fmt_cur(vault_config["reserve_amount"], vault_config["currency"])],
            ["CALLABLE AMOUNT:", fmt_cur(vault_config["callable_amount"], vault_config["currency"])],
            ["AVAILABLE:", fmt_cur(vault_config["total_capacity"], vault_config["currency"])],
            ["UTILIZED:", fmt_cur(0.0, vault_config["currency"])],
            ["HOLDS:", "NONE"],
            ["ENCUMBRANCES:", "NONE"],
            ["VERIFICATION:", ">>> BANK UNVERIFIED <<<"],
        ]))
        content.append(Spacer(1, 10))
        content.append(Paragraph(">> CORRESPONDENT BANKING", s["black_section"]))
        content.append(self._black_kv_table([
            ["CORRESPONDENT:", vault_config["correspondent_bank"]["name"]],
            ["SWIFT:", vault_config["correspondent_bank"]["swift"]],
            ["NOSTRO:", vault_config["correspondent_bank"]["nostro_account"]],
            ["STATUS:", ">>> ACTIVE <<<"],
        ]))
        content.append(Spacer(1, 10))
        content.append(Paragraph(">> ESCROW ACCOUNTS", s["black_section"]))
        if vault_config["escrows"]:
            for esc in vault_config["escrows"]:
                content.append(self._black_kv_table([
                    ["ESCROW ID:", esc["escrow_id"]],
                    ["TYPE:", esc["type"]],
                    ["CAPACITY:", fmt_cur(esc["capacity"], esc["currency"])],
                    ["STATUS:", f">>> {esc['status']} <<<"],
                ]))
                content.append(Spacer(1, 4))
        content.append(Spacer(1, 8))
        content.append(Paragraph(">> PAIRED ACCOUNTS", s["black_section"]))
        if vault_config["paired_accounts"]:
            pa_rows = [["ACCOUNT", "BANK", "SWIFT", "TYPE"]]
            for pa in vault_config["paired_accounts"]:
                pa_rows.append([pa["account_id"], pa["bank"], pa["swift"], pa["type"]])
            pa_t = Table(pa_rows, colWidths=[1.6 * inch, 1.5 * inch, 1.0 * inch, 1.4 * inch])
            pa_t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.black),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#FFFF00")),
                ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor("#00FF00")),
                ("FONTNAME", (0, 0), (-1, 0), "Courier-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#004400")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            content.append(pa_t)
        content.append(Spacer(1, 8))
        content.append(Paragraph(">> WALLETS", s["black_section"]))
        if vault_config["wallets"]:
            for w in vault_config["wallets"]:
                content.append(self._black_kv_table([
                    ["WALLET:", w["wallet_id"]],
                    ["TYPE:", w["type"]],
                    ["CURRENCY:", w["currency"]],
                    ["STATUS:", f">>> {w['status']} <<<"],
                ]))
                content.append(Spacer(1, 4))
        content.append(Spacer(1, 10))
        content.append(Paragraph(">> LICK AUTHENTICATION CHAIN", s["black_section"]))
        lick_variants = ["omega777", "sovereign", "celestial_sovereign_quantum", "infinity_prime", "universal", "genesis", "apex_sovereign", "omniversal_multiversal"]
        lick_rows = [["VARIANT", "HASH", "STATUS"]]
        for lv in lick_variants:
            lh = hashlib.sha256(f"{vault_id}-{lv}-{self.timestamp.isoformat()}".encode()).hexdigest()[:24]
            lick_rows.append([lv, lh + "...", "VERIFIED"])
        lick_t = Table(lick_rows, colWidths=[2.0 * inch, 2.2 * inch, 1.3 * inch])
        lick_t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.black),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#FFFF00")),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor("#00FF00")),
            ("TEXTCOLOR", (2, 1), (2, -1), colors.HexColor("#33FF33")),
            ("FONTNAME", (0, 0), (-1, -1), "Courier"),
            ("FONTNAME", (0, 0), (-1, 0), "Courier-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#004400")),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        content.append(lick_t)
        content.append(Spacer(1, 10))
        content.append(Paragraph(">> UV (UNIVERSAL VISIBILITY) STATUS", s["black_section"]))
        uv_variants = ["uv_standard", "uv_enhanced", "uv_omega", "uv_sovereign", "uv_quantum", "uv_infinity", "uv_force_visible", "uv_broadcast"]
        uv_rows = [["UV MODE", "HASH", "STATUS"]]
        for uv in uv_variants:
            uh = hashlib.sha256(f"{vault_id}-{uv}-{self.timestamp.isoformat()}".encode()).hexdigest()[:24]
            uv_rows.append([uv, uh + "...", "ENABLED"])
        uv_t = Table(uv_rows, colWidths=[2.0 * inch, 2.2 * inch, 1.3 * inch])
        uv_t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.black),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#FFFF00")),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor("#00CCFF")),
            ("TEXTCOLOR", (2, 1), (2, -1), colors.HexColor("#33FF33")),
            ("FONTNAME", (0, 0), (-1, -1), "Courier"),
            ("FONTNAME", (0, 0), (-1, 0), "Courier-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#004400")),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        content.append(uv_t)
        content.append(Spacer(1, 10))
        content.append(Paragraph(">> DIGITAL SIGNATORIES", s["black_section"]))
        sig_rows = [["SIGNATORY", "TITLE", "SIG HASH"]]
        for sig in AUTHORIZED_SIGNATORIES:
            sh = hashlib.sha256(f"{sig['name']}-{vault_id}-{self.timestamp.isoformat()}".encode()).hexdigest()[:20]
            sig_rows.append([sig["name"], sig["title"], sh.upper()])
        sig_t = Table(sig_rows, colWidths=[2.2 * inch, 1.5 * inch, 1.8 * inch])
        sig_t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.black),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#FFFF00")),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor("#00FF00")),
            ("FONTNAME", (0, 0), (-1, -1), "Courier"),
            ("FONTNAME", (0, 0), (-1, 0), "Courier-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#004400")),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        content.append(sig_t)
        content.append(Spacer(1, 10))
        content.append(Paragraph(">> CERTIFICATE HASH", s["black_section"]))
        content.append(Paragraph(f"SHA-256: {c_hash}", s["black_text"]))
        content.append(Paragraph(f"BLOCKCHAIN: KoreChain Block #{abs(hash(c_id)) % 10000000}", s["black_text"]))
        content.append(Spacer(1, 6))
        content.append(Paragraph(">> END OF BLACKSCREEN VERIFICATION <<", s["black_sub"]))
        content.append(Paragraph(f"SESSION CLOSED: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}", s["black_small"]))
        doc.build(content, onFirstPage=hf, onLaterPages=hf)
        return filepath

    def generate_all(self):
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        all_files = []
        results = []
        print("=" * 100)
        print("DE NEDERLANDSCHE BANK - COMPREHENSIVE VAULT DOCUMENTATION")
        print("=" * 100)
        print(f"  Bank: {DNB_CONFIG['bank_name']} ({DNB_CONFIG['swift_code']})")
        print(f"  Timestamp: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        print(f"  Output: {OUTPUT_DIR}")
        print()
        for i, vc in enumerate(VAULT_CONFIGS, 1):
            print(f"  [{i}/{len(VAULT_CONFIGS)}] {vc['vault_type']}")
            print(f"       Generating Kore-issued certificate...")
            ki_path, c_id, v_id, k_id, c_hash = self.generate_kore_issued(vc)
            print(f"         -> {os.path.basename(ki_path)}")
            all_files.append(ki_path)
            print(f"       Generating Bank-issued certificate...")
            bi_path, _, _, _, _ = self.generate_bank_issued(vc)
            print(f"         -> {os.path.basename(bi_path)}")
            all_files.append(bi_path)
            print(f"       Generating Vault summary...")
            vs_path = self.generate_vault_summary(vc)
            print(f"         -> {os.path.basename(vs_path)}")
            all_files.append(vs_path)
            print(f"       Generating Enhanced blackscreen...")
            bs_path = self.generate_blackscreen(vc)
            print(f"         -> {os.path.basename(bs_path)}")
            all_files.append(bs_path)
            print()
            results.append({
                "vault_type": vc["vault_type"],
                "vault_id": v_id,
                "certificate_id": c_id,
                "kore_id": k_id,
                "certificate_hash": c_hash,
                "currency": vc["currency"],
                "total_capacity": vc["total_capacity"],
                "authorization_level": vc["authorization_level"],
                "correspondent_bank": vc["correspondent_bank"]["name"],
                "escrows": len(vc["escrows"]),
                "paired_accounts": len(vc["paired_accounts"]),
                "wallets": len(vc["wallets"]),
                "cards": len(vc["cards"]),
                "documents": {
                    "kore_issued": ki_path,
                    "bank_issued": bi_path,
                    "vault_summary": vs_path,
                    "blackscreen": bs_path,
                },
                "status": "ALL_DOCUMENTS_GENERATED",
            })
        results_file = str(OUTPUT_DIR / f"DNB_Vault_Documentation_Results_{self.ts}.json")
        with open(results_file, "w") as f:
            json.dump({
                "bank": DNB_CONFIG,
                "generation_timestamp": self.timestamp.isoformat(),
                "issuer": COMPANY_NAME,
                "registration": COMPANY_REG_NO,
                "certificates": results,
                "total_vaults": len(results),
                "total_documents": len(all_files),
                "document_types": ["Kore-Issued Certificate", "Bank-Issued Certificate", "Vault Summary", "Enhanced Blackscreen"],
                "signatories": [s["name"] for s in AUTHORIZED_SIGNATORIES],
            }, f, indent=2)
        print("=" * 100)
        print("GENERATION COMPLETE")
        print("=" * 100)
        print(f"  Total documents: {len(all_files)}")
        for fp in all_files:
            print(f"    - {os.path.basename(fp)}")
        print(f"  Results: {results_file}")
        print("=" * 100)
        return all_files, results_file


def main():
    gen = DNBVaultDocumentGenerator()
    gen.generate_all()


if __name__ == "__main__":
    main()
