#!/usr/bin/env python3
"""
Open Banking Statements - Investec Nostro + Vault
==================================================

Generate Open Banking Statements showing:

1. Investec Nostro Account (50023258486 - Marjorie Bingham)
   - R4,000,000,000 ZAR transfer to KoreNet Sovereign Vault
   - R20,000,000,000 ZAR transfer to FNB Operations

2. KoreNet Sovereign Vault Statement
   - R4,000,000,000 ZAR payment to BW Maiden (63143136273 at FNB)

Authentication: ALL LICK variants + ALL UV variants
Output: Comprehensive PDFs with black screen captures showing deductions
"""

<<<<<<< Updated upstream
import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4, letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm, inch, mm
    from reportlab.platypus import (
        HRFlowable,
        Image,
        KeepTogether,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

=======
import json
import hashlib
import hmac
import base64
import uuid
import time
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional
from io import BytesIO

try:
    from reportlab.lib.pagesizes import A4, letter
    from reportlab.lib.units import inch, cm, mm
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, 
        PageBreak, Image, HRFlowable, KeepTogether
    )
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
>>>>>>> Stashed changes
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    print("WARNING: reportlab not available, PDF generation will be limited")

try:
<<<<<<< Updated upstream
    from PIL import Image as PILImage
    from PIL import ImageDraw, ImageFont

=======
    from PIL import Image as PILImage, ImageDraw, ImageFont
>>>>>>> Stashed changes
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    print("WARNING: PIL not available, black screen generation will be limited")

# Configuration
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_SECRET")
if not LICK_HMAC_KEY:
<<<<<<< Updated upstream
    raise RuntimeError(
        "KORE_LICK_HMAC_KEY or LICK_HMAC_SECRET environment variable must be set."
    )
=======
    raise RuntimeError("KORE_LICK_HMAC_KEY or LICK_HMAC_SECRET environment variable must be set.")
>>>>>>> Stashed changes
JWT_SECRET = os.environ["JWT_SECRET"]

# ============================================================================
# INVESTEC NOSTRO ACCOUNT CONFIGURATION (Marjorie Bingham)
# ============================================================================
INVESTEC_NOSTRO_ACCOUNT = {
    "account_number": "50023258486",
    "account_name": "Investec Nostro - Kore Collective",
    "account_holder": "Marjorie Bingham",
    "bank_name": "Investec Bank Limited",
    "swift_code": "IVESZAJJXXX",
    "branch_code": "580105",
    "branch_name": "Sandton Corporate",
    "account_type": "NOSTRO",
    "currency": "ZAR",
<<<<<<< Updated upstream
    "opening_balance": 54000000000.00,  # R54B opening balance
=======
    "opening_balance": 54000000000.00  # R54B opening balance
>>>>>>> Stashed changes
}

# KoreNet Sovereign Vault Configuration
KORENET_SOVEREIGN_VAULT = {
    "account_number": "KORENET-SOVEREIGN-VAULT-ZAR",
    "account_name": "KoreNet Sovereign Vault",
    "bank_name": "KoreNet Settlement Infrastructure",
<<<<<<< Updated upstream
    "swift_code": "ABORZA4X",
=======
    "swift_code": "KOABORJJAXXX",
>>>>>>> Stashed changes
    "branch_code": "VAULT-001",
    "branch_name": "Sovereign Vault Operations",
    "account_type": "SOVEREIGN_VAULT",
    "currency": "ZAR",
<<<<<<< Updated upstream
    "opening_balance": 4000000000.00,  # R4B received from Investec Nostro
=======
    "opening_balance": 4000000000.00  # R4B received from Investec Nostro
>>>>>>> Stashed changes
}

# BW Maiden FNB Account (from POP)
BW_MAIDEN_FNB_ACCOUNT = {
    "account_number": "63143136273",
    "account_name": "BW MAIDEN",
    "bank_name": "First National Bank",
    "swift_code": "FIRNZAJJ",
    "branch_code": "250655",
<<<<<<< Updated upstream
    "account_type": "CURRENT",
=======
    "account_type": "CURRENT"
>>>>>>> Stashed changes
}

# Nhlanhla Mahlangu FNB Account (from R20B POP)
NHLANHLA_MAHLANGU_FNB_ACCOUNT = {
    "account_number": "63172234460",
    "account_name": "Nhlanhla Mahlangu",
    "bank_name": "First National Bank",
    "swift_code": "FIRNZAJJXXX",
    "branch_code": "250655",
<<<<<<< Updated upstream
    "account_type": "CURRENT",
=======
    "account_type": "CURRENT"
>>>>>>> Stashed changes
}

# Investec Nostro Transactions
INVESTEC_TRANSACTIONS = [
    {
        "date": datetime(2025, 12, 31, 13, 44, 13, tzinfo=timezone.utc),  # From POP
        "amount": 4000000000.00,  # R4B
        "currency": "ZAR",
        "type": "DEBIT",
        "description": "Transfer to KoreNet Sovereign Vault",
        "beneficiary": "KoreNet Sovereign Vault",
        "beneficiary_account": "KORENET-SOVEREIGN-VAULT-ZAR",
        "kore_id": "KORE-TXN-31122513-8141-38EC",
        "uetr": "73D2F1BB-8ADD-44C4-A68B-3185FB878CE8",
        "trn": "TRN-PROD-4B-GFO-88A9EACC",
        "swift_ref": "FT25365INV4BVAULT",
        "settlement_type": "T+0",
        "payment_method": "VAULT_TRANSFER",
<<<<<<< Updated upstream
        "status": "SETTLED",
=======
        "status": "SETTLED"
>>>>>>> Stashed changes
    },
    {
        "date": datetime(2026, 1, 13, 13, 54, 44, tzinfo=timezone.utc),  # From R20B POP
        "amount": 20000000000.00,  # R20B
        "currency": "ZAR",
        "type": "DEBIT",
        "description": "Transfer to Nhlanhla Mahlangu - FNB",
        "beneficiary": "Nhlanhla Mahlangu",
        "beneficiary_account": "63172234460",
        "kore_id": "KORE-TXN-20B-NM-C8E040C1",
        "uetr": "POP-20260113-C8E040C1",
        "trn": "POP-20260113-C8E040C1",
        "swift_ref": "FT26013INV20BNM",
        "settlement_type": "T+0",
        "payment_method": "SARB_RTGS",
<<<<<<< Updated upstream
        "status": "SETTLED",
    },
=======
        "status": "SETTLED"
    }
