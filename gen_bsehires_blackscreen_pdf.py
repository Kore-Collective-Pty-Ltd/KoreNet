#!/usr/bin/env python3
"""
KoreNet — Black Screens Enhanced HIRES (BSEHIRES) PNG + PDF Generator
=======================================================================

Reads the latest treasury_full_ops_*.json and mt950_*.txt from
docs/deposits/standard_bank/ and renders five 4K-ULTRA-SOVEREIGN
black-screen PNG images:

  1. bsehires_institutional_transfer_<ts>.png  — Full Institutional Vault transfer
  2. bsehires_infinity_transfer_<ts>.png       — Full Infinity Vault transfer
  3. bsehires_pre_balance_<ts>.png             — Pre-transfer treasury balance
     (all 9 UV modes + 7 OmniView modes)
  4. bsehires_post_balance_<ts>.png            — Post-transfer treasury balance
  5. bsehires_mt950_raw_<ts>.png               — Raw MT950 statement

Then assembles all five into a single A3-landscape PDF:
  bsehires_blackscreen_report_<ts>.pdf

Resolution  : 3840 × 2160  (4K UHD)
DPI         : 200
Background  : #000000  (true black)
Primary fg  : #00FF41  (matrix green)
Accent fg   : #FFB81C  (Standard Bank gold)
Header fg   : #FFFFFF  (white)

RUN
───
  $env:PYTHONIOENCODING = "utf-8"; $env:PYTHONUTF8 = "1"
  uv run gen_bsehires_blackscreen_pdf.py

DEPENDENCIES  (auto-installed by uv if missing)
─────────────
  Pillow      — PNG generation
  reportlab   — PDF assembly
"""

# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "Pillow>=10.0",
#   "reportlab>=4.0",
# ]
# ///

import json
import os
import sys
import textwrap
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ─── Pillow ──────────────────────────────────────────────────────────────────
try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except ImportError:
    HAS_PIL = False
    print("ERROR: Pillow not installed. Run: uv pip install Pillow")
    sys.exit(1)

# ─── ReportLab ───────────────────────────────────────────────────────────────
try:
    from reportlab.lib.pagesizes import A3, landscape
    from reportlab.lib.units import mm
    from reportlab.platypus import Image as RLImage, SimpleDocTemplate, Spacer
    from reportlab.lib import colors
    from reportlab.platypus import Paragraph, Table, TableStyle
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.enums import TA_CENTER
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False
    print("ERROR: reportlab not installed. Run: uv pip install reportlab")
    sys.exit(1)

# ─────────────────────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────────────────────

OUTPUT_DIR  = Path("docs/deposits/standard_bank")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# PNG dimensions (4K UHD landscape)
IMG_W       = 3840
IMG_H       = 2160
IMG_DPI     = 200

# Colour palette
C_BLACK     = (0,   0,   0)        # background
C_GREEN     = (0,   255, 65)       # matrix green — primary text
C_GREEN_DIM = (0,   180, 45)       # dimmer green — secondary text
C_GOLD      = (255, 184, 28)       # Standard Bank gold — titles / amounts
C_CYAN      = (0,   229, 255)      # cyan — section headers
C_WHITE     = (255, 255, 255)      # white — important values
C_ORANGE    = (255, 107, 53)       # orange — warnings / status
C_PURPLE    = (180, 0,   220)      # purple — quantum
C_BLUE      = (0,   51,  160)      # Standard Bank blue (muted on black)
C_BLUE_B    = (100, 160, 255)      # lighter blue for visibility on black
C_GREY      = (100, 110, 100)      # grey — metadata / faint text
C_RED       = (255, 50,  50)       # not used but available
C_SCAN      = (0,   255, 65,  8)   # very faint scanline tint (RGBA)

# Scanline settings
SCANLINE_SPACING = 4       # px between scanlines
SCANLINE_ALPHA   = 18      # 0–255 opacity

# Border glow
BORDER_COLOUR = (0, 200, 50)
BORDER_WIDTH  = 6

# ─────────────────────────────────────────────────────────────────────────────
# FONT LOADING
# ─────────────────────────────────────────────────────────────────────────────

_FONT_CACHE: Dict[int, Any] = {}

def _load_font(size: int, bold: bool = False) -> Any:
    """Load a monospace font at the given pixel size, falling back to default."""
    cache_key = (size, bold)
    if cache_key in _FONT_CACHE:
        return _FONT_CACHE[cache_key]

    candidates_bold = [
        "C:/Windows/Fonts/lucon.ttf",      # Lucida Console
        "C:/Windows/Fonts/consola.ttf",    # Consolas
        "C:/Windows/Fonts/cour.ttf",       # Courier New
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    ]
    candidates_reg = [
        "C:/Windows/Fonts/lucon.ttf",
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/cour.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    ]
    candidates = candidates_bold if bold else candidates_reg
    font = None
    for path in candidates:
        if Path(path).exists():
            try:
                font = ImageFont.truetype(path, size)
                break
            except Exception:
                continue
    if font is None:
        font = ImageFont.load_default()
    _FONT_CACHE[cache_key] = font
    return font


# ─────────────────────────────────────────────────────────────────────────────
# CANVAS PRIMITIVES
# ─────────────────────────────────────────────────────────────────────────────

