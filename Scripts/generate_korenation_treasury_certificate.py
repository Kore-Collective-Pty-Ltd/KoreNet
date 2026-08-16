#!/usr/bin/env python3
"""Render the KoreNation Treasury formation instrument as a branded PDF + PNG.

The execution date is REQUIRED and has no default. It is the formation date of
the Kore Society Sovereign DAO Cooperative, which is not recorded anywhere in
this repository - so it must be supplied by the owner rather than inferred. A
formation instrument carrying a guessed formation date is worthless.

    python Scripts/generate_korenation_treasury_certificate.py \
        --execution-date 2024-03-15

Outputs (alongside the markdown source):
    KN-TR-FORM-2026-0001_treasury_formation.pdf
    KN-TR-FORM-2026-0001_treasury_formation.png
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from datetime import date
from pathlib import Path

from reportlab.lib.colors import Color, HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

REPO = Path(__file__).resolve().parent.parent
OUT_DIR = REPO / "docs" / "korenation"
STEM = "KN-TR-FORM-2026-0001_treasury_formation"
SOURCE_MD = OUT_DIR / f"{STEM}.md"

CREST = REPO / "assets" / "branding" / "korenation_crest.png"
SEAL = REPO / "assets" / "branding" / "korenation_seal.png"

INK = HexColor("#0B1F3A")
GOLD = HexColor("#B8912F")
RULE = HexColor("#C8CDD6")
MUTED = HexColor("#4A5568")

PAGE_W, PAGE_H = A4
MARGIN = 22 * mm


def content_digest() -> str:
    """SHA-256 over the substance of the instrument (everything before §6)."""
    text = SOURCE_MD.read_text(encoding="utf-8")
    marker = "## 6. Integrity"
    body = text.split(marker)[0] if marker in text else text
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def register_anchor() -> tuple[str | None, str | None]:
    """Read the Genesis Block 07 anchor recorded in §6 of the instrument.

    Sourced from the document rather than passed in, so the certificate can
    never assert an anchor the instrument does not record. Returns
    (anchor_id, block_height), either of which may be None before anchoring.
    """
    text = SOURCE_MD.read_text(encoding="utf-8")
    aid = re.search(r"Register anchor:\s*([0-9a-f]{8}-[0-9a-f-]{27})", text)
    height = re.search(r"\|\s*Block height\s*\|\s*(\d+)\s*\|", text)
    return (aid.group(1) if aid else None, height.group(1) if height else None)


def _rule(c: canvas.Canvas, y: float, colour=RULE, width: float = 0.6) -> None:
    c.setStrokeColor(colour)
    c.setLineWidth(width)
    c.line(MARGIN, y, PAGE_W - MARGIN, y)


def _para(c: canvas.Canvas, y: float, lines, size=9.5, leading=13.5, colour=INK):
    c.setFillColor(colour)
    c.setFont("Helvetica", size)
    for line in lines:
        c.drawString(MARGIN, y, line)
        y -= leading
    return y


def _heading(c: canvas.Canvas, y: float, text: str) -> float:
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(MARGIN, y, text.upper())
    return y - 6 * mm


def build_pdf(pdf_path: Path, execution_date: str, digest: str) -> None:
    c = canvas.Canvas(str(pdf_path), pagesize=A4)
    c.setTitle("KoreNation Treasury - Instrument of Formation and Registration")
    c.setAuthor("KoreNation")

    # --- masthead ---------------------------------------------------------
    if CREST.exists():
        c.drawImage(
            str(CREST), MARGIN, PAGE_H - MARGIN - 26 * mm,
            width=26 * mm, height=26 * mm, mask="auto",
            preserveAspectRatio=True, anchor="nw",
        )
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 17)
    c.drawString(MARGIN + 32 * mm, PAGE_H - MARGIN - 9 * mm, "KORENATION")
    c.setFillColor(GOLD)
    c.setFont("Helvetica", 10)
    c.drawString(
        MARGIN + 32 * mm, PAGE_H - MARGIN - 15 * mm,
        "TREASURY \u2014 INSTRUMENT OF FORMATION AND REGISTRATION",
    )
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 8)
    c.drawString(
        MARGIN + 32 * mm, PAGE_H - MARGIN - 21 * mm,
        "Issued under the Sovereign Charter of 2024",
    )

    y = PAGE_H - MARGIN - 32 * mm
    _rule(c, y, GOLD, 1.2)
    y -= 8 * mm

    # --- reference block --------------------------------------------------
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 9)
    for label, value in (
        ("Instrument reference", "KN-TR-FORM-2026-0001"),
        ("Register", "KoreNation Treasury Register"),
        ("Date of execution", execution_date),
        ("Status", "FORMED \u2014 jointly executed"),
    ):
        c.setFillColor(MUTED)
        c.setFont("Helvetica", 8.5)
        c.drawString(MARGIN, y, label.upper())
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 10)
        c.drawString(MARGIN + 42 * mm, y, value)
        y -= 6 * mm

    y -= 3 * mm
    _rule(c, y)
    y -= 8 * mm

    # --- 1. instrument ----------------------------------------------------
    y = _heading(c, y, "1. Instrument")
    y = _para(c, y, [
        "This instrument records the formation and registration of the KoreNation Treasury as an",
        "organ of KoreNation, and its entry into the KoreNation Treasury Register.",
        "",
        "The Treasury is constituted as the treasury of KoreNation and its authority applies",
        "throughout the WHOLE OF KORENATION, extending to every organ, register, instrument and",
        "undertaking of KoreNation without exception or territorial limit within it.",
        "",
        "No organ of KoreNation stands outside the Treasury's scope.",
    ])

    y -= 4 * mm
    y = _heading(c, y, "2. Parties to the formation")
    y = _para(c, y, [
        "Bryan Wayne Maiden          \u2014  Founder and Principal, KoreNation",
        "General Benjii Nakamoto     \u2014  Co-signatory, KoreNation Treasury",
        "",
        "Jointly executed. Neither signature is effective without the other, and neither party",
        "may amend, extend or revoke this instrument acting alone.",
    ])

    y -= 4 * mm
    y = _heading(c, y, "3. Standing and effect")
    y = _para(c, y, [
        "This is an internal sovereign instrument of KoreNation. Its effect is limited to",
        "KoreNation and the parties named above. Specifically:",
        "",
        "\u2022  KoreNation is constituted under its own Sovereign Charter of 2024. It is not a",
        "   registry-backed corporate entity, and KORENATION00001LEI is an internal reference,",
        "   not a valid ISO 17442 Legal Entity Identifier.",
        "\u2022  This instrument does not evidence any bank account, deposit, balance, security or",
        "   holding at any financial institution.",
        "\u2022  It confers no right, title or claim against any third party, and creates no",
        "   obligation binding on any bank, regulator, counterparty or jurisdiction.",
        "\u2022  It should not be presented to a financial institution as evidence of account",
        "   ownership or of funds.",
        "",
        "Any external claim must rest on documents issued by the institution or registry",
        "concerned, not on this instrument.",
    ], size=9, leading=12.5)

    # --- page 2: execution + integrity ------------------------------------
    # Execution lives on its own page so a long body can never collide with the
    # signature blocks - the failure mode of flowing both onto one page.
    c.showPage()

    if CREST.exists():
        c.drawImage(
            str(CREST), MARGIN, PAGE_H - MARGIN - 16 * mm,
            width=16 * mm, height=16 * mm, mask="auto",
            preserveAspectRatio=True, anchor="nw",
        )
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(MARGIN + 21 * mm, PAGE_H - MARGIN - 7 * mm, "KORENATION TREASURY")
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 8)
    c.drawString(
        MARGIN + 21 * mm, PAGE_H - MARGIN - 12 * mm,
        "KN-TR-FORM-2026-0001  \u2014  Instrument of Formation and Registration",
    )
    y2 = PAGE_H - MARGIN - 22 * mm
    _rule(c, y2, GOLD, 1.2)
    y2 -= 12 * mm

    y2 = _heading(c, y2, "4. Execution")
    y2 = _para(c, y2, [
        "Executed jointly by the parties named in \u00a72. Neither signature is effective",
        "without the other.",
    ])

    sig_y = y2 - 26 * mm
    col_w = (PAGE_W - 2 * MARGIN) / 2
    for i, (name, role) in enumerate(
        (
            ("Bryan Wayne Maiden", "Founder and Principal, KoreNation"),
            ("General Benjii Nakamoto", "Co-signatory, KoreNation Treasury"),
        )
    ):
        x = MARGIN + i * col_w
        c.setStrokeColor(INK)
        c.setLineWidth(0.7)
        c.line(x, sig_y, x + col_w - 14 * mm, sig_y)
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 10)
        c.drawString(x, sig_y - 5.5 * mm, name)
        c.setFillColor(MUTED)
        c.setFont("Helvetica", 8.5)
        c.drawString(x, sig_y - 10.5 * mm, role)
        c.drawString(x, sig_y - 17 * mm, "Date: ______________________")

    if SEAL.exists():
        c.drawImage(
            str(SEAL), PAGE_W - MARGIN - 34 * mm, sig_y - 62 * mm,
            width=34 * mm, height=34 * mm, mask="auto",
            preserveAspectRatio=True, anchor="sw",
        )

    FOOTER_TOP = MARGIN + 20 * mm
    _rule(c, FOOTER_TOP)
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 7)
    c.drawString(MARGIN, FOOTER_TOP - 6 * mm, "CONTENT DIGEST (SHA-256, over the substance of this instrument)")
    c.setFillColor(INK)
    c.setFont("Courier", 7.5)
    c.drawString(MARGIN, FOOTER_TOP - 11 * mm, digest[:32])
    c.drawString(MARGIN, FOOTER_TOP - 15 * mm, digest[32:])

    # Register anchor, read from the instrument itself so the certificate can
    # never state an anchor the document does not record.
    anchor_id, block_height = register_anchor()
    ax = MARGIN + 92 * mm
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 7)
    c.drawString(ax, FOOTER_TOP - 6 * mm, "REGISTER ANCHOR (GENESIS BLOCK 07, append-only)")
    c.setFillColor(INK)
    c.setFont("Courier", 7.5)
    if anchor_id:
        c.drawString(ax, FOOTER_TOP - 11 * mm, anchor_id)
        c.drawString(ax, FOOTER_TOP - 15 * mm, f"block height {block_height}")
    else:
        c.drawString(ax, FOOTER_TOP - 11 * mm, "not yet anchored")

    c.setFillColor(MUTED)
    c.setFont("Helvetica-Oblique", 7)
    c.drawString(
        MARGIN, FOOTER_TOP - 20 * mm,
        "Any alteration after execution changes this digest and voids the register entry.",
    )

    c.showPage()
    c.save()


def build_png(pdf_path: Path, png_path: Path, scale: float = 2.2) -> None:
    """Render every page and stack them vertically into a single image."""
    import pypdfium2 as pdfium
    from PIL import Image

    doc = pdfium.PdfDocument(str(pdf_path))
    pages = [doc[i].render(scale=scale).to_pil() for i in range(len(doc))]
    doc.close()

    gap = 24
    width = max(p.width for p in pages)
    height = sum(p.height for p in pages) + gap * (len(pages) - 1)
    sheet = Image.new("RGB", (width, height), "white")
    y = 0
    for p in pages:
        sheet.paste(p, (0, y))
        y += p.height + gap
    sheet.save(png_path)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--execution-date",
        required=True,
        help="Formation date of the Kore Society Sovereign DAO Cooperative "
        "(e.g. '15 March 2024'). No default - it is not recorded in this repo.",
    )
    args = ap.parse_args()

    if not SOURCE_MD.exists():
        print(f"source instrument missing: {SOURCE_MD}", file=sys.stderr)
        return 1

    digest = content_digest()
    pdf_path = OUT_DIR / f"{STEM}.pdf"
    png_path = OUT_DIR / f"{STEM}.png"

    build_pdf(pdf_path, args.execution_date, digest)
    build_png(pdf_path, png_path)

    print(f"  digest : {digest}")
    print(f"  pdf    : {pdf_path.relative_to(REPO)}  ({pdf_path.stat().st_size:,} bytes)")
    print(f"  png    : {png_path.relative_to(REPO)}  ({png_path.stat().st_size:,} bytes)")
    print(f"  dated  : {args.execution_date}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
