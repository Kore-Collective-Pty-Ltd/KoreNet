#!/usr/bin/env python3
"""
KoreNation Master — Atlas + Bible generator (branded edition).

Produces two flattened, compressed PDFs:
  KORENATION_ATLAS.pdf  — visual-first atlas: one plate per topic
  KORENATION_BIBLE.pdf  — comprehensive reference, one chapter per topic

Brand asset is the canonical KoreNation lockup:
  src/assets/branding/korenation_branding_full_transparent.png
  docs/whitepapers/assets/heroes/*.png
"""

import os
import hashlib
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, Image, KeepTogether,
)
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon, Circle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image as PILImage

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ASSETS = os.path.join(REPO, "docs", "whitepapers", "assets")
BRAND_DIR = os.path.join(HERE, "assets", "brand")
BRAND_WORDMARK = os.path.join(BRAND_DIR, "korenation-crown-wordmark.png")
BRAND_SEAL     = os.path.join(BRAND_DIR, "korenation-sovereign-seal.jpg")
BRAND_HEADER   = os.path.join(BRAND_DIR, "korenation-header-logo.jpg")
HEROES = os.path.join(ASSETS, "heroes")
BANNERS = os.path.join(HERE, "assets")
os.makedirs(BANNERS, exist_ok=True)

_NOW = datetime.now(timezone.utc)
TODAY = _NOW.strftime("%d %B %Y")
STAMP = _NOW.strftime("%Y%m%d")
EDITION = "QUANTUM SOVEREIGN · v7.7.7"
REFS = {"ATLAS": f"KRN-ATLAS-{STAMP}-001",
        "BIBLE": f"KRN-BIBLE-{STAMP}-001"}
PAGE_TOTAL = {"n": 0}
DISCLAIMER = ("DESCRIPTIVE DOCUMENT — DOES NOT CONFER AUTHORITY, PROVE "
              "BALANCES OR AUTHORIZE THE MOVEMENT OF VALUE")

_FONT_DIR = r"C:\Windows\Fonts"
for _fn, _file in [("Georgia", "georgia.ttf"), ("Georgia-Bold", "georgiab.ttf"),
                   ("Georgia-Italic", "georgiai.ttf"),
                   ("Arial", "arial.ttf"), ("Arial-Bold", "arialbd.ttf"),
                   ("Arial-Italic", "ariali.ttf")]:
    try:
        pdfmetrics.registerFont(TTFont(_fn, os.path.join(_FONT_DIR, _file)))
    except Exception:
        pass

INK        = colors.HexColor("#0a1628")
NAVY       = colors.HexColor("#004080")
NAVY_DK    = colors.HexColor("#002050")
NAVY_MID   = colors.HexColor("#003070")
BRONZE     = colors.HexColor("#8a5a00")
GOLD       = colors.HexColor("#f0e070")
GOLD_DK    = colors.HexColor("#c8a018")
PAPER      = colors.HexColor("#faf7ef")
PAPER_DK   = colors.HexColor("#efe9db")
WHITE      = colors.HexColor("#fffdf8")
MUTED      = colors.HexColor("#5c6a7a")
LINE_C     = colors.HexColor("#d8d2c4")
SAND       = colors.HexColor("#92400e")
# aliases so existing diagram code picks up the KoreNation palette
FOREST     = NAVY
FOREST_DK  = NAVY_DK
COPPER     = BRONZE

W, H = A4
CW = W - 36 * mm          # content width = 174mm


def st(name, **kw):
    base = dict(fontName="Arial", fontSize=10, leading=14,
                textColor=INK, spaceAfter=6)
    base.update(kw)
    return ParagraphStyle(name, **base)


S = {
    "plate_no":   st("plate_no", fontName="Arial-Bold", fontSize=9,
                     textColor=BRONZE, alignment=TA_CENTER, spaceAfter=2),
    "plate_title": st("plate_title", fontName="Georgia-Bold", fontSize=24,
                      textColor=NAVY_DK, alignment=TA_CENTER, leading=29,
                      spaceAfter=3),
    "plate_sub":  st("plate_sub", fontName="Georgia-Italic", fontSize=11.5,
                     textColor=NAVY, alignment=TA_CENTER, spaceAfter=8),
    "h1":         st("h1", fontName="Georgia-Bold", fontSize=16,
                     textColor=FOREST_DK, spaceBefore=10, spaceAfter=7,
                     leading=20),
    "h2":         st("h2", fontName="Arial-Bold", fontSize=12,
                     textColor=FOREST, spaceBefore=9, spaceAfter=5,
                     leading=15),
    "h3":         st("h3", fontName="Arial-Bold", fontSize=10.5,
                     textColor=INK, spaceBefore=7, spaceAfter=4),
    "body":       st("body", fontName="Arial", fontSize=10, leading=14.5, alignment=TA_JUSTIFY),
    "body_l":     st("body_l", fontName="Arial", fontSize=10.5, leading=15.5,
                     alignment=TA_JUSTIFY),
    "small":      st("small", fontName="Arial", fontSize=8.5, leading=12, textColor=MUTED),
    "cell":       st("cell", fontName="Arial", fontSize=8.5, leading=11.5),
    "cell_b":     st("cell_b", fontName="Arial-Bold", fontSize=8.5,
                     leading=11.5, textColor=WHITE),
    "cell_h":     st("cell_h", fontName="Arial-Bold", fontSize=8.5,
                     leading=11.5, textColor=FOREST_DK),
    "quote":      st("quote", fontName="Georgia-Italic", fontSize=11,
                     textColor=FOREST, alignment=TA_CENTER, leading=15,
                     spaceBefore=4, spaceAfter=4),
    "mono":       st("mono", fontName="Courier", fontSize=7.6, leading=10,
                     textColor=FOREST_DK),
    "bullet":     st("bullet", fontName="Arial", fontSize=9.5, leading=13, leftIndent=12,
                     bulletIndent=0, spaceAfter=3),
    "toc_t":      st("toc_t", fontName="Arial-Bold", fontSize=10.5,
                     textColor=FOREST_DK, spaceAfter=2),
    "toc_s":      st("toc_s", fontName="Arial", fontSize=9, textColor=MUTED, spaceAfter=8),
}


# ------------------------------------------------------------- helpers ----
def make_doc(path, top=20*mm, title="KoreNation"):
    return SimpleDocTemplate(
        path, pagesize=A4,
        leftMargin=18*mm, rightMargin=18*mm,
        topMargin=top, bottomMargin=20*mm,
        title=title, author="Kore Collective (Pty) Ltd",
        subject="Quantum Sovereign Edition v7.7.7",
    )


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


CANONICAL_SOURCES = [
    ("KoreNet Bible", "docs/KORENET_BIBLE.md"),
    ("KoreNation Bible", "docs/KORENATION_BIBLE.md"),
    ("Genesis Block 07 / LIFE blueprint",
     "docs/Genesis_Block_07_LIFE_Sovereign_Monetary_Layer_Top100.md"),
    ("Omega Capability Catalogue",
     "KoreNet.OmegaEngine/EndState/OmegaCapabilityCatalogue.cs"),
    ("Canonical Asset Registry", "docs/CANONICAL_ASSET_REGISTRY.md"),
    ("Blockchain Asset Registry", "docs/BLOCKCHAIN_ASSET_REGISTRY.md"),
]


def source_register():
    """Source register table with SHA-256 pins of canonical docs."""
    rows = [["Canonical source", "Repository path", "SHA-256"]]
    for label, rel in CANONICAL_SOURCES:
        full = os.path.join(REPO, rel)
        try:
            digest = sha256_of(full)
        except OSError:
            digest = "UNAVAILABLE"
        rows.append([label, rel, digest[:16] + "…" + digest[-12:]
                     if digest != "UNAVAILABLE" else digest])
    rows.append(["Retrieved", TODAY, "Working tree at generation"])
    return tbl(rows, [42 * mm, 78 * mm, 50 * mm])


def M(sources, status, xref=None):
    """Thunk factory — fresh Paragraph per build pass."""
    return lambda: meta_line(sources, status, xref)


def meta_line(sources, status, xref=None):
    """Per-plate/chapter provenance line: sources, status, cross-ref."""
    parts = [f"<b>Sources:</b> {sources}",
             f"<b>Status:</b> {status}"]
    if xref:
        parts.append(f"<b>See:</b> {xref}")
    return p(" &nbsp;·&nbsp; ".join(parts), "small")


def attestation_page(kind):
    """Closing attestation & document-control page."""
    return [
        Paragraph("Attestation & Document Control", S["h1"]),
        p("This volume was prepared by the Kore Collective (Pty) Ltd "
          "documentation cell under the Master Prompt REV 7.7.7 and the "
          "KoreNation brand manifest v1. It records doctrine, design "
          "intent and evidenced state as marked; it is not an "
          "instrument of authority.", "body"),
        tbl([
            ["Document control", "Entry"],
            ["Title", "KoreNation — The " + ("Atlas" if kind == "ATLAS"
                                             else "Bible")],
            ["Document reference", REFS[kind]],
            ["Edition", EDITION],
            ["Prepared", TODAY + " (UTC)"],
            ["Proponent", "Kore Collective (Pty) Ltd — Reg. 2020/118214/07"],
            ["Classification", "CONFIDENTIAL — SOVEREIGN EDITION"],
            ["Status", DISCLAIMER],
        ], [45 * mm, 125 * mm]),
        Spacer(1, 8),
        p("<b>Sovereign quorum.</b> Major resolutions of the Kore "
          "Society Sovereign DAO Cooperative are consented by four "
          "signatories — Bryan Wayne Maiden (Sovereign Principal), "
          "Governor, Kore Society and General Benjii — under the "
          "eternal sovereign seal, committed once and never rolled "
          "back.", "body"),
        tbl([
            ["Signatory", "Role", "Consent"],
            ["Bryan Wayne Maiden", "Sovereign Principal", "______________"],
            ["Governor", "Sovereign governance authority", "______________"],
            ["Kore Society", "DAO Cooperative seat", "______________"],
            ["General Benjii", "Treasury Commander · GBCC", "______________"],
        ], [55 * mm, 75 * mm, 40 * mm]),
        Spacer(1, 8),
        Paragraph("Revision history", S["h2"]),
        tbl([
            ["Rev", "Date", "Change"],
            ["7.7.7", TODAY, "First KoreNation master edition — Atlas + Bible"],
        ], [20 * mm, 40 * mm, 110 * mm]),
        Spacer(1, 8),
        Paragraph("Canonical source register", S["h2"]),
        p("SHA-256 pins of the repository documents this volume "
          "reconciles. A pin mismatch on regeneration means a "
          "canonical source changed and this edition must be reissued.",
          "small"),
        source_register(),
    ]


def notice_page(kind):
    """Verso notice: scope, honesty rule, disclaimer."""
    return [
        Paragraph("Notice &amp; Scope", S["h1"]),
        p("This volume is one of a pair: the <b>Atlas</b> is the visual "
          "overview; the <b>Bible</b> is the comprehensive reference. "
          "Both are descriptive records of the KoreNation sovereign "
          "universe at version 7.7.7.", "body_l"),
        p("<b>Evidence discipline.</b> Every section carries a status "
          "mark: <b>DOCTRINE</b> (governing rule), <b>REGISTRY</b> "
          "(declared catalogue), <b>DESIGN INTENT</b> (specified, not "
          "evidenced as operating), <b>PARTIAL</b> (some surfaces "
          "implemented), <b>UNVERIFIED</b> (evidence unresolved), or "
          "<b>VERIFIED &lt;date&gt;</b> (evidence pinned). Where "
          "evidence is missing, this record says so — it never "
          "substitutes assertion for proof.", "body"),
        p("<b>Honesty rule.</b> Discovered implementations are evidence "
          "that work exists, not that it satisfies a requirement. "
          "Declared endpoints are not proof of operation. Helm "
          "manifests are intent, not deployment evidence. On-chain "
          "figures carry their verification date or they are not "
          "stated.", "body"),
        tbl([
            ["Field", "Entry"],
            ["Document", "KoreNation — The " +
             ("Atlas" if kind == "ATLAS" else "Bible")],
            ["Reference", REFS[kind]],
            ["Edition", EDITION],
            ["Classification", "CONFIDENTIAL — SOVEREIGN EDITION"],
        ], [45 * mm, 125 * mm]),
        Spacer(1, 10),
        p(DISCLAIMER + ".", "quote"),
        p("Kore Collective (Pty) Ltd · Reg. 2020/118214/07 · "
          "docs.korenet.cloud", "small"),
    ]


def tbl(data, widths, header=True):
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.5, LINE_C),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), FOREST_DK))
        for r in range(1, len(data)):
            if r % 2 == 0:
                style.append(("BACKGROUND", (0, r), (-1, r), PAPER))
    for r in range(len(data)):
        for c in range(len(widths)):
            sty = S["cell_b"] if (header and r == 0) else S["cell"]
            data[r][c] = Paragraph(str(data[r][c]), sty)
    t.setStyle(TableStyle(style))
    return t