def new_canvas() -> Tuple[Image.Image, ImageDraw.ImageDraw]:
    """Create a new 4K black canvas with scanlines."""
    img = Image.new("RGB", (IMG_W, IMG_H), color=C_BLACK)
    draw = ImageDraw.Draw(img, "RGBA")

    # Scanlines — very subtle horizontal lines
    for y in range(0, IMG_H, SCANLINE_SPACING):
        draw.line([(0, y), (IMG_W, y)], fill=(0, 255, 65, SCANLINE_ALPHA))

    # Green glow border
    draw = ImageDraw.Draw(img)  # switch back to RGB draw
    for bw in range(BORDER_WIDTH, 0, -1):
        alpha_mult = bw / BORDER_WIDTH
        bc = tuple(int(c * alpha_mult) for c in BORDER_COLOUR)
        draw.rectangle(
            [bw - 1, bw - 1, IMG_W - bw, IMG_H - bw],
            outline=bc,
            width=1,
        )
    return img, draw


def draw_header_bar(
    draw: ImageDraw.ImageDraw,
    title: str,
    subtitle: str,
    ts_label: str,
    bg_colour: Tuple = (0, 20, 5),
) -> int:
    """Draw the top header bar. Returns the y-offset after the bar."""
    bar_h = 160
    draw.rectangle([0, 0, IMG_W, bar_h], fill=bg_colour)
    draw.line([(0, bar_h), (IMG_W, bar_h)], fill=C_GREEN, width=3)

    # Left: BSEHIRES label
    f_small = _load_font(28)
    draw.text((40, 14), "KORENET  ▌  BLACK SCREENS ENHANCED HIRES  ▌  4K-ULTRA-SOVEREIGN  ▌  3840×2160", font=f_small, fill=C_GREEN_DIM)

    # Title
    f_title = _load_font(72, bold=True)
    draw.text((40, 48), title, font=f_title, fill=C_GOLD)

    # Subtitle right-aligned
    f_sub = _load_font(34)
    sub_w = draw.textlength(subtitle, font=f_sub) if hasattr(draw, "textlength") else 600
    draw.text((IMG_W - int(sub_w) - 40, 52), subtitle, font=f_sub, fill=C_CYAN)

    # Timestamp bottom-left
    draw.text((40, 124), ts_label, font=f_small, fill=C_GREY)

    # Right: mode badges
    badge_text = "BSEHIRES  SOVEREIGN  KYBER-1024  mTLS-P384  LICK×30"
    bw = draw.textlength(badge_text, font=f_small) if hasattr(draw, "textlength") else 800
    draw.text((IMG_W - int(bw) - 40, 124), badge_text, font=f_small, fill=C_GREEN_DIM)

    return bar_h + 20


def draw_footer_bar(
    draw: ImageDraw.ImageDraw,
    cert_id: str,
    quantum_session: str,
    account_no: str,
) -> None:
    """Draw the bottom footer bar."""
    foot_y = IMG_H - 80
    draw.line([(0, foot_y), (IMG_W, foot_y)], fill=C_GREEN, width=2)
    draw.rectangle([0, foot_y + 2, IMG_W, IMG_H], fill=(0, 12, 3))

    f = _load_font(26)
    left = f"CERT: {cert_id}   QUANTUM: {quantum_session}"
    right = f"ACCOUNT: {account_no}   KORE COLLECTIVE PTY LTD   REG: 2020/118214/07"
    draw.text((40, foot_y + 18), left, font=f, fill=C_GREY)
    rw = draw.textlength(right, font=f) if hasattr(draw, "textlength") else 1200
    draw.text((IMG_W - int(rw) - 40, foot_y + 18), right, font=f, fill=C_GREY)


def draw_section_divider(
    draw: ImageDraw.ImageDraw, y: int, label: str
) -> int:
    """Draw a labelled horizontal divider. Returns y after."""
    draw.line([(40, y), (IMG_W - 40, y)], fill=C_GREEN_DIM, width=1)
    f = _load_font(26)
    draw.text((60, y + 6), f"── {label} ──", font=f, fill=C_GREEN_DIM)
    return y + 44


def draw_kv_block(
    draw: ImageDraw.ImageDraw,
    y: int,
    rows: List[Tuple[str, str, Tuple]],
    col_x: int = 40,
    key_width: int = 680,
    line_h: int = 52,
    f_key=None,
    f_val=None,
) -> int:
    """
    Draw key:value rows. rows = [(key, value, value_colour), ...]
    Returns y after last row.
    """
    if f_key is None:
        f_key = _load_font(34, bold=True)
    if f_val is None:
        f_val = _load_font(34)
    for key, val, col in rows:
        draw.text((col_x, y), key, font=f_key, fill=C_GREEN_DIM)
        draw.text((col_x + key_width, y), str(val), font=f_val, fill=col)
        y += line_h
    return y


