"""A bounded editorial proof using the first Investec proposal's brand sources."""

from collections import deque
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import json

import pymupdf
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph
from xml.sax.saxutils import escape

import brand
import build_investec_jv_binder as content


ROOT = content.REPO
OUT = content.OUT / "editorial_design_proof"
CREST = ROOT / ".artifacts/afra-site/wwwroot/images/korenation-crest.png"
REFERENCE = ROOT / "Scripts/generate_uganda_grant_docs_korenation_branding.py"
NAVY = "#0B1F3A"
BLUE = "#16335C"
GOLD = "#C6A15B"
PALE_GOLD = "#E4D2A6"
PAPER = "#FBFAF6"
WHITE = "#FFFFFF"
SLATE = "#4A5568"
LINE = "#D8D2C2"
WIDTH, HEIGHT = 595.276, 841.89
MARGIN = 43
TEXT_WIDTH = WIDTH - 2 * MARGIN


def isolated_crest():
    with Image.open(CREST) as original:
        image = original.crop((24, 205, 505, 705)).convert("RGBA")
    pixels = image.load()
    width, height = image.size
    queue = deque([(left, 0) for left in range(width)] + [(left, height - 1) for left in range(width)]
                  + [(0, top) for top in range(height)] + [(width - 1, top) for top in range(height)])
    visited = set()
    while queue:
        left, top = queue.popleft()
        if (left, top) in visited or not (0 <= left < width and 0 <= top < height):
            continue
        visited.add((left, top))
        red, green, blue, alpha = pixels[left, top]
        if min(red, green, blue) < 233:
            continue
        pixels[left, top] = (red, green, blue, 0)
        queue.extend(((left - 1, top), (left + 1, top), (left, top - 1), (left, top + 1)))
    return image


