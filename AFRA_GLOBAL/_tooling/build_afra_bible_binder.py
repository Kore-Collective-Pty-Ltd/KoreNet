"""The AFRA Bible, rendered with the same Binder design system as the bank
sovereign JV proposals (build_investec_jv_binder.py / build_rmb_fnb_jv_binder.py /
build_sa_banking_compliance_bible.py) - crest/seal branding, dark dividers,
box-grid diagrams and a source register - instead of the plain flowing-text
layout in exports/publication/AFRA_BIBLE_PUBLICATION.pdf.

Every book, chapter title and paragraph is PARSED DIRECTLY from
04_Bible/AFRA_BIBLE.md at build time (not re-typed into this script), so the
PDF cannot drift from the approved manuscript the way the existing publication
export had: 04_Bible/AFRA_BIBLE.md documents twelve books of three chapters
each (36 total); the existing exports/publication/AFRA_BIBLE_PUBLICATION.pdf
was generated from an earlier, shorter draft and no longer matches it.

No paragraph text is invented here. The one recurring design element that is
NOT lifted verbatim from a specific chapter - the "how this chapter argues"
four-box key on every chapter page - is grounded in the manuscript's own,
already-published editorial rule (BIBLE_EDITORIAL_STANDARD.md SS5-6: thesis,
a proposed situation, the strongest objection, a reasoned response), not
invented for this renderer.
"""

from __future__ import annotations

import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import brand
import build_rmb_fnb_jv_binder as rmb_fnb
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics

REPO = rmb_fnb.REPO
SRC = REPO / "AFRA_GLOBAL/04_Bible/AFRA_BIBLE.md"
OUT = REPO / "deliverables/afra-bible/2026-09-11"
WIDTH, HEIGHT = rmb_fnb.WIDTH, rmb_fnb.HEIGHT
NAVY, FOREST, GOLD, WHITE, INK, PAPER, GREEN = (
    rmb_fnb.NAVY, rmb_fnb.FOREST, rmb_fnb.GOLD, rmb_fnb.WHITE, rmb_fnb.INK, rmb_fnb.PAPER, rmb_fnb.GREEN
)

READING_KEY = ["The thesis", "A proposed situation", "The strongest objection", "A reasoned response"]


def clean_md(text):
    """Markdown source prose -> plain paragraph text safe for Binder.text().

    Strips link/backtick/bold markup (kept plain, not re-tagged, so this never
    collides with Binder.text()'s own html.escape()) and joins wrapped source
    lines into one flowing line.
    """
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = text.replace("**", "")
    text = text.replace("\n", " ")
    return re.sub(r"\s+", " ", text).strip()


def fit_label(text, size=12, font="Arial-Bold", max_width=290):
    """Truncate a diagram box label so it never wraps inside its fixed-height box."""
    if pdfmetrics.stringWidth(text, font, size) <= max_width:
        return text
    while text and pdfmetrics.stringWidth(text + "...", font, size) > max_width:
        text = text[:-1]
    return text.rstrip(", ") + "..."


def parse_bible():
    text = SRC.read_text(encoding="utf-8")

    note = re.search(r"^## A NOTE BEFORE THE BOOKS\s*\n\n(.*?)\n\n---\n\n# BOOK", text, re.S | re.M).group(1)
    front_paragraphs = [clean_md(p) for p in note.split("\n\n") if p.strip()]

    book_pattern = re.compile(
        r"^# BOOK ([IVXLC]+) \u2014 (.+?)\n\n\*\*Evidence and assumptions\.\*\* (.+?)\n\n(.*?)"
        r"(?=\n\n---\n\n# BOOK |\n\n---\n\n## DEPENDENCIES)",
        re.S | re.M,
    )
    books = []
    for match in book_pattern.finditer(text):
        roman, title, evidence, body = match.groups()
        sections = []
        # title uses [^\n]+ (not .+) so DOTALL on the body group can't let a
        # greedy title swallow every later section before backtracking.
        section_pattern = re.compile(r"^## (\d+)\. ([^\n]+)\n\n(.*?)(?=\n\n## \d+\.|\Z)", re.S | re.M)
        for section_match in section_pattern.finditer(body):
            num, sec_title, sec_body = section_match.groups()
            paragraphs = [clean_md(p) for p in sec_body.strip().split("\n\n")
                          if p.strip() and not p.strip().startswith("---")]
            sections.append({"num": int(num), "title": sec_title.strip(), "paragraphs": paragraphs})
        books.append({"roman": roman, "title": title.strip(), "evidence": clean_md(evidence), "sections": sections})

    assert len(books) == 12, f"expected 12 books, parsed {len(books)}"
    assert sum(len(b["sections"]) for b in books) == 36, "expected 36 chapters total"
    for book in books:
        assert len(book["sections"]) == 3, (book["roman"], len(book["sections"]))
        for section in book["sections"]:
            assert len(section["paragraphs"]) == 5, (book["roman"], section["num"], len(section["paragraphs"]))
    return front_paragraphs, books


