#!/usr/bin/env python3
"""Render a fixed-layout KoreNation atlas for LIFE and KoreNet."""

from __future__ import annotations

import argparse
import io
import textwrap
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = (
    REPO_ROOT
    / "deliverables"
    / "ecosystem-atlas"
    / "2026-08-26"
    / "KORENATION_LIFE_KORENET_COFFEE_TABLE_ATLAS_20260826.pdf"
)
CREST = REPO_ROOT / ".artifacts" / "afra-site" / "wwwroot" / "images" / "korenation-crest.png"
AFRA = REPO_ROOT / ".artifacts" / "afra-home-desktop-1440.png"
TRADEX = REPO_ROOT / ".artifacts" / "koretradex-workbench-desktop.png"
TRADEX_MOBILE = REPO_ROOT / ".artifacts" / "koretradex-workbench-mobile.png"

W, H = A4
NAVY = colors.HexColor("#08182D")
NAVY_2 = colors.HexColor("#102B4E")
GOLD = colors.HexColor("#C7A35A")
GOLD_LIGHT = colors.HexColor("#E8D8AA")
IVORY = colors.HexColor("#F6F3EA")
INK = colors.HexColor("#182231")
SLATE = colors.HexColor("#536170")
TEAL = colors.HexColor("#0E7C79")
GREEN = colors.HexColor("#2F8B63")
RED = colors.HexColor("#A64242")
SKY = colors.HexColor("#63A9CE")


def _rgb(color: colors.Color) -> tuple[int, int, int]:
    return tuple(round(channel * 255) for channel in (color.red, color.green, color.blue))


def _image_reader(
    path: Path,
    size: tuple[int, int],
    *,
    darken: float = 1.0,
    background: colors.Color = NAVY,
) -> ImageReader:
    with Image.open(path).convert("RGBA") as source:
        fitted = ImageOps.fit(source, size, method=Image.Resampling.LANCZOS)
        if darken != 1.0:
            fitted = ImageEnhance.Brightness(fitted).enhance(darken)
        base = Image.new("RGBA", size, (*_rgb(background), 255))
        base.alpha_composite(fitted)
        stream = io.BytesIO()
        base.convert("RGB").save(stream, format="JPEG", quality=92)
    stream.seek(0)
    return ImageReader(stream)


