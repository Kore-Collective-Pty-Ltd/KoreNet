#!/usr/bin/env python3
"""KoreNation Sovereign Grant - CAF proposal + award certificate.

Renders two artefacts on the KoreNation proposal identity (rich blue and gold,
per build_investec_jv_binder.py):

  1. A sovereign grant proposal to the Confederation of African Football
     (ATT: Patrice Motsepe, President) - EUR 28B under CSRB register v1.4
     ALLOC-191: 54 Olympic-level stadiums (one per country), 9 professional
     leagues from school level, a high-performance academy with a request to
     engage Ajax Amsterdam, plus the ACE Global 3-Layer Cake model rollout
     (sports fields + solar energy) as an additional grant.
  2. A one-page award certificate.

Grant status language follows the register's own rule: allocations are
declared and sealed, not yet disbursed.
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
OUT = REPO / "deliverables/korenation-grants/caf-2026-09-26"
WIDTH, HEIGHT = 850, 1200

# KoreNation proposal identity - rich blue and gold (build_investec_jv_binder.py)
NAVY = "#062957"
BLUE = "#084C91"
GOLD = "#D4AF37"
INK = "#14243A"
MUTED = "#66716b"
WHITE = "#FFFFFF"
PAPER = "#F0F4FA"

CREST = REPO / "assets/branding/korenation_crest.png"
SEAL = REPO / "assets/branding/korenation_seal.png"
SIGNATURE = REPO / "assets/signatures/bw_maiden_signature.png"

DOC_DATE = "26 September 2026"
REF = "KN-CAF-2026-001"


def mark(canvas, source: Path, left, top, width, height):
    with Image.open(source) as image:
        has_alpha = image.mode in ("RGBA", "LA") or "transparency" in image.info
        artwork = image.convert("RGBA" if has_alpha else "RGB")
        canvas.drawImage(ImageReader(artwork), left, HEIGHT - top - height,
                         width, height, preserveAspectRatio=True, anchor="c",
                         mask="auto")


def para(canvas, value, left, top, size=11, color=INK, font="Georgia",
         width=754, centre=False):
    style = ParagraphStyle("text", fontName=font, fontSize=size,
                           leading=size * 1.45, textColor=HexColor(color),
                           alignment=1 if centre else 0)
    p = Paragraph(html.escape(value).replace("\n", "<br/>"), style)
    _, h = p.wrap(width, HEIGHT)
    x = (WIDTH - width) / 2 if centre else left
    p.drawOn(canvas, x, HEIGHT - top - h)
    return top + h


def letterhead(canvas, category):
    canvas.setFillColor(HexColor(WHITE))
    canvas.rect(0, 0, WIDTH, HEIGHT, fill=1, stroke=0)
    canvas.setFillColor(HexColor(NAVY))
    canvas.rect(0, HEIGHT - 72, WIDTH, 72, fill=1, stroke=0)
    mark(canvas, CREST, 18, 8, 56, 56)
    para(canvas, "KoreNation", 92, 12, 30, WHITE, "Georgia", 400)
    para(canvas, "SOVEREIGN GRANT", 630, 30, 10, GOLD, "Arial-Bold", 180)
    canvas.setFillColor(HexColor(GOLD))
    canvas.rect(0, HEIGHT - 77, WIDTH, 5, fill=1, stroke=0)
    canvas.setFillColor(HexColor(BLUE))
    canvas.rect(WIDTH - 180, HEIGHT - 77, 180, 5, fill=1, stroke=0)
    para(canvas, category.upper(), 48, 92, 9, BLUE, "Arial-Bold")


def footer(canvas, page):
    canvas.setStrokeColor(HexColor(GOLD))
    canvas.setLineWidth(0.8)
    canvas.line(48, 52, WIDTH - 48, 52)
    canvas.setFont("Arial", 7.5)
    canvas.setFillColor(HexColor(MUTED))
    canvas.drawString(48, 38, "KORENATION / KORE COLLECTIVE - SOVEREIGN GRANT PROPOSAL - NOT YET DISBURSED")
    canvas.drawRightString(WIDTH - 80, 38, f"REF {REF} / {page:02d}")
    mark(canvas, SEAL, WIDTH - 58, HEIGHT - 62, 40, 40)


def band(canvas, top, title):
    canvas.setFillColor(HexColor(NAVY))
    canvas.rect(48, HEIGHT - top - 24, WIDTH - 96, 24, fill=1, stroke=0)
    canvas.setFillColor(HexColor(GOLD))
    canvas.setFont("Helvetica-Bold", 9.5)
    canvas.drawString(58, HEIGHT - top - 17, title)
    return top + 40


# ---------------------------------------------------------------------------
# Proposal
# ---------------------------------------------------------------------------

def build_proposal(path: Path):
    c = Canvas(str(path), pagesize=(WIDTH, HEIGHT))
    c.setTitle("KoreNation | Sovereign Grant Proposal - CAF")
    c.setAuthor("KoreNation / Kore Collective")
    letterhead(c, "Proposal to the Confederation of African Football")

    top = para(c, "African Football Infrastructure",
               48, 116, 30, NAVY, "Georgia-Bold", 754) + 6
    top = para(c, "Stadiums - Leagues - Academy - Community Energy",
               48, top, 13, BLUE, "Georgia", 754) + 24

    for line in ["ATT: Mr Patrice Motsepe, President",
                 "Confederation of African Football (CAF)"]:
        top = para(c, line, 48, top, 12, INK, "Georgia") + 4
    top = para(c, f"{DOC_DATE}   |   Ref {REF}", 48, top + 8, 10, MUTED, "Georgia") + 20

    top = para(c,
        "KoreNation, under the Kore Collective and the Commonwealth Sovereign "
        "Reserve Bank (CSRB), is pleased to present this Sovereign Grant "
        "proposal to the Confederation of African Football. A grant allocation "
        "of EUR 28,000,000,000 (twenty-eight billion euro) has been declared "
        "and sealed in favour of CAF under the CSRB Allocation Register "
        "(entry ALLOC-191, register v1.4), denominated in EUR and settled in "
        "recipient local currencies as koregrants per the register's rules.",
        48, top, 11.5, INK, "Georgia", 754) + 8
    top = para(c,
        "The grant funds a single continental programme: African Football "
        "Infrastructure - stadiums, leagues and an academy - plus a "
        "complementary community rollout detailed below.",
        48, top, 11.5, INK, "Georgia", 754) + 18

    top = band(c, top, "PILLAR ONE - 54 OLYMPIC-LEVEL STADIUMS")
    top = para(c,
        "One Olympic-level football stadium per African country - 54 stadiums "
        "in total - each designed to international competition standard and "
        "intended to anchor national football development. Delivery is staged "
        "per country against signed government and member-association "
        "memoranda of understanding, with land, permits and utility access "
        "confirmed before construction funds are released.",
        48, top, 11.5, INK, "Georgia", 754) + 18

    top = band(c, top, "PILLAR TWO - 9 PROFESSIONAL LEAGUES")
    top = para(c,
        "Nine professional soccer leagues across the continent, structured as "
        "a continuous pathway from school level through development tiers to "
        "the professional game. The leagues are designed so a schoolboy or "
        "schoolgirl in any member country has a visible, funded route to "
        "professional football - and so African talent is developed, retained "
        "and celebrated on the continent.",
        48, top, 11.5, INK, "Georgia", 754) + 18

    top = band(c, top, "PILLAR THREE - HIGH-PERFORMANCE ACADEMY")
    top = para(c,
        "A continental high-performance academy to develop elite players, "
        "coaches, officials and sports-science staff. We respectfully request "
        "CAF's permission and endorsement to engage Ajax Amsterdam to assist "
        "in the academy's design, curriculum and coaching methodology. Any "
        "engagement with the club remains subject to direct agreement with "
        "Ajax Amsterdam itself; this proposal seeks CAF's support for that "
        "approach, not a representation that the club is already committed.",
        48, top, 11.5, INK, "Georgia", 754) + 18

    footer(c, 1)
    c.showPage()

    # --- page 2 ------------------------------------------------------------
    letterhead(c, "Additional grant - ACE Global 3-Layer Cake rollout")
    top = band(c, 116, "ADDITIONAL GRANT - ACE GLOBAL 3-LAYER CAKE MODEL")
    top = para(c,
        "Complementing the football infrastructure programme, a further grant "
        "component funds the continental rollout of the ACE Global 3-Layer "
        "Cake model for sports fields and solar energy: community sports "
        "fields delivered together with solar generation capacity, layered so "
        "that each site produces sporting, energy and economic value for its "
        "community. The rollout is planned across the continent alongside the "
        "stadium and league programme.",
        48, top, 11.5, INK, "Georgia", 754) + 18

    top = band(c, top, "GOVERNANCE AND DELIVERY")
    for text in [
        "Grant status. The allocation is declared and sealed under the CSRB "
        "register; disbursement proceeds in staged tranches through the "
        "governed disbursement runbook, never ahead of verified delivery.",
        "Per-country structure. Each stadium, league tier, academy site and "
        "ACE Global field is governed by a signed memorandum of understanding "
        "with the member association and relevant public authority, covering "
        "land, permits, community obligations and long-term maintenance.",
        "Verification. Funds release against independently verified "
        "milestones - design sign-off, ground-breaking, construction stages "
        "and commissioning - with audit evidence retained for each tranche.",
        "Third parties. Ajax Amsterdam and ACE Global are named as intended "
        "delivery partners; both engagements require their own agreements and "
        "due-diligence sign-off before any funds are committed to them.",
    ]:
        top = para(c, text, 48, top, 11, INK, "Georgia", 754) + 10
    top += 12

    top = para(c,
        "We would welcome the opportunity to present this programme to you "
        "and the CAF executive, and to agree the first-country pilots and the "
        "academy engagement. A certificate recording the declared grant "
        "accompanies this proposal.",
        48, top, 11.5, INK, "Georgia", 754) + 24

    top = para(c, "With kind regards,", 48, top, 11.5, INK, "Georgia") + 10
    if SIGNATURE.exists():
        c.drawImage(ImageReader(str(SIGNATURE)), 48, HEIGHT - top - 54,
                    150, 54, preserveAspectRatio=True, anchor="c", mask="auto")
        top += 62
    else:
        top += 44
    top = para(c, "Bryan Maiden", 48, top, 13, NAVY, "Georgia-Bold") + 4
    para(c, "KoreNation / Kore Collective - on behalf of the CSRB\n"
            "bryan@korenet.cloud", 48, top, 10, MUTED, "Georgia")

    footer(c, 2)
    c.showPage()
    c.save()


# ---------------------------------------------------------------------------
# Certificate
# ---------------------------------------------------------------------------

def build_certificate(path: Path):
    c = Canvas(str(path), pagesize=(WIDTH, HEIGHT))
    c.setTitle("KoreNation | Sovereign Grant Certificate - CAF")
    c.setAuthor("KoreNation / Kore Collective")

    c.setFillColor(HexColor(WHITE))
    c.rect(0, 0, WIDTH, HEIGHT, fill=1, stroke=0)
    c.setStrokeColor(HexColor(GOLD))
    c.setLineWidth(3)
    c.rect(30, 30, WIDTH - 60, HEIGHT - 60)
    c.setLineWidth(0.7)
    c.setStrokeColor(HexColor(NAVY))
    c.rect(38, 38, WIDTH - 76, HEIGHT - 76)

    c.setFillColor(HexColor(NAVY))
    c.rect(38, HEIGHT - 150, WIDTH - 76, 112, fill=1, stroke=0)
    c.setFillColor(HexColor(GOLD))
    c.rect(38, HEIGHT - 156, WIDTH - 76, 6, fill=1, stroke=0)
    mark(c, CREST, WIDTH / 2 - 34, 46, 68, 68)
    c.setFillColor(HexColor(WHITE))
    c.setFont("Georgia", 30)
    c.drawCentredString(WIDTH / 2 + 44, HEIGHT - 92, "KoreNation")
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(HexColor(GOLD))
    c.drawCentredString(WIDTH / 2 + 44, HEIGHT - 112, "K O R E   C O L L E C T I V E")

    top = 210
    top = para(c, "SOVEREIGN GRANT", 0, top, 15, GOLD, "Georgia-Bold",
               WIDTH - 96, centre=True) + 4
    top = para(c, "CERTIFICATE OF AWARD", 0, top, 27, NAVY, "Georgia-Bold",
               WIDTH - 96, centre=True) + 26

    top = para(c, "This certificate records that a sovereign grant of",
               0, top, 12, INK, "Georgia", WIDTH - 96, centre=True) + 8
    top = para(c, "EUR 28,000,000,000", 0, top, 30, NAVY, "Georgia-Bold",
               WIDTH - 96, centre=True) + 4
    top = para(c, "(TWENTY-EIGHT BILLION EURO)", 0, top, 11, BLUE,
               "Georgia-Bold", WIDTH - 96, centre=True) + 18
    top = para(c, "has been declared and sealed in favour of", 0, top, 12,
               INK, "Georgia", WIDTH - 96, centre=True) + 8
    top = para(c, "Confederation of African Football", 0, top, 22, NAVY,
               "Georgia-Bold", WIDTH - 96, centre=True) + 6
    top = para(c, "ATT: Mr Patrice Motsepe, President", 0, top, 12, BLUE,
               "Georgia", WIDTH - 96, centre=True) + 26

    top = para(c,
        "for the African Football Infrastructure programme: 54 Olympic-level "
        "stadiums, one in each African country; nine professional leagues "
        "forming a pathway from school level to the professional game; a "
        "continental high-performance academy, with Ajax Amsterdam to be "
        "engaged as academy partner subject to agreement; and the ACE Global "
        "3-Layer Cake rollout of sports fields and solar energy across the "
        "continent.",
        0, top, 11.5, INK, "Georgia", WIDTH - 190, centre=True) + 22

    c.setStrokeColor(HexColor(GOLD))
    c.setLineWidth(1.2)
    c.line(WIDTH / 2 - 190, HEIGHT - top - 4, WIDTH / 2 + 190, HEIGHT - top - 4)
    top += 22

    top = para(c,
        "Declared under CSRB Allocation Register v1.4 - entry ALLOC-191\n"
        "EUR declared; settled in recipient local currencies as koregrants\n"
        "Declared and sealed - disbursed in staged tranches against verified delivery",
        0, top, 10.5, MUTED, "Georgia", WIDTH - 190, centre=True) + 70

    # signature + seal row
    if SIGNATURE.exists():
        c.drawImage(ImageReader(str(SIGNATURE)), WIDTH / 2 - 260,
                    HEIGHT - top - 60, 140, 52, preserveAspectRatio=True,
                    anchor="c", mask="auto")
    c.setFont("Georgia-Bold", 13)
    c.setFillColor(HexColor(NAVY))
    c.drawCentredString(WIDTH / 2 - 190, HEIGHT - top - 80, "Bryan Maiden")
    c.setFont("Georgia", 9.5)
    c.setFillColor(HexColor(MUTED))
    c.drawCentredString(WIDTH / 2 - 190, HEIGHT - top - 96,
                        "KoreNation / Kore Collective - on behalf of the CSRB")
    mark(c, SEAL, WIDTH / 2 + 100, top - 8, 96, 96)

    top += 120
    top = para(c, f"Awarded this {DOC_DATE}   |   Ref {REF}",
               0, top, 10, MUTED, "Georgia", WIDTH - 96, centre=True)

    c.setFont("Arial", 7.5)
    c.setFillColor(HexColor(MUTED))
    c.drawCentredString(WIDTH / 2, 48,
        "KORENATION / KORE COLLECTIVE - SOVEREIGN GRANT - DECLARED AND SEALED, NOT YET DISBURSED")

    c.showPage()
    c.save()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    proposal = OUT / "KORENATION_CAF_SOVEREIGN_GRANT_PROPOSAL_26September2026.pdf"
    certificate = OUT / "KORENATION_CAF_SOVEREIGN_GRANT_CERTIFICATE_26September2026.pdf"
    brand.register_fonts()
    build_proposal(proposal)
    build_certificate(certificate)
    print(proposal)
    print(certificate)


if __name__ == "__main__":
    main()