# --------------------------------------------------------------------------
# Back matter, transcribed verbatim from 04_Bible/AFRA_BIBLE.md (not invented).
# --------------------------------------------------------------------------

DEPENDENCIES = [
    ("Evidence base", "White Paper and evidence register, subject to Charter precedence"),
    ("Charter principles", "Charter of Assumptions"),
    ("Constitutional detail", "Global Constitution"),
    ("Brand and typography", "Brand system - KoreNation system"),
    ("Publication production", "BIBLE_PRODUCTION_SPEC.md - screen proof distinguished from proposed print requirements"),
]

APPENDIX_A = [
    "Invent empirical figures, model inputs, dates, quotations or historical examples. Chapter numbers and source identifiers are navigation, not measured results.",
    "Assert a material factual claim without a supplied supporting record and its exact scope.",
    "Describe as achieved anything that is designed.",
    "Imply recognition, licensing, funding or audit the programme does not hold.",
    "Use a third-party mark, or the Red Cross emblem, in illustration.",
]

APPENDIX_C = [
    ("Books I and II", "General institutional failure history and unsupported founding chronology",
     "Replaced with expressly proposed situations; no comparative historical claim"),
    ("Chapters 6, 26, 33 and 35", "Absolute inability to amend broad groups of principles",
     "Charter Article 10 and Constitution Articles 28/30 described within their actual scope"),
    ("Chapters 19-20", "Claims about prevalent education-reporting failure and success caused by learner attrition",
     "Removed; cohort change, missingness, comparability and selection limits explained without invented frequency or missing-learner outcomes"),
    ("Chapter 21", "Universal claim about credential status and future labour-market acceptance",
     "Replaced with the programme's EDU-02 naming rule and scope-specific issuer verification"),
    ("Chapter 23", "Zero adverse-event returns treated as proof of detection failure",
     "Removed; distinguish evidenced zero, incomplete returns and independently assessed assurance"),
    ("Chapters 25 and 27", "Continuing support necessarily creates dependence; local purchasing necessarily creates benefit",
     "Replaced with voluntary choice, separate UBI rights and outcomes requiring their own evidence"),
    ("Chapter 31", "Membership terms treated as conclusive securities-law classification",
     "Removed; design terms distinguished from jurisdiction-specific legal determination"),
    ("Chapter 36", "Participant commitments given absolute priority over other claims; asset transfer recipients overstated",
     "Removed; Article 31's actual requirements retained and creditor ranking left for competent review"),
]

APPROVALS = [
    ("Programme Owner", "Bryan Wayne Maiden", "PENDING", "-"),
    ("Editorial Director", "-", "PENDING", "-"),
    ("Source and editorial fact-check", "-", "REQUIRED before publication; includes Charter precedence and domain conflicts", "-"),
    ("Actual-use rights and accessible publication review", "-", "PENDING; a screen proof is not release clearance", "-"),
]

READING_ORDER = [
    ("Books I-III", "The argument: why this exists and how the money works"),
    ("Books IV-VI", "The safeguards"),
    ("Books VII-X", "The delivery"),
    ("Books XI-XII", "The people and the horizon"),
]


