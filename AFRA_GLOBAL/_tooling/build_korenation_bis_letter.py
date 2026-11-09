#!/usr/bin/env python3
"""KoreNation letterhead - BIS introduction letter.

Formal external correspondence on the KoreNation identity (palette and mark
assets per AFRA_GLOBAL/20_Brand/KORENATION_BRAND_GUIDE.md and the binder
conventions in build_investec_jv_binder.py).
"""

from __future__ import annotations

import html
from pathlib import Path

from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

import brand

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "deliverables/korenation-correspondence/2026-09-26"
WIDTH, HEIGHT = 850, 1200

# KoreNation proposal identity - rich blue and gold (build_investec_jv_binder.py)
NAVY = "#062957"
BLUE = "#084C91"
GOLD = "#D4AF37"
INK = "#14243A"
MUTED = "#66716b"
WHITE = "#FFFFFF"

CREST = REPO / "assets/branding/korenation_crest.png"
SEAL = REPO / "assets/branding/korenation_seal.png"
SIGNATURE = REPO / "assets/signatures/bw_maiden_signature.png"

DOC_DATE = "26 September 2026"
REF = "KN-BIS-2026-001"


def mark(canvas, source: Path, left, top, width, height):
    with Image.open(source) as image:
        has_alpha = image.mode in ("RGBA", "LA") or "transparency" in image.info
        artwork = image.convert("RGBA" if has_alpha else "RGB")
        canvas.drawImage(ImageReader(artwork), left, HEIGHT - top - height,
                         width, height, preserveAspectRatio=True, anchor="c",
                         mask="auto")


def para(canvas, value, left, top, size=11, color=INK, font="Georgia", width=754):
    style = ParagraphStyle("text", fontName=font, fontSize=size,
                           leading=size * 1.45, textColor=HexColor(color))
    p = Paragraph(html.escape(value).replace("\n", "<br/>"), style)
    _, h = p.wrap(width, HEIGHT)
    p.drawOn(canvas, left, HEIGHT - top - h)
    return top + h


def letterhead(canvas):
    canvas.setFillColor(HexColor(WHITE))
    canvas.rect(0, 0, WIDTH, HEIGHT, fill=1, stroke=0)
    canvas.setFillColor(HexColor(NAVY))
    canvas.rect(0, HEIGHT - 72, WIDTH, 72, fill=1, stroke=0)
    mark(canvas, CREST, 18, 8, 56, 56)
    para(canvas, "KoreNation", 92, 12, 30, WHITE, "Georgia", 400)
    para(canvas, "KORE COLLECTIVE", 640, 30, 10, GOLD, "Arial-Bold", 170)
    canvas.setFillColor(HexColor(GOLD))
    canvas.rect(0, HEIGHT - 77, WIDTH, 5, fill=1, stroke=0)
    canvas.setFillColor(HexColor(BLUE))
    canvas.rect(WIDTH - 180, HEIGHT - 77, 180, 5, fill=1, stroke=0)


def footer(canvas, page=1):
    canvas.setStrokeColor(HexColor(GOLD))
    canvas.setLineWidth(0.8)
    canvas.line(48, 52, WIDTH - 48, 52)
    canvas.setFont("Arial", 7.5)
    canvas.setFillColor(HexColor(MUTED))
    canvas.drawString(48, 38, "KORENATION / KORE COLLECTIVE - OFFICIAL CORRESPONDENCE")
    canvas.drawRightString(WIDTH - 80, 38, f"REF {REF} / {page:02d}")
    mark(canvas, SEAL, WIDTH - 58, HEIGHT - 62, 40, 40)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"KORENATION_BIS_INTRODUCTION_LETTER_{DOC_DATE.replace(' ', '')}.pdf"
    brand.register_fonts()

    c = Canvas(str(path), pagesize=(WIDTH, HEIGHT))
    c.setTitle("KoreNation | BIS Introduction - KoreNet Omega 777")
    c.setAuthor("KoreNation / Kore Collective")

    letterhead(c)

    top = 118
    top = para(c, DOC_DATE, 48, top, 11, MUTED, "Georgia") + 6
    top = para(c, f"Our ref: {REF}", 48, top, 9.5, MUTED, "Georgia") + 22

    for line in ["Ms Sarah Bell", "Bank for International Settlements (BIS)",
                 "sarah.bell@bis.org"]:
        top = para(c, line, 48, top, 11.5, INK, "Georgia") + 4
    top += 14

    top = para(c, "By email - c/o Nasim Siddiqi, New York", 48, top, 10, MUTED, "Georgia") + 16
    top = para(c,
               "Introduction via Nasim Siddiqi - KoreNet Omega 777, "
               "KoreGrant allocation and ABN AMRO introduction",
               48, top, 13, NAVY, "Georgia-Bold", 700) + 22

    body = [
        "Dear Ms Bell,",
        "I hope this letter finds you well. Nasim Siddiqi suggested I reach out "
        "to you as the right point of contact at BIS, and I am grateful for the "
        "introduction.",
        "I lead KoreNet - we act as treasury to the Africa Central Bank - and I "
        "am writing for two reasons.",
        "First, an introduction and an opening for collaboration. Our KoreNet "
        "Omega 777 programme is a sovereign monetary and settlement architecture "
        "we have been building across the continent - treasury, payments and "
        "reserve infrastructure operating at institutional scale. There is a "
        "natural alignment between this work and BIS's role as the bank for "
        "central banks, and I believe there is meaningful benefit on both sides "
        "in exploring how we might work hand in hand.",
        "As part of that engagement, I am pleased to confirm that a 250 billion "
        "KoreGrant allocation to BIS has been declared under our CSRB allocation "
        "programme. I would welcome the opportunity to detail its structure and "
        "intended application with you.",
        "Second, a request for your assistance. A significant portion of our "
        "assets and funds are held at ABN AMRO, and we would greatly value an "
        "introduction to a senior contact there - someone at a level appropriate "
        "to a treasury relationship of this scale. If BIS is able to facilitate "
        "that introduction, it would be sincerely appreciated.",
        "I would very much like to arrange a time to speak - even briefly - "
        "about KoreNet Omega 777, the KoreGrant allocation and the possibility "
        "of a closer working relationship between our institutions. Please let "
        "me know a time that suits you, or feel free to suggest whoever on your "
        "side should be in the room.",
        "I look forward to hearing from you.",
    ]
    for text in body:
        top = para(c, text, 48, top, 11.5, INK, "Georgia", 754) + 14

    top += 8
    top = para(c, "With kind regards,", 48, top, 11.5, INK, "Georgia") + 10
    if SIGNATURE.exists():
        c.drawImage(ImageReader(str(SIGNATURE)), 48, HEIGHT - top - 54,
                    150, 54, preserveAspectRatio=True, anchor="c", mask="auto")
        top += 62
    else:
        top += 44
    top = para(c, "Bryan Maiden", 48, top, 13, NAVY, "Georgia-Bold") + 4
    para(c, "KoreNet - Treasury, Africa Central Bank\nbryan@korenet.cloud",
         48, top, 10, MUTED, "Georgia")

    footer(c)
    c.showPage()
    c.save()
    print(path)


if __name__ == "__main__":
    main()
