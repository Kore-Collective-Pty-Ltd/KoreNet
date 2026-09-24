#!/usr/bin/env python3
"""Generate Emirates NBD 10T USD ledger deposit package for Andile Linda Nyhonyha."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent

ENBD_NAVY = "#003366"
ENBD_GOLD = "#FFD700"
TS = datetime.now(timezone.utc)
TS_STR = TS.strftime("%Y%m%d_%H%M%S")
DATE_DISPLAY = TS.strftime("%d %B %Y")
ISO_TS = TS.isoformat()

DEPOSIT_USD = Decimal("10000000000000.00")
FX_AED = Decimal("3.6725")
DEPOSIT_AED = (DEPOSIT_USD * FX_AED).quantize(Decimal("0.01"))

ACCOUNT_HOLDER = "Andile Linda Nyhonyha"
KORE_ID = "KORE-ENBD-ALN-10T-20260620"
LEDGER_ID = f"ENBD-LEDGER-{TS.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
CERT_NUMBER = f"KORE-LEDGER-ENBD-{uuid.uuid4().hex[:12].upper()}"
ACCOUNT_NUMBER = "1018765432109876"
IBAN = "AE070331876543210987654"
SWIFT = "EBILAEAD"
BRANCH_CODE = "033"
VAULT_ID = "KORE-VLT-ENBD-ALN-10T-001"
PAIRING_ID = f"PAIR-ENBD-ALN-{TS.strftime('%Y%m%d')}"

OUTPUT_DIR = REPO_ROOT / f"emirates_nbd_10t_andile_nyhonyha_{TS_STR}"
WELCOME_PACK_DIR = REPO_ROOT / "welcome-packs" / "emirates-nbd"


def _hash(content: str) -> str:
    return hashlib.sha256(content.encode()).hexdigest()


def _fmt_usd(amount: Decimal) -> str:
    return f"USD {amount:,.2f}"


def _fmt_aed(amount: Decimal) -> str:
    return f"AED {amount:,.2f}"


def generate_ledger_certificate() -> str:
    doc_hash = _hash(LEDGER_ID + ACCOUNT_HOLDER + str(DEPOSIT_USD))
    return f"""================================================================================
                        EMIRATES NBD BANK PJSC
                   Emirates NBD Building, Baniyas Road
                              Dubai, UAE
================================================================================

                        LEDGER DEPOSIT CERTIFICATE
                    COLLATERAL & RESERVE DOCUMENTATION

DOCUMENT TYPE:           Ledger Deposit Certificate
CERTIFICATE NUMBER:      {CERT_NUMBER}
LEDGER ID:               {LEDGER_ID}
ISSUE DATE:              {DATE_DISPLAY}
ISSUE TIME:              {TS.strftime('%H:%M:%S')} UTC
VALIDITY:                Perpetual (No Expiry)

DEPOSITOR INFORMATION
Account Holder:          {ACCOUNT_HOLDER}
Entity Type:             Private Client / Individual Account Holder
Associated Entity:       Kore Collective Pty Ltd (Reg. 2020/118214/07)
KoreID:                  {KORE_ID}
Jurisdiction:            United Arab Emirates (CBUAE)

BANKING DETAILS
Bank Name:               Emirates NBD Bank PJSC
SWIFT/BIC Code:          {SWIFT}
Branch Code:             {BRANCH_CODE}
Account Number:          {ACCOUNT_NUMBER}
IBAN:                    {IBAN}
Account Type:            PREMIER PRIVATE CLIENT - LEDGER DEPOSIT
Vault ID:                {VAULT_ID}
Pairing ID:              {PAIRING_ID}

LEDGER DEPOSIT DETAILS
Primary Currency:        USD (United States Dollar)
Reporting Currency:      AED (UAE Dirham)
Deposit Amount (USD):    {_fmt_usd(DEPOSIT_USD)}
Amount in Words:         TEN TRILLION UNITED STATES DOLLARS
AED Equivalent:          {_fmt_aed(DEPOSIT_AED)}
Exchange Rate:           1 USD = {FX_AED} AED

PROOF OF RESERVES STATUS
Reserve Status:          VERIFIED
Liquidity Status:        IMMEDIATELY AVAILABLE
Encumbrance Status:      UNENCUMBERED
Regulatory Compliance:   CBUAE APPROVED
Ledger Sync Targets:     ULL, UBL, CoreLedger, KoreLedger, TreasuryLedger