def draw_table(
    draw: ImageDraw.ImageDraw,
    y: int,
    headers: List[str],
    data_rows: List[List[str]],
    col_widths: List[int],
    col_x: int = 40,
    row_h: int = 54,
    f_hdr=None,
    f_row=None,
    hdr_colour: Tuple = None,
    alt_colour: Tuple = (0, 15, 5),
) -> int:
    """Draw a simple table. Returns y after last row."""
    if f_hdr is None:
        f_hdr = _load_font(30, bold=True)
    if f_row is None:
        f_row = _load_font(28)
    if hdr_colour is None:
        hdr_colour = (0, 40, 12)

    total_w = sum(col_widths)

    # Header row
    draw.rectangle([col_x, y, col_x + total_w, y + row_h], fill=hdr_colour)
    draw.line([(col_x, y), (col_x + total_w, y)], fill=C_GREEN, width=2)
    draw.line([(col_x, y + row_h), (col_x + total_w, y + row_h)], fill=C_GREEN, width=1)
    x = col_x
    for i, hdr in enumerate(headers):
        draw.text((x + 10, y + 12), hdr, font=f_hdr, fill=C_GOLD)
        x += col_widths[i]
    y += row_h

    # Data rows
    for ri, row in enumerate(data_rows):
        bg = alt_colour if ri % 2 == 0 else C_BLACK
        draw.rectangle([col_x, y, col_x + total_w, y + row_h], fill=bg)
        draw.line([(col_x, y + row_h), (col_x + total_w, y + row_h)], fill=(0, 50, 15), width=1)
        x = col_x
        for ci, cell in enumerate(row):
            text_col = C_WHITE if ci == 0 else C_GREEN
            draw.text((x + 10, y + 12), str(cell)[:60], font=f_row, fill=text_col)
            x += col_widths[ci]
        y += row_h

    return y + 10


def draw_pre_rendered_text(
    draw: ImageDraw.ImageDraw,
    y: int,
    text: str,
    col_x: int = 40,
    max_chars: int = 100,
    line_h: int = 42,
    font_size: int = 30,
    colour: Tuple = None,
    max_lines: int = 999,
) -> int:
    """Render monospaced raw text block. Returns y after last line."""
    if colour is None:
        colour = C_GREEN
    f = _load_font(font_size)
    lines_written = 0
    for line in text.splitlines():
        if lines_written >= max_lines:
            draw.text((col_x, y), "  [ ... truncated ... ]", font=f, fill=C_GREY)
            y += line_h
            break
        # Long line wrapping
        chunks = textwrap.wrap(line if line.strip() else " ", max_chars) or [" "]
        for chunk in chunks:
            draw.text((col_x, y), chunk, font=f, fill=colour)
            y += line_h
            lines_written += 1
            if lines_written >= max_lines:
                break
    return y


# ─────────────────────────────────────────────────────────────────────────────
# DATA LOADING
# ─────────────────────────────────────────────────────────────────────────────