class Binder(rmb_fnb.Binder):
    def start(self, title, category="The AFRA Bible", dark=False):
        # Fully self-contained start(): calling a parent start() then drawing a
        # second footer/title on top garbles the page (established pattern from
        # the RMB/FNB and SA compliance bible builds); never call-then-patch here.
        if self.page:
            self.canvas.showPage()
        self.page += 1
        self.contents.append((self.page, title))
        self.canvas.setFillColor(HexColor(FOREST if dark else WHITE))
        self.canvas.rect(0, 0, WIDTH, HEIGHT, fill=1, stroke=0)
        self.canvas.setFillColor(HexColor(NAVY))
        self.canvas.rect(0, HEIGHT - 55, WIDTH, 55, fill=1, stroke=0)
        self.mark("crest", 12, 5, 44, 44)
        self.text("KoreNation", 68, 7, 28, WHITE, "Georgia", 350)
        self.text("AFRA GLOBAL", 645, 22, 10, WHITE, "Arial-Bold", 160)
        self.canvas.setFillColor(HexColor(GREEN))
        self.canvas.rect(0, HEIGHT - 59, WIDTH / 2, 4, fill=1, stroke=0)
        self.canvas.setFillColor(HexColor(GOLD))
        self.canvas.rect(WIDTH / 2, HEIGHT - 59, WIDTH / 2, 4, fill=1, stroke=0)
        self.text(category.upper(), 48, 82, 9, GOLD if dark else FOREST, "Arial-Bold")
        title_size = 30
        while pdfmetrics.stringWidth(title.split("\n")[0], "Georgia", title_size) > 754 and title_size > 16:
            title_size -= 1
        self.text(title, 48, 107, title_size, WHITE if dark else NAVY, "Georgia", 754)
        self.canvas.setStrokeColor(HexColor(GOLD))
        self.canvas.line(48, 42, 802, 42)
        self.canvas.setFont("Arial", 8)
        self.canvas.setFillColor(HexColor(WHITE if dark else INK))
        self.canvas.drawString(48, 27, "CONFIDENTIAL / DISCUSSION DRAFT / 11 SEP 2026 / DRAFT - PENDING OWNER APPROVAL")
        self.canvas.drawRightString(802, 27, f"{self.page:02d}")
        self.mark("seal", 813, 10, 30, 30)


def essay_page(binder, book, section):
    heading = f"{section['num']}. {section['title']}"
    binder.start(heading, f"BOOK {book['roman']} \u00b7 {book['title']}")
    top = binder.diagram(READING_KEY, top=175, kind="layers")
    for paragraph in section["paragraphs"]:
        top = binder.text(paragraph, 48, top, 12, width=754) + 14
    binder.text(
        f"Source: AFRA_GLOBAL/04_Bible/AFRA_BIBLE.md, Book {book['roman']} \u2014 {book['title']}, chapter {section['num']}. "
        "Proposed argument and examples; not evidence of delivery, and not legal, investment or medical advice.",
        48, 771, 8, FOREST)


def first_sentence(paragraph):
    """First sentence of a paragraph, for a pull-quote - never invented text."""
    match = re.match(r"(.{15,200}?[.!?])(\s|$)", paragraph)
    return match.group(1) if match else paragraph[:180].rsplit(" ", 1)[0] + "\u2026"


def divider(binder, book):
    label = f"BOOK {book['roman']} \u00b7 CHAPTERS {book['sections'][0]['num']}\u2013{book['sections'][-1]['num']}"
    binder.start(book["title"], label, dark=True)
    binder.text(book["evidence"], 48, 233, 12, WHITE, width=700)
    binder.canvas.setStrokeColor(HexColor(GOLD))
    binder.canvas.setLineWidth(2)
    binder.canvas.line(48, HEIGHT - 320, 802, HEIGHT - 320)
    labels = [fit_label(f"{s['num']}. {s['title']}") for s in book["sections"]]
    top = binder.diagram(labels, top=345, kind="layers") + 45
    quote = first_sentence(book["sections"][0]["paragraphs"][0])
    top = binder.text(f"\u201c{quote}\u201d", 48, top, 20, GOLD, "Georgia-Italic", 706) + 18
    binder.text(f"Opening line, chapter {book['sections'][0]['num']}: {book['sections'][0]['title']}.",
                48, top, 10, WHITE, "Arial-Bold")