def _crest_reader(size: int = 700) -> ImageReader:
    with Image.open(CREST).convert("RGBA") as source:
        source = source.crop((20, 145, 490, 715))
        pixels = [
            (red, green, blue, 0)
            if red > 248 and green > 248 and blue > 248
            else (red, green, blue, alpha)
            for red, green, blue, alpha in source.get_flattened_data()
        ]
        source.putdata(pixels)
        source.thumbnail((size - 60, size - 60), Image.Resampling.LANCZOS)
        square = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        square.alpha_composite(
            source,
            ((size - source.width) // 2, (size - source.height) // 2),
        )
        stream = io.BytesIO()
        square.save(stream, format="PNG")
    stream.seek(0)
    return ImageReader(stream)


def _fit_lines(text: str, font: str, size: float, width: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if not current or stringWidth(candidate, font, size) <= width:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _text(
    c: canvas.Canvas,
    text: str,
    x: float,
    y: float,
    width: float,
    *,
    font: str = "Helvetica",
    size: float = 10,
    leading: float | None = None,
    color: colors.Color = INK,
    max_lines: int | None = None,
) -> float:
    leading = leading or size * 1.35
    lines: list[str] = []
    for paragraph in text.split("\n"):
        lines.extend(_fit_lines(paragraph, font, size, width) if paragraph else [""])
    if max_lines is not None:
        lines = lines[:max_lines]
    c.setFillColor(color)
    c.setFont(font, size)
    for line in lines:
        c.drawString(x, y, line)
        y -= leading
    return y


def _label(c: canvas.Canvas, text: str, x: float, y: float, color: colors.Color = GOLD) -> None:
    c.setFillColor(color)
    c.setFont("Helvetica-Bold", 8)
    c.drawString(x, y, text.upper())


def _footer(c: canvas.Canvas, page: int, title: str, *, dark: bool = False) -> None:
    color = GOLD_LIGHT if dark else SLATE
    c.setStrokeColor(color)
    c.setLineWidth(0.35)
    c.line(34, 28, W - 34, 28)
    c.setFillColor(color)
    c.setFont("Helvetica", 6.8)
    c.drawString(34, 17, "KORENATION • LIFE / KORENET ATLAS • 26 AUGUST 2026")
    c.drawCentredString(W / 2, 17, title.upper())
    c.drawRightString(W - 34, 17, f"{page:02d}")


def _page_title(c: canvas.Canvas, kicker: str, title: str, page: int) -> float:
    c.setFillColor(IVORY)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    _label(c, kicker, 42, H - 48)
    y = _text(c, title, 42, H - 82, W - 84, font="Helvetica-Bold", size=27, leading=30, color=NAVY)
    c.setFillColor(GOLD)
    c.rect(42, y - 4, 76, 3, fill=1, stroke=0)
    _footer(c, page, kicker)
    return y - 28


def _pill(c: canvas.Canvas, x: float, y: float, text: str, fill: colors.Color) -> None:
    width = stringWidth(text.upper(), "Helvetica-Bold", 7) + 18
    c.setFillColor(fill)
    c.roundRect(x, y - 10, width, 16, 8, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 7)
    c.drawCentredString(x + width / 2, y - 4.5, text.upper())


def _card(
    c: canvas.Canvas,
    x: float,
    y: float,
    width: float,
    height: float,
    title: str,
    body: str,
    *,
    accent: colors.Color = GOLD,
    number: str | None = None,
) -> None:
    c.setFillColor(colors.white)
    c.setStrokeColor(colors.HexColor("#D9D4C8"))
    c.roundRect(x, y - height, width, height, 6, fill=1, stroke=1)
    c.setFillColor(accent)
    c.rect(x, y - height, 5, height, fill=1, stroke=0)
    if number:
        c.setFont("Helvetica-Bold", 24)
        c.drawString(x + 16, y - 34, number)
        title_y = y - 54
    else:
        title_y = y - 25
    _text(c, title, x + 16, title_y, width - 30, font="Helvetica-Bold", size=11, leading=13, color=NAVY)
    _text(c, body, x + 16, title_y - 28, width - 30, size=8.4, leading=11.2, color=SLATE)


def _cover(c: canvas.Canvas) -> None:
    c.setFillColor(NAVY)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setFillColor(NAVY_2)
    c.circle(W * 0.82, H * 0.18, 210, fill=1, stroke=0)
    c.setFillColor(GOLD)
    c.rect(0, H - 8, W, 8, fill=1, stroke=0)
    c.drawImage(_crest_reader(), 42, H - 162, 100, 100, mask="auto")
    _label(c, "KoreNation Atlas No. 01", 42, H - 190)
    _text(c, "LIFE", 42, H - 256, W - 84, font="Helvetica-Bold", size=62, leading=62, color=colors.white)
    _text(c, "KoreNation / KoreNet", 44, H - 306, W - 88, font="Helvetica-Bold", size=26, leading=30, color=GOLD_LIGHT)
    _text(
        c,
        "An introduction to a human-centred operating system, a jurisdictional policy layer, and the network that carries identity, evidence and value.",
        44,
        H - 362,
        W * 0.66,
        font="Helvetica",
        size=13,
        leading=19,
        color=colors.white,
    )
    _pill(c, 44, 148, "Production overview", TEAL)
    _pill(c, 169, 148, "Evidence qualified", GREEN)
    c.setFillColor(GOLD_LIGHT)
    c.setFont("Helvetica", 8)
    c.drawString(44, 74, "Kore Collective (Pty) Ltd • Registration 2020/118214/07")
    c.drawString(44, 58, "26 August 2026 • Confidential overview and marketing edition")


def _opening(c: canvas.Canvas, page: int) -> None:
    y = _page_title(c, "The proposition", "Three names. One operating idea.", page)
    c.setFillColor(NAVY)
    c.roundRect(42, y - 225, W - 84, 210, 8, fill=1, stroke=0)
    _text(c, "LIFE", 62, y - 52, 130, font="Helvetica-Bold", size=30, color=GOLD_LIGHT)
    _text(c, "The human and institutional operating model. In code, LIFE also becomes a four-rung gate: Liquidity, Identity, Finality, Evidence.", 62, y - 86, 140, size=9.3, leading=13, color=colors.white)
    _text(c, "KoreNation", 224, y - 52, 150, font="Helvetica-Bold", size=21, color=GOLD_LIGHT)
    _text(c, "The jurisdiction and entitlement layer: what is permitted, under which authority, on which rail, with which reporting obligations.", 224, y - 86, 145, size=9.3, leading=13, color=colors.white)
    _text(c, "KoreNet", 398, y - 52, 130, font="Helvetica-Bold", size=25, color=GOLD_LIGHT)
    _text(c, "The connectivity and settlement platform: authenticated routing, messages, ledgers, reconciliation and evidence.", 398, y - 86, 130, size=9.3, leading=13, color=colors.white)
    _text(c, "The shared promise", 42, y - 276, 210, font="Helvetica-Bold", size=18, color=NAVY)
    _text(c, "A financial and civic system should know who is acting, whether the action is permitted, whether value is truly available, whether settlement is final, and where the evidence lives.", 42, y - 308, W - 84, size=12, leading=17, color=INK)


def _life_two_views(c: canvas.Canvas, page: int) -> None:
    y = _page_title(c, "LIFE", "An experience layer. A readiness discipline.", page)
    _card(c, 42, y, 244, 214, "Living Intelligent Financial Ecosystem", "The broader product identity is a sovereign financial, identity, governance and human operating system. Its implemented orchestrator exposes lanes for identity, settlement, governance, healthcare, education, treaty, UBI and sovereign-global coordination.", accent=TEAL, number="01")
    _card(c, 309, y, 244, 214, "Liquidity • Identity • Finality • Evidence", "The operational ladder is a fail-closed readiness gate. It asks four different questions before a result may be represented as real: is value available, is identity established, is state final, and is evidence sufficient?", accent=GOLD, number="02")
    c.setFillColor(NAVY_2)
    c.roundRect(42, y - 260, W - 84, 108, 6, fill=1, stroke=0)
    _text(c, "The distinction matters", 62, y - 292, 180, font="Helvetica-Bold", size=14, color=GOLD_LIGHT)
    _text(c, "The first LIFE describes the world the platform is trying to serve. The second is the discipline that prevents the platform from claiming success without liquidity, identity, finality and evidence.", 62, y - 322, W - 124, size=10.2, leading=14.5, color=colors.white)


def _ladder(c: canvas.Canvas, page: int) -> None:
    y = _page_title(c, "The LIFE ladder", "Four questions before confidence.", page)
    items = [
        ("L", "LIQUIDITY", "Is usable value actually available under the applicable account, currency, restriction and timing rules?", TEAL),
        ("I", "IDENTITY", "Are the person, institution, mandate, credential and entitlement established by authoritative records?", SKY),
        ("F", "FINALITY", "Has the applicable rail or system of record reached the state it defines as final, posted or irrevocable?", GOLD),
        ("E", "EVIDENCE", "Can every material claim be traced to an authenticated source, immutable reference and reproducible calculation?", GREEN),
    ]
    for index, (letter, title, body, color) in enumerate(items):
        top = y - index * 116
        c.setFillColor(color)
        c.circle(82, top - 35, 30, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 25)
        c.drawCentredString(82, top - 44, letter)
        c.setStrokeColor(color)
        c.setLineWidth(2)
        c.line(114, top - 35, 154, top - 35)
        _text(c, title, 166, top - 25, 180, font="Helvetica-Bold", size=15, color=NAVY)
        _text(c, body, 166, top - 49, 350, size=9.4, leading=13, color=SLATE)


def _lanes(c: canvas.Canvas, page: int) -> None:
    y = _page_title(c, "LIFE lanes", "Eight pathways through one control fabric.", page)
    lanes = [
        ("IDENTITY", "Authenticate • validate • risk • passport • anchor"),
        ("SETTLEMENT", "Authenticate • price • route • settle • post • notify"),
        ("GOVERNANCE", "Authenticate • submit • vote • anchor • notify"),
        ("HEALTHCARE", "Claim • risk • adjudicate • disburse • post"),
        ("EDUCATION", "Enrol • credential • anchor • notify"),
        ("TREATY", "Register • validate • activate • anchor"),
        ("UBI", "Enrol • verify • disburse • post"),
        ("SOVEREIGN GLOBAL", "Align • assess • interoperate • notify"),
    ]
    for i, (name, body) in enumerate(lanes):
        col = i % 2
        row = i // 2
        x = 42 + col * 268
        top = y - row * 104
        _card(c, x, top, 244, 84, name, body, accent=TEAL if col == 0 else GOLD)
    _text(c, "Every implemented lane begins with KoreID authentication. A blocked risk band halts routing; step errors stop the lane and preserve the result as blocked or failed.", 42, y - 438, W - 84, font="Helvetica-Bold", size=9.5, leading=13.5, color=NAVY)


def _korenation(c: canvas.Canvas, page: int) -> None:
    y = _page_title(c, "KoreNation", "The constitutional layer of movement.", page)
    pillars = [
        ("Jurisdiction policy", "Per-country rail and operation rules"),
        ("Rail entitlement", "Who may transact where"),
        ("Regulatory gateway", "Licence • permit • consent"),
        ("Sanctions fabric", "Authoritative list ingestion"),
        ("Tax & reporting", "Jurisdiction-specific schemas"),
        ("Sovereign ledger", "Authority-grade decision record"),
    ]
    for i, (name, body) in enumerate(pillars):
        col = i % 3
        row = i // 3
        _card(c, 42 + col * 178, y - row * 136, 160, 114, name, body, accent=[GOLD, TEAL, SKY][col], number=f"{i+1:02d}")
    c.setFillColor(NAVY)
    c.roundRect(42, y - 310, W - 84, 96, 6, fill=1, stroke=0)
    _text(c, "DECLARE  →  LICENCE  →  ENTITLE  →  ENFORCE  →  REPORT", 62, y - 348, W - 124, font="Helvetica-Bold", size=16, color=GOLD_LIGHT)
    _text(c, "Policy should precede optimisation. A route that is fast but not permitted is not a route.", 62, y - 380, W - 124, size=10, color=colors.white)


def _korenet(c: canvas.Canvas, page: int) -> None:
    y = _page_title(c, "KoreNet", "Connectivity below. Settlement above.", page)
    c.setFillColor(NAVY)
    c.roundRect(42, y - 156, W - 84, 136, 8, fill=1, stroke=0)
    _label(c, "Layer 4", 62, y - 48, GOLD)
    _text(c, "S.A.T.O.S.H.I Settlement", 62, y - 78, 250, font="Helvetica-Bold", size=22, color=colors.white)
    _text(c, "Payment state, ledger posting, reconciliation, finality and evidence. Value changes state only under explicit controls.", 330, y - 70, 200, size=10, leading=14, color=colors.white)
    c.setFillColor(NAVY_2)
    c.roundRect(42, y - 315, W - 84, 136, 8, fill=1, stroke=0)
    _label(c, "Layer 3", 62, y - 207, SKY)
    _text(c, "KoreNet Connectivity", 62, y - 237, 250, font="Helvetica-Bold", size=22, color=colors.white)
    _text(c, "Routing, messaging, bank and rail adapters, service discovery, callbacks and the transport fabric that carries signed intent.", 330, y - 229, 200, size=10, leading=14, color=colors.white)
    _text(c, "Identity and evidence span both layers. Neither layer turns a transport response into financial truth.", 42, y - 359, W - 84, font="Helvetica-Bold", size=11, color=NAVY)


def _system_map(c: canvas.Canvas, page: int) -> None:
    y = _page_title(c, "System atlas", "From human intent to auditable outcome.", page)
    nodes = [
        ("HUMAN INTENT", 54, y - 74, GOLD),
        ("KOREID", 218, y - 74, SKY),
        ("KORENATION", 382, y - 74, TEAL),
        ("KORENET", 382, y - 204, NAVY_2),
        ("RAIL / BANK", 218, y - 204, GREEN),
        ("EVIDENCE", 54, y - 204, GOLD),
    ]
    for name, x, top, color in nodes:
        c.setFillColor(color)
        c.roundRect(x, top - 62, 126, 62, 8, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 10)
        c.drawCentredString(x + 63, top - 37, name)
    arrows = [((180, y - 105), (218, y - 105)), ((344, y - 105), (382, y - 105)), ((445, y - 136), (445, y - 204)), ((382, y - 235), (344, y - 235)), ((218, y - 235), (180, y - 235)), ((117, y - 204), (117, y - 136))]
    c.setStrokeColor(SLATE)
    c.setLineWidth(1.5)
    for (x1, y1), (x2, y2) in arrows:
        c.line(x1, y1, x2, y2)
    _text(c, "Authenticate", 203, y - 92, 70, font="Helvetica-Bold", size=7, color=SLATE)
    _text(c, "Entitle", 365, y - 92, 60, font="Helvetica-Bold", size=7, color=SLATE)
    _text(c, "Route", 452, y - 175, 55, font="Helvetica-Bold", size=7, color=SLATE)
    _text(c, "Confirm", 352, y - 223, 60, font="Helvetica-Bold", size=7, color=SLATE)
    _text(c, "Anchor", 193, y - 223, 60, font="Helvetica-Bold", size=7, color=SLATE)
    _text(c, "Explain", 126, y - 173, 60, font="Helvetica-Bold", size=7, color=SLATE)
    _text(c, "The loop closes only when the external system of record and the internal evidence chain agree. Until then, the outcome remains pending, blocked, failed or unknown.", 42, y - 328, W - 84, size=11, leading=16, color=INK)


def _image_spread(c: canvas.Canvas, page: int, image: Path, title: str, caption: str, kicker: str) -> None:
    c.setFillColor(NAVY)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    c.drawImage(_image_reader(image, (1400, 900), darken=0.68), 0, 0, W, H, preserveAspectRatio=False)
    c.setFillColor(colors.Color(0.03, 0.09, 0.16, alpha=0.74))
    c.rect(0, 0, W, H, fill=1, stroke=0)
    _label(c, kicker, 44, H - 54)
    _text(c, title, 44, H - 100, W * 0.72, font="Helvetica-Bold", size=31, leading=35, color=colors.white)
    c.setFillColor(GOLD)
    c.rect(44, H - 178, 78, 3, fill=1, stroke=0)
    _text(c, caption, 44, H - 210, W * 0.62, size=11.5, leading=17, color=colors.white)
    _footer(c, page, kicker, dark=True)


def _governance(c: canvas.Canvas, page: int) -> None:
    y = _page_title(c, "Governance", "The system is designed to stop.", page)
    _text(c, "A trustworthy platform is not defined only by what it can execute. It is defined by the evidence it requires before it executes, and by its willingness to halt when that evidence is absent.", 42, y, W - 84, font="Helvetica-Bold", size=14, leading=20, color=NAVY)
    gates = [
        ("1", "Intent", "Human purpose, scope and authority are captured."),
        ("2", "Identity", "KoreID, credentials and entitlement are verified."),
        ("3", "Policy", "Jurisdiction, sanctions and mandate are evaluated."),
        ("4", "Evidence", "Inputs, approvals and system-of-record facts are sufficient."),
        ("5", "Commit", "Irreversible actions cross a separate governed gate."),
    ]
    for i, (num, title, body) in enumerate(gates):
        _card(c, 42, y - 62 - i * 77, W - 84, 62, title, body, accent=GOLD if i == 4 else TEAL, number=num)


def _status(c: canvas.Canvas, page: int) -> None:
    y = _page_title(c, "Evidence key", "What this atlas can — and cannot — claim.", page)
    entries = [
        ("IMPLEMENTED", GREEN, "A concrete code path, test, API contract or workflow exists in the repository."),
        ("DECLARED", SKY, "A design, topology, policy or product contract is documented but may require runtime proof."),
        ("OBSERVED", TEAL, "A live read-only query or captured artifact showed the stated condition at a specific time."),
        ("NOT VERIFIED", RED, "The available evidence does not establish the claim. No inference fills the gap."),
    ]
    for i, (name, color, body) in enumerate(entries):
        top = y - i * 106
        c.setFillColor(color)
        c.rect(42, top - 76, 16, 76, fill=1, stroke=0)
        _text(c, name, 74, top - 24, 150, font="Helvetica-Bold", size=14, color=NAVY)
        _text(c, body, 230, top - 22, 320, size=9.7, leading=14, color=SLATE)
    _text(c, "This edition intentionally excludes transaction volumes, performance percentages, certifications and deployment claims that were not independently supported by the examined records.", 42, y - 454, W - 84, font="Helvetica-Bold", size=10, leading=14, color=NAVY)


def _sources(c: canvas.Canvas, page: int) -> None:
    y = _page_title(c, "Source register", "Built from inspectable artifacts.", page)
    sources = [
        "LogicAppsNew/LIFE.Orchestrator/Program.cs, Models/LifeModels.cs and Services/LifeServices.cs",
        "config/fleet/production-orchestration-quorum.yaml — LIFE ladder definition",
        ".github/workflows/genesis-life-ci.yml — LIFE OS test and lint scope",
        "config/runbooks/rb-life-korenet-korenations-launch-001.yaml — verification-only source registration",
        "LogicAppsNew/docs/whitepapers/korenation.md — jurisdiction and entitlement design",
        ".github/copilot-instructions.md and AGENTS.md — KoreNet layers and governance boundaries",
        ".artifacts/afra-home-desktop-1440.png — observed AFRA interface capture",
        ".artifacts/koretradex-workbench-desktop.png — observed KoreTradeX interface capture",
    ]
    for i, source in enumerate(sources):
        top = y - i * 54
        c.setFillColor(GOLD if i % 2 == 0 else TEAL)
        c.circle(53, top - 4, 4, fill=1, stroke=0)
        _text(c, source, 70, top, W - 115, size=9.2, leading=12.8, color=INK)
    c.setFillColor(NAVY)
    c.roundRect(42, y - 472, W - 84, 74, 6, fill=1, stroke=0)
    _text(c, "Publication boundary", 60, y - 496, 140, font="Helvetica-Bold", size=12, color=GOLD_LIGHT)
    _text(c, "This atlas is an introduction and marketing overview, not an operational readiness certificate, legal opinion, financial statement, or authority to transact.", 205, y - 493, 330, size=8.8, leading=12.3, color=colors.white)


def _closing(c: canvas.Canvas, page: int) -> None:
    c.setFillColor(NAVY)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    c.drawImage(_crest_reader(), W / 2 - 55, H - 185, 110, 110, mask="auto")
    _text(c, "KoreNation", 42, H - 240, W - 84, font="Helvetica-Bold", size=34, leading=38, color=GOLD_LIGHT)
    _text(c, "A constitution for movement.", 42, H - 286, W - 84, font="Helvetica-Bold", size=20, color=colors.white)
    _text(c, "KoreNet is the network. LIFE is the discipline and the lived system. KoreNation is the policy boundary that makes movement accountable to identity, jurisdiction and evidence.", 42, H - 338, W - 84, size=12, leading=18, color=colors.white)
    c.setFillColor(GOLD)
    c.rect(42, 128, W - 84, 2, fill=1, stroke=0)
    _text(c, "Kore Collective (Pty) Ltd", 42, 102, 260, font="Helvetica-Bold", size=11, color=GOLD_LIGHT)
    _text(c, "Registration 2020/118214/07", 42, 84, 260, size=8.5, color=colors.white)
    _text(c, "Confidential • 26 August 2026", 42, 66, 260, size=8.5, color=colors.white)
    _footer(c, page, "Closing", dark=True)


def render(output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(output), pagesize=A4, pageCompression=1)
    c.setTitle("KoreNation LIFE / KoreNet Coffee-Table Atlas")
    c.setAuthor("Kore Collective (Pty) Ltd")
    pages = [
        lambda: _cover(c),
        lambda: _opening(c, 2),
        lambda: _life_two_views(c, 3),
        lambda: _ladder(c, 4),
        lambda: _lanes(c, 5),
        lambda: _korenation(c, 6),
        lambda: _korenet(c, 7),
        lambda: _system_map(c, 8),
        lambda: _image_spread(
            c,
            9,
            AFRA,
            "A civic interface to a governed system.",
            "An observed interface capture: a place where programmes, institutions and people can meet the governed platform.",
            "AFRA / KORENATION",
        ),
        lambda: _image_spread(
            c,
            10,
            TRADEX,
            "Operational surfaces make policy visible.",
            "An observed KoreTradeX workbench capture: workflow, risk and settlement context expressed as an operator-facing surface.",
            "KORETRADEX / KORENET",
        ),
        lambda: _governance(c, 11),
        lambda: _status(c, 12),
        lambda: _sources(c, 13),
        lambda: _closing(c, 14),
    ]
    for index, page in enumerate(pages):
        page()
        if index < len(pages) - 1:
            c.showPage()
    c.save()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    render(args.output)
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())