def banner(name, ratio):
    """Center-crop a square hero PNG into a wide banner."""
    src = os.path.join(HEROES, name)
    dst = os.path.join(BANNERS, f"{name.replace('.png','')}_r{str(ratio).replace('.','_')}.jpg")
    if not os.path.exists(dst):
        im = PILImage.open(src).convert("RGB")
        w, h = im.size
        ch = int(w / ratio)
        top = max(0, (h - ch) // 2)
        im.crop((0, top, w, top + ch)).resize(
            (1200, int(1200 / ratio))).save(dst, "JPEG", quality=75,
                                           optimize=True)
    return dst


def brand(src, px):
    """Cached thumbnail of a KoreNation brand asset, `px` wide."""
    name = os.path.splitext(os.path.basename(src))[0]
    dst = os.path.join(BANNERS, f"{name}_{px}px.png")
    if not os.path.exists(dst):
        im = PILImage.open(src)
        if im.mode == "RGBA":
            bbox = im.getchannel("A").getbbox()
            if bbox:
                im = im.crop(bbox)
        r = px / im.size[0]
        im.convert("RGBA" if "A" in im.getbands() or im.mode == "P"
                   else "RGB").resize(
            (px, max(1, int(im.size[1] * r))), PILImage.LANCZOS
        ).save(dst, optimize=True)
    return dst


def hero_img(name, ratio, width=None):
    """Plate art: banner crop framed like a mounted plate."""
    path = banner(name, ratio)
    w = width or CW
    h = w / ratio
    img = Image(path, width=w, height=h)
    t = Table([[img]], colWidths=[w])
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.9, NAVY_DK),
        ("LINEBEFORE", (0, 0), (0, -1), 2.2, GOLD_DK),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    return t


def plate(num, title, sub, blocks, meta=None):
    el = [
        Paragraph(f"PLATE {num:02d}", S["plate_no"]),
        Paragraph(title, S["plate_title"]),
        Paragraph(sub, S["plate_sub"]),
    ]
    if meta:
        el.append(meta)
    el += blocks
    return el


def p(txt, style="body"):
    return Paragraph(txt, S[style])


# ------------------------------------------------------- vector diagrams --
def _txt(d, x, y, s, size=8, color=WHITE, bold=False, anchor="middle"):
    fn = "Arial-Bold" if bold else "Arial"
    d.add(String(x, y, s, fontName=fn, fontSize=size,
                 fillColor=color, textAnchor=anchor))


def _box(d, x, y, w, h, label, fill=FOREST, tcolor=WHITE, fs=8, sub=None):
    d.add(Rect(x, y, w, h, fillColor=fill, strokeColor=INK, strokeWidth=0.7))
    if sub:
        _txt(d, x + w / 2, y + h - fs - 3, label, fs, tcolor, True)
        _txt(d, x + w / 2, y + h / 2 - fs / 2 - 1, sub, fs - 1.5,
             colors.HexColor("#e8ecf4"))
    else:
        _txt(d, x + w / 2, y + h / 2 - fs * 0.36, label, fs, tcolor, True)


def _arrow(d, x1, y1, x2, y2, color=GOLD, w=1.4):
    d.add(Line(x1, y1, x2, y2, strokeColor=color, strokeWidth=w))
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    s = 2.6
    p1 = (x2 - s * math.cos(ang - 0.45), y2 - s * math.sin(ang - 0.45))
    p2 = (x2 - s * math.cos(ang + 0.45), y2 - s * math.sin(ang + 0.45))
    d.add(Polygon([x2, y2, p1[0], p1[1], p2[0], p2[1]],
                  fillColor=color, strokeColor=color))


# ---- plate diagrams ------------------------------------------------------
def diag_universe():
    """Stacked sovereignty pyramid: authority → instruments."""
    d = Drawing(CW, 96 * mm)
    layers = [
        ("AUTHORITY", "Kore Society Sovereign DAO Cooperative", FOREST_DK, 150),
        ("QUORUM", "Bryan Wayne Maiden · Governor · Kore Society · General Benjii", FOREST, 158),
        ("PLATFORM", "KoreNet Omega Ultra v7.7.7 — 272 services", colors.HexColor("#003070"), 166),
        ("SOVEREIGN LAYER", "KoreNation — passports · citizenship · jurisdiction", colors.HexColor("#004080"), 174),
        ("PROGRAMMES", "Sahara Sands · RRR · Afri-Commodity Nexus · Satoshi Settlement · AFRA-AID · LIFE · Genesis 07", SAND, 160),
        ("INSTRUMENTS", "Monetary Layer v2 · KoreChain 7777 · KoreBTC · LICK · UETR", COPPER, 140),
    ]
    y = 88 * mm
    for i, (tag, name, col, wdt) in enumerate(layers):
        x = (CW - wdt * mm) / 2
        _box(d, x, y, wdt * mm, 11 * mm, f"{tag}  —  {name}", col, fs=8.5)
        if i < len(layers) - 1:
            _arrow(d, CW / 2, y, CW / 2, y - 2.2 * mm)
        y -= 14.6 * mm
    return d


def diag_quorum():
    """Four signatories around the sovereign seal."""
    d = Drawing(CW, 78 * mm)
    cx, cy = CW / 2, 39 * mm
    sigs = [("Bryan Wayne Maiden", "SOVEREIGN PRINCIPAL", -1, 1),
            ("Governor", "GOVERNANCE", 1, 1),
            ("Kore Society", "DAO COOPERATIVE", -1, -1),
            ("General Benjii", "TREASURY · GBCC", 1, -1)]
    for name, role, sx, sy in sigs:
        bx = cx + sx * 62 * mm - 30 * mm
        by = cy + sy * 24 * mm - 8 * mm
        _box(d, bx, by, 60 * mm, 16 * mm, name, FOREST, fs=9, sub=role)
        sx0 = bx + 60 * mm if sx < 0 else bx
        tx = cx - 19 * mm if sx < 0 else cx + 19 * mm
        ty = cy + 9 * mm if sy > 0 else cy - 9 * mm
        sy0 = by if sy > 0 else by + 16 * mm
        _arrow(d, sx0, sy0, tx, ty)
    d.add(Circle(cx - 17 * mm, cy - 8.5 * mm, 17 * mm,
                 fillColor=GOLD, strokeColor=FOREST_DK, strokeWidth=1))
    _txt(d, cx, cy + 1.5 * mm, "ETERNAL", 9, FOREST_DK, True)
    _txt(d, cx, cy - 2.5 * mm, "SEAL", 9, FOREST_DK, True)
    _txt(d, cx, cy - 8 * mm, "irreversible", 7, FOREST_DK)
    _txt(d, cx, 8 * mm, "4-of-4 LICK-SOVEREIGN_SEAL consent required — committed once, never rolled back",
         8, MUTED)
    return d


def diag_korenet():
    """6-layer payment stack."""
    d = Drawing(CW, 92 * mm)
    layers = [
        ("L5", "Product Integration", "KoreVault · KoreCard · KoreNet", GOLD),
        ("L4", "Payment Execution", "PaymentExecutionEscrow.sol", COPPER),
        ("L3", "Merge & Reconcile", "ReconciliationEscrow.sol", SAND),
        ("L2", "Ledger Posting", "LedgerPostingEscrow.sol", FOREST),
        ("L1", "Settlement Posting", "SARBSettlementEscrow / CrossBorderEscrow", colors.HexColor("#003070")),
        ("L0", "Account Validation", "AccountValidationEscrow.sol", FOREST_DK),
    ]
    y = 84 * mm
    for tag, name, sub, col in layers:
        _box(d, 12 * mm, y, 96 * mm, 10.5 * mm, f"{tag} · {name} — {sub}",
             col, fs=8.5)
        _arrow(d, CW / 2, y, CW / 2, y - 2.4 * mm)
        y -= 13.4 * mm
    _txt(d, CW / 2, 6 * mm,
         "MasterEscrowController orchestrates; failure at any layer = atomic rollback of all prior layers",
         8, MUTED)
    return d


def diag_korenation():
    """Hub-and-spoke sovereign layer."""
    d = Drawing(CW, 84 * mm)
    cx, cy = CW / 2, 42 * mm
    _box(d, cx - 34 * mm, cy - 9 * mm, 68 * mm, 18 * mm,
         "KORENATION", FOREST_DK, fs=10, sub="sovereign layer v7.7.7")
    spokes = [("GLOBAL PASSPORT", -1, 1), ("CITIZENSHIP", 1, 1),
              ("JURISDICTION & REGULATION", -1, -1),
              ("GOVERNANCE", 1, -1), ("GO-LIVE MACHINERY", 0, 1)]
    pos = [(-1, 1, 8 * mm, 62 * mm), (1, 1, CW - 68 * mm, 62 * mm),
           (-1, -1, 8 * mm, 12 * mm), (1, -1, CW - 68 * mm, 12 * mm),
           (0, 1, cx - 30 * mm, 66 * mm)]
    for (name, sx, sy), (px, py, bx, by) in zip(spokes, pos):
        _box(d, bx, by, 60 * mm, 12 * mm, name, FOREST, fs=8.5)
        _arrow(d, bx + 30 * mm if sx <= 0 else bx, by + 6 * mm,
               cx - (10 if sx < 0 else -10), cy + (9 if sy > 0 else -9))
    return d


def diag_omega():
    """Ascending Omega grade steps."""
    d = Drawing(CW, 92 * mm)
    grades = [
        ("OMEGA", "Genesis & activation", FOREST_DK),
        ("OMEGA ULTRA", "Hyper-scale optimisation", FOREST),
        ("OMEGA INFINITY", "Continuous evolution", colors.HexColor("#003070")),
        ("OMEGA CELESTIAL", "Global infrastructure", colors.HexColor("#004080")),
        ("OMEGA TRANSCENDENTAL", "Symbolic reasoning", SAND),
        ("OMEGA 777", "Multidimensional orchestration", COPPER),
        ("OMEGA FULL", "Universal completeness", GOLD),
        ("OMEGA FINAL", "Verified completion", GOLD_DK),
        ("OMEGA OMEGA", "Master end-state — apex", colors.HexColor("#002050")),
    ]
    n = len(grades)
    gap = 3 * mm
    bw = (CW - (n - 1) * gap) / n
    base_y = 8 * mm
    bh = 9 * mm
    for i, (g, s, col) in enumerate(grades):
        x = i * (bw + gap)
        h = bh + i * 2.6 * mm
        y = base_y
        _box(d, x, y, bw, h, g, col, fs=7.4)
        _txt(d, x + bw / 2, y - 4.4 * mm, s.split()[0] if " " in s else s,
             6.3, MUTED)
        _txt(d, x + bw / 2, y - 8.6 * mm, " ".join(s.split()[1:]) or " ",
             6.3, MUTED)
    _txt(d, CW / 2, 2 * mm,
         "Cumulative tiers: Omega-20 → 30 → 40 → 50 → Advanced register (A01–A16) — evidence-gated, never asserted",
         7.5, MUTED)
    return d


def diag_genesis():
    """Canonical KoreNation.Genesis state machine (KoreNationGenesisState)."""
    d = Drawing(CW, 66 * mm)
    steps = [("DORMANT", "pre-genesis"), ("GENESIS_ANCHORED", "GB07 on KoreChain"),
             ("PARTICIPANTS_ENROLLED", "KoreID certified"),
             ("SATOSHI_ARMED", "engine pre-flight"), ("LIVE", "fully operational")]
    bw = 28 * mm
    gap = (CW - 5 * bw) / 4
    y = 38 * mm
    for i, (s, sub) in enumerate(steps):
        x = i * (bw + gap)
        col = FOREST_DK if i == len(steps) - 1 else FOREST
        _box(d, x, y, bw, 13 * mm, s, col, fs=8, sub=sub)
        if i < 4:
            _arrow(d, x + bw, y + 6.5 * mm, x + bw + gap - 1 * mm,
                   y + 6.5 * mm)
    _txt(d, CW / 2, 24 * mm,
         "Ordered, no skips: DORMANT → GENESIS_ANCHORED → PARTICIPANTS_ENROLLING → ENROLLED → CORRIDORS_ACTIVATING → ACTIVE → SATOSHI_ARMING → ARMED → LIVE",
         7.5, MUTED)
    _txt(d, CW / 2, 17 * mm,
         "Transitions emit immutable audit events anchored to KoreChain · emergency SUSPENDED/HALTED multi-sig only",
         8, MUTED)
    _txt(d, CW / 2, 9 * mm,
         "Launch quorum: Commander + Operator + Treasurer (3 signatures) · GenesisBlock07.Module anchor API reports UNVERIFIED",
         8, MUTED)
    return d