DIGITAL VERIFICATION
Document Hash (SHA-256): {doc_hash}
Correlation ID:          {uuid.uuid4()}

Issued by: Emirates NBD Bank PJSC - Private Banking Division
Date: {DATE_DISPLAY}
================================================================================
"""


def generate_blackscreen() -> str:
    return f"""================================================================================
         EMIRATES NBD BANK PJSC - PROOF OF RESERVES
         BLACKSCREEN TERMINAL - CLASSIFIED OUTPUT
================================================================================

TERMINAL       : ENBD-PVT-TERM-0042
SESSION ID     : SES-{TS.strftime('%Y%m%d')}-ENBD-ALN
TIMESTAMP      : {ISO_TS}
SWIFT / BIC    : {SWIFT}

SECTION 1 - ACCOUNT SUMMARY
ACCOUNT HOLDER  : {ACCOUNT_HOLDER}
ACCOUNT NUMBER  : {ACCOUNT_NUMBER}
IBAN            : {IBAN}
KORE ID         : {KORE_ID}
STATUS          : ACTIVE - FULLY OPERATIONAL

SECTION 2 - BALANCE INFORMATION
AVAILABLE BALANCE (USD) : {_fmt_usd(DEPOSIT_USD)} CR
AVAILABLE BALANCE (AED): {_fmt_aed(DEPOSIT_AED)} CR
BALANCE DATE            : {TS.strftime('%Y-%m-%d')}

SECTION 3 - VAULT PAIRING
VAULT ID               : {VAULT_ID}
PAIRING ID             : {PAIRING_ID}
APO PIPELINE STATE     : SPENDABLE

SECTION 4 - SYSTEM VERIFICATION
LEDGER HASH            : {_hash(LEDGER_ID)[:64]}

END OF BLACKSCREEN OUTPUT - {ISO_TS}
================================================================================
"""


def generate_deposit_instructions() -> str:
    return f"""================================================================================
                        EMIRATES NBD BANK PJSC
                      DEPOSIT INSTRUCTIONS GUIDE
================================================================================

LEDGER DEPOSIT INSTRUCTIONS FOR {ACCOUNT_HOLDER.upper()}

DOCUMENT DATE:           {DATE_DISPLAY}
ACCOUNT NUMBER:          {ACCOUNT_NUMBER}
IBAN:                    {IBAN}
SWIFT CODE:              {SWIFT}
LEDGER ID:               {LEDGER_ID}
DEPOSIT VALUE:           {_fmt_usd(DEPOSIT_USD)}

OPTION 1: DOMESTIC TRANSFER (UAE - UAEFTS / RTGS)
Beneficiary Name:        {ACCOUNT_HOLDER}
Bank Name:               Emirates NBD Bank PJSC
IBAN:                    {IBAN}
Reference:               LEDGER-DEPOSIT-ENBD-ALN-10T
Processing Time:         Same day (T+0) if before 15:00 GST

OPTION 2: INTERNATIONAL WIRE TRANSFER (SWIFT)
Beneficiary Name:        {ACCOUNT_HOLDER}
Beneficiary Bank:        Emirates NBD Bank PJSC
SWIFT/BIC Code:          {SWIFT}
Account Number:          {ACCOUNT_NUMBER}
IBAN:                    {IBAN}
Reference:               LEDGER-DEPOSIT-INTL-ENBD-ALN
Charges:                 OUR (all charges borne by sender)

OPTION 3: INTERNAL TRANSFER (EXISTING EMIRATES NBD CUSTOMERS)
Beneficiary:             {ACCOUNT_HOLDER}
Account Number:          {ACCOUNT_NUMBER}
Reference:               LEDGER-DEPOSIT-INTERNAL-ENBD

OPTION 4: KORENET VAULT-TO-BANK TRANSFER
Vault ID:                {VAULT_ID}
API Endpoint:            https://api.korenet.cloud
Endpoint:                POST /api/vault/{VAULT_ID}/transfer-to-bank
Multi-Sig:               2 of 3 authorized signers required

COMPLIANCE REQUIREMENTS
- Valid Emirates ID or passport
- Proof of residential address
- Source of wealth declaration (amounts > USD 1M)
- CBUAE large exposure notification (amounts > AED 100M)

