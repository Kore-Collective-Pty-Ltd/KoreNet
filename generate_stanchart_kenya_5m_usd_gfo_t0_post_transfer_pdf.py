#!/usr/bin/env python3
"""
Standard Chartered Kenya Treasury Transfer - 5M USD T+0 GFO Post-Transfer Completion
Generates comprehensive single consolidated PDF documentation for a completed
T+0 GFO treasury transfer of USD 5,000,000 from Standard Chartered Kenya
to ABC Holdings Ltd via African Banking Corporation Ltd.

Includes:
- MT103 SWIFT confirmation with barcode, KoreID, ACK request
- PACS.008 ISO 20022 message
- MT199 free-format message
- Payment slip
- Black screen transfer visualization
- Deep ledger traces (levels 3-4)
- Hummingbird traces (levels 1-5)
- SniffSniff traces (levels 1-5)
- Deep root trace (levels 1-5)
- Deep downstream trace (verbose)
- Sender ledger (verifiable debit)
- Receiver ledger (verifiable credit)
- Escrow smart contract / release codes
- Nostro reconciliation
- OTT (One Time Token)
- Wire confirmation with remittance
- GFO 16 forced operations log
- AML compliance / supporting document pack
- Compliance certificate with PID codes
- 4-signatory digital notarization
- Release notes (Standard Chartered branded)
- All LICK authentication variants
- All UV broadcast variants

Branded as Standard Chartered (sender/source bank).
"""

import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm, inch, mm
    from reportlab.pdfgen import canvas
    from reportlab.platypus import (
        Image,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )
    from reportlab.platypus.doctemplate import BaseDocTemplate, PageTemplate
    from reportlab.platypus.frames import Frame
except ImportError:
    print("Installing reportlab...")
    os.system(f"{sys.executable} -m pip install reportlab")
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm, inch, mm
    from reportlab.pdfgen import canvas
    from reportlab.platypus import (
        Image,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )
    from reportlab.platypus.doctemplate import BaseDocTemplate, PageTemplate
    from reportlab.platypus.frames import Frame

try:
    from reportlab.graphics.barcode import code128
except ImportError:
    code128 = None

TIMESTAMP_STR = datetime.now().strftime("%Y%m%d_%H%M%S")
TIMESTAMP_ISO = datetime.now(timezone.utc).isoformat()
VALUE_DATE = datetime.now(timezone.utc).strftime("%Y-%m-%d")
VALUE_DATE_SWIFT = datetime.now(timezone.utc).strftime("%y%m%d")

COMPANY_NAME = "Kore Collective Pty Ltd"
COMPANY_REG = "2020/118214/07"
COMPANY_ADDRESS = (
    "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa"
)

SC_BRAND_COLOR = colors.HexColor("#0072AA")
SC_DARK = colors.HexColor("#003D5B")
SC_LIGHT = colors.HexColor("#E6F3F9")
SC_GREEN = colors.HexColor("#00A86B")
KORE_BLUE = colors.HexColor("#1E3A8A")


def gen_uetr():
    raw = uuid.uuid4().hex + uuid.uuid4().hex[:4]
    return raw[:36].upper()


def gen_kore_id():
    d = datetime.now().strftime("%d%m%y") + "02"
    p = "01140001"
    c = "840c"
    n1 = "0a1b"
    n2 = "03e8"
    s = f"00010da{uuid.uuid4().hex[:6]}"
    return f"KORE-TXN-{d}/{p}-{c}-{n1}-{n2}-{s}"


def gen_trn():
    return f"TRN{datetime.now().strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}"


def lick_sig(variant, payload, key=None):
    if key is None:
        _k = os.getenv("KORE_LICK_HMAC_KEY")
        if not _k:
            raise RuntimeError(
                "[PRODUCTION ENFORCEMENT] KORE_LICK_HMAC_KEY environment variable is required."
            )
        key = _k.encode("utf-8")