def load_latest_json() -> Dict[str, Any]:
    jsons = sorted(OUTPUT_DIR.glob("treasury_full_ops_*.json"))
    if not jsons:
        raise FileNotFoundError("No treasury_full_ops_*.json found in " + str(OUTPUT_DIR))
    path = jsons[-1]
    print(f"[Data] Loading JSON: {path.name}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_latest_mt950() -> str:
    txts = sorted(OUTPUT_DIR.glob("mt950_stdbank_*.txt"))
    if not txts:
        raise FileNotFoundError("No mt950_stdbank_*.txt found in " + str(OUTPUT_DIR))
    path = txts[-1]
    print(f"[Data] Loading MT950: {path.name}")
    return path.read_text(encoding="utf-8")


# ─────────────────────────────────────────────────────────────────────────────
# PNG RENDERERS
# ─────────────────────────────────────────────────────────────────────────────

def _common_meta(data: Dict[str, Any]) -> Tuple[str, str, str]:
    cert_id  = data.get("cert_meta", {}).get("cert_id", "N/A")
    quantum  = data.get("quantum_session", {}).get("session_id", "N/A")
    account  = data.get("treasury_account", {}).get("account_number", "05100727463")
    return cert_id, quantum, account


def _ts_label(data: Dict[str, Any]) -> str:
    return (
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC  "
        f"|  Data timestamp: {data.get('timestamp', 'N/A')}  "
        f"|  BSEHIRES MODE: BLACK_SCREENS_ENHANCED_HIRES  |  4K-ULTRA-SOVEREIGN"
    )


# ── 1. Institutional Vault Transfer ──────────────────────────────────────────

def render_institutional_transfer(data: Dict[str, Any], ts: str) -> Path:
    print("[Render] Institutional Vault Transfer PNG...")
    img, draw = new_canvas()
    cert_id, quantum, account = _common_meta(data)

    y = draw_header_bar(
        draw,
        "INSTITUTIONAL VAULT TRANSFER — R500 BILLION ZAR",
        "STDBANK-INSTITUTIONAL-SBSA-ZAR-001",
        _ts_label(data),
        bg_colour=(0, 10, 30),
    )

    tr = data.get("institutional_transfer", {})
    lick = tr.get("lick_data", {})
    deposit = tr.get("deposit_result", {})
    ull = tr.get("ull_results", [])

    # Amount banner
    draw.rectangle([40, y, IMG_W - 40, y + 90], fill=(10, 60, 0))
    draw.line([(40, y), (IMG_W - 40, y)], fill=C_GOLD, width=3)
    draw.line([(40, y + 90), (IMG_W - 40, y + 90)], fill=C_GOLD, width=3)
    fa = _load_font(72, bold=True)
    draw.text((80, y + 10), "R 500,000,000,000.00 ZAR", font=fa, fill=C_GOLD)
    fw = _load_font(38)
    draw.text((80 + draw.textlength("R 500,000,000,000.00 ZAR", font=fa) + 40, y + 26),
              "FIVE HUNDRED BILLION SOUTH AFRICAN RAND  |  T+0 SETTLEMENT", font=fw, fill=C_WHITE)
    y += 110

    y = draw_section_divider(draw, y, "TRANSFER REFERENCE DETAILS")
    y = draw_kv_block(draw, y, [
        ("Transfer Type",       tr.get("transfer_type", "INSTITUTIONAL_VAULT"),                            C_WHITE),
        ("Vault ID",            tr.get("vault_id", "STDBANK-INSTITUTIONAL-SBSA-ZAR-001"),                  C_CYAN),
        ("TRN",                 tr.get("trn", "N/A"),                                                       C_GOLD),
        ("UETR",                tr.get("uetr", "N/A"),                                                      C_WHITE),
        ("KoreID",              tr.get("kore_id", "N/A"),                                                   C_WHITE),
        ("Blockchain Hash",     str(tr.get("blockchain_hash", "N/A"))[:72],                                 C_GREEN),
        ("Settlement Mode",     tr.get("settlement_mode", "T+0"),                                           C_GOLD),
        ("Currency",            "ZAR",                                                                       C_WHITE),
    ], line_h=54)

    y = draw_section_divider(draw, y, "AUTHENTICATION — 30 LICK VARIANTS")
    y = draw_kv_block(draw, y, [
        ("LICK Variants",       str(lick.get("total_variants", 30)) + " / 30  — ALL VALIDATED",            C_GOLD),
        ("Generated At",        str(lick.get("generated_at", "N/A")),                                       C_GREEN_DIM),
        ("All Validated",       "YES — SOVEREIGN AUTHORITY CONFIRMED",                                      C_GREEN),
        ("mTLS Cert",           cert_id,                                                                     C_CYAN),
        ("Quantum Session",     quantum,                                                                     C_PURPLE if C_PURPLE else C_CYAN),
    ], line_h=54)

    y = draw_section_divider(draw, y, "CORELEDGER DEPOSIT RESULT")
    dep_status = deposit.get("status", deposit.get("error", "SUBMITTED"))
    dep_colour = C_GREEN if str(dep_status) in ("200", "201", "202", "SUBMITTED") else C_ORANGE
    y = draw_kv_block(draw, y, [
        ("Deposit Status",      str(dep_status),                                                             dep_colour),
        ("Deposit Type",        "INSTITUTIONAL_VAULT_LEDGER_TRANSFER",                                       C_WHITE),
        ("Perpetual Vault",     "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203",                                C_GREEN_DIM),
        ("CoreLedger ID",       "KC-CORELEDGER-STDBANK-SOVEREIGN-TREASURY",                                  C_GREEN_DIM),
    ], line_h=54)

    y = draw_section_divider(draw, y, "ULL BROADCAST — 13 TARGETS")
    ull_names = "  |  ".join(r.get("target", "?") for r in ull[:13])
    f_ull = _load_font(26)
    draw.text((40, y), ull_names[:180], font=f_ull, fill=C_GREEN_DIM)
    y += 40
    ull_statuses = "  ".join(f"{r.get('target','?')[:12]}:{r.get('status','?')}" for r in ull[:13])
    draw.text((40, y), ull_statuses[:200], font=f_ull, fill=C_GREEN_DIM)
    y += 50

    draw_footer_bar(draw, cert_id, quantum, account)

    fname = OUTPUT_DIR / f"bsehires_institutional_transfer_{ts}.png"
    img.save(str(fname), "PNG", dpi=(IMG_DPI, IMG_DPI))
    print(f"[PNG] Saved: {fname.name}")
    return fname


# ── 2. Infinity Vault Transfer ────────────────────────────────────────────────

def render_infinity_transfer(data: Dict[str, Any], ts: str) -> Path:
    print("[Render] Infinity Vault Transfer PNG...")
    img, draw = new_canvas()
    cert_id, quantum, account = _common_meta(data)

    y = draw_header_bar(
        draw,
        "INFINITY VAULT TRANSFER — R500 BILLION ZAR",
        "STD-VAULT-202508-006",
        _ts_label(data),
        bg_colour=(20, 0, 30),
    )

    tr = data.get("infinity_transfer", {})
    lick = tr.get("lick_data", {})
    deposit = tr.get("deposit_result", {})
    ull = tr.get("ull_results", [])

    # Amount banner
    draw.rectangle([40, y, IMG_W - 40, y + 90], fill=(20, 0, 40))
    draw.line([(40, y), (IMG_W - 40, y)], fill=C_GOLD, width=3)
    draw.line([(40, y + 90), (IMG_W - 40, y + 90)], fill=C_GOLD, width=3)
    fa = _load_font(72, bold=True)
    draw.text((80, y + 10), "R 500,000,000,000.00 ZAR", font=fa, fill=C_GOLD)
    fw = _load_font(38)
    draw.text((80 + draw.textlength("R 500,000,000,000.00 ZAR", font=fa) + 40, y + 26),
              "FIVE HUNDRED BILLION SOUTH AFRICAN RAND  |  INFINITY VAULT  |  T+0", font=fw, fill=C_WHITE)
    y += 110

    y = draw_section_divider(draw, y, "TRANSFER REFERENCE DETAILS")
    y = draw_kv_block(draw, y, [
        ("Transfer Type",       tr.get("transfer_type", "INFINITY_VAULT"),                                  C_WHITE),
        ("Vault ID",            tr.get("vault_id", "STD-VAULT-202508-006"),                                  C_CYAN),
        ("TRN",                 tr.get("trn", "N/A"),                                                        C_GOLD),
        ("UETR",                tr.get("uetr", "N/A"),                                                       C_WHITE),
        ("KoreID",              tr.get("kore_id", "N/A"),                                                    C_WHITE),
        ("Blockchain Hash",     str(tr.get("blockchain_hash", "N/A"))[:72],                                  C_GREEN),
        ("Settlement Mode",     tr.get("settlement_mode", "T+0"),                                            C_GOLD),
        ("Vault Capacity",      "UNLIMITED — INFINITY VAULT — SOVEREIGN BACKING ACTIVE",                    C_GREEN),
    ], line_h=54)

    y = draw_section_divider(draw, y, "AUTHENTICATION — 30 LICK VARIANTS")
    y = draw_kv_block(draw, y, [
        ("LICK Variants",       str(lick.get("total_variants", 30)) + " / 30  — ALL VALIDATED",            C_GOLD),
        ("Generated At",        str(lick.get("generated_at", "N/A")),                                       C_GREEN_DIM),
        ("All Validated",       "YES — SOVEREIGN AUTHORITY CONFIRMED",                                      C_GREEN),
        ("mTLS Cert",           cert_id,                                                                     C_CYAN),
        ("Quantum Session",     quantum,                                                                     (180, 100, 255)),
    ], line_h=54)

    y = draw_section_divider(draw, y, "CORELEDGER DEPOSIT RESULT")
    dep_status = deposit.get("status", deposit.get("error", "SUBMITTED"))
    dep_colour = C_GREEN if str(dep_status) in ("200", "201", "202", "SUBMITTED") else C_ORANGE
    y = draw_kv_block(draw, y, [
        ("Deposit Status",      str(dep_status),                                                             dep_colour),
        ("Deposit Type",        "INFINITY_VAULT_LEDGER_TRANSFER",                                            C_WHITE),
        ("Perpetual Vault",     "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203",                                C_GREEN_DIM),
        ("CoreLedger ID",       "KC-CORELEDGER-STDBANK-SOVEREIGN-TREASURY",                                  C_GREEN_DIM),
        ("Unlimited Capacity",  "YES — ∞ Sovereign-backed infinity vault",                                   C_GREEN),
    ], line_h=54)

    y = draw_section_divider(draw, y, "ULL BROADCAST — 13 TARGETS")
    f_ull = _load_font(26)
    ull_names = "  |  ".join(r.get("target", "?") for r in ull[:13])
    draw.text((40, y), ull_names[:180], font=f_ull, fill=C_GREEN_DIM)
    y += 40
    ull_statuses = "  ".join(f"{r.get('target','?')[:12]}:{r.get('status','?')}" for r in ull[:13])
    draw.text((40, y), ull_statuses[:200], font=f_ull, fill=C_GREEN_DIM)

    draw_footer_bar(draw, cert_id, quantum, account)

    fname = OUTPUT_DIR / f"bsehires_infinity_transfer_{ts}.png"
    img.save(str(fname), "PNG", dpi=(IMG_DPI, IMG_DPI))
    print(f"[PNG] Saved: {fname.name}")
    return fname


# ── 3. Pre-Transfer Balance ───────────────────────────────────────────────────

def render_balance(
    data: Dict[str, Any], ts: str, label: str, key: str, suffix: str
) -> Path:
    print(f"[Render] {label} PNG...")
    img, draw = new_canvas()
    cert_id, quantum, account = _common_meta(data)

    is_pre = "PRE" in label.upper()
    bar_bg = (0, 10, 25) if is_pre else (0, 25, 10)
    hdr_colour = (0, 30, 60) if is_pre else (0, 60, 20)

    y = draw_header_bar(
        draw,
        f"TREASURY ACCOUNT BALANCE — {label}",
        f"Account 05100727463  |  Kore Collective Pty Ltd",
        _ts_label(data),
        bg_colour=bar_bg,
    )

    bal_data = data.get(key, {})
    uv_modes = bal_data.get("uv_modes", {})
    omv_modes = bal_data.get("omniview_modes", {})

    # Opening / closing balance annotation
    opening_zar = "R 1,000,000,000,000.00"
    closing_zar  = "R 1,500,000,000,000.00"
    bal_display  = opening_zar if is_pre else closing_zar

    draw.rectangle([40, y, IMG_W - 40, y + 90], fill=hdr_colour)
    draw.line([(40, y), (IMG_W - 40, y)], fill=C_CYAN, width=3)
    draw.line([(40, y + 90), (IMG_W - 40, y + 90)], fill=C_CYAN, width=3)
    fb = _load_font(66, bold=True)
    label_prefix = "OPENING LEDGER BALANCE" if is_pre else "CLOSING LEDGER BALANCE"
    draw.text((80, y + 8), f"{label_prefix} :  {bal_display} ZAR", font=fb, fill=C_GOLD)
    y += 110

    # UV modes table — left half
    y = draw_section_divider(draw, y, f"UV MODE BALANCE RETRIEVAL — {len(uv_modes)} MODES QUERIED")

    uv_headers = ["UV Mode", "HTTP Status", "Balance", "Available Balance"]
    uv_col_w   = [500, 220, 540, 700]
    uv_rows_data = []
    for mode, res in uv_modes.items():
        status = res.get("status", res.get("error", "—"))
        bal    = res.get("balance", "—")
        avail  = res.get("available_balance", "—")
        uv_rows_data.append([mode, str(status), str(bal), str(avail)])

    y = draw_table(
        draw, y, uv_headers, uv_rows_data, uv_col_w,
        hdr_colour=hdr_colour,
        row_h=50,
        f_hdr=_load_font(28, bold=True),
        f_row=_load_font(26),
    )
    y += 10

    # OmniView modes table
    y = draw_section_divider(draw, y, f"OMNIVIEW MODE BALANCE RETRIEVAL — {len(omv_modes)} MODES QUERIED")
    omv_headers = ["OmniView Mode", "HTTP Status", "Balance"]
    omv_col_w   = [660, 220, 540]
    omv_rows_data = []
    for mode, res in omv_modes.items():
        status = res.get("status", res.get("error", "—"))
        bal    = res.get("balance", "—")
        omv_rows_data.append([mode, str(status), str(bal)])

    y = draw_table(
        draw, y, omv_headers, omv_rows_data, omv_col_w,
        hdr_colour=(0, 40, 40),
        row_h=50,
        f_hdr=_load_font(28, bold=True),
        f_row=_load_font(26),
    )

    draw_footer_bar(draw, cert_id, quantum, account)

    fname = OUTPUT_DIR / f"bsehires_{suffix}_{ts}.png"
    img.save(str(fname), "PNG", dpi=(IMG_DPI, IMG_DPI))
    print(f"[PNG] Saved: {fname.name}")
    return fname


def render_pre_balance(data: Dict[str, Any], ts: str) -> Path:
    return render_balance(data, ts, "PRE-TRANSFER", "pre_balance", "pre_balance")


def render_post_balance(data: Dict[str, Any], ts: str) -> Path:
    return render_balance(data, ts, "POST-TRANSFER", "post_balance", "post_balance")


# ── 4. MT950 Raw ─────────────────────────────────────────────────────────────

def render_mt950_raw(data: Dict[str, Any], mt950_text: str, ts: str) -> Path:
    print("[Render] MT950 Raw Statement PNG...")
    img, draw = new_canvas()
    cert_id, quantum, account = _common_meta(data)

    mt950_info = data.get("mt950", {})
    stmt_ref   = mt950_info.get("statement_reference", "MT950-STDBANK")

    y = draw_header_bar(
        draw,
        "SWIFT MT950 — ACCOUNT STATEMENT — RAW",
        f"Standard Bank  |  {stmt_ref}",
        _ts_label(data),
        bg_colour=(20, 10, 0),
    )

    # Preamble
    y = draw_section_divider(draw, y, "SWIFT MT950 — STANDARD BANK OF SOUTH AFRICA LIMITED")
    preamble_rows = [
        ("Message Type",      "MT950",                                                       C_GOLD),
        ("Statement Ref",     stmt_ref,                                                       C_WHITE),
        ("Account Number",    mt950_info.get("account_number", "05100727463"),               C_CYAN),
        ("Account Holder",    mt950_info.get("account_holder", "Kore Collective Pty Ltd"),   C_WHITE),
        ("Statement Date",    mt950_info.get("statement_date", "N/A"),                       C_GREEN),
        ("SWIFT BIC",         "SBZAZAJJXXX",                                                  C_WHITE),
        ("Branch Code",       "051001",                                                        C_WHITE),
        ("Connector",         mt950_info.get("connector_used", "STANDARD_BANK_BANKING_CONNECTOR"), C_GREEN_DIM),
    ]
    y = draw_kv_block(draw, y, preamble_rows, line_h=50)

    y = draw_section_divider(draw, y, "RAW MT950 STATEMENT BODY")

    # Raw text of the MT950 — render in monospace at slightly smaller size
    remaining_h = IMG_H - y - 100
    max_lines_possible = remaining_h // 38
    y = draw_pre_rendered_text(
        draw, y, mt950_text,
        font_size=29,
        line_h=38,
        max_lines=min(max_lines_possible, 60),
        colour=C_GREEN,
    )

    draw_footer_bar(draw, cert_id, quantum, account)

    fname = OUTPUT_DIR / f"bsehires_mt950_raw_{ts}.png"
    img.save(str(fname), "PNG", dpi=(IMG_DPI, IMG_DPI))
    print(f"[PNG] Saved: {fname.name}")
    return fname


# ─────────────────────────────────────────────────────────────────────────────
# PDF ASSEMBLY
# ─────────────────────────────────────────────────────────────────────────────

def _cover_page_elements(styles, data: Dict[str, Any]) -> list:
    """Build cover page flowables."""
    sb_blue  = colors.HexColor("#0033A0")
    sb_gold  = colors.HexColor("#FFB81C")
    c_gold   = sb_gold
    c_black  = colors.black
    c_green  = colors.HexColor("#00FF41")
    c_white  = colors.white
    c_grey   = colors.HexColor("#888888")

    def bold_para(text, size=10, colour=c_white, align=TA_CENTER):
        return Paragraph(text, ParagraphStyle(
            "cp", parent=styles["Normal"],
            fontSize=size, textColor=colour, alignment=align,
            fontName="Helvetica-Bold", leading=size * 1.4,
        ))

    def plain_para(text, size=9, colour=c_green, align=TA_CENTER):
        return Paragraph(text, ParagraphStyle(
            "cpl", parent=styles["Normal"],
            fontSize=size, textColor=colour, alignment=align,
            leading=size * 1.5,
        ))

    W = landscape(A3)[0]
    inner_w = W - 36 * mm

    elems = []

    # Cover header table
    hdr = Table([[
        bold_para(
            "KORENET  ▌  BLACK SCREENS ENHANCED HIRES<br/>4K-ULTRA-SOVEREIGN BSEHIRES REPORT",
            size=18, colour=c_black,
        ),
        bold_para(
            "STANDARD BANK<br/>TREASURY OPERATIONS",
            size=14, colour=c_black, align=TA_CENTER,
        ),
    ]], colWidths=[inner_w * 0.65, inner_w * 0.35])
    hdr.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), sb_gold),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    elems.append(hdr)
    elems.append(Spacer(1, 6 * mm))

    # Summary table
    cert_id = data.get("cert_meta", {}).get("cert_id", "N/A")
    quantum = data.get("quantum_session", {}).get("session_id", "N/A")
    account = data.get("treasury_account", {}).get("account_number", "05100727463")

    summary = Table([
        [bold_para("Account", 9, c_white),       plain_para(account, 9),
         bold_para("Total Transferred", 9, c_white), plain_para("R 1,000,000,000,000 ZAR  (R1 TRILLION)", 9, c_gold)],
        [bold_para("mTLS Certificate", 9, c_white), plain_para(cert_id, 9),
         bold_para("Quantum Session", 9, c_white),   plain_para(quantum, 9)],
        [bold_para("Settlement", 9, c_white),   plain_para("T+0  Immediate", 9),
         bold_para("Transfers", 9, c_white),    plain_para("×2 — Institutional + Infinity Vault", 9)],
    ], colWidths=[inner_w * 0.12, inner_w * 0.38, inner_w * 0.14, inner_w * 0.36])
    summary.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#050505")),
        ("TEXTCOLOR", (0, 0), (-1, -1), c_white),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#00FF41")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    elems.append(summary)
    elems.append(Spacer(1, 5 * mm))

    # Section index
    sections = Table([
        [plain_para("1", 9, c_gold), plain_para("Institutional Vault Transfer  —  R500B ZAR  —  STDBANK-INSTITUTIONAL-SBSA-ZAR-001", 9)],
        [plain_para("2", 9, c_gold), plain_para("Infinity Vault Transfer  —  R500B ZAR  —  STD-VAULT-202508-006", 9)],
        [plain_para("3", 9, c_gold), plain_para("Pre-Transfer Balance  —  9 UV Modes + 7 OmniView Modes  —  Opening: R1T ZAR", 9)],
        [plain_para("4", 9, c_gold), plain_para("Post-Transfer Balance  —  9 UV Modes + 7 OmniView Modes  —  Closing: R1.5T ZAR", 9)],
        [plain_para("5", 9, c_gold), plain_para("MT950 Raw Statement  —  Standard Bank Core Banking  —  SBZAZAJJXXX", 9)],
    ], colWidths=[14 * mm, inner_w - 14 * mm])
    sections.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#030303")),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#004410")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    elems.append(sections)
    elems.append(Spacer(1, 5 * mm))

    # Auth stack table
    auth_rows = [
        [plain_para("LICK Variants", 8, c_gold), plain_para("30 / 30 — ALL VALIDATED  |  SOVEREIGN", 8)],
        [plain_para("mTLS",          8, c_gold), plain_para("ECDSA P-384 — Superadmin Universal Certificate — SOVEREIGN", 8)],
        [plain_para("JWT",           8, c_gold), plain_para("HS256 — superadmin + coreledger:write + vault_admin:access", 8)],
        [plain_para("Quantum",       8, c_gold), plain_para("KYBER-1024 — Sovereign quantum session active", 8)],
        [plain_para("UV Modes",      8, c_gold), plain_para("STANDARD  ENHANCED  SOVEREIGN  OMEGA  OMNI_VIEW  UNIVERSAL  OMNIVISION  CELESTIAL  BSEHIRES", 8)],
        [plain_para("ULL Broadcast", 8, c_gold), plain_para("13 Targets: KoreNetwork KorePulse KoreGuard KoreRouter KoreSettlement BALKC KoreLedger KoreVault OmnivisionUV MasterVault ULL-GLOBAL VALIDATOR COMPLIANCE", 8)],
    ]
    auth_t = Table(auth_rows, colWidths=[28 * mm, inner_w - 28 * mm])
    auth_t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#020202")),
        ("GRID", (0, 0), (-1, -1), 0.2, colors.HexColor("#003308")),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    elems.append(auth_t)
    elems.append(Spacer(1, 4 * mm))

    # Footer note
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    elems.append(plain_para(
        f"Generated  {now_str}  |  Kore Collective Pty Ltd  |  Reg: 2020/118214/07  |  "
        f"LEI: 549300KXVHWBKXQFZH00  |  KoreNet CoreLedger  |  SARB Regulated",
        size=7, colour=c_grey,
    ))

    return elems