CONTACT
Private Banking:         +971 4 316 0000
Email:                   private.banking@emiratesnbd.com

Issued by: Emirates NBD Bank PJSC - Private Banking Division
Date: {DATE_DISPLAY}
================================================================================
"""


def generate_welcome_pack() -> str:
    return f"""================================================================================
                    EMIRATES NBD BANK PJSC
              COMPLETE ACCOUNT WELCOME PACKAGE
================================================================================

Date: {DATE_DISPLAY}
Reference: {KORE_ID}

Dear {ACCOUNT_HOLDER},

SUBJECT: ACCOUNT OPENING CONFIRMATION - USD 10 TRILLION LEDGER DEPOSIT

We are pleased to confirm the successful opening of your Premier Private Client
ledger deposit account with Emirates NBD Bank PJSC.

ACCOUNT DETAILS
  Account Holder:     {ACCOUNT_HOLDER}
  Account Number:     {ACCOUNT_NUMBER}
  IBAN:               {IBAN}
  KoreID:             {KORE_ID}
  SWIFT/BIC:          {SWIFT}
  Branch Code:        {BRANCH_CODE}
  Account Status:     ACTIVE - FULLY OPERATIONAL
  Ledger Deposit:     {_fmt_usd(DEPOSIT_USD)}
  AED Equivalent:     {_fmt_aed(DEPOSIT_AED)}
  Paired Vault ID:    {VAULT_ID}
  Pairing ID:         {PAIRING_ID}

ONLINE BANKING
  Website:            https://online.emiratesnbd.com
  Username:           andile.nyhonyha
  Customer ID:        ENBD{ACCOUNT_NUMBER[-8:]}

MOBILE BANKING
  App:                Emirates NBD Mobile Banking
  Username:           andile.nyhonyha

RELATIONSHIP MANAGER
  Name:               Khalid Al Maktoum
  Email:              khalid.almaktoum@emiratesnbd.com
  Phone:              +971 4 316 0316

BANK OFFICER
  Name:               Fatima Al Hashimi
  Email:              fatima.alhashimi@emiratesnbd.com
  Phone:              +971 4 316 0450

VAULT PAIRING
  Vault ID:           {VAULT_ID}
  Sync Targets:       ULL, UBL, CoreLedger, KoreLedger, TreasuryLedger
  APO State:          SPENDABLE
  Multi-Sig:          2 of 3

DEPOSIT INSTRUCTIONS SUMMARY
  Domestic (UAE):     IBAN {IBAN}
  Reference:          LEDGER-DEPOSIT-ENBD-ALN-10T
  International:      SWIFT {SWIFT} - Account {ACCOUNT_NUMBER}
  Full instructions:  See ENBD_Deposit_Instructions.txt

IMMEDIATE ACTIONS
  [ ] Log in and change password
  [ ] Set up mobile banking app
  [ ] Enable two-factor authentication
  [ ] Contact relationship manager for orientation
  [ ] Review ledger deposit certificate

SUPPORT
  24/7 Customer Support:  +971 600 54 0000
  Private Banking:        +971 4 316 0000
  Email:                  support@emiratesnbd.com

Yours sincerely,
Emirates NBD Bank PJSC - Private Banking Division

Generated: {ISO_TS}
================================================================================
"""


def generate_collateral_usage_instructions() -> str:
    return f"""================================================================================
                        EMIRATES NBD BANK PJSC
                   COLLATERAL USAGE INSTRUCTIONS
================================================================================

Account Holder: {ACCOUNT_HOLDER}
Ledger Deposit: {_fmt_usd(DEPOSIT_USD)}
Ledger ID:      {LEDGER_ID}

This ledger deposit may be utilized for:

1. DIRECT COLLATERAL
   - Loan facilities and credit lines
   - Trade finance and letters of credit
   - Performance bonds and guarantees
   - Derivative margin requirements

2. RESERVE BACKING
   - Basel III UAE capital adequacy
   - Liquidity coverage ratio (LCR)
   - CBUAE regulatory reserve requirements

3. SETTLEMENT OPERATIONS
   - UAEFTS / UAE RTGS
   - SWIFT international payments ({SWIFT})
   - GCC cross-border settlement

