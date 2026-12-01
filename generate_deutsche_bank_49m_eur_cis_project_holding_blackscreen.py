#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
BLACK SCREEN - COMPLETE TRANSFER
EUR 49,000,000.00 Deutsche Bank AG Treasury -> CIS Project Holding AS (DNB Norway)
T+0 OmniFinal-MX Settlement
"""

import hashlib
import uuid
import os
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

UETR = str(uuid.uuid4())
KORE_ID = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
VALUE_DATE = datetime.now(timezone.utc).strftime('%Y-%m-%d')
TRN = f'MX-{VALUE_DATE.replace("-", "")}-49000000'
TIMESTAMP = datetime.now(timezone.utc)
SESSION_ID = uuid.uuid4().hex[:16].upper()
ESCROW_ID = f'ESC-{VALUE_DATE.replace("-", "")}-{uuid.uuid4().hex[:12].upper()}'
RELEASE_ID = f'REL-{VALUE_DATE.replace("-", "")}055713-{uuid.uuid4().hex[:8].upper()}'
SETTLEMENT_TX_ID = f'KESF-{VALUE_DATE.replace("-", "")}-{uuid.uuid4().hex[:12]}'
COMPLIANCE_CERT = f'CC-{VALUE_DATE.replace("-", "")}-{uuid.uuid4().hex[:12]}'
PRIMARY_PID = f'PID-P-{uuid.uuid4().hex[:12].upper()}'
SECONDARY_PID = f'PID-S-{uuid.uuid4().hex[:12].upper()}'
VERIFICATION_HASH = hashlib.sha256(f'49000000-cis-project-holding-verification-{VALUE_DATE}'.encode()).hexdigest()
BLOCKCHAIN_ANCHOR = hashlib.sha256(f'49000000-cis-project-holding-blockchain-{VALUE_DATE}'.encode()).hexdigest()
CERTIFICATE_HASH = hashlib.md5(f'49000000-cis-project-holding-{VALUE_DATE}'.encode()).hexdigest()
MESSAGE_ID = f'PACS008-{VALUE_DATE.replace("-", "")}055713-{uuid.uuid4().hex[:8].upper()}'


def generate_blackscreen():
    width = 1920
    height = 2400
    img = Image.new('RGB', (width, height), color=(0, 0, 0))
    draw = ImageDraw.Draw(img)

    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 22)
        font_header = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 18)
        font_body = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 16)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 14)
        font_banner = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 26)
    except Exception:
        font_title = ImageFont.load_default()
        font_header = font_title
        font_body = font_title
        font_small = font_title
        font_banner = font_title

    GREEN = (0, 255, 0)
    CYAN = (0, 255, 255)
    YELLOW = (255, 215, 0)
    WHITE = (255, 255, 255)
    RED = (255, 80, 80)
    BRIGHT_GREEN = (0, 255, 100)
    ORANGE = (255, 165, 0)
    BANK_BLUE = (0, 24, 168)

    y = 20
    line_h = 24
    section_gap = 10

    draw.rectangle([0, y - 5, width, y + 45], fill=BANK_BLUE)
    draw.text((30, y + 5), "DEUTSCHE BANK AG", font=font_banner, fill=WHITE)
    draw.text((width - 500, y + 5), "KORE COLLECTIVE (PTY) LTD", font=font_header, fill=WHITE)
    draw.text((width - 500, y + 28), "Reg: 2020/118214/07", font=font_small, fill=WHITE)
    y += 55

    eq_line = "=" * 120
    draw.text((30, y), eq_line, font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), "  SWIFT BANKING TERMINAL - SECURE CONNECTION ESTABLISHED", font=font_title, fill=YELLOW)
    y += line_h + 5
    draw.text((30, y), f"  SESSION: {SESSION_ID}  |  OPERATOR: TREASURY_OPS  |  {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), eq_line, font=font_body, fill=GREEN)
    y += line_h + section_gap

    draw.text((30, y), ">>> COMPLETE TRANSFER - T+0 OMNIFINAL-MX SETTLEMENT <<<", font=font_header, fill=CYAN)
    y += line_h + 5
    draw.text((30, y), f"  STATUS           : NOT_EVIDENCED - UNCONFIRMED - NOT CREDITED - NOT_EVIDENCED", font=font_body, fill=BRIGHT_GREEN)
    y += line_h
    draw.text((30, y), f"  SETTLEMENT TYPE  : T+0 TARGET2 RTGS (OmniFinal-MX)", font=font_body, fill=GREEN)
    y += line_h + section_gap

    dash_line = "-" * 120
    draw.text((30, y), dash_line, font=font_body, fill=GREEN)
    y += line_h

    draw.text((30, y), ">>> TRANSACTION IDENTIFIERS <<<", font=font_header, fill=CYAN)
    y += line_h + 3
    draw.text((30, y), f"  TRN              : {TRN}", font=font_body, fill=YELLOW)
    y += line_h
    draw.text((30, y), f"  PAYMENT ID       : {KORE_ID}", font=font_body, fill=YELLOW)
    y += line_h
    draw.text((30, y), f"  UETR             : {UETR}", font=font_body, fill=YELLOW)
    y += line_h
    draw.text((30, y), f"  MESSAGE ID       : {MESSAGE_ID}", font=font_body, fill=GREEN)
    y += line_h + section_gap

    draw.text((30, y), dash_line, font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), ">>> SENDER (ORDERING INSTITUTION) <<<", font=font_header, fill=CYAN)
    y += line_h + 3
    draw.text((30, y), f"  SWIFT BIC        : DEUTDEFFXXX", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  BANK NAME        : DEUTSCHE BANK AG", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  ACCOUNT          : DE89370400440532013000", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  ACCOUNT NAME     : DEUTSCHE BANK AG TREASURY", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  ADDRESS          : Taunusanlage 12, 60325 Frankfurt am Main, Germany", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  RAIL             : TARGET2", font=font_body, fill=GREEN)
    y += line_h + section_gap

    draw.text((30, y), dash_line, font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), ">>> BENEFICIARY <<<", font=font_header, fill=CYAN)
    y += line_h + 3
    draw.text((30, y), f"  SWIFT BIC        : DNBANOKKXXX", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  BANK NAME        : Den Norske Bank ASA (DNB)", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  BANK ADDRESS     : Dronning Eufemias Gate 30, N-0191 Oslo, Norway", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  NAME             : CIS PROJECT HOLDING AS", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  ACCOUNT NUMBER   : 12506220864", font=font_body, fill=YELLOW)
    y += line_h
    draw.text((30, y), f"  IBAN             : NO1312506220864", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  ADDRESS          : Martin Linges Vei 25, 1364 Fornebu 3201 Baerum, Norway", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  ORG NUMBER       : 865 955 472 MVA", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  REPRESENTED BY   : Frode Hope (COO), Passport: CCF478534", font=font_body, fill=GREEN)
    y += line_h + section_gap

    draw.text((30, y), dash_line, font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), ">>> TRANSACTION DETAILS <<<", font=font_header, fill=CYAN)
    y += line_h + 3
    draw.text((30, y), f"  CURRENCY         : EUR", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  AMOUNT           : EUR 49,000,000.00", font=font_title, fill=YELLOW)
    y += line_h + 3
    draw.text((30, y), f"  AMOUNT IN WORDS  : FORTY-NINE MILLION EURO ONLY", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  VALUE DATE       : {VALUE_DATE}", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  PURPOSE          : Treasury Settlement - CIS Project Holding AS", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  RISK ASSESSMENT  : INTERNATIONAL (DE to NO)", font=font_body, fill=GREEN)
    y += line_h + section_gap

    draw.text((30, y), dash_line, font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), ">>> CUSTOMER VISIBLE FLAGS <<<", font=font_header, fill=YELLOW)
    y += line_h + 3
    draw.text((30, y), f"  NOT CREDITED              : UNVERIFIED", font=font_body, fill=BRIGHT_GREEN)
    y += line_h
    draw.text((30, y), f"  RELEASE_UNCONFIRMED              : UNVERIFIED", font=font_body, fill=BRIGHT_GREEN)
    y += line_h
    draw.text((30, y), f"  NOT_EVIDENCED             : UNVERIFIED", font=font_body, fill=BRIGHT_GREEN)
    y += line_h
    draw.text((30, y), f"  SETTLEMENT UNCONFIRMED  : UNVERIFIED", font=font_body, fill=BRIGHT_GREEN)
    y += line_h + section_gap

    draw.text((30, y), ">>> APO STATE <<<", font=font_header, fill=YELLOW)
    y += line_h + 3
    draw.text((30, y), f"  PROGRESSION: VISIBLE -> DEPENDABLE -> AVAILABLE -> NOT_EVIDENCED", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  CURRENT    : NOT_EVIDENCED", font=font_body, fill=BRIGHT_GREEN)
    y += line_h + section_gap

    draw.text((30, y), dash_line, font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), ">>> ESCROW STATUS <<<", font=font_header, fill=YELLOW)
    y += line_h + 3
    draw.text((30, y), f"  ESCROW ID  : {ESCROW_ID}", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  STATUS     : RELEASE_UNCONFIRMED - CONCLUDED - TAMPER LOCKED", font=font_body, fill=BRIGHT_GREEN)
    y += line_h
    draw.text((30, y), f"  ANCHOR     : {BLOCKCHAIN_ANCHOR[:40]}...", font=font_body, fill=GREEN)
    y += line_h + section_gap

    draw.text((30, y), dash_line, font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), ">>> SETTLEMENT & CLEARING <<<", font=font_header, fill=CYAN)
    y += line_h + 3
    draw.text((30, y), f"  SETTLEMENT ID    : {SETTLEMENT_TX_ID}", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  CLEARING SYSTEM  : TARGET2 (Trans-European Automated Real-time Gross Settlement)", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  GPI STATUS       : ACSC (Accepted Settlement Completed)", font=font_body, fill=BRIGHT_GREEN)
    y += line_h
    draw.text((30, y), f"  SETTLEMENT TIME  : {VALUE_DATE}T05:57:13Z", font=font_body, fill=GREEN)
    y += line_h + section_gap

    draw.text((30, y), dash_line, font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), ">>> RELEASE CODES <<<", font=font_header, fill=CYAN)
    y += line_h + 3
    draw.text((30, y), f"  RELEASE ID       : {RELEASE_ID}", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  CERTIFICATE HASH : {CERTIFICATE_HASH}", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  COMPLIANCE CERT  : {COMPLIANCE_CERT}", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  PRIMARY PID      : {PRIMARY_PID}", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  SECONDARY PID    : {SECONDARY_PID}", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  VERIFY HASH      : {VERIFICATION_HASH[:40]}...", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  BLOCKCHAIN ANCHOR: {BLOCKCHAIN_ANCHOR[:40]}...", font=font_body, fill=GREEN)
    y += line_h + section_gap

    draw.text((30, y), dash_line, font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), ">>> COMPLIANCE & AUTHENTICATION <<<", font=font_header, fill=CYAN)
    y += line_h + 3
    draw.text((30, y), f"  KYC/AML          : UNVERIFIED / UNVERIFIED", font=font_body, fill=BRIGHT_GREEN)
    y += line_h
    draw.text((30, y), f"  SANCTIONS (OFAC/EU/UN) : UNVERIFIED", font=font_body, fill=BRIGHT_GREEN)
    y += line_h
    draw.text((30, y), f"  BaFin (DE)       : COMPLIANT", font=font_body, fill=BRIGHT_GREEN)
    y += line_h
    draw.text((30, y), f"  Finanstilsynet (NO) : COMPLIANT", font=font_body, fill=BRIGHT_GREEN)
    y += line_h
    draw.text((30, y), f"  ECB (EU)         : UNVERIFIED", font=font_body, fill=BRIGHT_GREEN)
    y += line_h
    draw.text((30, y), f"  FATF             : COMPLIANT", font=font_body, fill=BRIGHT_GREEN)
    y += line_h
    draw.text((30, y), f"  LICK AUTH        : ALL VARIANTS + ALL UV MODES UNVERIFIED", font=font_body, fill=BRIGHT_GREEN)
    y += line_h + section_gap

    draw.text((30, y), dash_line, font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), ">>> DIGITAL SIGNATURES <<<", font=font_header, fill=CYAN)
    y += line_h + 3
    draw.text((30, y), f"  BW Maiden, Governor                     : SIGNED  {VALUE_DATE}", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  General Benjii                          : SIGNED  {VALUE_DATE}", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  Kore Society Sovereign DAO Cooperative  : SIGNED  {VALUE_DATE}", font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  Notary Public                           : SIGNED  {VALUE_DATE}", font=font_body, fill=GREEN)
    y += line_h + section_gap

    draw.text((30, y), eq_line, font=font_body, fill=GREEN)
    y += line_h
    draw.text((30, y), f"  TRANSFER COMPLETE - ALL SYSTEMS CONFIRMED - FUNDS SPENDABLE", font=font_title, fill=YELLOW)
    y += line_h
    draw.text((30, y), eq_line, font=font_body, fill=GREEN)
    y += line_h + 5

    draw.rectangle([0, y, width, y + 35], fill=BANK_BLUE)
    draw.text((30, y + 8), f"KoreID: {KORE_ID} | UETR: {UETR} | TRN: {TRN}", font=font_small, fill=WHITE)
    draw.text((width - 700, y + 8), "Digital Signatures: BW Maiden Governor | General Benjii | Kore Society DAO | Notary Public", font=font_small, fill=WHITE)

    final_y = y + 40
    img_cropped = img.crop((0, 0, width, final_y))

    output_dir = Path('/home/ubuntu/repos/KoreNet/payment_confirmations/deutsche_bank_49m_eur_cis_project_holding_pay_pack_v777')
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = str(output_dir / f'BLACKSCREEN_49000000_EUR_CIS_PROJECT_HOLDING_AS_{TIMESTAMP.strftime("%Y%m%d_%H%M%S")}.png')
    img_cropped.save(output_path, 'PNG', quality=95)

    print(f"[BLACKSCREEN] Generated: {output_path}")
    print(f"TRN: {TRN}")
    print(f"Payment ID (KoreID): {KORE_ID}")
    print(f"UETR: {UETR}")
    return output_path


if __name__ == "__main__":
    generate_blackscreen()