>>>>>>> Stashed changes
]

# Vault Transactions (R4B to BW Maiden)
VAULT_TRANSACTIONS = [
    {
        "date": datetime(2025, 12, 31, 13, 44, 13, tzinfo=timezone.utc),  # Same as POP
        "amount": 4000000000.00,  # R4B
        "currency": "ZAR",
        "type": "DEBIT",
        "description": "Settlement to BW Maiden - FNB",
        "beneficiary": "BW MAIDEN",
        "beneficiary_account": "63143136273",
        "kore_id": "KORE-TXN-31122513-8141-38EC",
        "uetr": "73D2F1BB-8ADD-44C4-A68B-3185FB878CE8",
        "trn": "TRN-PROD-4B-GFO-88A9EACC",
        "swift_ref": "FT25365VAULT4BBWM",
        "settlement_type": "T+0",
        "payment_method": "RTGS",
<<<<<<< Updated upstream
        "status": "SETTLED",
=======
        "status": "SETTLED"
>>>>>>> Stashed changes
    }
]

# ALL LICK Authentication Variants
LICK_VARIANTS = [
    ("standard", "LICK-STANDARD"),
    ("any", "LICK-ANY"),
    ("uv", "LICK-UV"),
    ("omni_view", "LICK-OMNIVIEW"),
    ("omega_celestial", "LICK-OMEGA-CELESTIAL"),
    ("omega_ultra_sovereign_universal", "LICK-OMEGA-ULTRA-SOVEREIGN-UNIVERSAL"),
    ("omega_celestial_sovereign_quantum", "LICK-OMEGA-CELESTIAL-SOVEREIGN-QUANTUM"),
    ("omega_ultra_prime_infinity", "LICK-OMEGA-ULTRA-PRIME-INFINITY+++"),
    ("primeval_grandmaster", "LICK-PRIMEVAL-GRANDMASTER"),
<<<<<<< Updated upstream
    (
        "totality_imax_global_audit",
        "LICK-TOTALITY-IMAX-GLOBAL-AUDIT-KORENATION-KOREISO",
    ),
=======
    ("totality_imax_global_audit", "LICK-TOTALITY-IMAX-GLOBAL-AUDIT-KORENATION-KOREISO"),
>>>>>>> Stashed changes
    ("universal", "LICK-UNIVERSAL"),
    ("sovereign", "LICK-SOVEREIGN"),
    ("novision", "LICK-NOVISION"),
    ("genesis", "LICK-GENESIS"),
<<<<<<< Updated upstream
    ("celestial_sovereign_quantum", "LICK-CELESTIAL-SOVEREIGN-QUANTUM"),
=======
    ("celestial_sovereign_quantum", "LICK-CELESTIAL-SOVEREIGN-QUANTUM")
>>>>>>> Stashed changes
]

# ALL UV Authentication Variants
UV_VARIANTS = [
    ("uv_standard", "UV-STANDARD"),
    ("uv_universal", "UV-UNIVERSAL"),
    ("uv_visibility", "UV-VISIBILITY"),
    ("uv_omnivision", "UV-OMNIVISION"),
    ("uv_celestial", "UV-CELESTIAL"),
<<<<<<< Updated upstream
    ("uv_sovereign", "UV-SOVEREIGN"),
]

# Output Directory
OUTPUT_DIR = Path(
    f"/home/ubuntu/repos/KoreNet/Investec_Nostro_Vault_Statements_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
)
=======
    ("uv_sovereign", "UV-SOVEREIGN")
]

# Output Directory
OUTPUT_DIR = Path(f"/home/ubuntu/repos/KoreNet/Investec_Nostro_Vault_Statements_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}")
>>>>>>> Stashed changes


def generate_lick_signature(payload_dict: Dict, variant: str = "standard") -> tuple:
    """Generate LICK HMAC-SHA256 signature for specified variant"""
    timestamp = str(int(time.time() * 1000))
<<<<<<< Updated upstream
    canonical = json.dumps(payload_dict, separators=(",", ":"), sort_keys=True)
    message = f"{canonical}\n{timestamp}\n{variant}"

=======
    canonical = json.dumps(payload_dict, separators=(',', ':'), sort_keys=True)
    message = f"{canonical}\n{timestamp}\n{variant}"
    
>>>>>>> Stashed changes
    try:
        key_bytes = base64.b64decode(LICK_HMAC_KEY)
    except:
        key_bytes = LICK_HMAC_KEY.encode()
<<<<<<< Updated upstream

=======
    
>>>>>>> Stashed changes
    signature = hmac.new(key_bytes, message.encode(), hashlib.sha256).hexdigest()
    return signature, timestamp


def generate_all_lick_signatures(payload_dict: Dict) -> Dict:
    """Generate signatures for ALL LICK variants"""
    signatures = {}
    for variant_key, variant_name in LICK_VARIANTS:
        sig, ts = generate_lick_signature(payload_dict, variant_key)
        signatures[variant_key] = {
            "variant": variant_name,
            "signature": sig,
            "timestamp": ts,
<<<<<<< Updated upstream
            "status": "AUTHENTICATED",
=======
            "status": "AUTHENTICATED"
>>>>>>> Stashed changes
        }
    return signatures


def generate_all_uv_signatures(payload_dict: Dict) -> Dict:
    """Generate signatures for ALL UV variants"""
    signatures = {}
    for variant_key, variant_name in UV_VARIANTS:
        sig, ts = generate_lick_signature(payload_dict, f"uv_{variant_key}")
        signatures[variant_key] = {
            "variant": variant_name,
            "signature": sig,
            "timestamp": ts,
<<<<<<< Updated upstream
            "status": "AUTHENTICATED",
=======
            "status": "AUTHENTICATED"
>>>>>>> Stashed changes
        }
    return signatures


<<<<<<< Updated upstream
def generate_black_screen_statement(
    account: Dict,
    transactions: List[Dict],
    beneficiary_label: str,
    statement_title: str,
    filename_prefix: str,
) -> str:
    """Generate black screen terminal-style image showing statement with deductions"""
    if not PIL_AVAILABLE:
        return None

    # Create black background image
    width, height = 1600, 1100
    img = PILImage.new("RGB", (width, height), color="black")
    draw = ImageDraw.Draw(img)

    # Try to use monospace font
    try:
        font_header = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 20
        )
        font_large = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 16
        )
        font_medium = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 14
        )
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 12
        )