def diag_life():
    """LIFE cycle: identity→trust→governance→value→exchange→prosperity."""
    d = Drawing(CW, 84 * mm)
    cx, cy = CW / 2, 44 * mm
    r = 27 * mm
    import math
    nodes = ["IDENTITY", "TRUST", "GOVERNANCE", "VALUE", "EXCHANGE",
             "PROSPERITY"]
    pts = []
    for i, n in enumerate(nodes):
        a = math.pi / 2 - i * math.pi / 3
        x = cx + r * math.cos(a)
        y = cy + r * math.sin(a)
        pts.append((x, y))
        _box(d, x - 17 * mm, y - 6 * mm, 34 * mm, 12 * mm, n, FOREST, fs=8)
    for i in range(6):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % 6]
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        dx, dy = mx - cx, my - cy
        L = math.hypot(dx, dy) or 1
        ex, ey = mx - dx / L * 4 * mm, my - dy / L * 4 * mm
        _arrow(d, x1 + (x2 - x1) * 0.28, y1 + (y2 - y1) * 0.28,
               ex, ey, color=GOLD, w=1.2)
    _box(d, cx - 20 * mm, cy - 7 * mm, 40 * mm, 14 * mm, "L.I.F.E.",
         GOLD, FOREST_DK, fs=10, sub="Life·Intel·Finance·Exchange")
    return d


def diag_monetary():
    """Monetary Layer v2: reserves → contract → M1/M2."""
    d = Drawing(CW, 74 * mm)
    _box(d, 14 * mm, 52 * mm, 60 * mm, 11 * mm,
         "ATTESTED RESERVES", colors.HexColor("#7a5200"), fs=9)
    _arrow(d, CW / 2 - 12 * mm, 52 * mm, CW / 2 - 12 * mm, 45 * mm)
    _arrow(d, CW / 2 + 12 * mm, 45 * mm, CW / 2 + 12 * mm, 52 * mm)
    _txt(d, CW / 2 - 12 * mm - 3 * mm, 47.5 * mm, "issue", 7, MUTED,
         anchor="end")
    _txt(d, CW / 2 + 12 * mm + 3 * mm, 47.5 * mm, "retire", 7, MUTED,
         anchor="start")
    _box(d, CW / 2 - 45 * mm, 34 * mm, 90 * mm, 11 * mm,
         "MonetaryLayerV2 · 0x0165878A…2Eb8F", FOREST_DK, fs=9,
         sub="KoreChain-7777 · reserve-backed")
    _arrow(d, CW / 2, 34 * mm, CW / 2, 27 * mm)
    _box(d, CW / 2 - 38 * mm, 16 * mm, 30 * mm, 11 * mm,
         "M1 · KoreStable v2", FOREST, fs=9)
    _box(d, CW / 2 + 8 * mm, 16 * mm, 30 * mm, 11 * mm,
         "M2", FOREST, fs=9)
    _txt(d, CW / 2, 6 * mm,
         "Issuance only against attested reserves · retirement = contract-enforced burn · all anchored on-chain",
         8, MUTED)
    return d


def diag_tokenomics():
    """Log-scale supply bars for headline assets."""
    d = Drawing(CW, 96 * mm)
    data = [
        ("KUSDv2/DC", 12.3), ("KUBI", 9.0), ("KMIRROR", 9.0),
        ("KTLOCK", 7.6), ("KCARD", 7.3), ("KDAO", 6.6),
        ("KSOV", 8.0), ("KORE", 8.0), ("KSILVER", 5.9),
        ("KBOND", 5.3), ("KGOLD", 4.3), ("wKBTC", 6.0),
    ]
    maxv = 12.6
    y = 88 * mm
    rh = 6.4 * mm
    label_w = 26 * mm
    bar_max = CW - label_w - 16 * mm
    for name, logv in data:
        w = bar_max * (logv / maxv)
        _txt(d, label_w - 2 * mm, y + rh / 2 - 2, name, 7.5, INK,
             anchor="end")
        d.add(Rect(label_w, y, w, rh, fillColor=FOREST, strokeColor=None))
        _txt(d, label_w + w + 2 * mm, y + rh / 2 - 2, f"10^{logv:.1f}",
             7, MUTED, anchor="start")
        y -= rh + 1.6 * mm
    _txt(d, CW / 2, 4 * mm,
         "Bar length = log10(on-chain supply) · KoreChain-7777 · verified by totalSupply() 2026-10-11",
         7.5, MUTED)
    return d


def diag_sahara():
    """Six-subsystem grid."""
    d = Drawing(CW, 66 * mm)
    subs = [("SAHARA TRADEX", "tokenized resource trading", COPPER),
            ("RRR", "resource rights registry", SAND),
            ("AFRI-COMMODITY NEXUS", "continental exchange", FOREST),
            ("UBW ENGINE", "universal basic wealth", GOLD),
            ("AFRICA ECON DASHBOARD", "continental metrics", colors.HexColor("#003070")),
            ("GIRC", "community governance", FOREST_DK)]
    bw = (CW - 9 * mm) / 3
    bh = 17 * mm
    gap = 4.5 * mm
    for i, (name, sub, col) in enumerate(subs):
        r, c = divmod(i, 3)
        x = c * (bw + gap)
        y = 52 * mm - r * (bh + gap)
        _box(d, x, y, bw, bh, name, col, fs=8.5, sub=sub)
    _txt(d, CW / 2, 8 * mm,
         "9 commodities · 5 land types · satellite + ground + chain verification · sahara.korenet.cloud",
         8, MUTED)
    return d


def diag_rrr():
    """Title pipeline."""
    d = Drawing(CW, 56 * mm)
    steps = [("EXTRACT", "concession active"), ("SURVEY", "satellite + ground"),
             ("ANCHOR", "deed on KoreChain"), ("TOKENIZE", "RRGT issued"),
             ("TRADE", "Nexus settlement")]
    bw = 28 * mm
    gap = (CW - 5 * bw) / 4
    y = 30 * mm
    for i, (s, sub) in enumerate(steps):
        x = i * (bw + gap)
        _box(d, x, y, bw, 13 * mm, s, FOREST, fs=9, sub=sub)
        if i < 4:
            _arrow(d, x + bw, y + 6.5 * mm, x + bw + gap - 1 * mm,
                   y + 6.5 * mm)
    _txt(d, CW / 2, 16 * mm,
         "Every parcel: satellite-verified boundaries + blockchain-anchored deed — opaque title becomes legible, portable, contestable",
         8, MUTED)
    return d


def diag_nexus():
    """Continental hub."""
    d = Drawing(CW, 70 * mm)
    cx, cy = CW / 2, 36 * mm
    _box(d, cx - 30 * mm, cy - 8 * mm, 60 * mm, 16 * mm,
         "AFRI-COMMODITY", FOREST_DK, fs=9, sub="NEXUS HUB")
    _txt(d, cx, cy - 14 * mm, "price discovery · matching · settlement", 7.5,
         MUTED)
    corr = [("AfCFTA · 54 STATE PARTIES", -1, 1), ("GOLD · DIAMONDS", 1, 1),
            ("COBALT · LITHIUM", -1, -1), ("OIL · GAS · MINERALS", 1, -1)]
    pos = [(8 * mm, 56 * mm), (CW - 68 * mm, 56 * mm),
           (8 * mm, 8 * mm), (CW - 68 * mm, 8 * mm)]
    for (name, sx, sy), (bx, by) in zip(corr, pos):
        _box(d, bx, by, 60 * mm, 11 * mm, name, FOREST, fs=8)
        _arrow(d, bx + 30 * mm if sx < 0 else bx, by + 5.5 * mm,
               cx - 10 * mm if sx < 0 else cx + 10 * mm,
               cy + (8 if sy > 0 else -8))
    return d


def diag_satoshi():
    """Settlement state machine."""
    d = Drawing(CW, 58 * mm)
    steps = [("CREATED", "idempotency key"), ("LOCKED", "amount sealed"),
             ("VALIDATED", "state asserted"), ("SETTLED", "chain anchored"),
             ("FINAL", "irreversible")]
    bw = 28 * mm
    gap = (CW - 5 * bw) / 4
    y = 32 * mm
    for i, (s, sub) in enumerate(steps):
        x = i * (bw + gap)
        col = COPPER if i == 4 else FOREST
        _box(d, x, y, bw, 13 * mm, s, col, FOREST_DK if i == 4 else WHITE,
             fs=9, sub=sub)
        if i < 4:
            _arrow(d, x + bw, y + 6.5 * mm, x + bw + gap - 1 * mm,
                   y + 6.5 * mm)
    _txt(d, CW / 2, 18 * mm,
         "TransactionId = SHA-256(key|amount|currency|correlationId) · decimal-18 precision · ISO 4217 (+XKN)",
         8, MUTED)
    _txt(d, CW / 2, 11 * mm,
         "FINAL is sealed by KoreChain TxId — replay, tamper and state-skip all fail closed",
         8, MUTED)
    return d


def diag_afraaid():
    """Four-pillar citizen card."""
    d = Drawing(CW, 60 * mm)
    cards = [("INCOME", "KUBI rail · everyday life", COPPER),
             ("HEALTH", "care without cost barriers", FOREST),
             ("EDUCATION", "next-chapter skills", SAND),
             ("PASSPORT", "sovereign programme passport", FOREST_DK)]
    bw = (CW - 13.5 * mm) / 4
    gap = 4.5 * mm
    for i, (name, sub, col) in enumerate(cards):
        x = i * (bw + gap)
        _box(d, x, 38 * mm, bw, 15 * mm, name, col, fs=9, sub=sub)
    _box(d, CW / 2 - 50 * mm, 18 * mm, 100 * mm, 12 * mm,
         "CONNECTED CITIZEN PACKAGE", GOLD, FOREST_DK, fs=9,
         sub="rights · safeguards · accountability published")
    _txt(d, CW / 2, 8 * mm,
         "AFRA Global — pre-operational design under Charter; parameters subject to funding evidence & eligibility law",
         7.5, MUTED)
    return d


def diag_doctrine():
    """Five invariants + gate."""
    d = Drawing(CW, 78 * mm)
    inv = ["NO_KOREID_NO_DATA", "NO_SIGNATURE_NO_TRUST",
           "NO_EVENT_NO_ACTION", "NO_CHAIN_LINK_NO_VALID_STATE",
           "NO_FIELD_WITHOUT_KOREID_REJECT"]
    y = 66 * mm
    for s in inv:
        _box(d, 10 * mm, y, CW - 20 * mm, 9 * mm, s, FOREST, fs=8.5)
        y -= 11.6 * mm
    _box(d, 10 * mm, 8 * mm, CW - 20 * mm, 9 * mm,
         "GATE: KoreID → LICK → EventBus → KoreChain → confirmation phrase + PNR preflight → kill switch",
         COPPER, fs=8)
    return d


# ------------------------------------------------------------- covers -----
def _spaced(cv, x, y, text, font="Arial-Bold", size=10, color=NAVY_DK,
            anchor="middle", tracking=1.6):
    """Letterspaced centred/anchored text via textobject charSpace."""
    cv.saveState()
    cv.setFont(font, size)
    cv.setFillColor(color)
    t = cv.beginText()
    t.setTextOrigin(x, y)
    t.setCharSpace(tracking)
    width = cv.stringWidth(text, font, size) + tracking * (len(text) - 1)
    if anchor == "middle":
        t.setTextOrigin(x - width / 2, y)
    elif anchor == "end":
        t.setTextOrigin(x - width, y)
    t.textLine(text)
    cv.drawText(t)
    cv.restoreState()