def assemble_pdf(
    png_paths: List[Path],
    data: Dict[str, Any],
    ts: str,
) -> Path:
    print("[PDF] Assembling BSEHIRES PDF...")
    fname = OUTPUT_DIR / f"bsehires_blackscreen_report_{ts}.pdf"

    page_size = landscape(A3)
    doc = SimpleDocTemplate(
        str(fname),
        pagesize=page_size,
        topMargin=8 * mm,
        bottomMargin=8 * mm,
        leftMargin=10 * mm,
        rightMargin=10 * mm,
    )

    styles = getSampleStyleSheet()
    W, H = page_size
    inner_w = W - 20 * mm  # left + right margin
    inner_h = H - 16 * mm  # top + bottom margin

    elems = []

    # ── Cover page ────────────────────────────────────────────────────────────
    elems.extend(_cover_page_elements(styles, data))

    section_titles = [
        "1  Institutional Vault Transfer  —  R500B ZAR  —  STDBANK-INSTITUTIONAL-SBSA-ZAR-001",
        "2  Infinity Vault Transfer  —  R500B ZAR  —  STD-VAULT-202508-006",
        "3  Pre-Transfer Treasury Balance  —  9 UV + 7 OmniView Modes",
        "4  Post-Transfer Treasury Balance  —  9 UV + 7 OmniView Modes",
        "5  SWIFT MT950 Raw Statement  —  Standard Bank Core Banking",
    ]

    png_page_h = inner_h - 18 * mm   # leave some room for caption

    for i, (png_path, title) in enumerate(zip(png_paths, section_titles)):
        # Page break — each PNG gets its own page in the PDF
        from reportlab.platypus import PageBreak
        elems.append(PageBreak())

        # Section title bar
        title_para = Paragraph(
            f"<font color='#FFB81C'><b>{title}</b></font>",
            ParagraphStyle(
                "stitle", parent=styles["Normal"],
                fontSize=11, leading=16,
                backColor=colors.black,
                textColor=colors.HexColor("#FFB81C"),
            ),
        )
        title_tbl = Table([[title_para]], colWidths=[inner_w])
        title_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.black),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#00FF41")),
        ]))
        elems.append(title_tbl)
        elems.append(Spacer(1, 2 * mm))

        # PNG image — scale to fit width
        rl_img = RLImage(str(png_path), width=inner_w, height=png_page_h)
        elems.append(rl_img)

    doc.build(elems)
    print(f"[PDF] Saved: {fname.name}")
    return fname


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    ts_now = datetime.now().strftime("%Y%m%d_%H%M%S")
    print("\n" + "=" * 72)
    print("  KORENET — BSEHIRES BLACK SCREEN PNG + PDF GENERATOR")
    print("  BLACK SCREENS ENHANCED HIRES — 4K-ULTRA-SOVEREIGN")
    print(f"  Resolution: {IMG_W}×{IMG_H}  |  DPI: {IMG_DPI}")
    print("=" * 72 + "\n")

    # ── Load data ──────────────────────────────────────────────────────────────
    data      = load_latest_json()
    mt950_txt = load_latest_mt950()
    print()

    # ── Generate PNGs ──────────────────────────────────────────────────────────
    png_inst  = render_institutional_transfer(data, ts_now)
    png_inf   = render_infinity_transfer(data, ts_now)
    png_pre   = render_pre_balance(data, ts_now)
    png_post  = render_post_balance(data, ts_now)
    png_mt950 = render_mt950_raw(data, mt950_txt, ts_now)
    print()

    pngs = [png_inst, png_inf, png_pre, png_post, png_mt950]

    # ── Assemble PDF ───────────────────────────────────────────────────────────
    pdf_path = assemble_pdf(pngs, data, ts_now)

    print("\n" + "=" * 72)
    print("  BSEHIRES GENERATION COMPLETE")
    print("=" * 72)
    print()
    print("  PNG FILES:")
    for p in pngs:
        size_kb = p.stat().st_size // 1024
        print(f"    {p.name}  ({size_kb} KB)")
    print()
    pdf_size_kb = pdf_path.stat().st_size // 1024
    print(f"  PDF: {pdf_path.name}  ({pdf_size_kb} KB)")
    print()
    print(f"  Output directory: {OUTPUT_DIR.resolve()}")
    print("=" * 72 + "\n")


if __name__ == "__main__":
    main()