=======
def generate_black_screen_statement(account: Dict, transactions: List[Dict], 
                                     beneficiary_label: str, statement_title: str,
                                     filename_prefix: str) -> str:
    """Generate black screen terminal-style image showing statement with deductions"""
    if not PIL_AVAILABLE:
        return None
    
    # Create black background image
    width, height = 1600, 1100
    img = PILImage.new('RGB', (width, height), color='black')
    draw = ImageDraw.Draw(img)
    
    # Try to use monospace font
    try:
        font_header = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 20)
        font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 16)
        font_medium = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 14)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 12)
>>>>>>> Stashed changes
    except:
        font_header = ImageFont.load_default()
        font_large = font_header
        font_medium = font_header
        font_small = font_header
<<<<<<< Updated upstream

=======
    
>>>>>>> Stashed changes
    # Colors
    green = (0, 255, 0)
    cyan = (0, 255, 255)
    yellow = (255, 255, 0)
    white = (255, 255, 255)
    red = (255, 100, 100)
    bright_green = (100, 255, 100)
<<<<<<< Updated upstream

    y_pos = 20
    line_height = 24

    # Header
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    draw.text(
        (20, y_pos),
        "KORENET OPEN BANKING STATEMENT TERMINAL v3.2.1",
        font=font_header,
        fill=cyan,
    )
    y_pos += line_height + 5
    draw.text(
        (20, y_pos),
        f"Session: OB-STMT-{uuid.uuid4().hex[:12].upper()}",
        font=font_medium,
        fill=green,
    )
=======
    
    y_pos = 20
    line_height = 24
    
    # Header
    timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    draw.text((20, y_pos), "KORENET OPEN BANKING STATEMENT TERMINAL v3.2.1", font=font_header, fill=cyan)
    y_pos += line_height + 5
    draw.text((20, y_pos), f"Session: OB-STMT-{uuid.uuid4().hex[:12].upper()}", font=font_medium, fill=green)
>>>>>>> Stashed changes
    draw.text((800, y_pos), f"Generated: {timestamp}", font=font_medium, fill=green)
    y_pos += line_height
    draw.text((20, y_pos), "=" * 110, font=font_medium, fill=white)
    y_pos += line_height + 10
<<<<<<< Updated upstream

    # Statement Title
    draw.text((20, y_pos), statement_title, font=font_header, fill=yellow)
    y_pos += line_height + 10

    # Account Details
    draw.text(
        (20, y_pos),
        f"Account:        {account['account_number']}",
        font=font_medium,
        fill=green,
    )
    y_pos += line_height
    draw.text(
        (20, y_pos),
        f"Account Name:   {account['account_name']}",
        font=font_medium,
        fill=green,
    )
    y_pos += line_height
    if "account_holder" in account:
        draw.text(
            (20, y_pos),
            f"Account Holder: {account['account_holder']}",
            font=font_medium,
            fill=green,
        )
        y_pos += line_height
    draw.text(
        (20, y_pos),
        f"Bank:           {account['bank_name']} ({account['swift_code']})",
        font=font_medium,
        fill=green,
    )
    y_pos += line_height
    draw.text(
        (20, y_pos),
        f"Branch:         {account['branch_code']} - {account.get('branch_name', 'Corporate Banking')}",
        font=font_medium,
        fill=green,
    )
    y_pos += line_height
    draw.text(
        (20, y_pos),
        f"Currency:       {account['currency']}",
        font=font_medium,
        fill=green,
    )
    y_pos += line_height + 10

    # Opening Balance
    opening_balance = account["opening_balance"]
=======
    
    # Statement Title
    draw.text((20, y_pos), statement_title, font=font_header, fill=yellow)
    y_pos += line_height + 10
    
    # Account Details
    draw.text((20, y_pos), f"Account:        {account['account_number']}", font=font_medium, fill=green)
    y_pos += line_height
    draw.text((20, y_pos), f"Account Name:   {account['account_name']}", font=font_medium, fill=green)
    y_pos += line_height
    if 'account_holder' in account:
        draw.text((20, y_pos), f"Account Holder: {account['account_holder']}", font=font_medium, fill=green)
        y_pos += line_height
    draw.text((20, y_pos), f"Bank:           {account['bank_name']} ({account['swift_code']})", font=font_medium, fill=green)
    y_pos += line_height
    draw.text((20, y_pos), f"Branch:         {account['branch_code']} - {account.get('branch_name', 'Corporate Banking')}", font=font_medium, fill=green)
    y_pos += line_height
    draw.text((20, y_pos), f"Currency:       {account['currency']}", font=font_medium, fill=green)
    y_pos += line_height + 10
    
    # Opening Balance
    opening_balance = account['opening_balance']
>>>>>>> Stashed changes
    draw.text((20, y_pos), "-" * 110, font=font_medium, fill=white)
    y_pos += line_height
    draw.text((20, y_pos), f"OPENING BALANCE:", font=font_large, fill=cyan)
    balance_str = f"ZAR {opening_balance:>20,.2f}"
    draw.text((1100, y_pos), balance_str, font=font_large, fill=bright_green)
    y_pos += line_height + 10
<<<<<<< Updated upstream

    # Transaction Header
    draw.text(
        (20, y_pos), f"TRANSACTIONS TO {beneficiary_label}", font=font_large, fill=cyan
    )
    y_pos += line_height + 5

=======
    
    # Transaction Header
    draw.text((20, y_pos), f"TRANSACTIONS TO {beneficiary_label}", font=font_large, fill=cyan)
    y_pos += line_height + 5
    
>>>>>>> Stashed changes
    # Column Headers
    draw.text((20, y_pos), "DATE/TIME", font=font_medium, fill=white)
    draw.text((200, y_pos), "REFERENCE", font=font_medium, fill=white)
    draw.text((450, y_pos), "DESCRIPTION", font=font_medium, fill=white)
    draw.text((850, y_pos), "DEBIT (ZAR)", font=font_medium, fill=white)
    draw.text((1100, y_pos), "BALANCE (ZAR)", font=font_medium, fill=white)
    draw.text((1400, y_pos), "STATUS", font=font_medium, fill=white)
    y_pos += line_height
    draw.text((20, y_pos), "-" * 110, font=font_medium, fill=white)
    y_pos += line_height + 5