def cover_page(kind, hero):
    """House-style cover: masthead, crown wordmark, title, meta, plate art,
    stamped sovereign seal — matching the master sovereign proposals."""
    def draw(cv, doc):
        cv.setFillColor(PAPER)
        cv.rect(0, 0, W, H, fill=1, stroke=0)
        # double frame
        cv.setStrokeColor(NAVY_DK)
        cv.setLineWidth(2.2)
        cv.rect(9 * mm, 9 * mm, W - 18 * mm, H - 18 * mm)
        cv.setStrokeColor(GOLD_DK)
        cv.setLineWidth(0.6)
        cv.rect(12 * mm, 12 * mm, W - 24 * mm, H - 24 * mm)

        # masthead
        _spaced(cv, W / 2, H - 20 * mm, "KORENATION", size=13,
                tracking=2.4)
        cv.setFont("Arial", 7.5)
        cv.setFillColor(MUTED)
        cv.drawCentredString(W / 2, H - 25 * mm,
                             "KORE COLLECTIVE (PTY) LTD  ·  REG. "
                             "2020/118214/07")
        cv.setStrokeColor(GOLD_DK)
        cv.setLineWidth(0.8)
        cv.line(W / 2 - 45 * mm, H - 28.5 * mm,
                W / 2 + 45 * mm, H - 28.5 * mm)

        # crown wordmark
        try:
            cv.drawImage(ImageReader(brand(BRAND_WORDMARK, 620)),
                         W / 2 - 41 * mm, H - 79 * mm, 82 * mm, 55 * mm,
                         mask="auto", preserveAspectRatio=True)
        except Exception as e:
            print("WARNING: cover asset failed:", e)

        # title block
        cv.setFillColor(NAVY_DK)
        cv.setFont("Georgia-Bold", 32)
        cv.drawCentredString(W / 2, H - 95 * mm, kind)
        cv.setFillColor(NAVY)
        cv.setFont("Georgia-Italic", 12)
        cv.drawCentredString(
            W / 2, H - 103 * mm,
            "The visual overview of the KoreNation sovereign universe"
            if kind == "THE ATLAS"
            else "The comprehensive reference — one chapter per topic")
        cv.setStrokeColor(GOLD_DK)
        cv.setLineWidth(0.8)
        cv.line(W / 2 - 22 * mm, H - 107.5 * mm,
                W / 2 + 22 * mm, H - 107.5 * mm)

        # meta block
        cv.setFont("Arial", 8)
        cv.setFillColor(INK)
        ref = ("KRN-ATLAS-20261107-001" if kind == "THE ATLAS"
               else "KRN-BIBLE-20261107-001")
        for i, line in enumerate([
                f"DOCUMENT REFERENCE   {ref}",
                f"PREPARED             {TODAY.upper()}",
                "EDITION              QUANTUM SOVEREIGN · v7.7.7",
                "CLASSIFICATION       CONFIDENTIAL — SOVEREIGN EDITION",
                "STATUS               DESCRIPTIVE ONLY — NO AUTHORITY "
                "CONFERRED"]):
            cv.drawCentredString(W / 2, H - (114 + i * 5.2) * mm, line)

        # plate art band
        band_x, band_y, band_w, band_h = 20 * mm, 30 * mm, 170 * mm, 50 * mm
        cv.setFillColor(WHITE)
        cv.rect(band_x, band_y, band_w, band_h, fill=1, stroke=0)
        cv.setStrokeColor(NAVY_DK)
        cv.setLineWidth(1.1)
        cv.rect(band_x, band_y, band_w, band_h, fill=0, stroke=1)
        cv.setStrokeColor(GOLD_DK)
        cv.setLineWidth(0.5)
        cv.rect(band_x + 1.6 * mm, band_y + 1.6 * mm,
                band_w - 3.2 * mm, band_h - 3.2 * mm, fill=0, stroke=1)
        try:
            hp = banner(hero, band_w / band_h)
            cv.drawImage(ImageReader(hp), band_x + 2.4 * mm,
                         band_y + 2.4 * mm, band_w - 4.8 * mm,
                         band_h - 4.8 * mm, mask="auto",
                         preserveAspectRatio=True)
        except Exception as e:
            print("WARNING: cover asset failed:", e)
        cv.setFont("Arial-Italic", 7.5)
        cv.setFillColor(MUTED)
        cv.drawCentredString(W / 2, band_y - 4.5 * mm,
                             "KoreNation sovereign universe — plate art")

        # stamped sovereign seal, bottom-right
        try:
            cv.drawImage(ImageReader(brand(BRAND_SEAL, 300)),
                         W - 44 * mm, 7 * mm, 24 * mm, 24 * mm,
                         mask="auto", preserveAspectRatio=True)
        except Exception as e:
            print("WARNING: cover asset failed:", e)
        cv.setFont("Arial", 7.5)
        cv.setFillColor(MUTED)
        cv.drawString(14 * mm, 12 * mm, "CONFIDENTIAL")
        cv.drawRightString(W - 47 * mm, 12 * mm,
                           "Kore Collective (Pty) Ltd")
    return draw


def page_footer(cv, doc, kind):
    cv.saveState()
    cv.setStrokeColor(LINE_C)
    cv.line(18 * mm, 14 * mm, W - 18 * mm, 14 * mm)
    cv.setFont("Arial", 7.5)
    cv.setFillColor(MUTED)
    cv.drawString(18 * mm, 9 * mm,
                  "CONFIDENTIAL — DESCRIPTIVE ONLY · KORE COLLECTIVE (PTY) LTD")
    cv.drawRightString(W - 36 * mm, 9 * mm,
                       f"{REFS[kind]} · PAGE {doc.page} OF "
                       f"{PAGE_TOTAL['n']}")
    try:
        cv.drawImage(ImageReader(brand(BRAND_SEAL, 120)),
                     W - 31 * mm, 4 * mm, 11 * mm, 11 * mm, mask="auto",
                     preserveAspectRatio=True)
    except Exception as e:
        print("WARNING: footer seal failed:", e)
    cv.restoreState()


def page_header(cv, doc, kind):
    page_footer(cv, doc, kind)
    try:
        cv.drawImage(ImageReader(brand(BRAND_WORDMARK, 120)),
                     18 * mm, H - 14.5 * mm, 18 * mm, 7 * mm, mask="auto",
                     preserveAspectRatio=True)
    except Exception as e:
        print("WARNING: header wordmark failed:", e)
    _spaced(cv, W - 18 * mm, H - 12.5 * mm, f"KORENATION — {kind}",
            font="Arial-Bold", size=7.5, color=NAVY_DK, anchor="end",
            tracking=1.4)
    cv.setStrokeColor(GOLD_DK)
    cv.setLineWidth(0.6)
    cv.line(18 * mm, H - 16.5 * mm, W - 18 * mm, H - 16.5 * mm)


def _build_with_total(make_doc_fn, make_el, on_first, on_later, path):
    """Two-pass build so footers can print 'PAGE x OF y'.
    Fresh flowables are required per pass — ReportLab flowables are
    consumed by a build, so make_el() regenerates them."""
    import pymupdf
    d1 = make_doc_fn()
    d1.build(make_el(), onFirstPage=on_first, onLaterPages=on_later)
    probe = pymupdf.open(path)
    PAGE_TOTAL["n"] = probe.page_count
    probe.close()
    d2 = make_doc_fn()
    d2.build(make_el(), onFirstPage=on_first, onLaterPages=on_later)