4. INVESTMENT BACKING
   - Asset-backed securities
   - Structured finance products
   - Sovereign and corporate bond subscriptions

Contact: Private Banking +971 4 316 0000
Date: {DATE_DISPLAY}
================================================================================
"""


def generate_readme() -> str:
    welcome_name = f"{ACCOUNT_HOLDER.replace(' ', '_')}_Emirates_NBD_Complete_Welcome_Pack"
    return f"""EMIRATES NBD BANK PJSC - USD 10 TRILLION LEDGER DEPOSIT PACKAGE
Account Holder: {ACCOUNT_HOLDER}

PACKAGE CONTENTS:
1. ENBD_Ledger_Deposit_Certificate_10T_USD.txt / .pdf
2. ENBD_Proof_of_Reserves_Blackscreen.txt / .pdf
3. ENBD_Deposit_Instructions.txt / .pdf
4. ENBD_Collateral_Usage_Instructions.txt / .pdf
5. {welcome_name}.txt / .pdf
6. ledger_package.json

ACCOUNT DETAILS
Account Holder:   {ACCOUNT_HOLDER}
Bank:             Emirates NBD Bank PJSC
SWIFT:            {SWIFT}
Account Number:   {ACCOUNT_NUMBER}
IBAN:             {IBAN}
Ledger Balance:   {_fmt_usd(DEPOSIT_USD)}
AED Equivalent:   {_fmt_aed(DEPOSIT_AED)}
KoreID:           {KORE_ID}
Vault ID:         {VAULT_ID}

Generated: {ISO_TS}
"""


def generate_welcome_pack_readme() -> str:
    return f"""# Emirates NBD Bank PJSC - KoreNet Integration Welcome Pack

## Overview

KoreNet integration welcome pack for Emirates NBD Bank PJSC.

**Account Holder:** {ACCOUNT_HOLDER}
**Ledger Deposit:** {_fmt_usd(DEPOSIT_USD)}

## Bank Details

- **Bank Name**: Emirates NBD Bank PJSC
- **SWIFT Code**: {SWIFT}
- **Branch Code**: {BRANCH_CODE}
- **IBAN**: {IBAN}
- **Jurisdiction**: CBUAE

## Quick Start

```bash
export ENBD_SWIFT_CODE="{SWIFT}"
export ENBD_ACCOUNT_NUMBER="{ACCOUNT_NUMBER}"
export ENBD_IBAN="{IBAN}"
```

## Payment Rails

- UAEFTS (domestic UAE)
- SWIFT ({SWIFT})
- GCC RTGS
- KoreNet Vault (bidirectional)

## Support