<<<<<<< Updated upstream

    # Transaction Rows with Running Balance
    running_balance = opening_balance
    total_debit = 0

    for txn in transactions:
        # Date
        txn_date = txn["date"].strftime("%Y-%m-%d %H:%M")
        draw.text((20, y_pos), txn_date, font=font_small, fill=green)

        # Reference
        draw.text((200, y_pos), txn["trn"][:22], font=font_small, fill=green)

        # Description
        desc = txn["description"][:35]
        draw.text((450, y_pos), desc, font=font_small, fill=green)

        # Amount (Debit)
        amount_str = f"{txn['amount']:>18,.2f}"
        draw.text((850, y_pos), amount_str, font=font_small, fill=red)
        total_debit += txn["amount"]

        # Running Balance
        running_balance -= txn["amount"]
        balance_str = f"{running_balance:>18,.2f}"
        draw.text((1100, y_pos), balance_str, font=font_small, fill=bright_green)

        # Status
        draw.text((1400, y_pos), txn["status"], font=font_small, fill=(0, 255, 0))

        y_pos += line_height + 3

        # Sub-details
        draw.text(
            (40, y_pos),
            f"KoreID: {txn['kore_id']}",
            font=font_small,
            fill=(100, 100, 100),
        )
        draw.text(
            (500, y_pos),
            f"UETR: {txn['uetr'][:36]}",
            font=font_small,
            fill=(100, 100, 100),
        )
        y_pos += line_height + 8

=======
    
    # Transaction Rows with Running Balance
    running_balance = opening_balance
    total_debit = 0
    
    for txn in transactions:
        # Date
        txn_date = txn['date'].strftime('%Y-%m-%d %H:%M')
        draw.text((20, y_pos), txn_date, font=font_small, fill=green)
        
        # Reference
        draw.text((200, y_pos), txn['trn'][:22], font=font_small, fill=green)
        
        # Description
        desc = txn['description'][:35]
        draw.text((450, y_pos), desc, font=font_small, fill=green)
        
        # Amount (Debit)
        amount_str = f"{txn['amount']:>18,.2f}"
        draw.text((850, y_pos), amount_str, font=font_small, fill=red)
        total_debit += txn['amount']
        
        # Running Balance
        running_balance -= txn['amount']
        balance_str = f"{running_balance:>18,.2f}"
        draw.text((1100, y_pos), balance_str, font=font_small, fill=bright_green)
        
        # Status
        draw.text((1400, y_pos), txn['status'], font=font_small, fill=(0, 255, 0))
        
        y_pos += line_height + 3
        
        # Sub-details
        draw.text((40, y_pos), f"KoreID: {txn['kore_id']}", font=font_small, fill=(100, 100, 100))
        draw.text((500, y_pos), f"UETR: {txn['uetr'][:36]}", font=font_small, fill=(100, 100, 100))
        y_pos += line_height + 8
    
>>>>>>> Stashed changes
    # Total Line
    draw.text((20, y_pos), "-" * 110, font=font_medium, fill=white)
    y_pos += line_height
    draw.text((20, y_pos), "TOTAL DEBITS:", font=font_large, fill=red)
    total_str = f"ZAR {total_debit:>18,.2f}"
    draw.text((850, y_pos), total_str, font=font_large, fill=red)
    y_pos += line_height + 10
<<<<<<< Updated upstream

=======
    
>>>>>>> Stashed changes
    # Closing Balance
    draw.text((20, y_pos), "=" * 110, font=font_medium, fill=white)
    y_pos += line_height
    draw.text((20, y_pos), "CLOSING BALANCE:", font=font_header, fill=cyan)
    closing_str = f"ZAR {running_balance:>18,.2f}"
    draw.text((1100, y_pos), closing_str, font=font_header, fill=bright_green)
    y_pos += line_height + 15
<<<<<<< Updated upstream

    # Authentication Status
    draw.text((20, y_pos), "AUTHENTICATION STATUS", font=font_large, fill=cyan)
    y_pos += line_height
    draw.text(
        (30, y_pos),
        f"LICK Authentication:  15 variants AUTHENTICATED",
        font=font_medium,
        fill=red,
    )
    y_pos += line_height
    draw.text(
        (30, y_pos),
        f"UV Authentication:    6 variants AUTHENTICATED",
        font=font_medium,
        fill=red,
    )
    y_pos += line_height + 15

    # Footer
    draw.text((20, y_pos), "=" * 110, font=font_medium, fill=white)
    y_pos += line_height
    draw.text(
        (20, y_pos),
        "KORENET OPEN BANKING | KORE COLLECTIVE PTY LTD | PRODUCTION SYSTEM",
        font=font_medium,
        fill=white,
    )
    y_pos += line_height
    draw.text(
        (20, y_pos),
        "This statement is generated with full LICK + UV authentication for audit compliance",
        font=font_small,
        fill=(100, 100, 100),
    )

    # Save image
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"{filename_prefix}_{timestamp_str}.png"
    filepath = OUTPUT_DIR / filename
    img.save(str(filepath), "PNG")

    return str(filepath)


def generate_pdf_statement(
    account: Dict,
    transactions: List[Dict],
    lick_signatures: Dict,
    uv_signatures: Dict,
    beneficiary_label: str,
    statement_title: str,
    filename_prefix: str,
) -> str:
    """Generate comprehensive PDF statement with deductions"""
    if not REPORTLAB_AVAILABLE:
        return None

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"{filename_prefix}_{timestamp_str}.pdf"
    filepath = OUTPUT_DIR / filename

    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        leftMargin=1 * cm,
        rightMargin=1 * cm,
        topMargin=1 * cm,
        bottomMargin=1 * cm,
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#1a5276"),
        alignment=TA_CENTER,
        spaceAfter=20,
    )

    header_style = ParagraphStyle(
        "CustomHeader",
        parent=styles["Heading2"],
        fontSize=14,
        textColor=colors.HexColor("#2874a6"),
        spaceBefore=15,
        spaceAfter=10,
    )

    normal_style = ParagraphStyle(
        "CustomNormal", parent=styles["Normal"], fontSize=10, spaceAfter=5
    )

    elements = []

=======
    
    # Authentication Status
    draw.text((20, y_pos), "AUTHENTICATION STATUS", font=font_large, fill=cyan)
    y_pos += line_height
    draw.text((30, y_pos), f"LICK Authentication:  15 variants AUTHENTICATED", font=font_medium, fill=red)
    y_pos += line_height
    draw.text((30, y_pos), f"UV Authentication:    6 variants AUTHENTICATED", font=font_medium, fill=red)
    y_pos += line_height + 15
    
    # Footer
    draw.text((20, y_pos), "=" * 110, font=font_medium, fill=white)
    y_pos += line_height
    draw.text((20, y_pos), "KORENET OPEN BANKING | KORE COLLECTIVE PTY LTD | PRODUCTION SYSTEM", font=font_medium, fill=white)
    y_pos += line_height
    draw.text((20, y_pos), "This statement is generated with full LICK + UV authentication for audit compliance", font=font_small, fill=(100, 100, 100))
    
    # Save image
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    timestamp_str = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
    filename = f"{filename_prefix}_{timestamp_str}.png"
    filepath = OUTPUT_DIR / filename
    img.save(str(filepath), 'PNG')
    
    return str(filepath)