# ============================================================== ATLAS ======
def build_atlas():
    path = os.path.join(HERE, "KORENATION_ATLAS.pdf")

    def make_el():
        el = [PageBreak(), *notice_page("ATLAS"), PageBreak()]

        # contents
        el += [
            Paragraph("Contents", S["h1"]),
            tbl([
                ["#", "Plate", "Focus"],
                ["01", "The KoreNation Universe", "ecosystem map — authority to instruments"],
                ["02", "The Sovereign Order", "DAO · quorum · authority chain"],
                ["03", "KoreNet", "Omega Ultra settlement platform"],
                ["04", "KoreNation", "brand & sovereign layer"],
                ["05", "The Omega Grade Ladder", "quantum sovereign editions"],
                ["06", "Genesis Block 07", "GENESIS-07 origin instrument"],
                ["07", "LIFE", "Life · Intelligence · Finance · Exchange"],
                ["08", "The Monetary Layer v2", "reserve-backed issuance"],
                ["09", "Tokenomics", "canonical asset registry"],
                ["10", "Sahara Sands", "resource repatriation platform"],
                ["11", "RRR", "Resource Rights Registry"],
                ["12", "Afri-Commodity Nexus Hub", "continental exchange"],
                ["13", "Satoshi Settlement", "S.A.T.O.S.H.I. engine"],
                ["14", "AFRA-AID", "the citizen programme"],
                ["15", "Operating Doctrine", "invariants & gates"],
            ], [12 * mm, 62 * mm, 100 * mm]),
            Spacer(1, 5),
            p("Each plate pairs a visual diagram with its facts and "
              "carries its own source/status/cross-reference line. For "
              "full doctrine, contracts, phase tables and module "
              "catalogues, see the companion volume — the KoreNation "
              "Bible.", "small"),
            Spacer(1, 8),
            Paragraph("Canonical source register", S["h2"]),
            p("SHA-256 pins of the repository documents this volume "
              "reconciles — full register and attestation in the Bible.",
              "small"),
            source_register(),
            PageBreak(),
        ]

        PLATE_META = [
            M("docs/KORENATION_BIBLE.md · docs/KORENET_BIBLE.md",
                      "DOCTRINE — ecosystem map", "Bible front matter · Ch.01–14"),
            M("docs/KORENATION_BIBLE.md — quorum & revision doctrine",
                      "DOCTRINE — authority structure", "Bible Ch.01"),
            M("docs/KORENET_BIBLE.md · KoreNet.API · Common.Fabric",
                      "IMPLEMENTED modules; 272-service inventory count — "
                      "per-service launch evidence required", "Bible Ch.02"),
            M("KoreNation.Module korenation.proto · IKoreNationService.cs · "
                      "Common.Fabric KorePassportService",
                      "PARTIAL — proto declares the full surface; implemented "
                      "gRPC exposes health + nation/regulatory domain only",
                      "Bible Ch.03"),
            M("KoreNet.OmegaEngine/EndState/OmegaCapabilityCatalogue.cs",
                      "REGISTRY — evidence-gated; discovered != certifiable",
                      "Bible Ch.04"),
            M("GenesisBlock07.Module · KoreNation.Genesis.Module · "
                      "Genesis Block 07/LIFE blueprint",
                      "UNVERIFIED — anchor API reports productionReady=false / "
                      "GENESIS_EVIDENCE_UNRESOLVED", "Bible Ch.05"),
            M("docs/Genesis_Block_07_LIFE_Sovereign_Monetary_Layer_Top100.md",
                      "DESIGN BLUEPRINT — 100 ranked enhancements", "Bible Ch.06"),
            M("docs/CANONICAL_ASSET_REGISTRY.md",
                      "VERIFIED ON-CHAIN 2026-10-11", "Bible Ch.07"),
            M("docs/CANONICAL_ASSET_REGISTRY.md · "
                      "docs/BLOCKCHAIN_ASSET_REGISTRY.md",
                      "VERIFIED ON-CHAIN 2026-10-11 — honest gaps recorded",
                      "Bible Ch.08"),
            M("KoreNet.API SaharaSandsController.cs · helm/korenet-umbrella "
                      "charts/sahara",
                      "DESIGN INTENT — declared endpoints & ingress manifests; "
                      "trading claims unverified", "Bible Ch.09"),
            M("KoreOrchestrator RRRIntegrationService.cs · helm chart rrr",
                      "DESIGN INTENT — integration surface declared; registry "
                      "operation unverified", "Bible Ch.10"),
            M("KoreOrchestrator AfriCommodityNexusIntegrationService.cs · "
                      "helm chart afri-commodity-nexus",
                      "DESIGN INTENT — exchange specified; operation unverified",
                      "Bible Ch.11"),
            M("SATOSHI.Settlement.Core · EmperorSatoshi.Module "
                      "(READ-ONLY observability)",
                      "IMPLEMENTED settlement state machine · agent surface "
                      "read-only", "Bible Ch.12"),
            M("AFRA Global Charter Art. 3.5 · AFRA-AID programme docs",
                      "PRE-OPERATIONAL DESIGN — parameters subject to funding "
                      "evidence", "Bible Ch.13"),
            M("AGENTS.md · docs/KORENATION_BIBLE.md · fleet manifests",
                      "DOCTRINE — governing rules; go-live claims are declared "
                      "phases, not verified completion", "Bible Ch.14"),
        ]

        plates = [
            plate(1, "The KoreNation Universe", "one sovereign order, many instruments",
                  [hero_img("atlas-constellation.png", 5.1, width=CW),
                   Spacer(1, 4), diag_universe(), Spacer(1, 5),
                   p("Everything resolves to one authority structure: the "
                     "Kore Society Sovereign DAO Cooperative governs through "
                     "a four-signatory quorum; KoreNet moves the value; "
                     "KoreNation declares who may move it, under which law, "
                     "under which seal; the programme instruments carry that "
                     "mandate into human and economic life.", "small")]),
            plate(2, "The Sovereign Order", "authority before architecture",
                  [hero_img("atlas-governance.png", 5.1, width=CW),
                   Spacer(1, 4), diag_quorum(), Spacer(1, 5),
                   tbl([
                       ["Role", "Authority"],
                       ["Bryan Wayne Maiden", "Sovereign Principal"],
                       ["Governor", "Sovereign governance authority"],
                       ["Kore Society", "DAO Cooperative — collective representation"],
                       ["General Benjii", "Treasury Commander · GBCC Authority"],
                       ["GFICH", "Clearing & Truth only — no funds"],
                   ], [55*mm, 115*mm]),
                   Spacer(1, 4),
                   p("Master Prompt REV 7.7.7 is the sole authority — it "
                     "supersedes all prior revisions. Ledger law: SETTLED → "
                     "POSTED → AVAILABLE → SPENDABLE. Doctrine: no "
                     "simulations, fail-closed, double-anchored, LICK-signed, "
                     "evidence-driven.", "small")]),
            plate(3, "KoreNet", "Omega Ultra v7.7.7 — the settlement machine",
                  [hero_img("korenet-api.png", 5.1, width=CW),
                   Spacer(1, 4), diag_korenet(), Spacer(1, 5),
                   p("158+ .NET 10 modules · Python korenet_infrastructure · "
                     "Go/Helm/Kubernetes control plane — a 272-service inventory behind "
                     "KoreNet.API and the Common.Fabric channels "
                     "(microservice-comm · transaction · settlement · "
                     "compliance · notification · krpt); the count is doctrine "
                     "inventory — per-service launch evidence is required "
                     "before READY is claimed. Governance: 12 "
                     "banking layers + 3 omega layers; verdicts Allow · "
                     "AllowWithConditions · Hold · Reject · Escalate · "
                     "KillSwitch.", "small")]),
            plate(4, "KoreNation", "the sovereign layer — who may move value",
                  [hero_img("korenation.png", 5.1, width=CW),
                   Spacer(1, 4), diag_korenation(), Spacer(1, 5),
                   p("Declares who may move value: korenation.proto specifies the "
                     "full surface — nation & jurisdiction, regulatory "
                     "framework, currency & monetary policy, institutions, "
                     "cross-border, tax, sanctions, KYC, Global Passport, "
                     "citizenship, governance and Omega-operations "
                     "domains — but the implemented gRPC service exposes "
                     "health plus the nation/regulatory domain; passport, "
                     "citizenship and governance operations are "
                     "proto-declared, not verified live. The 24-phase / "
                     "18-stage go-live machinery is declared doctrine.",
                     "small")]),
            plate(5, "The Omega Grade Ladder", "quantum sovereign editions",
                  [hero_img("omniview.png", 5.1, width=CW),
                   Spacer(1, 4), diag_omega(), Spacer(1, 5),
                   tbl([
                       ["Grade", "Scope"],
                       ["Omega", "Genesis & activation — ordered, evidence-gated start"],
                       ["OmegaUltra", "Hyper-scale optimisation & resilience"],
                       ["OmegaInfinity", "Continuous capability lifecycle & controlled evolution"],
                       ["OmegaCelestial", "Global infrastructure coordination, jurisdictional mapping"],
                       ["OmegaTranscendental", "Symbolic reasoning, explainable intelligence"],
                       ["Omega777", "Multidimensional financial orchestration"],
                       ["OmegaFull", "Universal completeness verification — evidence-backed"],
                       ["OmegaFinal", "Verified completion & finality"],
                       ["OmegaOmega", "Master end-state evaluation — apex"],
                   ], [38*mm, 132*mm]),
                   Spacer(1, 4),
                   p("Grades are certification-backed: ImplementedBy is "
                     "populated only where a certifiable service exists; "
                     "discovery is evidence work exists, not that it "
                     "satisfies the requirement.", "small")]),
            plate(6, "Genesis Block 07", "GENESIS-07 — the origin instrument",
                  [hero_img("quest.png", 5.1, width=CW),
                   Spacer(1, 4), diag_genesis(), Spacer(1, 5),
                   p("Two systems must be distinguished: KoreNation.Genesis.Module "
                     "carries the canonical nine-state machine (DORMANT "
                     "→ GENESIS_ANCHORED → … → SATOSHI_ARMED → LIVE) "
                     "with append-only transitions and a "
                     "Commander+Operator+Treasurer launch quorum; "
                     "GenesisBlock07.Module is the Day-Zero anchor API — "
                     "it currently reports UNVERIFIED "
                     "(productionReady=false, GENESIS_EVIDENCE_UNRESOLVED) "
                     "and persists no genesis state. Status: UNVERIFIED.",
                     "small")]),
            plate(7, "LIFE", "Life · Intelligence · Finance · Exchange",
                  [hero_img("koreorchestrator.png", 5.1, width=CW),
                   Spacer(1, 4), diag_life(), Spacer(1, 5),
                   p("The sovereign operating-system thesis: identity "
                     "creates trust, trust enables governance, governance "
                     "secures value, value powers exchange, exchange "
                     "supports prosperity, prosperity strengthens LIFE. The "
                     "Genesis Block 07 blueprint defines 100 ranked "
                     "enhancements (E001–E100) across Tiers 0–9.", "small")]),
            plate(8, "The Monetary Layer v2", "reserve-backed issuance",
                  [hero_img("koretreasury.png", 5.1, width=CW),
                   Spacer(1, 4), diag_monetary(), Spacer(1, 5),
                   p("MonetaryLayerV2 on KoreChain-7777 enforces reserve-"
                     "backed M1/M2 issuance and retirement against attested "
                     "reserves; KoreStable v2 is the M1 token. Paired "
                     "contracts: KoreBTCBridge · LockMintBridge · "
                     "SplitForwarder · CentralBankEscrowSystem · "
                     "KoreNetProofOfFundsRegistry — all verified on-chain "
                     "2026-10-11.", "small")]),
            plate(9, "Tokenomics", "the canonical asset registry",
                  [hero_img("korepulse.png", 5.1, width=CW),
                   Spacer(1, 4), diag_tokenomics(), Spacer(1, 5),
                   p("Newest production evidence wins; Hardhat addresses are "
                     "never canonical. KoreChain Mainnet = chain ID 7777; "
                     "KoreBTC is a native UTXO coin. Supplies verified by "
                     "totalSupply() against the production Besu node "
                     "(2026-10-11). KSOVv2 is deployed but never minted; "
                     "KUBI & KMIRROR at 1,000,000,000 target.", "small")]),
            plate(10, "Sahara Sands", "Africa's resources for Africa's people",
                   [hero_img("atlas-jurisdictions.png", 5.1, width=CW),
                    Spacer(1, 4), diag_sahara(), Spacer(1, 5),
                    p("Design intent: a resource-repatriation and African development "
                      "platform — track, trade and repatriate gold, "
                      "diamonds, platinum, cobalt, lithium, copper, "
                      "uranium, oil and gas so wealth benefits African "
                      "communities — specified blockchain-verified, "
                      "transparent, accountable; six subsystems, six "
                      "layers, AfCFTA-aligned. Current surfaces are "
                      "declared status endpoints and event integrations "
                      "(sahara.korenet.cloud ingress manifest); trading "
                      "operation is unverified.", "small")]),
            plate(11, "RRR — Resource Rights Registry", "the ownership backbone",
                   [hero_img("korechain.png", 5.1, width=CW),
                    Spacer(1, 4), diag_rrr(), Spacer(1, 5),
                    p("Design intent: a blockchain registry of mineral and land "
                      "rights — satellite-verified boundaries, "
                      "blockchain-anchored deeds, RRGT rights tokens, "
                      "fractional ownership and secondary markets across "
                      "nine minerals and five land types with tri-layer "
                      "verification. The RRR integration service "
                      "acknowledges requests pending validation; registry "
                      "operation is unverified.", "small")]),
            plate(12, "Afri-Commodity Nexus Hub", "the continental exchange",
                   [hero_img("korebridge.png", 5.1, width=CW),
                    Spacer(1, 4), diag_nexus(), Spacer(1, 5),
                    p("Design intent: a continental commodity exchange and "
                      "price-discovery venue — AfCFTA-aligned across 54 "
                      "state parties (of 55 AU members; Eritrea is not a "
                      "party). Specified so every trade is UETR-traceable "
                      "and LICK-signed, gated by KoreNation jurisdiction "
                      "policy; the integration service validates and "
                      "publishes events — live exchange operation is "
                      "unverified.", "small")]),
            plate(13, "Satoshi Settlement", "S.A.T.O.S.H.I. — digital-asset settlement",
                   [hero_img("koresettlement.png", 5.1, width=CW),
                    Spacer(1, 4), diag_satoshi(), Spacer(1, 5),
                    p("SATOSHI.Settlement.Core is the implemented KoreID settlement "
                      "engine: immutable decimal amount, ISO 4217 "
                      "currency, deterministic TransactionId, append-only "
                      "history, FINAL sealed by KoreChain TxId. "
                      "EmperorSatoshi.Module exposes read-only settlement "
                      "observability; BTC treasury, UTXO and cross-chain "
                      "bridge duties are agent mandate, not implemented "
                      "settlement capability.", "small")]),
            plate(14, "AFRA-AID", "the citizen programme",
                   [hero_img("koreacademy.png", 5.1, width=CW),
                    Spacer(1, 4), diag_afraaid(), Spacer(1, 5),
                    p("Citizen-facing programme of AFRA Global: income for "
                      "everyday life (KUBI rail), healthcare without cost "
                      "barriers, education, and a sovereign programme "
                      "passport — with published rights, safeguards and "
                      "accountability. Pre-operational design under Charter; "
                      "parameters subject to funding evidence and "
                      "eligibility law.", "small")]),
            plate(15, "Operating Doctrine", "the invariants that never bend",
                   [hero_img("sentinel.png", 5.1, width=CW),
                    Spacer(1, 4), diag_doctrine(), Spacer(1, 5),
                    p("Five global invariants, fail-closed. State changes: KoreID → "
                      "LICK → EventBus → KoreChain → confirmation phrase "
                      "+ PNR preflight → kill switch. The Go-Live doctrine "
                      "registry declares a 21-variant LICK band (settlement "
                      "orchestrators carry a different underscore-named "
                      "set — namespace unification pending). Agent fleet at "
                      "quantum-sovereign tier: mTLS 1.3 · JWT RS256 · "
                      "per-agent LICK · Key Vault custody. Go-live: 24 "
                      "declared phases + 18-stage launcher doctrine "
                      "targeting enumerated service subsets; the eternal "
                      "seal is irreversible. Phase 14 declares a "
                      "twelve-framework payload list — other modules carry "
                      "different sets; enforcement is not independently "
                      "evidenced.", "small")]),
        ]
        for i, pl in enumerate(plates):
            el += pl[:3] + [PLATE_META[i](), Spacer(1, 2)] + pl[3:]
            el.append(PageBreak())

        el += attestation_page("ATLAS")
        return el

    _build_with_total(
        lambda: make_doc(path, title="KoreNation Atlas — The Atlas"),
        make_el, cover_page("THE ATLAS", "atlas-cover.png"),
        lambda c, d: page_header(c, d, "ATLAS"), path)
    return path


# ============================================================== BIBLE =====
CHAPTERS = []


def bible_chapter(num, title, sub, hero, blocks, meta=None):
    CHAPTERS.append((num, title, sub, hero, blocks, meta))


CH_META = {
    "00": M("docs/KORENATION_BIBLE.md · docs/KORENET_BIBLE.md",
                    "DOCTRINE — ecosystem map", "Atlas Plate 01"),
    "01": M("docs/KORENATION_BIBLE.md — quorum & revision doctrine",
                    "DOCTRINE — authority structure", "Atlas Plate 02"),
    "02": M("docs/KORENET_BIBLE.md · KoreNet.API · Common.Fabric",
                    "IMPLEMENTED modules; 272-service count is inventory "
                    "doctrine", "Atlas Plate 03"),
    "03": M("KoreNation.Module korenation.proto · IKoreNationService.cs · "
                    "Common.Fabric KorePassportService",
                    "PARTIAL — proto declares full surface; implemented "
                    "gRPC exposes health + nation/regulatory domain",
                    "Atlas Plate 04"),
    "04": M("KoreNet.OmegaEngine/EndState/OmegaCapabilityCatalogue.cs",
                    "REGISTRY — evidence-gated; discovered != certifiable",
                    "Atlas Plate 05"),
    "05": M("GenesisBlock07.Module · KoreNation.Genesis.Module · "
                    "Genesis Block 07/LIFE blueprint",
                    "UNVERIFIED — GenesisBlock07 reports "
                    "GENESIS_EVIDENCE_UNRESOLVED; KoreNation.Genesis "
                    "state machine is canonical", "Atlas Plate 06"),
    "06": M("docs/Genesis_Block_07_LIFE_Sovereign_Monetary_Layer_Top100.md",
                    "DESIGN BLUEPRINT — 100 ranked enhancements",
                    "Atlas Plate 07"),
    "07": M("docs/CANONICAL_ASSET_REGISTRY.md",
                    "VERIFIED ON-CHAIN 2026-10-11", "Atlas Plate 08"),
    "08": M("docs/CANONICAL_ASSET_REGISTRY.md · "
                    "docs/BLOCKCHAIN_ASSET_REGISTRY.md",
                    "VERIFIED ON-CHAIN 2026-10-11 — honest gaps recorded",
                    "Atlas Plate 09"),
    "09": M("KoreNet.API SaharaSandsController.cs · helm "
                    "charts/sahara",
                    "DESIGN INTENT — declared endpoints; trading "
                    "unverified", "Atlas Plate 10"),
    "10": M("KoreOrchestrator RRRIntegrationService.cs · helm rrr",
                    "DESIGN INTENT — registry operation unverified",
                    "Atlas Plate 11"),
    "11": M("KoreOrchestrator AfriCommodityNexusIntegrationService.cs",
                    "DESIGN INTENT — exchange specified; operation "
                    "unverified", "Atlas Plate 12"),
    "12": M("SATOSHI.Settlement.Core · EmperorSatoshi.Module "
                    "(READ-ONLY)",
                    "IMPLEMENTED settlement engine · agent read-only",
                    "Atlas Plate 13"),
    "13": M("AFRA Global Charter Art. 3.5",
                    "PRE-OPERATIONAL DESIGN", "Atlas Plate 14"),
    "14": M("AGENTS.md · docs/KORENATION_BIBLE.md · fleet manifests",
                    "DOCTRINE — go-live phases declared, completion "
                    "unverified", "Atlas Plate 15"),
}