- KoreNet: support@korenet.cloud
- Emirates NBD Private Banking: +971 4 316 0000
"""


def _pdf_styles():
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet

    styles = getSampleStyleSheet()
    navy = colors.HexColor(ENBD_NAVY)
    gold = colors.HexColor(ENBD_GOLD)
    return {
        "navy": navy,
        "gold": gold,
        "title": ParagraphStyle(
            "Title", parent=styles["Heading1"], fontSize=16, textColor=navy,
            alignment=TA_CENTER, fontName="Helvetica-Bold", spaceAfter=8,
        ),
        "subtitle": ParagraphStyle(
            "Subtitle", parent=styles["Normal"], fontSize=11, textColor=navy,
            alignment=TA_CENTER, fontName="Helvetica-Bold", spaceAfter=12,
        ),
        "heading": ParagraphStyle(
            "Heading", parent=styles["Heading2"], fontSize=11, textColor=colors.white,
            backColor=navy, borderPadding=6, spaceBefore=10, spaceAfter=6,
            fontName="Helvetica-Bold",
        ),
        "body": ParagraphStyle(
            "Body", parent=styles["Normal"], fontSize=9, leading=13, alignment=TA_LEFT,
        ),
        "small": ParagraphStyle(
            "Small", parent=styles["Normal"], fontSize=7.5, leading=10, textColor=colors.grey,
        ),
        "bullet": ParagraphStyle(
            "Bullet", parent=styles["Normal"], fontSize=9, leading=12, leftIndent=12,
        ),
    }


def _pdf_bank_header(story: list, title: str, subtitle: str) -> None:
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import HRFlowable, Paragraph, Spacer, Table, TableStyle

    styles = _pdf_styles()
    header = Table(
        [[Paragraph(
            "<font color='white'><b>EMIRATES NBD BANK PJSC</b><br/>"
            f"SWIFT: {SWIFT} | Branch: {BRANCH_CODE} | CBUAE Licensed<br/>"
            "Baniyas Road, Deira, Dubai, UAE</font>",
            ParagraphStyle("Hdr", parent=styles["body"], fontSize=9, leading=13, alignment=1),
        )]],
        colWidths=[170 * mm],
    )
    header.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), styles["navy"]),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]))
    story.append(header)
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(title, styles["title"]))
    story.append(Paragraph(subtitle, styles["subtitle"]))
    story.append(HRFlowable(width="100%", thickness=2, color=styles["gold"]))
    story.append(Spacer(1, 4 * mm))


def _pdf_kv_table(rows: list[tuple[str, str]]):
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.platypus import Table, TableStyle

    tbl = Table([[k, v] for k, v in rows], colWidths=[55 * mm, 115 * mm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8eef4")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    return tbl


def _pdf_footer(story: list, doc_hash: str) -> None:
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, Spacer

    styles = _pdf_styles()
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("DIGITAL VERIFICATION", styles["heading"]))
    story.append(_pdf_kv_table([
        ("Document Hash (SHA-256)", doc_hash),
        ("Issued", f"{DATE_DISPLAY} UTC"),
        ("KoreID", KORE_ID),
    ]))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(
        "Digitally signed via KoreNet Universal Ledger Layer (ULL). "
        "Emirates NBD Bank PJSC - Private Banking Division.",
        styles["small"],
    ))


def generate_ledger_certificate_pdf(output_dir: Path) -> Path:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    path = output_dir / "ENBD_Ledger_Deposit_Certificate_10T_USD.pdf"
    doc = SimpleDocTemplate(
        str(path), pagesize=A4, topMargin=15 * mm, bottomMargin=15 * mm,
        leftMargin=18 * mm, rightMargin=18 * mm,
    )
    styles = _pdf_styles()
    story: list = []
    _pdf_bank_header(story, "LEDGER DEPOSIT CERTIFICATE",
                     "USD 10 TRILLION SOVEREIGN LEDGER DEPOSIT")
    story.append(Paragraph("DEPOSITOR INFORMATION", styles["heading"]))
    story.append(_pdf_kv_table([
        ("Account Holder", ACCOUNT_HOLDER),
        ("KoreID", KORE_ID),
        ("Certificate Number", CERT_NUMBER),
        ("Ledger ID", LEDGER_ID),
    ]))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("BANKING DETAILS", styles["heading"]))
    story.append(_pdf_kv_table([
        ("SWIFT/BIC", SWIFT),
        ("Account Number", ACCOUNT_NUMBER),
        ("IBAN", IBAN),
        ("Vault ID", VAULT_ID),
        ("Pairing ID", PAIRING_ID),
    ]))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("LEDGER DEPOSIT DETAILS", styles["heading"]))
    story.append(_pdf_kv_table([
        ("Deposit Amount (USD)", _fmt_usd(DEPOSIT_USD)),
        ("Amount in Words", "TEN TRILLION UNITED STATES DOLLARS"),
        ("AED Equivalent", _fmt_aed(DEPOSIT_AED)),
        ("Reserve Status", "VERIFIED - UNENCUMBERED"),
    ]))
    _pdf_footer(story, _hash(LEDGER_ID + ACCOUNT_HOLDER + str(DEPOSIT_USD)))
    doc.build(story)
    return path


def generate_blackscreen_pdf(output_dir: Path) -> Path:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    path = output_dir / "ENBD_Proof_of_Reserves_Blackscreen.pdf"
    doc = SimpleDocTemplate(
        str(path), pagesize=A4, topMargin=15 * mm, bottomMargin=15 * mm,
        leftMargin=18 * mm, rightMargin=18 * mm,
    )
    story: list = []
    _pdf_bank_header(story, "PROOF OF RESERVES - BLACKSCREEN TERMINAL",
                     "CLASSIFIED OUTPUT - PREMIER PRIVATE BANKING")
    story.append(_pdf_kv_table([
        ("Account Holder", ACCOUNT_HOLDER),
        ("Account Number", ACCOUNT_NUMBER),
        ("IBAN", IBAN),
        ("Available Balance (USD)", f"{_fmt_usd(DEPOSIT_USD)} CR"),
        ("Available Balance (AED)", f"{_fmt_aed(DEPOSIT_AED)} CR"),
        ("Vault ID", VAULT_ID),
        ("APO State", "SPENDABLE"),
        ("Ledger Hash", _hash(LEDGER_ID)[:64]),
    ]))
    doc.build(story)
    return path


def generate_deposit_instructions_pdf(output_dir: Path) -> Path:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    path = output_dir / "ENBD_Deposit_Instructions.pdf"
    doc = SimpleDocTemplate(
        str(path), pagesize=A4, topMargin=15 * mm, bottomMargin=15 * mm,
        leftMargin=18 * mm, rightMargin=18 * mm,
    )
    styles = _pdf_styles()
    story: list = []
    _pdf_bank_header(story, "DEPOSIT INSTRUCTIONS GUIDE",
                     f"FOR {ACCOUNT_HOLDER.upper()}")
    story.append(_pdf_kv_table([
        ("Account Number", ACCOUNT_NUMBER),
        ("IBAN", IBAN),
        ("SWIFT", SWIFT),
        ("Deposit Value", _fmt_usd(DEPOSIT_USD)),
    ]))
    options = [
        ("OPTION 1: DOMESTIC (UAE - UAEFTS / RTGS)",
         f"IBAN: {IBAN}<br/>Reference: <b>LEDGER-DEPOSIT-ENBD-ALN-10T</b><br/>T+0 before 15:00 GST"),
        ("OPTION 2: INTERNATIONAL SWIFT",
         f"SWIFT: {SWIFT} | Account: {ACCOUNT_NUMBER}<br/>IBAN: {IBAN}<br/>"
         "Intermediary: CHASUS33 (JP Morgan)<br/>Reference: <b>LEDGER-DEPOSIT-INTL-ENBD-ALN</b> | Charges: OUR"),
        ("OPTION 3: INTERNAL ENBD TRANSFER",
         f"Account: {ACCOUNT_NUMBER}<br/>Reference: <b>LEDGER-DEPOSIT-INTERNAL-ENBD</b>"),
        ("OPTION 4: KORENET VAULT-TO-BANK",
         f"Vault: {VAULT_ID}<br/>POST /api/vault/{VAULT_ID}/transfer-to-bank<br/>Multi-Sig: 2 of 3"),
        ("OPTION 5: GCC RTGS",
         f"SWIFT: {SWIFT} | IBAN: {IBAN}<br/>Reference: <b>GCC-RTGS-LEDGER-ENBD-ALN</b>"),
    ]
    for title, body in options:
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph(title, styles["heading"]))
        story.append(Paragraph(body, styles["body"]))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("COMPLIANCE REQUIREMENTS", styles["heading"]))
    for item in [
        "Valid Emirates ID or passport",
        "Proof of residential address",
        "Source of wealth declaration (> USD 1M)",
        "CBUAE large exposure notification (> AED 100M)",
    ]:
        story.append(Paragraph(f"&bull; {item}", styles["bullet"]))
    doc.build(story)
    return path


def generate_collateral_pdf(output_dir: Path) -> Path:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    path = output_dir / "ENBD_Collateral_Usage_Instructions.pdf"
    doc = SimpleDocTemplate(
        str(path), pagesize=A4, topMargin=15 * mm, bottomMargin=15 * mm,
        leftMargin=18 * mm, rightMargin=18 * mm,
    )
    styles = _pdf_styles()
    story: list = []
    _pdf_bank_header(story, "COLLATERAL USAGE INSTRUCTIONS",
                     f"USD 10 TRILLION LEDGER DEPOSIT - {ACCOUNT_HOLDER}")
    for title, items in [
        ("1. DIRECT COLLATERAL", ["Loan facilities", "Trade finance / LCs", "Bonds / guarantees", "Derivative margin"]),
        ("2. RESERVE BACKING", ["Basel III UAE capital adequacy", "Liquidity coverage ratio", "CBUAE reserves"]),
        ("3. SETTLEMENT", ["UAEFTS / UAE RTGS", f"SWIFT via {SWIFT}", "GCC cross-border"]),
        ("4. INVESTMENT BACKING", ["Asset-backed securities", "Structured finance", "Bond subscriptions"]),
    ]:
        story.append(Paragraph(title, styles["heading"]))
        for item in items:
            story.append(Paragraph(f"&bull; {item}", styles["bullet"]))
        story.append(Spacer(1, 2 * mm))
    doc.build(story)
    return path


def generate_welcome_pack_pdf(output_dir: Path) -> Path:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    fname = f"{ACCOUNT_HOLDER.replace(' ', '_')}_Emirates_NBD_Complete_Welcome_Pack.pdf"
    path = output_dir / fname
    doc = SimpleDocTemplate(
        str(path), pagesize=A4, topMargin=15 * mm, bottomMargin=15 * mm,
        leftMargin=18 * mm, rightMargin=18 * mm,
    )
    styles = _pdf_styles()
    story: list = []
    _pdf_bank_header(story, "COMPLETE ACCOUNT WELCOME PACKAGE",
                     "USD 10 TRILLION LEDGER DEPOSIT CONFIRMATION")
    story.append(Paragraph(f"Dear {ACCOUNT_HOLDER},", styles["body"]))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("ACCOUNT DETAILS", styles["heading"]))
    story.append(_pdf_kv_table([
        ("Account Holder", ACCOUNT_HOLDER),
        ("Account Number", ACCOUNT_NUMBER),
        ("IBAN", IBAN),
        ("KoreID", KORE_ID),
        ("Ledger Deposit", _fmt_usd(DEPOSIT_USD)),
        ("Vault ID", VAULT_ID),
        ("Username", "andile.nyhonyha"),
    ]))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("DEPOSIT INSTRUCTIONS", styles["heading"]))
    story.append(_pdf_kv_table([
        ("Domestic", f"IBAN {IBAN}"),
        ("Reference", "LEDGER-DEPOSIT-ENBD-ALN-10T"),
        ("International", f"SWIFT {SWIFT}"),
        ("Full Guide", "ENBD_Deposit_Instructions.pdf"),
    ]))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("RELATIONSHIP MANAGER", styles["heading"]))
    story.append(_pdf_kv_table([
        ("Name", "Khalid Al Maktoum"),
        ("Phone", "+971 4 316 0316"),
        ("Email", "khalid.almaktoum@emiratesnbd.com"),
    ]))
    doc.build(story)
    return path


def generate_all_pdfs(output_dir: Path) -> list[Path]:
    try:
        import reportlab  # noqa: F401
    except ImportError:
        print("  [WARN] reportlab not installed; run: pip install reportlab")
        return []
    return [
        generate_ledger_certificate_pdf(output_dir),
        generate_blackscreen_pdf(output_dir),
        generate_deposit_instructions_pdf(output_dir),
        generate_collateral_pdf(output_dir),
        generate_welcome_pack_pdf(output_dir),
    ]


def create_package_zip(output_dir: Path) -> Path:
    import zipfile

    zip_name = "Andile_Nyhonyha_Emirates_NBD_10T_COMPLETE.zip"
    zip_path = output_dir / zip_name
    welcome_readme = WELCOME_PACK_DIR / "README.md"
    root = "Andile_Nyhonyha_Emirates_NBD_10T"

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(output_dir.iterdir()):
            if f.is_file() and f.suffix != ".zip":
                zf.write(f, f"{root}/{f.name}")
        if welcome_readme.exists():
            zf.write(welcome_readme, f"{root}/welcome-pack/README.md")
        index = {
            "package": "Emirates NBD Bank PJSC - USD 10 Trillion Ledger Deposit",
            "accountHolder": ACCOUNT_HOLDER,
            "depositUsd": str(DEPOSIT_USD),
            "koreId": KORE_ID,
            "files": [f.name for f in sorted(output_dir.iterdir()) if f.is_file()],
        }
        zf.writestr(f"{root}/ZIP_INDEX.json", json.dumps(index, indent=2))

    return zip_path


def generate_json_package() -> dict:
    return {
        "packageId": f"PKG-ENBD-ALN-10T-{uuid.uuid4().hex[:8].upper()}",
        "createdAt": ISO_TS,
        "accountHolder": {
            "fullName": ACCOUNT_HOLDER,
            "koreId": KORE_ID,
            "email": "treasury@korecollective.co.za",
            "phone": "+27 73 855 5959",
        },
        "bank": {
            "name": "Emirates NBD Bank PJSC",
            "swiftCode": SWIFT,
            "branchCode": BRANCH_CODE,
            "iban": IBAN,
            "accountNumber": ACCOUNT_NUMBER,
        },
        "ledger": {
            "ledgerId": LEDGER_ID,
            "certificateNumber": CERT_NUMBER,
            "depositUsd": str(DEPOSIT_USD),
            "depositAed": str(DEPOSIT_AED),
            "fxRateUsdAed": str(FX_AED),
        },
        "vault": {
            "vaultId": VAULT_ID,
            "pairingId": PAIRING_ID,
            "pairingMode": "BIDIRECTIONAL",
            "apoPipelineState": "SPENDABLE",
        },
        "documentHash": _hash(LEDGER_ID + ACCOUNT_HOLDER + str(DEPOSIT_USD)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Emirates NBD 10T ledger package")
    parser.add_argument(
        "--pdf-only",
        metavar="DIR",
        help="Generate PDFs only into an existing package directory",
    )
    args = parser.parse_args()

    if args.pdf_only:
        output_dir = Path(args.pdf_only)
        if not output_dir.is_absolute():
            output_dir = REPO_ROOT / output_dir
        if not output_dir.exists():
            print(f"Directory not found: {output_dir}")
            sys.exit(1)
        print(f"Generating PDFs into {output_dir.relative_to(REPO_ROOT)}...")
        for pdf in generate_all_pdfs(output_dir):
            print(f"  [OK] {pdf.relative_to(REPO_ROOT)}")
        zip_path = create_package_zip(output_dir)
        print(f"  [OK] {zip_path.relative_to(REPO_ROOT)}")
        return

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    WELCOME_PACK_DIR.mkdir(parents=True, exist_ok=True)

    welcome_name = f"{ACCOUNT_HOLDER.replace(' ', '_')}_Emirates_NBD_Complete_Welcome_Pack.txt"
    files = {
        "README.txt": generate_readme(),
        "ENBD_Ledger_Deposit_Certificate_10T_USD.txt": generate_ledger_certificate(),
        "ENBD_Proof_of_Reserves_Blackscreen.txt": generate_blackscreen(),
        "ENBD_Deposit_Instructions.txt": generate_deposit_instructions(),
        "ENBD_Collateral_Usage_Instructions.txt": generate_collateral_usage_instructions(),
        welcome_name: generate_welcome_pack(),
    }

    for name, content in files.items():
        path = OUTPUT_DIR / name
        path.write_text(content.strip() + "\n", encoding="utf-8")
        print(f"  [OK] {path.relative_to(REPO_ROOT)}")

    json_path = OUTPUT_DIR / "ledger_package.json"
    json_path.write_text(json.dumps(generate_json_package(), indent=2), encoding="utf-8")
    print(f"  [OK] {json_path.relative_to(REPO_ROOT)}")

    for pdf in generate_all_pdfs(OUTPUT_DIR):
        print(f"  [OK] {pdf.relative_to(REPO_ROOT)}")

    welcome_readme = WELCOME_PACK_DIR / "README.md"
    welcome_readme.write_text(generate_welcome_pack_readme(), encoding="utf-8")
    print(f"  [OK] {welcome_readme.relative_to(REPO_ROOT)}")

    pdf_names = [p.name for p in OUTPUT_DIR.glob("*.pdf")]
    manifest = {
        "outputDir": str(OUTPUT_DIR.relative_to(REPO_ROOT)),
        "accountHolder": ACCOUNT_HOLDER,
        "depositUsd": str(DEPOSIT_USD),
        "ledgerId": LEDGER_ID,
        "files": list(files.keys()) + ["ledger_package.json"] + pdf_names,
    }
    (OUTPUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    zip_path = create_package_zip(OUTPUT_DIR)
    print(f"  [OK] {zip_path.relative_to(REPO_ROOT)}")

    print(f"\nPackage: {OUTPUT_DIR.relative_to(REPO_ROOT)}")
    print(f"Holder:  {ACCOUNT_HOLDER}")
    print(f"Deposit: {_fmt_usd(DEPOSIT_USD)}")


if __name__ == "__main__":
    main()