class Proof:
    def __init__(self, path):
        self.canvas = Canvas(str(path) if isinstance(path, (str, Path)) else path, pagesize=(WIDTH, HEIGHT))
        self.canvas.setTitle("KoreNation / Investec - Editorial design proof")
        self.canvas.setAuthor("KoreNation / Kore Collective")
        self.crest = isolated_crest()
        self.page = 0

    def rect(self, left, top, width, height, color):
        self.canvas.setFillColor(HexColor(color))
        self.canvas.rect(left, HEIGHT - top - height, width, height, stroke=0, fill=1)

    def rule(self, left, top, width, color=LINE, weight=0.6):
        self.canvas.setStrokeColor(HexColor(color))
        self.canvas.setLineWidth(weight)
        self.canvas.line(left, HEIGHT - top, left + width, HEIGHT - top)

    def text(self, value, left, top, width=TEXT_WIDTH, size=11, font="Georgia", color=NAVY, leading=None):
        style = ParagraphStyle("proof", fontName=font, fontSize=size, leading=leading or size * 1.42,
                               textColor=HexColor(color))
        paragraph = Paragraph(escape(value).replace("\n", "<br/>"), style)
        _, height = paragraph.wrap(width, HEIGHT)
        assert top + height < HEIGHT - 37, (self.page, value[:35], top + height)
        paragraph.drawOn(self.canvas, left, HEIGHT - top - height)
        return top + height

    def new_page(self, section, dark=False):
        if self.page:
            self.canvas.showPage()
        self.page += 1
        self.rect(0, 0, WIDTH, HEIGHT, NAVY if dark else PAPER)
        self.text("KoreNation", MARGIN, 27, 225, 20, color=PALE_GOLD if dark else NAVY)
        self.text("KORE COLLECTIVE", 408, 34, 145, 8, "Helvetica-Bold", PALE_GOLD if dark else SLATE)
        self.rule(MARGIN, 64, TEXT_WIDTH, GOLD)
        self.text(section.upper(), MARGIN, 84, size=8, font="Helvetica-Bold", color=GOLD if dark else SLATE)
        self.rule(MARGIN, 783, TEXT_WIDTH, GOLD)
        self.canvas.setFont("Helvetica", 7)
        self.canvas.setFillColor(HexColor(PALE_GOLD if dark else SLATE))
        self.canvas.drawString(MARGIN, 42, "CONFIDENTIAL  /  DISCUSSION DRAFT  /  DESIGN PROOF")
        self.canvas.drawRightString(WIDTH - MARGIN, 42, f"09 SEP 2026    /    {self.page:02d}")

    def cover(self):
        self.new_page("Prepared for Investec executive leadership", dark=True)
        self.canvas.drawImage(ImageReader(self.crest), 217, HEIGHT - 142 - 172,
                              width=165, height=172, mask="auto")
        self.text("Sovereign assets.\nInstitutional partnership.", MARGIN, 350,
                  size=35, color=WHITE, leading=43)
        self.rule(MARGIN, 465, 61, GOLD, 2)
        self.text("A proposed joint venture with Investec", MARGIN, 489, size=17, color=PALE_GOLD)
        self.text("Asset management and kingdom advisory.\nTreasury, banking and accountable digital infrastructure.",
                  MARGIN, 536, width=462, size=12, color=WHITE, leading=19)
        self.rule(MARGIN, 615, TEXT_WIDTH, BLUE)
        self.text("51 / 49", MARGIN, 638, 230, 37, color=PALE_GOLD)
        self.text("PROPOSED OWNERSHIP", 304, 642, 248, 8, "Helvetica-Bold", PALE_GOLD)
        self.text("Kore 51% / Investec 49%\nAlternative structures remain under discussion.",
                  304, 663, 248, 10, "Helvetica", WHITE)
        self.text("KoreNation Sovereign Banking  /  Kore Collective\nA proponent discussion document; not Investec-issued or an agreement.",
                  MARGIN, 728, size=8, font="Helvetica", color=PALE_GOLD)

    def executive_left(self):
        self.new_page("01 / Executive proposition")
        self.text("A clear invitation.\nA disciplined beginning.", MARGIN, 119, size=29, leading=37)
        self.text("Combine Kore's proposed asset and development network with\nbank-approved services, evidenced mandates and independent assurance.",
                  MARGIN, 214, size=12, color=SLATE, leading=18)
        self.rule(MARGIN, 282, TEXT_WIDTH)
        self.text("01", MARGIN, 305, 100, 35, color=GOLD)
        self.text("The institutional proposition", 168, 305, 382, 15)
        self.text("A majority-Kore joint venture would evaluate asset management, kingdom financial advice, treasury, custody, project finance and digital infrastructure. Each contribution needs its own evidence: assignable technology, qualified origination, enforceable mandates and independently admissible assets.",
                  168, 340, 382, 11, leading=16)
        self.rule(168, 451, 384)
        self.text("02", MARGIN, 474, 100, 35, color=GOLD)
        self.text("The bank's proposed role", 168, 474, 382, 15)
        self.text("Invite Investec to shape the licensed perimeter, banking products, credit appetite, treasury and custody arrangements, and the integration standards. Banking permissions are not transferred by this proposal. Client assets, proprietary capital and bank liquidity must remain legally and operationally distinct.",
                  168, 509, 382, 11, leading=16)
        self.rule(168, 620, 384)
        self.text("03", MARGIN, 643, 100, 35, color=GOLD)
        self.text("The first executive decision", 168, 643, 382, 15)
        self.text("Appoint bank and Kore leads, authenticate the account evidence, address the urgent service requests and agree a bounded feasibility workstream. No claimed asset value or source-register entry substitutes for bank confirmation.",
                  168, 678, 382, 11, leading=16)
        self.text("Basis: current executive-proposal manuscript; proposed responsibilities, not established mandates.",
                  MARGIN, 758, size=7, font="Helvetica", color=SLATE)

    def executive_right(self):
        self.new_page("02 / Opening engagement")
        self.text("First establish availability.\nThen execute authorised services.", MARGIN, 119, size=27, leading=35)
        self.text("An urgent request is not a balance confirmation.\nA drawable facility is not deposited cash.", MARGIN, 216, size=13, color=SLATE)
        self.rule(MARGIN, 282, TEXT_WIDTH)
        rows = [
            ("01", "Bank-originated evidence", "At the outset, require authenticated camt.053 or MT940 statements for the agreed account scope. Obtain separate clarification of available funds and restrictions; a credit-line alternative needs its own lender confirmation."),
            ("02", "US$10 million: urgent decision", "Dated request for 9 September 2026, covering Microsoft licensing and emergency staff relief. Secure invoice and beneficiary evidence, authorised instructions and a named processing or escalation contact are required."),
            ("03", "US$500 million: usable liquidity", "Available cash may remain in Kore Collective's account, or an existing credit line may meet the request if the bank confirms actual drawability. These are alternatives, not cumulative balances. No immediate outward payment is assumed."),
            ("04", "Payroll and KoreOne", "Prioritise secure payroll onboarding and card-programme feasibility. Confirm funding, account mandates, file/API controls, scheme requirements and exception handling. No release, card approval or live service is represented here."),
        ]
        self.canvas.setStrokeColor(HexColor(LINE))
        self.canvas.setLineWidth(1)
        self.canvas.line(60, HEIGHT - 323, 60, HEIGHT - 687)
        for index, (number, heading, body) in enumerate(rows):
            top = 307 + index * 108
            self.rect(43, top + 1, 35, 31, NAVY)
            self.text(number, 50, top + 7, 25, 11, "Helvetica-Bold", PALE_GOLD)
            self.text(heading, 96, top, 456, 14)
            self.text(body, 96, top + 29, 456, 10.5, leading=15)
        self.text("The US$10m treatment within or additional to US$500m remains unagreed.\nFull terms and evidence limits remain in the main proposal; this is a design proof.",
                  MARGIN, 746, size=8, font="Helvetica", color=SLATE, leading=12)

    def funding(self):
        self.new_page("03 / Funding architecture")
        self.text("One base.\nTwo distinct uses.", MARGIN, 118, size=32, leading=38)
        self.text("P = 1.30 x B", 333, 123, 219, 23, color=BLUE)
        self.text("B = US$500 million\nFully funded cash illustration", 333, 165, 219, 10, "Helvetica", SLATE)
        self.text("US$650m", MARGIN, 235, 240, 33)
        self.text("TOTAL PROPOSED POOL", 309, 242, 243, 8, "Helvetica-Bold", SLATE)
        self.text("US$500m principal + US$150m allocations", 309, 264, 243, 10, "Helvetica", SLATE)
        self.rule(MARGIN, 303, TEXT_WIDTH)
        principal_width = float(Decimal(100) / 130) * TEXT_WIDTH
        allocation_width = TEXT_WIDTH - principal_width
        self.rect(MARGIN, 325, principal_width, 65, NAVY)
        self.rect(MARGIN + principal_width, 325, allocation_width, 65, GOLD)
        self.text("US$500m", MARGIN + 15, 337, principal_width - 30, 20, color=WHITE)
        self.text("AVAILABLE PRINCIPAL / 100% OF B", MARGIN + 15, 370, principal_width - 30, 7, "Helvetica-Bold", PALE_GOLD)
        self.text("US$150m", MARGIN + principal_width + 11, 339, allocation_width - 22, 17, color=NAVY)
        self.text("30% OF B", MARGIN + principal_width + 11, 370, allocation_width - 22, 7, "Helvetica-Bold", NAVY)
        self.text("Widths show 100:30 parts of P. Every recipient percentage below is calculated on B.",
                  MARGIN, 405, size=8, font="Helvetica", color=SLATE)
        self.text("RECIPIENT / PROPOSED PURPOSE", MARGIN, 441, 256, 8, "Helvetica-Bold", SLATE)
        self.text("% OF B", 332, 441, 70, 8, "Helvetica-Bold", SLATE)
        self.text("USD MILLIONS", 460, 441, 93, 8, "Helvetica-Bold", SLATE)
        for index, (recipient, percent) in enumerate(content.ALLOCATIONS):
            top = 468 + index * 27
            self.text(recipient, MARGIN, top, 270, 10, "Helvetica", NAVY)
            self.text(f"{percent}%", 335, top, 40, 10, "Helvetica-Bold", NAVY)
            self.rect(383, top + 4, percent * 8, 7, BLUE if index % 2 == 0 else GOLD)
            amount = Decimal(500) * percent / 100
            self.text(f"{amount:,.0f}", 506, top, 46, 10, "Helvetica-Bold", NAVY)
        self.rule(MARGIN, 693, TEXT_WIDTH)
        self.text("30% OF B ALLOCATED", MARGIN, 706, 325, 9, "Helvetica-Bold", NAVY)
        self.text("US$150m", 460, 702, 92, 15, color=NAVY)
        self.text("Cash illustration only: an undrawn credit line does not fund the allocations.\nUS$500m can remain disposable in Kore Collective's account; its separate 5% allocation is US$25m.\nNo bank balance, payment or approval is established by this diagram. Source: owner's corrected terms.",
                  MARGIN, 736, size=7.5, font="Helvetica", color=SLATE, leading=11)