def build_bible():
    path = os.path.join(HERE, "KORENATION_BIBLE.pdf")

    def make_el():
        CHAPTERS.clear()
        register_chapters()
        el = [PageBreak(), *notice_page("BIBLE"), PageBreak()]

        # front matter
        el += [
            Paragraph("How to read the Bible", S["h1"]),
            p("This volume is the comprehensive companion to the Atlas. Each "
              "chapter treats one topic of the KoreNation universe in "
              "depth: its mandate, its machinery, its invariants and its "
              "place in the sovereign order. Where the Atlas shows the "
              "shape, the Bible gives the substance. All doctrine descends "
              "from the canonical sources — the KoreNet Bible, the KoreNation "
              "Bible, the Genesis Block 07 blueprint, the Omega Capability "
              "Catalogue and the canonical asset registry — reconciled at "
              "version 7.7.7.", "body_l"),
            Spacer(1, 8),
            tbl([["#", "Chapter", "Topic"]] +
                [[n, t, s] for n, t, s, _, _, _ in CHAPTERS],
                [12 * mm, 80 * mm, 78 * mm]),
            PageBreak(),
            Paragraph("Canonical source register", S["h1"]),
            p("SHA-256 pins of the repository documents this volume "
              "reconciles. A pin mismatch on regeneration means a "
              "canonical source changed and this edition must be "
              "reissued.", "small"),
            source_register(),
            PageBreak(),
        ]

        for num, title, sub, hero, blocks, meta in CHAPTERS:
            meta = meta or (CH_META[num]() if num in CH_META else None)
            el += [
                Paragraph(f"CHAPTER {num}", S["plate_no"]),
                Paragraph(title, S["plate_title"]),
                Paragraph(sub, S["plate_sub"]),
                hero_img(hero, 5.8, width=CW),
                Spacer(1, 3),
            ]
            if meta:
                el.append(meta)
                el.append(Spacer(1, 2))
            for b in blocks:
                el.append(b)
            el.append(PageBreak())

        el += attestation_page("BIBLE")
        return el

    _build_with_total(
        lambda: make_doc(path, top=24*mm,
                         title="KoreNation Bible — The Bible"),
        make_el, cover_page("THE BIBLE", "korenation.png"),
        lambda c, d: page_header(c, d, "BIBLE"), path)
    return path
    _build_with_total(
        lambda: make_doc(path, top=24*mm,
                         title="KoreNation Bible — The Bible"),
        el, cover_page("THE BIBLE", "korenation.png"),
        lambda c, d: page_header(c, d, "BIBLE"), path)
    return path