def build():
    brand.register_fonts()
    OUT.mkdir(parents=True, exist_ok=True)
    front_paragraphs, books = parse_bible()

    primary = OUT / "THE_AFRA_BIBLE.pdf"
    binder = Binder(primary)
    binder.canvas.setTitle("KoreNation | The AFRA Bible | AFRA Global")
    binder.canvas.setAuthor("KoreNation / AFRA Global - discussion draft")

    # Cover
    binder.start("The AFRA Bible", "AFRA Global \u00b7 11 September 2026", dark=True)
    binder.text("Twelve books on building something that lasts", 48, 233, 15, GOLD, "Georgia", 700)
    binder.text("Evidence. Restraint. Continuity.", 48, 286, 30, WHITE, "Georgia")
    binder.text("KoreNation / AFRA Global \u2014 doctrinal text, open to revision; not a record of achievement", 48, 341, 12, GOLD, "Arial-Bold", 700)
    binder.mark("logo", 647, 261, 152, 83)
    binder.mark("crest", 647, 350, 152, 151)
    binder.text("12 books / 36 chapters", 48, 400, 36, GOLD, "Georgia")
    binder.text("Origin, Vision, Prosperity, Governance, Leadership, Stewardship, Education, Healthcare, Enterprise, Innovation, Citizenship, Future Generations.", 48, 460, 13, WHITE, width=580)
    binder.text("DRAFT \u2014 pending Owner approval / 11 September 2026\nA statement of intent and reasoning, not evidence the described system works. Pre-operational design under Charter Article 3.5; not an offer, solicitation, investment or legal advice.", 48, 714, 11, WHITE)

    # Front matter
    binder.start("A note before the books", "Reader's guide")
    top = 177
    for paragraph in front_paragraphs:
        top = binder.text(paragraph, 48, top, 12, width=754) + 14
    binder.text("Source: AFRA_GLOBAL/04_Bible/AFRA_BIBLE.md, \u201cA note before the books\u201d.", 48, 771, 8, FOREST)

    # How this bible argues
    binder.start("How this bible argues", "Reader's guide")
    top = binder.text(
        "The Bible Editorial Standard requires every chapter to state the strongest objection to its own "
        "position in its strongest form, then answer it (rule V-6). In practice each of the 36 chapters "
        "below follows the same four-part arc: a thesis, a proposed operational situation that tests it, "
        "the strongest objection available, and a reasoned response. The box below marks that structure on "
        "every chapter page so it stays visible, not because each chapter is announcing it in those words.",
        48, 177, 12, width=754) + 20
    top = binder.diagram(READING_KEY, top=top, kind="layers") + 20
    top = binder.table([("Books", "Part of the argument")] + READING_ORDER, [140, 614], top, 11) + 18
    binder.text("\u201cA reader with an hour should read Book III, Book IV, and chapter 36.\u201d \u2014 Appendix B, Reading Order.", 48, top, 11, FOREST, "Arial-Bold", 754)
    binder.text("Source: AFRA_GLOBAL/04_Bible/AFRA_BIBLE.md, Appendix B (Reading Order) and BIBLE_EDITORIAL_STANDARD.md SS5\u20136.", 48, 771, 8, FOREST)

    for book in books:
        divider(binder, book)
        for section in book["sections"]:
            essay_page(binder, book, section)

    # Back matter
    binder.start("Dependencies and references", "Source register")
    top = binder.table([("Dependency", "Source")] + DEPENDENCIES, [220, 534], 177, 10.5) + 20
    binder.text(
        "These are supplied programme records, not independent evidence of implementation. Book-level notes "
        "identify their documentary status; nearby chapter references identify the relevant provision or workflow. "
        "No external source was added to support a historical, empirical or legal claim in this edition.",
        48, top, 11, width=754)
    binder.text("Source: AFRA_GLOBAL/04_Bible/AFRA_BIBLE.md, DEPENDENCIES and REFERENCES.", 48, 771, 8, FOREST)

    binder.start("What this bible may not do", "Appendix A")
    top = binder.text("Being narrative does not lower the evidence standard. This volume may not:", 48, 177, 13, FOREST, "Arial-Bold", 754) + 18
    for index, rule in enumerate(APPENDIX_A, start=1):
        top = binder.text(f"{index}. {rule}", 48, top, 12, width=754) + 14
    binder.text(
        "Normative argument and explicitly proposed situations are not evidence of actual performance. No "
        "inference about a missing learner, patient, supplier, permission or payment may be substituted for "
        "an unavailable record.", 48, top + 6, 11, width=754)
    binder.text("Source: AFRA_GLOBAL/04_Bible/AFRA_BIBLE.md, Appendix A.", 48, 771, 8, FOREST)

    binder.start("Superseded claims from version 1.0.0", "Appendix C")
    top = binder.text(
        "This record preserves the substance and location of corrected claims from version 1.0.0 for editorial "
        "traceability. It does not endorse those claims or reproduce them as current programme facts.",
        48, 177, 11, width=754) + 16
    binder.table([("Earlier location", "Superseded assertion", "Treatment in this edition")] + APPENDIX_C,
                 [130, 290, 334], top, 8.5)
    binder.text("Source: AFRA_GLOBAL/04_Bible/AFRA_BIBLE.md, Appendix C.", 48, 771, 8, FOREST)

    binder.start("Approvals and revision history", "Closing record")
    top = binder.table([("Role", "Name", "Status", "Date")] + APPROVALS, [220, 160, 300, 74], 177, 9.5) + 20
    binder.table([("Version", "Date", "Change"),
                  ("1.0.0", "2026-09-08", "Initial manuscript, twelve books, 36 chapters."),
                  ("1.1.0", "2026-09-08", "Expanded every chapter into a source-linked essay; corrected unsupported claims (Appendix C)."),
                  ("This binder", "2026-09-11", "Coffee-table rendering of the current manuscript in the bank-proposal Binder design; no manuscript text changed.")],
                 [110, 90, 554], top, 9.5)
    binder.text("Source: AFRA_GLOBAL/04_Bible/AFRA_BIBLE.md, APPROVALS and REVISION HISTORY.", 48, 771, 8, FOREST)

    binder.canvas.save()

    editorial = OUT / "THE_AFRA_BIBLE.md"
    lines = ["# The AFRA Bible", "", "KoreNation / AFRA Global", "",
             "DISCUSSION DRAFT / 11 September 2026 / pending Owner approval", "",
             "Not an offer, solicitation, investment or legal advice.", ""]
    for book in books:
        lines.extend([f"# BOOK {book['roman']} \u2014 {book['title']}", "", book["evidence"], ""])
        for section in book["sections"]:
            lines.extend([f"## {section['num']}. {section['title']}", ""])
            lines.extend(section["paragraphs"])
            lines.append("")
    editorial.write_text("\n\n".join(lines), encoding="utf-8")

    manifest = {
        "eventType": "afra_bible.local_build", "correlationId": str(uuid4()),
        "causationId": "owner-afra-bible-binder-20260911",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "status": "DISCUSSION DRAFT / PENDING OWNER APPROVAL / NOT LEGAL, INVESTMENT OR MEDICAL ADVICE",
        "books": len(books), "chapters": sum(len(b["sections"]) for b in books), "pages": binder.page,
        "sourceManuscript": rmb_fnb.inv.source_record(SRC),
        "outputs": {path.name: rmb_fnb.inv.source_record(path) for path in [primary, editorial]},
    }
    (OUT / "THE_AFRA_BIBLE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pages": binder.page, "books": len(books),
                      "chapters": sum(len(b["sections"]) for b in books),
                      "primary": str(primary), "editorial": str(editorial)}))


if __name__ == "__main__":
    build()