def verify(path):
    with pymupdf.open(path) as document:
        assert len(document) == 4
        for page in document:
            blocks = page.get_text("dict")["blocks"]
            spans = [span for block in blocks if "lines" in block
                     for line in block["lines"] for span in line["spans"] if span["text"].strip()]
            assert "DESIGN PROOF" in page.get_text()
            for index, span in enumerate(spans):
                bounds = pymupdf.Rect(span["bbox"])
                assert page.rect.contains(bounds), (page.number, span["text"], "clipped")
                for other in spans[index + 1:]:
                    assert (bounds & pymupdf.Rect(other["bbox"])).get_area() < 1, (page.number, span["text"], other["text"])
        text = " ".join(document[-1].get_text().split())
        for recipient, percent in content.ALLOCATIONS:
            assert f"{recipient} {percent}% {500 * percent // 100}" in text, recipient
        assert "undrawn credit line does not fund" in text
        assert "30% OF B" in text and "US$650m" in text


def build():
    brand.register_fonts()
    assert brand.SERIF == "Georgia"
    assert content.ALLOCATIONS == [("Investec", 7), ("SARB / Government", 5), ("Kore Collective", 5),
                                  ("Perpetual Trade", 5), ("Mandate", 3), ("KoreNation", 3),
                                  ("Support Staff", 1), ("Everyone Else", 1)]
    assert sum(Decimal(500) * percent / 100 for _, percent in content.ALLOCATIONS) == Decimal(150)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "KORENATION_INVESTEC_EDITORIAL_DESIGN_PROOF.pdf"
    proof = Proof(path)
    proof.cover()
    proof.executive_left()
    proof.executive_right()
    proof.funding()
    proof.canvas.save()
    verify(path)
    with pymupdf.open(path) as document:
        for index, page in enumerate(document):
            page.get_pixmap(matrix=pymupdf.Matrix(1.6, 1.6), alpha=False).save(OUT / f"PROOF_{index + 1:02d}.png")
    with Image.open(OUT / "PROOF_02.png") as left, Image.open(OUT / "PROOF_03.png") as right:
        spread = Image.new("RGB", (left.width + right.width + 20, left.height), LINE)
        spread.paste(left, (0, 0))
        spread.paste(right, (left.width + 20, 0))
        spread.save(OUT / "EDITORIAL_SPREAD.png")
    manifest = {"scope": "Four-page design proof only; full binder and original annexures unchanged",
                "brand_reference": str(REFERENCE.relative_to(ROOT)),
                "brand_reference_sha256": sha256(REFERENCE.read_bytes()).hexdigest(),
                "crest_source": str(CREST.relative_to(ROOT)), "crest_sha256": sha256(CREST.read_bytes()).hexdigest(),
                "crest_treatment": "Crop surrounding caption; remove only edge-connected near-white background; original unchanged",
                "colors": {"navy": NAVY, "gold": GOLD},
                "validation": ["four pages", "no clipped or overlapping text", "exact recipient percentages and amounts", "cash-or-credit caveat retained"],
                "pdf_sha256": sha256(path.read_bytes()).hexdigest()}
    (OUT / "PROOF_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: four-page design proof; layout and allocation checks passed. {path}")


if __name__ == "__main__":
    build()