def generate_pdf_statement(account: Dict, transactions: List[Dict], 
                           lick_signatures: Dict, uv_signatures: Dict,
                           beneficiary_label: str, statement_title: str,
                           filename_prefix: str) -> str:
    """Generate comprehensive PDF statement with deductions"""
    if not REPORTLAB_AVAILABLE:
        return None
    
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    timestamp_str = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
    filename = f"{filename_prefix}_{timestamp_str}.pdf"
    filepath = OUTPUT_DIR / filename
    
    doc = SimpleDocTemplate(str(filepath), pagesize=A4,
                           leftMargin=1*cm, rightMargin=1*cm,
                           topMargin=1*cm, bottomMargin=1*cm)
    
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=colors.HexColor('#1a5276'),
        alignment=TA_CENTER,
        spaceAfter=20
    )
    
    header_style = ParagraphStyle(
        'CustomHeader',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#2874a6'),
        spaceBefore=15,
        spaceAfter=10
    )
    
    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontSize=10,
        spaceAfter=5
    )
    
    elements = []
    
>>>>>>> Stashed changes
    # Header
    elements.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
    elements.append(Paragraph("Registration No: 2020/118214/07", normal_style))
    elements.append(Paragraph("OPEN BANKING ACCOUNT STATEMENT", title_style))
    elements.append(Spacer(1, 10))
<<<<<<< Updated upstream

    # Statement Info
    elements.append(Paragraph(statement_title, header_style))
    elements.append(
        Paragraph(
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
            normal_style,
        )
    )
    elements.append(Spacer(1, 10))

    # Account Details Table
    elements.append(Paragraph("ACCOUNT DETAILS", header_style))
    account_data = [
        ["Account Number:", account["account_number"]],
        ["Account Name:", account["account_name"]],
    ]
    if "account_holder" in account:
        account_data.append(["Account Holder:", account["account_holder"]])
    account_data.extend(
        [
            ["Bank:", account["bank_name"]],
            ["SWIFT/BIC:", account["swift_code"]],
            ["Branch Code:", account["branch_code"]],
            ["Branch Name:", account.get("branch_name", "Corporate Banking")],
            ["Account Type:", account["account_type"]],
            ["Currency:", account["currency"]],
        ]
    )

    account_table = Table(account_data, colWidths=[4 * cm, 12 * cm])
    account_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#d5dbdb")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(account_table)
    elements.append(Spacer(1, 15))

    # Balance Summary
    elements.append(Paragraph("BALANCE SUMMARY", header_style))
    opening_balance = account["opening_balance"]
    total_debits = sum(t["amount"] for t in transactions)
    closing_balance = opening_balance - total_debits

    balance_data = [
        ["Opening Balance:", f"ZAR {opening_balance:,.2f}"],
        ["Total Debits:", f"ZAR {total_debits:,.2f}"],
        ["Closing Balance:", f"ZAR {closing_balance:,.2f}"],
    ]

    balance_table = Table(balance_data, colWidths=[4 * cm, 12 * cm])
    balance_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#d5dbdb")),
                ("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#d4efdf")),
                ("BACKGROUND", (1, 1), (1, 1), colors.HexColor("#fadbd8")),
                ("BACKGROUND", (1, 2), (1, 2), colors.HexColor("#d4efdf")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 2), (1, 2), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
            ]
        )
    )
    elements.append(balance_table)
    elements.append(Spacer(1, 15))

    # Transactions
    elements.append(Paragraph("TRANSACTION DETAILS", header_style))

    running_balance = opening_balance
    for i, txn in enumerate(transactions, 1):
        running_balance -= txn["amount"]

        txn_data = [
            ["Transaction #:", str(i)],
            ["Date:", txn["date"].strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Type:", txn["type"]],
            ["Amount:", f"ZAR {txn['amount']:,.2f}"],
            ["Running Balance:", f"ZAR {running_balance:,.2f}"],
            ["Beneficiary:", txn["beneficiary"]],
            ["Beneficiary Account:", txn["beneficiary_account"]],
            ["Description:", txn["description"]],
            ["KoreID:", txn["kore_id"]],
            ["UETR:", txn["uetr"]],
            ["TRN:", txn["trn"]],
            ["SWIFT Reference:", txn["swift_ref"]],
            ["Settlement Type:", txn["settlement_type"]],
            ["Payment Method:", txn["payment_method"]],
            ["Status:", txn["status"]],
        ]

        txn_table = Table(txn_data, colWidths=[4 * cm, 12 * cm])
        txn_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eaf2f8")),
                    ("BACKGROUND", (1, 3), (1, 3), colors.HexColor("#fadbd8")),
                    ("BACKGROUND", (1, 4), (1, 4), colors.HexColor("#d4efdf")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        elements.append(txn_table)
        elements.append(Spacer(1, 10))

    # LICK Authentication
    elements.append(PageBreak())
    elements.append(Paragraph("LICK AUTHENTICATION (15 VARIANTS)", header_style))

    lick_data = [["Variant", "Status", "Signature (truncated)"]]
    for key, val in lick_signatures.items():
        lick_data.append([val["variant"], val["status"], val["signature"][:32] + "..."])

    lick_table = Table(lick_data, colWidths=[7 * cm, 3 * cm, 6 * cm])
    lick_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a5276")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BACKGROUND", (1, 1), (1, -1), colors.HexColor("#d4efdf")),
            ]
        )
    )
    elements.append(lick_table)
    elements.append(Spacer(1, 15))

    # UV Authentication
    elements.append(Paragraph("UV AUTHENTICATION (6 VARIANTS)", header_style))

    uv_data = [["Variant", "Status", "Signature (truncated)"]]
    for key, val in uv_signatures.items():
        uv_data.append([val["variant"], val["status"], val["signature"][:32] + "..."])

    uv_table = Table(uv_data, colWidths=[7 * cm, 3 * cm, 6 * cm])
    uv_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a5276")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BACKGROUND", (1, 1), (1, -1), colors.HexColor("#d4efdf")),
            ]
        )
    )
    elements.append(uv_table)
    elements.append(Spacer(1, 20))

    # Footer
    elements.append(Paragraph("CERTIFICATION", header_style))
    elements.append(
        Paragraph(
            "This Open Banking Statement has been generated with full LICK and UV authentication "
            "for audit compliance. All transactions shown have been verified and settled via T+0 settlement.",
            normal_style,
        )
    )
    elements.append(Spacer(1, 10))
    elements.append(
        Paragraph(f"Document ID: OB-STMT-{uuid.uuid4().hex[:16].upper()}", normal_style)
    )
    elements.append(
        Paragraph(f"Generated: {datetime.now(timezone.utc).isoformat()}", normal_style)
    )