def register_chapters():
    bible_chapter("00", "The KoreNation Universe",
                  "one sovereign order, many instruments — the map",
                  "atlas-constellation.png",
                  [
        p("<b>Mandate.</b> The KoreNation universe is one sovereign "
          "order expressed through many instruments. At the apex "
          "sits the Kore Society Sovereign DAO Cooperative — the "
          "institutional authority governed through a "
          "four-signatory quorum. Beneath it, KoreNet moves value "
          "across rails and ledgers; KoreNation declares who may "
          "move it, under which law, under whose seal and with "
          "which passport. The programme instruments — Sahara "
          "Sands, RRR, the Afri-Commodity Nexus Hub, Satoshi "
          "Settlement, AFRA-AID, LIFE and Genesis Block 07 — carry "
          "that mandate into human and economic life, settled "
          "through the Monetary Layer v2 and the canonical "
          "tokenomics registry."),
        p("<b>Reading order.</b> This Bible proceeds from authority "
          "to instruments: Ch.01 the sovereign order, Ch.02 KoreNet, "
          "Ch.03 KoreNation, Ch.04 the Omega grade ladder, Ch.05 "
          "Genesis Block 07, Ch.06 LIFE, Ch.07 the Monetary Layer "
          "v2, Ch.08 tokenomics, Ch.09–11 the resource programmes, "
          "Ch.12 Satoshi Settlement, Ch.13 AFRA-AID and Ch.14 the "
          "operating doctrine. The companion Atlas plates mirror "
          "this order visually."),
    ])

    bible_chapter("01", "The Sovereign Order",
                  "Kore Society Sovereign DAO Cooperative · Kore Collective · the quorum",
                  "atlas-governance.png",
                  [
        p("<b>Mandate.</b> The Kore Society Sovereign DAO Cooperative is "
          "the institutional authority of the KoreNation — the "
          "cooperative seat that governs the ecosystem under the "
          "constitutional mandate of the Kore Collective (Pty) Ltd "
          "(Reg. 2020/118214/07). It is the fourth signatory of the "
          "sovereign quorum and the institutional ratifier of major "
          "resolutions."),
        tbl([
            ["Role", "Authority"],
            ["Bryan Wayne Maiden", "Sovereign Principal — founder"],
            ["Governor", "Sovereign governance authority"],
            ["Kore Society", "Collective representation — DAO Cooperative seat"],
            ["General Benjii", "Treasury Commander · GBCC Authority"],
            ["GFICH", "Clearing & Truth only — no funds"],
        ], [45 * mm, 125 * mm]),
        p("<b>Revision doctrine.</b> Master Prompt REV 7.7.7 is the sole "
          "authority — it supersedes all prior revisions, invalidates "
          "prior mandates, binds treasury, compliance, operations and "
          "ledger to the authority chain, and terminates only when the "
          "ledger reaches SPENDABLE with confirmation logged and the "
          "case closed. Phases: Authority Lock → Ledger Convergence → "
          "Notifications & Preadvice → Sentinel Enforcement."),
    ])

    bible_chapter("02", "KoreNet",
                  "Omega Ultra v7.7.7 — universal payment gateway & settlement",
                  "korenet-api.png",
                  [
        p("<b>Mandate.</b> KoreNet is a sovereign-grade financial "
          "orchestration platform for high-value cross-border "
          "settlements, multi-rail banking connectivity, institutional "
          "vault management, and the bridge between fiat banking and "
          "distributed ledger technology."),
        p("<b>Topology.</b> External banks and clients reach KoreNet.API "
          "(JWT + LICK auth, transfer orchestration). The Governance "
          "Pipeline (12 banking layers + 3 omega layers) evaluates every "
          "money-moving operation; KoreNet.TransactionGate re-evaluates "
          "at the Settlement Release Gate. The Rail Dispatcher selects "
          "domestic and international rails (SWIFT, RTGS, SAMOS, SEPA, "
          "Fedwire, CHAPS, CIPS, NPP, blockchain). Common.Fabric routes "
          "all inter-module traffic over Hyperledger Fabric channels: "
          "microservice-comm, transaction-channel, settlement-channel, "
          "compliance-channel, notification-channel, krpt-channel."),
        p("<b>The 6-layer payment architecture.</b> Every value-bearing "
          "transaction flows through strictly ordered layers, each "
          "protected by an escrow smart contract and a governance gate, "
          "with atomic rollback on failure:"),
        tbl([
            ["#", "Layer", "Escrow contract"],
            ["0", "Account Validation — 0-value probe confirms account exists", "AccountValidationEscrow.sol"],
            ["1", "Settlement Posting — funds move to settlement/nostro; bank clears", "SARBSettlementEscrow.sol / CrossBorderEscrow.sol"],
            ["2", "Ledger Posting — common ledger only after settlement clears", "LedgerPostingEscrow.sol"],
            ["3", "Merge & Reconcile — ledger reconciled with account", "ReconciliationEscrow.sol"],
            ["4", "Payment Execution — payment references ledger tx", "PaymentExecutionEscrow.sol"],
            ["5", "Product Integration — KoreVault / KoreCard / KoreNet pull", "ProductSyncEscrow.sol"],
        ], [10 * mm, 100 * mm, 60 * mm]),
        p("<b>Doctrine.</b> No simulations in production. Fail-closed. "
          "Evidence-driven — every material action produces a "
          "cryptographic artefact (LICK signature, UETR anchor, ledger "
          "row, MT message, PDF pack, chain proof). Policy-gated. "
          "Audit-anchored — state double-anchored in the relational "
          "ledger and on KoreChain."),
        p("<b>Scale.</b> 158+ .NET 10 service modules, the Python "
          "korenet_infrastructure layer, and the Go/Helm/Kubernetes "
          "control plane — 272 services in total, an inventory "
          "count, not a verified-live census. Go-Live doctrine: KORS "
          "treats the fleet as first-class and the launcher gates on "
          "per-service READY evidence."),
    ])

    bible_chapter("03", "KoreNation",
                  "the sovereign layer — citizenship, passport, jurisdiction",
                  "korenation.png",
                  [
        p("<b>Mandate.</b> Where KoreNet moves value, KoreNation declares "
          "who is allowed to move it, under whose law, under whose seal, "
          "and with which passport. It is the constitutional layer — "
          "its policy decisions supersede every optimisation, AI "
          "advisory and operator preference."),
        p("<b>Surfaces.</b> KoreNation.Module declares gRPC + REST "
          "(korenation.proto) and IKoreNationService covers nation & "
          "jurisdiction, regulatory framework, currency & monetary "
          "policy, financial institutions, cross-border operations, "
          "tax & reporting, sanctions & restrictions and KYC "
          "standards. korenation.proto additionally declares Global "
          "Passport, citizenship, governance, cross-module integration "
          "and Omega-Omega-Prime-Infinity operations — but the "
          "implemented gRPC service currently overrides GetHealth "
          "only; those domains are proto-declared design surface, "
          "not verified live."),
        p("<b>Global Passport (design surface).</b> The declared model "
          "binds a KoreID to an entity — Individual, Legal, "
          "Institution, SovereignNode or AI-Agent — with roles, "
          "clearance and jurisdictions; lifecycle Created → Enriched "
          "→ Validated → Active → Revoked with KoreChain anchoring "
          "and one-block revocation. The implemented "
          "Common.Fabric KorePassportService instead issues "
          "ID-timestamped passports as HmacSha256 JWTs (issuer "
          "korenet.cloud, 24h expiry) with clearance mapped to "
          "transaction-limit tiers 1–5. The 1–10 bound, ≥9 sovereign "
          "rule, lifecycle states and chain anchoring are specified, "
          "not evidenced."),
        p("<b>Citizenship (design surface).</b> The declared membership "
          "layer grants access to KoreVault, KoreCard, Vale, KorePay, "
          "OmniView and the wider ecosystem, with LICK-signed "
          "clearance changes; AI agents are specified to present a "
          "SymbolicPassport and pass Hummingbird behavioural checks. "
          "No implemented citizenship service was evidenced in this "
          "edition."),
        p("<b>Operating mode (declared posture).</b> The doctrine enum is "
          "MILITARY_GRADE | CELESTIAL_SOVEREIGN | QUANTUM_PRIMEVAL | "
          "GRANDMASTER with GodMode, SovereignOverride and "
          "SuperAdminOverride TRUE and simulation permanently "
          "blocked — declared flags, runtime state not independently "
          "verified. LICK variants: the Go-Live doctrine registry "
          "declares a 21-name hyphenated sovereign band "
          "(LICK-SOVEREIGN, LICK-SOVEREIGN_SEAL, LICK-CELESTIAL, "
          "LICK-OMEGA777, LICK-GODMODE, LICK-ETERNAL, …); settlement "
          "orchestrators carry a different underscore-named 21-set "
          "and LICK.Module exposes eight capability variants — the "
          "namespace is not unified."),
    ])

    bible_chapter("04", "The Omega Grade Ladder",
                  "quantum sovereign editions — the capability registry",
                  "omniview.png",
                  [
        p("<b>Mandate.</b> The Omega grades are cumulative capability "
          "tiers of the KoreNation standard. The canonical registry "
          "(KoreNet.OmegaEngine, OmegaCapabilityCatalogue) declares "
          "requirements and records discoveries; it never asserts that a "
          "discovered module satisfies a requirement — that verdict "
          "belongs to the OmegaOmega evaluator over real evidence."),
        tbl([
            ["Grade", "Id", "Scope"],
            ["Omega", "OMEGA-08", "Genesis & activation — ordered, evidence-gated start"],
            ["OmegaUltra", "OMEGA-03", "Hyper-scale optimisation & resilience"],
            ["OmegaInfinity", "OMEGA-A16", "Continuous capability lifecycle & controlled evolution"],
            ["OmegaCelestial", "OMEGA-02 / A01", "Global infrastructure coordination, jurisdictional mapping, resilience"],
            ["OmegaTranscendental", "OMEGA-01 / A02", "Symbolic reasoning, explainable intelligence, knowledge synthesis"],
            ["Omega777", "OMEGA-05", "Multidimensional financial orchestration"],
            ["OmegaFull", "OMEGA-19", "Universal completeness verification — evidence-backed"],
            ["OmegaFinal", "OMEGA-20", "Verified completion & finality"],
            ["OmegaOmega", "OMEGA-A15", "Master end-state evaluation — apex"],
        ], [32 * mm, 30 * mm, 108 * mm]),
        p("<b>Tier ladder.</b> Omega-20 capability core (OMEGA-01…20 plus "
          "functional requirements: Autonomy, Intelligence, Trust, "
          "Security, Governance, Ledger, Settlement, Liquidity, "
          "Orchestration, Assurance) → Omega-30 fabric & platform "
          "(Fabric, Edge, Gateway, Wallet, Pipeline, Sentinel, Workflow, "
          "Identity, Business, Certification) → Omega-40 truth & "
          "operations (Truth, Ripples, Harmonics, Merge, BankFactory, "
          "Nodes, Control, Config, Deploy, Stress) → Omega-50 "
          "intelligence & continuity (DigitalTwin, Causality, Predict, "
          "Finality, Recovery, Commerce, Academy, Audit, Synchrony, "
          "Evolution) → Advanced register A01–A16."),
        p("<b>Honesty rule.</b> ImplementedBy is populated only where a "
          "certifiable IOmegaCapabilityService exists; discovered "
          "implementations are evidence that work exists, not that it "
          "satisfies the requirement. OMEGA FINAL is not claimed until "
          "every dimension carries evidence."),
    ])

    bible_chapter("05", "Genesis Block 07",
                  "GENESIS-07 — the origin instrument",
                  "quest.png",
                  [
        p("<b>Mandate.</b> Genesis Block 07 is the origin instrument of "
          "the ecosystem — codename GENESIS-07 / LIFE-OS — anchoring "
          "the genesis constitution on KoreChain. Two modules must "
          "be distinguished: <b>KoreNation.Genesis.Module</b> carries "
          "the canonical state machine below; "
          "<b>GenesisBlock07.Module</b> is the Day-Zero anchor API and "
          "currently reports UNVERIFIED — /health returns "
          "productionReady=false and /health/ready answers 503 "
          "GENESIS_EVIDENCE_UNRESOLVED; it persists no genesis state. "
          "Orchestrator: Benjii Prime. Security: Q.U.E.S.T. (mTLS + "
          "JWT RS256 + KoreID + LICK)."),
        tbl([
            ["Entity", "Content"],
            ["KoreNationGenesisContext", "One per instantiation — network name, CurrentState (DORMANT…), GenesisBlockId, GenesisEpochId, LaunchAuthorizedAtUtc, SchemaVersion 7.7.7"],
            ["KoreNationGenesisTransition", "Append-only — TransitionId, GenesisBlockId, CorrelationId, PreviousState→NextState, Reason, Description, AuthorizedByKoreId, CoSignatoriesJson, LickSignature, KoreChainTxId, IsAnchored, MetadataJson"],
            ["KoreNationGenesisParticipant", "KoreId, DisplayName, Role, EnrollmentState (PENDING_REGISTRATION…), CertificateThumbprint, KoreIdVerificationRef, GenesisContextId"],
            ["Idempotency cache", "CacheKey → ResultJson; every orchestrator action safely repeatable"],
        ], [42 * mm, 128 * mm]),
        p("<b>State machine.</b> KoreNationGenesisState is locked pending "
          "DAO governance: DORMANT → GENESIS_ANCHORED → "
          "PARTICIPANTS_ENROLLING → PARTICIPANTS_ENROLLED → "
          "CORRIDORS_ACTIVATING → CORRIDORS_ACTIVE → SATOSHI_ARMING → "
          "SATOSHI_ARMED → LIVE, with SUSPENDED/HALTED emergency "
          "transitions requiring multi-sig. Launch quorum: Commander "
          "+ Operator + Treasurer (3 signatures) — distinct from the "
          "four-signatory sovereign quorum. Every transition emits an "
          "immutable KoreChain-anchored audit event."),
        p("<b>Day-zero.</b> The LIFE blueprint's Tier-0 anchors this: the "
          "Genesis Constitution is stored as a signed, hash-chained "
          "genesis block rooted at GENESIS-07 with a versioned amendment "
          "log requiring supermajority multisig; a Constitutional "
          "Controls Enforcement Kernel evaluates every write path; the "
          "Signatory Chain roots authority delegation in HSM custody; "
          "amendments pass through proposal → timelock → ratification, "
          "all anchored."),
    ])

    bible_chapter("06", "LIFE",
                  "Life · Intelligence · Finance · Exchange — the sovereign OS",
                  "koreorchestrator.png",
                  [
        p("<b>Mandate.</b> LIFE is the thesis that KoreNet becomes a "
          "sovereign operating system: identity creates trust, trust "
          "enables governance, governance secures value, value powers "
          "exchange, exchange supports prosperity, and prosperity "
          "strengthens LIFE. The Genesis Block 07 blueprint defines "
          "100 implementation-ready enhancements (E001–E100) ranked by "
          "Priority Score across ten impact axes."),
        p("<b>Priority model.</b> PS = 10·Sovereignty + 9·Monetary + "
          "8·Governance + 7·Trust + 6·Economic + 5·Community + "
          "4·Operational + 3·Security + 2·Resilience + 1·Scalability; "
          "each axis 0–5, maximum 275. Enhancements group into Tiers "
          "0–9, constitutional foundation first."),
        tbl([
            ["Tier", "Theme", "Anchor enhancements"],
            ["T0", "Constitutional", "Genesis constitution & day-zero anchor · enforcement kernel · signatory chain · amendment timelock"],
            ["T1", "Identity", "Sovereign KoreID · verifiable credentials · org identity · reputation · agent attestation · trust registry"],
            ["T2", "Governance", "Governance engine · policy-as-code · digital voting · multisig treasury · human oversight · compliance governance"],
            ["T3", "Trust", "KoreChain durable ledger · LICK proof fabric · event lineage · decision explainability"],
            ["T4–T9", "Value → Exchange → Prosperity", "Monetary instruments, liquidity, settlement finality, marketplaces, academy, audit, synchrony, evolution"],
        ], [14 * mm, 30 * mm, 126 * mm]),
        p("<b>Global invariants (fail-closed).</b> NO_KOREID_NO_DATA · "
          "NO_SIGNATURE_NO_TRUST · NO_EVENT_NO_ACTION · "
          "NO_CHAIN_LINK_NO_VALID_STATE · NO_FIELD_WITHOUT_KOREID_REJECT. "
          "Every state-changing action requires KoreID on every field → "
          "LICK signature → EventBus event → KoreChain anchor → "
          "confirmation-gate + PNR preflight for money movement."),
    ])

    bible_chapter("07", "The Monetary Layer v2",
                  "reserve-backed M1/M2 issuance and retirement",
                  "koretreasury.png",
                  [
        p("<b>Mandate.</b> The Monetary Layer v2 is the smart-contract "
          "monetary authority on KoreChain. Canonical deployment "
          "(KoreChain-7777): MonetaryLayerV2 at "
          "<font face='Courier'>0x0165878A594ca255338adfa4d48449f69242Eb8F"
          "</font>. It enforces reserve-backed M1 and M2 issuance and "
          "retirement against attested reserves; KoreStable v2 is the "
          "reserve-backed M1 token it governs."),
        p("<b>Controls.</b> Issuance only against attested reserves — no "
          "unbacked emission. Retirement is contract-enforced burn "
          "against reserve release. Backing is proven by attested "
          "reserve proofs anchored to KoreChain. On-chain state is "
          "verified by direct totalSupply reads against the production "
          "BESU node — figures in the Atlas tokenomics plate carry "
          "2026-10-11 evidence."),
        p("<b>Paired infrastructure.</b> KoreBTCBridge "
          "(0x9A676e781A523b5d0C0e43731313A708CB607508), LockMintBridge "
          "(0x0B306BF915C4d645ff596e518fAf3F9669b97016), SplitForwarder "
          "(0x8A791620dd6260079BF849Dc5567aDC3F2FdC318), "
          "CentralBankEscrowSystem "
          "(0x610178dA211FEF7D417bC0e6FeD39F05609AD788) and "
          "KoreNetProofOfFundsRegistry "
          "(0xB7f8BC63BbcaD18155201308C8f3540b07f84F5e) — all deployed "
          "and verified on-chain 2026-10-11."),
    ])

    bible_chapter("08", "Tokenomics",
                  "the canonical asset registry — reconciled truth",
                  "korepulse.png",
                  [
        p("<b>Mandate.</b> The Canonical Asset Registry reconciles "
          "duplicate and conflicting contract addresses across the "
          "repository's deployment artifacts into a single canonical "
          "list. Reconciliation rule: newest production evidence wins — "
          "the June-2026 production deployment, then the April-2026 "
          "contract registry, then reference-only Hardhat packs. "
          "Recycled Hardhat first-deployer addresses are placeholders, "
          "never canonical."),
        p("<b>Networks.</b> KoreChain Mainnet (chain ID 7777) is "
          "production — every token contract is live there. KoreChain "
          "Testnet (7778) is registered, RPC only. Ethereum, Polygon, "
          "BSC, Arbitrum, Optimism, Base, Avalanche and Tron are "
          "registered and enabled in deployments/mainnet-networks.json "
          "with no per-chain deployment evidence yet. KoreBTC Mainnet "
          "is a native UTXO coin with no contracts."),
        tbl([
            ["Symbol", "Role", "Decimals", "On-chain supply (2026-10-11)"],
            ["KUSDv2 / DC", "Numéraire — quote asset", "6", "2,000,001,005,020,000"],
            ["KUSD", "Stable unit", "6", "1,010,000"],
            ["KSOVv2", "Sovereign v2", "6", "0 — deployed, never minted"],
            ["KORE", "Native ecosystem coin", "18", "100,010,000 (mint capped)"],
            ["KSOV", "Sovereign coin", "18", "100,010,000 (mint capped)"],
            ["wKBTC", "Wrapped KoreBTC", "8", "1,000,000 sats (0.01 BTC)"],
            ["KGOLD", "Gold instrument", "8", "18,000"],
            ["KSILVER", "Silver instrument", "8", "810,000"],
            ["KBOND", "Bond instrument", "6", "210,000"],
            ["KCARD", "Card-linked token", "6", "20,010,000"],
            ["KDAO", "DAO governance token", "18", "4,010,000"],
            ["KTLOCK", "Timelock instrument", "18", "40,010,000"],
            ["KUBI", "Universal basic income", "18", "1,000,000,000 (at target)"],
            ["KMIRROR", "Mirror ledger token", "6", "1,000,000,000 (at target)"],
            ["PMIR", "PaymentMirror (per-UETR)", "—", "bytecode deployed"],
            ["KoreBTC", "Native UTXO coin", "—", "miner-issued; wrapped as wKBTC"],
        ], [24 * mm, 62 * mm, 18 * mm, 66 * mm]),
        p("<b>Verification.</b> Supplies are on-chain verified by "
          "eth_call totalSupply() against the production Besu node "
          "(2026-10-11). Where document values differ, the on-chain "
          "figure governs and the document value is retained in "
          "parentheses for audit. KORE-MW and KBOL NFT contracts carry "
          "no on-chain code on the current production chain — recorded "
          "honestly, not assumed."),
    ])

    bible_chapter("09", "Sahara Sands",
                  "resource repatriation & African development platform",
                  "atlas-jurisdictions.png",
                  [
        p("<b>Mandate.</b> Sahara Sands is the platform for tracking, "
          "trading and repatriating Africa's natural resources — gold, "
          "diamonds, platinum, cobalt, lithium, copper, uranium, oil and "
          "gas — so that the wealth generated from African soil benefits "
          "African communities through blockchain-verified, transparent, "
          "accountable systems. Motto: “Africa's resources. Africa's "
          "wealth. Africa's future.” Dashboard: sahara.korenet.cloud."),
        p("<b>Six subsystems.</b> SaharaTradeX (tokenized resource "
          "trading, cross-border payments) · RRR (mineral and land "
          "rights) · Afri-Commodity Trading Nexus (continental exchange "
          "and price discovery) · UBW Engine (Universal Basic Wealth "
          "distribution via DeFi pools) · Africa Economic Dashboard "
          "(real-time continental metrics) · GIRC (community-driven "
          "resource-management governance)."),
        p("<b>Six-layer architecture.</b> User layer (wallets, banking UI, "
          "KYC portals, CBDC/RRR wallets) → application layer (cross-"
          "border payment engine, token swap, escrow contracts, resource "
          "marketplace, geo-fenced legal validation, SniffSniff AI) → "
          "blockchain layer (hybrid L1 public + L2 private, Cosmos/"
          "Polkadot/LayerZero interop, oracle layer) → finance layer "
          "(fiat rails SWIFT/SEPA/FedWire/ACH; crypto rails BTC/ETH/SOL/"
          "USDT/RRR; FX engine; on/off ramps) → data layer (IPFS/"
          "Filecoin, PostgreSQL, encrypted asset registry with token "
          "claims, geo tags, CVI scores) → infrastructure (validator and "
          "guardian nodes, AI clusters, IoT, satellite APIs OneWeb/"
          "Starlink/NASA, Kubernetes)."),
        p("<b>Status.</b> Sahara Sands is specified and partially "
          "surfaced: the Helm chart declares sahara.korenet.cloud "
          "ingress and SaharaSandsController returns declared status "
          "payloads; the six-layer architecture, satellite "
          "verification, RRGT flows and revenue distribution below "
          "are design intent — live trading operation is not "
          "evidenced in this edition."),
        p("<b>Design principles.</b> Resource sovereignty (GIRC-"
          "governed community decisions) · full traceability (satellite "
          "monitoring + IoT + blockchain anchoring, extraction to "
          "sale) · direct benefit (smart contracts distribute revenue to "
          "local communities) · intra-African trade (AfCFTA-aligned) · "
          "environmental accountability (satellite detection, automatic "
          "contract penalties) · tokenized ownership (RRGT rights tokens, "
          "fractional ownership, liquid secondary markets)."),
    ])

    bible_chapter("10", "RRR — Resource Rights Registry",
                  "the ownership backbone",
                  "korechain.png",
                  [
        p("<b>Mandate.</b> The Resource Rights Registry is the "
          "blockchain-based registry of mineral and land rights inside "
          "Sahara Sands — the answer to opaque ownership, disputed "
          "title and colonial-era registries that exclude indigenous "
          "communities."),
        p("<b>Mechanics.</b> Every mining concession, agricultural plot "
          "and commercial property is recorded with satellite-verified "
          "boundaries and blockchain-anchored deeds. Rights are issued "
          "as RRGT tokens — fractional ownership and liquid secondary "
          "markets become possible because title is finally legible, "
          "portable and contestable."),
        p("<b>Coverage.</b> Nine minerals (gold, diamonds, platinum, "
          "cobalt, lithium, copper, uranium, oil, gas) across key "
          "producing jurisdictions — South Africa, Ghana, Tanzania, "
          "Mali, Botswana, DRC, Angola, Sierra Leone, Zimbabwe, Zambia, "
          "Madagascar, Niger, Namibia, Nigeria, Algeria, Libya, "
          "Mozambique, Egypt. Five land-ownership types: mining "
          "concessions, agricultural, commercial, residential, tribal. "
          "Verification is tri-layered: satellite + ground survey + "
          "blockchain anchoring."),
        p("<b>Status.</b> RRR is design intent with a declared "
          "integration surface: RRRIntegrationService acknowledges "
          "requests and returns PENDING_VALIDATION when no bus "
          "response arrives. Satellite verification, anchored deeds, "
          "RRGT issuance and secondary markets are specified, not "
          "evidenced as operating."),
        p("<b>Rails.</b> RRGT functions as a crypto rail inside Sahara "
          "Sands settlement flows alongside BTC, ETH, SOL and USDT, and "
          "composes with fiat rails (SWIFT, SEPA, FedWire, ACH) for "
          "cross-border resource trade."),
    ])

    bible_chapter("11", "Afri-Commodity Nexus Hub",
                  "the continental exchange & price discovery — Afri-Commodity Trading Nexus",
                  "korebridge.png",
                  [
        p("<b>Mandate.</b> The Afri-Commodity Nexus Hub (the Afri-"
          "Commodity Trading Nexus) is the continental commodity "
          "exchange and price-discovery venue inside Sahara Sands. Its "
          "purpose is structural: African commodities should be priced, "
          "traded and settled inside Africa — aligned with AfCFTA "
          "objectives across 54 state parties (of 55 AU member "
          "states; Eritrea is not a party) — rather "
          "than exported as raw material and re-imported as finished "
          "value."),
        p("<b>Function.</b> Continental benchmark pricing for the nine "
          "tracked commodities; matched settlement through fiat and "
          "crypto rails with resource tokens deliverable against sale; "
          "GIRC community governance over market rules; and full "
          "specified KoreNet policy gating — every trade is intended "
          "UETR-traceable and LICK-signed, with jurisdiction policy "
          "evaluated per counterparty and corridor; the integration "
          "service validates and publishes events, live exchange "
          "operation is unverified."),
        p("<b>Context.</b> Africa holds roughly 30% of the world's "
          "known mineral reserves — 40% of gold, 60% of cobalt, 90% of "
          "platinum-group metals — yet retains a small fraction of the "
          "value chain. The Nexus Hub is the market infrastructure "
          "intended to close that gap, working with RRR title, "
          "SaharaTradeX tokenized trading, the UBW distribution engine "
          "and the Africa Economic Dashboard."),
    ])

    bible_chapter("12", "Satoshi Settlement",
                  "S.A.T.O.S.H.I. — the digital-asset settlement engine",
                  "koresettlement.png",
                  [
        p("<b>Mandate.</b> SATOSHI.Settlement.Core is the implemented "
          "KoreID settlement engine — the state machine and "
          "invariants below are code-evidenced. EmperorSatoshi.Module "
          "exposes read-only settlement and KoreChain-finality "
          "observability and registers no write-capable routes. BTC "
          "treasury, UTXO management and cross-chain bridge "
          "settlement are the agent's mandate, not implemented "
          "settlement capability in this edition."),
        tbl([
            ["Rule", "Detail"],
            ["Amount seal", "Amount set at creation, NEVER modified; any discrepancy fails the transition"],
            ["Currency", "ISO 4217; XKN = KoreNation native; no auto-conversion"],
            ["TransactionId", "Deterministic — SHA-256(IdempotencyKey|Amount|Currency|CorrelationId)"],
            ["History", "SettlementHistory append-only; each transition a SatoshiSettlementEvent"],
            ["Finality", "FINAL irreversible — sealed by KoreChain TxId"],
            ["Replay defence", "IdempotencyKey enforcement blocks adversarial replay"],
            ["Tamper defence", "Sealed TransactionId hash blocks amount tampering"],
            ["State integrity", "SatoshiSettlementStateMachine.AssertValidTransition blocks state skipping"],
            ["Precision", "decimal with explicit 18-digit precision — never float/double"],
        ], [36 * mm, 134 * mm]),
        p("<b>Event record.</b> Every transition carries EventId, "
          "TransactionId, CorrelationId, PreviousState, NextState, "
          "Reason, Description, AuthorizedByKoreId, EventAtUtc, "
          "KoreChainTxId, IsAnchored and metadata — the same evidence "
          "discipline as the wider sovereign stack."),
        p("<b>Locking.</b> Distributed settlement locking is provided in "
          "two implementations — InProcessSatoshiSettlementLock for "
          "single-node and RedisSatoshiSettlementLock for fleet-scale "
          "mutual exclusion — with ISatoshiSettlementEngine, "
          "ISatoshiSettlementStore and ISatoshiSettlementLock as the "
          "service contracts."),
    ])

    bible_chapter("13", "AFRA-AID",
                  "the citizen programme — income, health, education, passport",
                  "koreacademy.png",
                  [
        p("<b>Mandate.</b> AFRA-AID is the citizen-facing programme of "
          "the AFRA Global institution — the connective tissue between "
          "the sovereign monetary layer and everyday life. It exists to "
          "make the ecosystem's prosperity concrete: income for "
          "everyday life, healthcare without cost barriers, education "
          "for the next chapter, and a sovereign programme passport."),
        p("<b>Package.</b> The connected citizen package bundles: "
          "income participation on the KUBI rail (Universal Basic "
          "Income token, 1,000,000,000 at target on KoreChain-7777); "
          "healthcare access; education and skills; the sovereign "
          "programme passport — portable, verifiable, KoreID-bound; "
          "and explicit rights, safeguards and accountability "
          "published to participants."),
        p("<b>Status honesty.</b> AFRA Global operates pre-operationally "
          "under its Charter — Article 3.5 marks this as pre-operational "
          "design. Programme parameters (funding envelopes, local "
          "eligibility evidence, benefit schedules) are not established "
          "by the brand layer and remain subject to funding evidence, "
          "lawful delivery capability and community consultation. The "
          "citizen package is a design commitment, published with its "
          "limits."),
        p("<b>Relationship to the stack.</b> AFRA-AID rides the same "
          "rails as everything else: KoreID identity, LICK-signed "
          "events, KoreChain anchoring, governance pipeline policy "
          "gates, and the Monetary Layer v2 where reserve-backed "
          "instruments are involved."),
    ])

    bible_chapter("14", "Operating Doctrine",
                  "invariants, gates and the evidence discipline",
                  "sentinel.png",
                  [
        p("<b>The five global invariants</b> (fail-closed, from the "
          "KoreNet doctrine): NO_KOREID_NO_DATA · NO_SIGNATURE_NO_TRUST "
          "· NO_EVENT_NO_ACTION · NO_CHAIN_LINK_NO_VALID_STATE · "
          "NO_FIELD_WITHOUT_KOREID_REJECT."),
        p("<b>State-changing operations.</b> Require KoreID on every "
          "field → LICK signature → EventBus event → KoreChain anchor → "
          "confirmation-gate + PNR preflight for money movement. Runbook "
          "execution demands the exact phrase "
          "<font face='Courier'>CONFIRM RUNBOOK EXECUTION: &lt;runbookId&gt;"
          "</font>. PNR preflight refuses execution when state ≠ Armed, "
          "kill-switch armed, or the module unreachable — fail-CLOSED."),
        p("<b>LICK.</b> HMAC-SHA256 signing envelope required on every "
          "production-enforcement call: X-Kore-LICK-Signature, "
          "-Timestamp, -Nonce; key derived from Key Vault, never inline. "
          "Sovereign tier draws on the upper band — LICK-SOVEREIGN, "
          "LICK-SOVEREIGN_SEAL, LICK-CELESTIAL, LICK-OMEGA, "
          "LICK-OMEGA777, LICK-TRANSCENDENT, LICK-ULTRA, LICK-INFINITY, "
          "LICK-GODMODE, LICK-GENESIS, LICK-ETERNAL."),
        p("<b>UETR.</b> Unique End-to-End Transaction Reference — "
          "canonical spec: 36 characters, alphanumeric, immutable "
          "once generated, anchored by UetrAnchorService. "
          "Reconciliation note: SATOSHI.Settlement.Core currently "
          "generates the shape UETR-<32 hex> (hyphenated prefix); "
          "format unification is an open item, not an error to "
          "paper over."),
        p("<b>Agent fleet.</b> Every fleet agent operates at the "
          "quantum-sovereign tier: mutual TLS 1.3 with client certs "
          "(issuing CA in Key Vault, per-agent cert via Workload "
          "Identity), unified JWT (issuer https://auth.korenet.cloud, "
          "audience korenet-fleet, RS256), LICK on every call, and "
          "fail-closed governance embedded in each agent manifest. "
          "superadmin scope is an identity claim — it never bypasses "
          "the state-change gate."),
        p("<b>Go-live (declared doctrine).</b> KoreNation GoLive "
          "Orchestrator defines 24 phases from "
          "PRE_GOLIVE_SIMULATION_PURGE to POST_GOLIVE_VERIFICATION; "
          "Phase 23 (ETERNAL_GOLIVE_SEAL) is specified irreversible. "
          "Quantum Sovereign Global Launcher defines 18 stages; its "
          "stage arrays enumerate service subsets rather than all "
          "272. Mandatory end state: Sentinel, GBCC and KORS ARMED; "
          "GlobalAutonomyState ACTIVE; zero simulation paths. These "
          "are declared phases — completed launch is not evidenced "
          "(GenesisBlock07 still reports UNVERIFIED)."),
        p("<b>Compliance.</b> Phase 14 (COMPLIANCE_GOLIVE) declares a "
          "twelve-framework payload list: FATF_2025, BASEL_IV, "
          "MICA_2.0, DORA, PSD3, AML6, GDPR_2.0, SARB_DIRECTIVE, "
          "OFAC_SDN, UN_SANCTIONS, EU_SANCTIONS, BIS_IOSCO — other "
          "modules carry different framework sets (e.g. the "
          "settlement orchestrator's twelve and the variant "
          "orchestrator's fourteen) and actual enforcement is not "
          "independently evidenced. Governance verdicts: Allow · "
          "AllowWithConditions · Hold · Reject · Escalate · "
          "KillSwitch."),
        p("<b>Evidence discipline.</b> Every claim carries its evidence. "
          "The estate's governing lesson: reporting surfaces must never "
          "assert outcomes they lack evidence for — fabricated health, "
          "self-asserted reconciliation and invented proofs are the "
          "failure mode this doctrine exists to prevent. Where evidence "
          "is missing, the honest record says so."),
    ])


if __name__ == "__main__":
    register_chapters()
    atlas_path = build_atlas()
    bible_path = build_bible()
    print("ATLAS:", atlas_path)
    print("BIBLE:", bible_path)

    import pymupdf
    for src in (atlas_path, bible_path):
        doc = pymupdf.open(src)
        tmp = src + ".flattened"
        doc.save(tmp, garbage=4, deflate=True, clean=True,
                 deflate_images=True, deflate_fonts=True)
        doc.close()
        os.replace(tmp, src)
        print("compressed:", src)