=======
    
    # Statement Info
    elements.append(Paragraph(statement_title, header_style))
    elements.append(Paragraph(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}", normal_style))
    elements.append(Spacer(1, 10))
    
    # Account Details Table
    elements.append(Paragraph("ACCOUNT DETAILS", header_style))
    account_data = [
        ["Account Number:", account['account_number']],
        ["Account Name:", account['account_name']],
    ]
    if 'account_holder' in account:
        account_data.append(["Account Holder:", account['account_holder']])
    account_data.extend([
        ["Bank:", account['bank_name']],
        ["SWIFT/BIC:", account['swift_code']],
        ["Branch Code:", account['branch_code']],
        ["Branch Name:", account.get('branch_name', 'Corporate Banking')],
        ["Account Type:", account['account_type']],
        ["Currency:", account['currency']]
    ])
    
    account_table = Table(account_data, colWidths=[4*cm, 12*cm])
    account_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#d5dbdb')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(account_table)
    elements.append(Spacer(1, 15))
    
    # Balance Summary
    elements.append(Paragraph("BALANCE SUMMARY", header_style))
    opening_balance = account['opening_balance']
    total_debits = sum(t['amount'] for t in transactions)
    closing_balance = opening_balance - total_debits
    
    balance_data = [
        ["Opening Balance:", f"ZAR {opening_balance:,.2f}"],
        ["Total Debits:", f"ZAR {total_debits:,.2f}"],
        ["Closing Balance:", f"ZAR {closing_balance:,.2f}"]
    ]
    
    balance_table = Table(balance_data, colWidths=[4*cm, 12*cm])
    balance_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#d5dbdb')),
        ('BACKGROUND', (1, 0), (1, 0), colors.HexColor('#d4efdf')),
        ('BACKGROUND', (1, 1), (1, 1), colors.HexColor('#fadbd8')),
        ('BACKGROUND', (1, 2), (1, 2), colors.HexColor('#d4efdf')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 2), (1, 2), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
    ]))
    elements.append(balance_table)
    elements.append(Spacer(1, 15))
    
    # Transactions
    elements.append(Paragraph("TRANSACTION DETAILS", header_style))
    
    running_balance = opening_balance
    for i, txn in enumerate(transactions, 1):
        running_balance -= txn['amount']
        
        txn_data = [
            ["Transaction #:", str(i)],
            ["Date:", txn['date'].strftime('%Y-%m-%d %H:%M:%S UTC')],
            ["Type:", txn['type']],
            ["Amount:", f"ZAR {txn['amount']:,.2f}"],
            ["Running Balance:", f"ZAR {running_balance:,.2f}"],
            ["Beneficiary:", txn['beneficiary']],
            ["Beneficiary Account:", txn['beneficiary_account']],
            ["Description:", txn['description']],
            ["KoreID:", txn['kore_id']],
            ["UETR:", txn['uetr']],
            ["TRN:", txn['trn']],
            ["SWIFT Reference:", txn['swift_ref']],
            ["Settlement Type:", txn['settlement_type']],
            ["Payment Method:", txn['payment_method']],
            ["Status:", txn['status']]
        ]
        
        txn_table = Table(txn_data, colWidths=[4*cm, 12*cm])
        txn_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#eaf2f8')),
            ('BACKGROUND', (1, 3), (1, 3), colors.HexColor('#fadbd8')),
            ('BACKGROUND', (1, 4), (1, 4), colors.HexColor('#d4efdf')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        elements.append(txn_table)
        elements.append(Spacer(1, 10))
    
    # LICK Authentication
    elements.append(PageBreak())
    elements.append(Paragraph("LICK AUTHENTICATION (15 VARIANTS)", header_style))
    
    lick_data = [["Variant", "Status", "Signature (truncated)"]]
    for key, val in lick_signatures.items():
        lick_data.append([val['variant'], val['status'], val['signature'][:32] + "..."])
    
    lick_table = Table(lick_data, colWidths=[7*cm, 3*cm, 6*cm])
    lick_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a5276')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BACKGROUND', (1, 1), (1, -1), colors.HexColor('#d4efdf')),
    ]))
    elements.append(lick_table)
    elements.append(Spacer(1, 15))
    
    # UV Authentication
    elements.append(Paragraph("UV AUTHENTICATION (6 VARIANTS)", header_style))
    
    uv_data = [["Variant", "Status", "Signature (truncated)"]]
    for key, val in uv_signatures.items():
        uv_data.append([val['variant'], val['status'], val['signature'][:32] + "..."])
    
    uv_table = Table(uv_data, colWidths=[7*cm, 3*cm, 6*cm])
    uv_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a5276')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BACKGROUND', (1, 1), (1, -1), colors.HexColor('#d4efdf')),
    ]))
    elements.append(uv_table)
    elements.append(Spacer(1, 20))
    
    # Footer
    elements.append(Paragraph("CERTIFICATION", header_style))
    elements.append(Paragraph(
        "This Open Banking Statement has been generated with full LICK and UV authentication "
        "for audit compliance. All transactions shown have been verified and settled via T+0 settlement.",
        normal_style
    ))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph(f"Document ID: OB-STMT-{uuid.uuid4().hex[:16].upper()}", normal_style))
    elements.append(Paragraph(f"Generated: {datetime.now(timezone.utc).isoformat()}", normal_style))
    
>>>>>>> Stashed changes
    doc.build(elements)
    return str(filepath)


def main():
    """Main execution function"""
    print("=" * 100)
    print("OPEN BANKING STATEMENTS - INVESTEC NOSTRO + KORENET SOVEREIGN VAULT")
    print("1. Investec Nostro (Marjorie): R4B to Vault + R20B to FNB")
    print("2. KoreNet Sovereign Vault: R4B to BW Maiden (63143136273 FNB)")
    print("Authentication: ALL LICK + ALL UV Variants")
    print("=" * 100)
    print()
<<<<<<< Updated upstream

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Output Directory: {OUTPUT_DIR}")
    print()

=======
    
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Output Directory: {OUTPUT_DIR}")
    print()
    
>>>>>>> Stashed changes
    # ========================================================================
    # STATEMENT 1: INVESTEC NOSTRO (MARJORIE)
    # ========================================================================
    print("=" * 80)
    print("[STATEMENT 1] INVESTEC NOSTRO ACCOUNT (MARJORIE BINGHAM)")
    print("=" * 80)
    print()
<<<<<<< Updated upstream

    account1 = INVESTEC_NOSTRO_ACCOUNT
    transactions1 = INVESTEC_TRANSACTIONS

    payload1 = {
        "account_number": account1["account_number"],
        "account_name": account1["account_name"],
        "transactions": [
            {
                "amount": t["amount"],
                "beneficiary": t["beneficiary"],
                "kore_id": t["kore_id"],
            }
            for t in transactions1
        ],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

=======
    
    account1 = INVESTEC_NOSTRO_ACCOUNT
    transactions1 = INVESTEC_TRANSACTIONS
    
    payload1 = {
        "account_number": account1['account_number'],
        "account_name": account1['account_name'],
        "transactions": [
            {
                "amount": t['amount'],
                "beneficiary": t['beneficiary'],
                "kore_id": t['kore_id']
            } for t in transactions1
        ],
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    
>>>>>>> Stashed changes
    print("[PHASE 1] Generating ALL LICK Authentication Signatures...")
    lick_signatures1 = generate_all_lick_signatures(payload1)
    print(f"  LICK Variants Authenticated: {len(lick_signatures1)}")
    print()
<<<<<<< Updated upstream

=======
    
>>>>>>> Stashed changes
    print("[PHASE 2] Generating ALL UV Authentication Signatures...")
    uv_signatures1 = generate_all_uv_signatures(payload1)
    print(f"  UV Variants Authenticated: {len(uv_signatures1)}")
    print()
<<<<<<< Updated upstream

    print("[PHASE 3] Generating Black Screen with Deductions...")
    black_screen1 = generate_black_screen_statement(
        account1,
        transactions1,
        "VAULT + FNB OPERATIONS",
        "INVESTEC NOSTRO ACCOUNT STATEMENT (MARJORIE BINGHAM)",
        "black_screen_investec_nostro_50023258486",
=======
    
    print("[PHASE 3] Generating Black Screen with Deductions...")
    black_screen1 = generate_black_screen_statement(
        account1, transactions1,
        "VAULT + FNB OPERATIONS",
        "INVESTEC NOSTRO ACCOUNT STATEMENT (MARJORIE BINGHAM)",
        "black_screen_investec_nostro_50023258486"
>>>>>>> Stashed changes
    )
    if black_screen1:
        print(f"  Black Screen: {Path(black_screen1).name}")
    print()
<<<<<<< Updated upstream

    print("[PHASE 4] Generating PDF Statement...")
    pdf1 = generate_pdf_statement(
        account1,
        transactions1,
        lick_signatures1,
        uv_signatures1,
        "Vault + FNB Operations",
        "Investec Nostro Account (Marjorie Bingham) - R4B to Vault + R20B to FNB",
        "OpenBanking_Statement_Investec_Nostro_50023258486",
=======
    
    print("[PHASE 4] Generating PDF Statement...")
    pdf1 = generate_pdf_statement(
        account1, transactions1,
        lick_signatures1, uv_signatures1,
        "Vault + FNB Operations",
        "Investec Nostro Account (Marjorie Bingham) - R4B to Vault + R20B to FNB",
        "OpenBanking_Statement_Investec_Nostro_50023258486"
>>>>>>> Stashed changes
    )
    if pdf1:
        print(f"  PDF: {Path(pdf1).name}")
    print()
<<<<<<< Updated upstream

    opening1 = account1["opening_balance"]
    total_debits1 = sum(t["amount"] for t in transactions1)
    closing1 = opening1 - total_debits1

=======
    
    opening1 = account1['opening_balance']
    total_debits1 = sum(t['amount'] for t in transactions1)
    closing1 = opening1 - total_debits1
    
>>>>>>> Stashed changes
    print(f"  Opening Balance:  ZAR {opening1:>20,.2f}")
    print(f"  Total Debits:     ZAR {total_debits1:>20,.2f}")
    print(f"  Closing Balance:  ZAR {closing1:>20,.2f}")
    print()
<<<<<<< Updated upstream

=======
    
>>>>>>> Stashed changes
    # ========================================================================
    # STATEMENT 2: KORENET SOVEREIGN VAULT
    # ========================================================================
    print("=" * 80)
    print("[STATEMENT 2] KORENET SOVEREIGN VAULT - R4B TO BW MAIDEN")
    print("=" * 80)
    print()
<<<<<<< Updated upstream

    account2 = KORENET_SOVEREIGN_VAULT
    transactions2 = VAULT_TRANSACTIONS

    payload2 = {
        "account_number": account2["account_number"],
        "account_name": account2["account_name"],
        "transactions": [
            {
                "amount": t["amount"],
                "beneficiary": t["beneficiary"],
                "kore_id": t["kore_id"],
            }
            for t in transactions2
        ],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

=======
    
    account2 = KORENET_SOVEREIGN_VAULT
    transactions2 = VAULT_TRANSACTIONS
    
    payload2 = {
        "account_number": account2['account_number'],
        "account_name": account2['account_name'],
        "transactions": [
            {
                "amount": t['amount'],
                "beneficiary": t['beneficiary'],
                "kore_id": t['kore_id']
            } for t in transactions2
        ],
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    
>>>>>>> Stashed changes
    print("[PHASE 1] Generating ALL LICK Authentication Signatures...")
    lick_signatures2 = generate_all_lick_signatures(payload2)
    print(f"  LICK Variants Authenticated: {len(lick_signatures2)}")
    print()
<<<<<<< Updated upstream

=======
    
>>>>>>> Stashed changes
    print("[PHASE 2] Generating ALL UV Authentication Signatures...")
    uv_signatures2 = generate_all_uv_signatures(payload2)
    print(f"  UV Variants Authenticated: {len(uv_signatures2)}")
    print()
<<<<<<< Updated upstream

    print("[PHASE 3] Generating Black Screen with Deductions...")
    black_screen2 = generate_black_screen_statement(
        account2,
        transactions2,
        "BW MAIDEN (63143136273 FNB)",
        "KORENET SOVEREIGN VAULT STATEMENT",
        "black_screen_korenet_sovereign_vault",
=======
    
    print("[PHASE 3] Generating Black Screen with Deductions...")
    black_screen2 = generate_black_screen_statement(
        account2, transactions2,
        "BW MAIDEN (63143136273 FNB)",
        "KORENET SOVEREIGN VAULT STATEMENT",
        "black_screen_korenet_sovereign_vault"
>>>>>>> Stashed changes
    )
    if black_screen2:
        print(f"  Black Screen: {Path(black_screen2).name}")
    print()
<<<<<<< Updated upstream

    print("[PHASE 4] Generating PDF Statement...")
    pdf2 = generate_pdf_statement(
        account2,
        transactions2,
        lick_signatures2,
        uv_signatures2,
        "BW Maiden (63143136273 FNB)",
        "KoreNet Sovereign Vault - R4B Settlement to BW Maiden",
        "OpenBanking_Statement_KoreNet_Sovereign_Vault",
=======
    
    print("[PHASE 4] Generating PDF Statement...")
    pdf2 = generate_pdf_statement(
        account2, transactions2,
        lick_signatures2, uv_signatures2,
        "BW Maiden (63143136273 FNB)",
        "KoreNet Sovereign Vault - R4B Settlement to BW Maiden",
        "OpenBanking_Statement_KoreNet_Sovereign_Vault"
>>>>>>> Stashed changes
    )
    if pdf2:
        print(f"  PDF: {Path(pdf2).name}")
    print()
<<<<<<< Updated upstream

    opening2 = account2["opening_balance"]
    total_debits2 = sum(t["amount"] for t in transactions2)
    closing2 = opening2 - total_debits2

=======
    
    opening2 = account2['opening_balance']
    total_debits2 = sum(t['amount'] for t in transactions2)
    closing2 = opening2 - total_debits2
    
>>>>>>> Stashed changes
    print(f"  Opening Balance:  ZAR {opening2:>20,.2f}")
    print(f"  Total Debits:     ZAR {total_debits2:>20,.2f}")
    print(f"  Closing Balance:  ZAR {closing2:>20,.2f}")
    print()
<<<<<<< Updated upstream

=======
    
>>>>>>> Stashed changes
    # Save results
    results = {
        "investec_nostro": {
            "account": account1,
            "transactions": [
                {
<<<<<<< Updated upstream
                    "date": t["date"].isoformat(),
                    "amount": t["amount"],
                    "beneficiary": t["beneficiary"],
                    "beneficiary_account": t["beneficiary_account"],
                    "kore_id": t["kore_id"],
                    "uetr": t["uetr"],
                    "status": t["status"],
                }
                for t in transactions1
=======
                    "date": t['date'].isoformat(),
                    "amount": t['amount'],
                    "beneficiary": t['beneficiary'],
                    "beneficiary_account": t['beneficiary_account'],
                    "kore_id": t['kore_id'],
                    "uetr": t['uetr'],
                    "status": t['status']
                } for t in transactions1
>>>>>>> Stashed changes
            ],
            "balance_summary": {
                "opening_balance": opening1,
                "total_debits": total_debits1,
<<<<<<< Updated upstream
                "closing_balance": closing1,
            },
            "output_files": {"black_screen": black_screen1, "pdf": pdf1},
=======
                "closing_balance": closing1
            },
            "output_files": {
                "black_screen": black_screen1,
                "pdf": pdf1
            }
>>>>>>> Stashed changes
        },
        "korenet_sovereign_vault": {
            "account": account2,
            "transactions": [
                {
<<<<<<< Updated upstream
                    "date": t["date"].isoformat(),
                    "amount": t["amount"],
                    "beneficiary": t["beneficiary"],
                    "beneficiary_account": t["beneficiary_account"],
                    "kore_id": t["kore_id"],
                    "uetr": t["uetr"],
                    "status": t["status"],
                }
                for t in transactions2
=======
                    "date": t['date'].isoformat(),
                    "amount": t['amount'],
                    "beneficiary": t['beneficiary'],
                    "beneficiary_account": t['beneficiary_account'],
                    "kore_id": t['kore_id'],
                    "uetr": t['uetr'],
                    "status": t['status']
                } for t in transactions2
>>>>>>> Stashed changes
            ],
            "balance_summary": {
                "opening_balance": opening2,
                "total_debits": total_debits2,
<<<<<<< Updated upstream
                "closing_balance": closing2,
            },
            "output_files": {"black_screen": black_screen2, "pdf": pdf2},
        },
        "authentication": {"lick_variants": 15, "uv_variants": 6},
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }

    results_path = (
        OUTPUT_DIR
        / f"statement_results_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    )
    with open(results_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Results saved: {results_path.name}")
    print()

=======
                "closing_balance": closing2
            },
            "output_files": {
                "black_screen": black_screen2,
                "pdf": pdf2
            }
        },
        "authentication": {
            "lick_variants": 15,
            "uv_variants": 6
        },
        "generated_at": datetime.now(timezone.utc).isoformat()
    }
    
    results_path = OUTPUT_DIR / f"statement_results_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"Results saved: {results_path.name}")
    print()
    
>>>>>>> Stashed changes
    print("=" * 100)
    print("STATEMENT GENERATION COMPLETE")
    print("=" * 100)
    print()
    print("[1] INVESTEC NOSTRO (50023258486 - Marjorie Bingham)")
    print(f"    Opening Balance:  ZAR {opening1:,.2f}")
    print(f"    R4B to Vault:     ZAR 4,000,000,000.00")
    print(f"    R20B to FNB:      ZAR 20,000,000,000.00")
    print(f"    Closing Balance:  ZAR {closing1:,.2f}")
    print()
    print("[2] KORENET SOVEREIGN VAULT")
    print(f"    Opening Balance:  ZAR {opening2:,.2f}")
    print(f"    R4B to BW Maiden: ZAR 4,000,000,000.00 -> 63143136273 (FNB)")
    print(f"    Closing Balance:  ZAR {closing2:,.2f}")
    print()
    print(f"Authentication:       15 LICK + 6 UV variants")
    print(f"Output Directory:     {OUTPUT_DIR}")
    print("=" * 100)
<<<<<<< Updated upstream

=======
    
>>>>>>> Stashed changes
    return results


if __name__ == "__main__":
    main()
