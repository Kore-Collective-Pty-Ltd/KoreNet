#!/usr/bin/env python3
"""Render the AFRA Bible as a coffee-table volume.

Two things happen here:

1. Conceptual diagrams are generated. These carry NO data and therefore make no
   factual claim, so they do not require a Source. To stop that becoming a hole in
   the evidence rule, `@diagram` asserts the figure has no numeric axes - a
   conceptual illustration that has quietly grown a y-axis is a data chart wearing
   a disguise, and must go through brand.chart() with provenance instead.

2. The manuscript is typeset in PLATE format (260x260mm) - wide margins, image-led,
   one book per opening.

Usage:
    python AFRA_GLOBAL/_tooling/make_bible.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    BaseDocTemplate, Frame, Image, NextPageTemplate, PageBreak, PageTemplate,
    Paragraph, Spacer,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brand  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "04_Bible" / "AFRA_BIBLE.md"
PLATES = ROOT / "04_Bible" / "plates"
OUT = ROOT / "exports" / "pdf" / "04_Bible"


class ConceptualDiagramError(RuntimeError):
    """Raised when a 'conceptual' diagram is actually plotting data."""


def diagram(fn):
    """Mark a figure as conceptual: no data, therefore no Source required.

    Enforces the distinction rather than trusting it. If the axes carry numeric
    ticks, it is a data chart and must use brand.chart() with full provenance.
    """
    def wrapper(*a, **kw):
        brand.apply_mpl_theme()
        fig, path = fn(*a, **kw)
        for ax in fig.get_axes():
            # get_xticks() returns a list for categorical axes and an ndarray
            # otherwise; len() handles both, .size only handles one.
            if len(ax.get_xticks()) or len(ax.get_yticks()):
                plt.close(fig)
                raise ConceptualDiagramError(
                    f"{fn.__name__}() declares itself conceptual but has numeric "
                    f"axes. A figure with data must go through brand.chart() with "
                    f"a Source (publisher, series, vintage, licence)."
                )
        PLATES.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, bbox_inches="tight", pad_inches=0.5, facecolor=brand.HEX["paper"])
        plt.close(fig)
        return path
    wrapper.__name__ = fn.__name__
    return wrapper


def _blank(figsize=(8.4, 8.4)):
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_facecolor(brand.HEX["paper"])
    fig.patch.set_facecolor(brand.HEX["paper"])
    for s in ax.spines.values():
        s.set_visible(False)
    return fig, ax


def _box(ax, x, y, w, h, text, fill, fg="#fffdf8", size=10, weight="bold"):
    ax.add_patch(FancyBboxPatch(
        (x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.14",
        facecolor=fill, edgecolor="none"))
    ax.text(x, y, text, ha="center", va="center", color=fg,
            fontsize=size, fontweight=weight, linespacing=1.45)


def _arrow(ax, p1, p2, colour=None, style="-|>", lw=1.5, shrink=10):
    # shrink is in points; a short arrow needs a small value or it vanishes.
    ax.add_patch(FancyArrowPatch(
        p1, p2, arrowstyle=style, mutation_scale=15,
        color=colour or brand.HEX["muted"], linewidth=lw,
        shrinkA=shrink, shrinkB=shrink))


# --------------------------------------------------------------------------
# Book III — the orchard
# --------------------------------------------------------------------------

@diagram
def plate_orchard():
    fig, ax = _blank()
    ax.text(5, 9.4, "The Orchard", ha="center", fontsize=21,
            fontweight="bold", color=brand.HEX["forest-deep"])
    ax.text(5, 8.75, "You may eat the fruit. You may not eat the trees.",
            ha="center", fontsize=11, style="italic", color=brand.HEX["muted"])

    # trunk = corpus, permanent
    ax.add_patch(FancyBboxPatch((4.55, 1.6), 0.9, 3.4,
                                boxstyle="round,pad=0.06",
                                facecolor=brand.HEX["forest-deep"], edgecolor="none"))
    ax.text(5, 3.3, "C O R P U S", ha="center", va="center", color=brand.HEX["paper"],
            fontsize=10, fontweight="bold", rotation=90)

    # canopy
    for cx, cy, r in ((5, 6.2, 2.05), (3.5, 5.5, 1.35), (6.5, 5.5, 1.35)):
        ax.add_patch(Circle((cx, cy), r, facecolor=brand.HEX["forest"],
                            edgecolor="none", alpha=0.93))

    # fruit = yield, harvested
    for fx, fy in ((4.2, 6.6), (5.8, 6.8), (5.1, 5.6), (6.3, 6.1), (3.9, 5.4)):
        ax.add_patch(Circle((fx, fy), 0.24, facecolor=brand.HEX["gold"],
                            edgecolor="none"))
    ax.text(7.9, 6.6, "YIELD\ndistributed", ha="center", va="center",
            fontsize=9.5, fontweight="bold", color=brand.HEX["gold"])
    _arrow(ax, (6.9, 6.4), (7.35, 6.6), brand.HEX["gold"])

    ax.plot([1.4, 8.6], [1.55, 1.55], color=brand.HEX["line"], lw=1.6)
    ax.text(5, 1.05, "permanent \u00b7 never pledged \u00b7 never borrowed against",
            ha="center", fontsize=9, color=brand.HEX["muted"], style="italic")
    ax.text(5, 0.4, "CAP-01 \u2013 CAP-04  \u00b7  entrenched", ha="center",
            fontsize=8, color=brand.HEX["copper"], fontweight="bold")
    return fig, PLATES / "book3_orchard.png"


# --------------------------------------------------------------------------
# Book IV — separation of powers
# --------------------------------------------------------------------------

@diagram
def plate_separation():
    fig, ax = _blank()
    ax.text(5, 9.5, "Nobody Marks Their Own Work", ha="center", fontsize=20,
            fontweight="bold", color=brand.HEX["forest-deep"])

    _box(ax, 5, 8.15, 3.5, 0.85, "OWNER\nkill switch", brand.HEX["forest-deep"], size=10.5)

    branches = [(1.55, "EXECUTIVE\nallocates", brand.HEX["forest"]),
                (3.85, "DEVELOPMENT\nrequests", brand.HEX["forest"]),
                (6.15, "AUDIT\nverifies", brand.HEX["copper"]),
                (8.45, "JUDICIAL\ninterprets", brand.HEX["copper"])]
    for x, label, fill in branches:
        _box(ax, x, 6.15, 1.95, 0.95, label, fill, size=9)
        _arrow(ax, (5, 7.7), (x, 6.68))

    ax.text(5, 4.75, "the four hands", ha="center", fontsize=11.5,
            fontweight="bold", color=brand.HEX["forest-deep"])
    steps = ["REQUEST", "APPROVE", "EXECUTE", "VERIFY"]
    for i, s in enumerate(steps):
        x = 1.55 + i * 2.3
        _box(ax, x, 3.75, 1.8, 0.72, s, brand.HEX["paper-deep"],
             fg=brand.HEX["ink"], size=9)
        if i < 3:
            _arrow(ax, (x + 0.9, 3.75), (x + 1.4, 3.75), shrink=1)

    ax.text(5, 2.55, "No single actor spans request to payment.",
            ha="center", fontsize=11.5, style="italic", color=brand.HEX["ink"])
    ax.text(5, 1.65,
            "An audit function appointed, paid and dismissed by the people it audits\n"
            "is not an audit function. It is a reporting line with a different name.",
            ha="center", fontsize=9.2, color=brand.HEX["muted"], linespacing=1.7)
    return fig, PLATES / "book4_separation.png"


# --------------------------------------------------------------------------
# Book X — the automation boundary
# --------------------------------------------------------------------------

@diagram
def plate_gate():
    fig, ax = _blank(figsize=(8.4, 7.2))
    ax.set_ylim(0, 8.5)
    ax.text(5, 8.05, "Arm, Never Launch", ha="center", fontsize=20,
            fontweight="bold", color=brand.HEX["forest-deep"])
    ax.text(5, 7.45, "Automation reaches the gate and stops.",
            ha="center", fontsize=11, style="italic", color=brand.HEX["muted"])

    for i, (lbl, sub) in enumerate([
            ("OBSERVE", "read-only"), ("PLAN", "decompose"),
            ("REHEARSE", "shadow mode"), ("PROPOSE", "runbook")]):
        x = 1.35 + i * 1.72
        _box(ax, x, 5.4, 1.5, 1.0, lbl, brand.HEX["forest"], size=8.5)
        ax.text(x, 4.62, sub, ha="center", fontsize=7.5, color=brand.HEX["muted"])
        if i < 3:
            _arrow(ax, (x + 0.78, 5.4), (x + 0.94, 5.4), shrink=1)

    ax.plot([8.05, 8.05], [3.9, 6.6], color=brand.HEX["copper"],
            lw=3.5, linestyle=(0, (5, 3)))
    ax.text(8.05, 6.95, "THE GATE", ha="center", fontsize=10.5,
            fontweight="bold", color=brand.HEX["copper"])
    ax.text(8.05, 3.45,
            "confirmation phrase\n+ PNR preflight\n\nsupplied by a human",
            ha="center", va="top", fontsize=8, color=brand.HEX["copper"],
            fontweight="bold", linespacing=1.7)

    _arrow(ax, (6.9, 5.4), (7.85, 5.4), brand.HEX["forest"])
    _box(ax, 9.15, 5.4, 1.3, 1.0, "ACT", brand.HEX["gold"],
         fg=brand.HEX["ink"], size=9)

    ax.text(5, 2.4,
            "The machine may take a plan to the edge of execution autonomously.\n"
            "A person crosses the final line.",
            ha="center", fontsize=10.5, color=brand.HEX["ink"], linespacing=1.7)
    ax.text(5, 1.25,
            "This is not a limitation on the automation.\n"
            "It is the reason the automation can be trusted with everything else.",
            ha="center", fontsize=9, style="italic",
            color=brand.HEX["muted"], linespacing=1.6)
    return fig, PLATES / "book10_gate.png"


# --------------------------------------------------------------------------
# Book XII — what is inherited
# --------------------------------------------------------------------------

@diagram
def plate_inheritance():
    fig, ax = _blank(figsize=(8.4, 7.4))
    ax.set_ylim(0, 8.6)
    ax.text(5, 8.15, "What Is Actually Inherited", ha="center", fontsize=20,
            fontweight="bold", color=brand.HEX["forest-deep"])

    ax.add_patch(Circle((2.85, 4.9), 1.75, facecolor=brand.HEX["paper-deep"],
                        edgecolor=brand.HEX["line"], lw=1.4, linestyle="--"))
    ax.text(2.85, 5.35, "THE MONEY", ha="center", fontsize=11,
            fontweight="bold", color=brand.HEX["muted"])
    ax.text(2.85, 4.5, "can be rebuilt", ha="center", fontsize=9.5,
            style="italic", color=brand.HEX["muted"])

    ax.add_patch(Circle((7.15, 4.9), 1.95, facecolor=brand.HEX["forest"],
                        edgecolor=brand.HEX["gold"], lw=2.2))
    ax.text(7.15, 5.55, "THE STRUCTURE", ha="center", fontsize=11.5,
            fontweight="bold", color=brand.HEX["paper"])
    ax.text(7.15, 4.55,
            "separated powers\nindependent audit\nevidence in the tooling\nrefusals no majority can lift",
            ha="center", va="center", fontsize=8.2,
            color=brand.HEX["paper-deep"], linespacing=1.65)

    ax.text(5, 2.35,
            "If the structure survives, the money can be rebuilt.",
            ha="center", fontsize=11.5, color=brand.HEX["ink"])
    ax.text(5, 1.6,
            "If the structure is lost, the money will follow \u2014\nand the loss will be discovered late.",
            ha="center", fontsize=10.5, style="italic",
            color=brand.HEX["copper"], linespacing=1.7)
    return fig, PLATES / "book12_inheritance.png"


# --------------------------------------------------------------------------
# Coffee-table typesetting
# --------------------------------------------------------------------------

BOOK_PLATE = {
    "BOOK III": "book3_orchard.png",
    "BOOK IV": "book4_separation.png",
    "BOOK X": "book10_gate.png",
    "BOOK XII": "book12_inheritance.png",
}


class PlateDoc(BaseDocTemplate):
    def __init__(self, path: Path):
        s = brand.PLATE
        super().__init__(
            str(path), pagesize=s.size,
            leftMargin=s.left, rightMargin=s.right,
            topMargin=s.top, bottomMargin=s.bottom,
            title="The AFRA Bible", author="AFRA Global / KoreNation",
            subject="Twelve Books on Building Something That Lasts")
        f = Frame(s.left, s.bottom, self.width, self.height, id="p",
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates([
            PageTemplate(id="cover", frames=[f], onPage=self._cover),
            PageTemplate(id="body", frames=[f], onPage=self._body),
        ])

    def _cover(self, c, doc):
        w, h = doc.pagesize
        c.saveState()
        c.setFillColor(brand.FOREST_DEEP)
        c.rect(0, 0, w, h, stroke=0, fill=1)
        c.setFillColor(brand.GOLD)
        c.setLineWidth(0)
        c.rect(0, h * 0.735, w, 1.6 * mm, stroke=0, fill=1)
        c.setFont(brand.SANS, 8)
        c.drawString(22 * mm, 20 * mm, "AFRA GLOBAL  \u00b7  KORENATION")
        c.restoreState()

    def _body(self, c, doc):
        w, h = doc.pagesize
        c.saveState()
        c.setFillColor(brand.PAPER)
        c.rect(0, 0, w, h, stroke=0, fill=1)
        c.setFillColor(brand.MUTED)
        c.setFont(brand.SANS, 6.8)
        c.drawCentredString(w / 2, 13 * mm, str(doc.page - 1))
        c.setStrokeColor(brand.LINE)
        c.setLineWidth(0.4)
        c.line(22 * mm, h - 16 * mm, w - 22 * mm, h - 16 * mm)
        c.setFont(brand.SANS, 6.4)
        c.drawString(22 * mm, h - 14 * mm, "THE AFRA BIBLE")
        c.restoreState()


def strip_inline(t: str) -> str:
    t = re.sub(r"`([^`]+)`", r"\1", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<i>\1</i>", t)
    return t.replace("&", "&amp;").replace("&amp;#", "&#")


def build() -> Path:
    ss = brand.stylesheet(scale=1.18)
    md = SRC.read_text(encoding="utf-8")

    # Manuscript only: drop the front-matter table and the trailing apparatus.
    body = md.split("## A NOTE BEFORE THE BOOKS", 1)[-1]
    body = body.split("## DEPENDENCIES", 1)[0]

    OUT.mkdir(parents=True, exist_ok=True)
    doc = PlateDoc(OUT / "AFRA_BIBLE_COFFEE_TABLE.pdf")
    w = doc.width

    story = [
        Spacer(1, doc.height * 0.34),
        Paragraph("The AFRA<br/>Bible", ss["CoverTitle"]),
        Spacer(1, 8 * mm),
        Paragraph("Twelve Books on Building Something That Lasts", ss["CoverSub"]),
        NextPageTemplate("body"), PageBreak(),
    ]

    for raw in body.split("\n"):
        line = raw.rstrip()
        if not line.strip() or line.startswith(("|", "---")):
            continue

        m = re.match(r"^#\s+(BOOK [IVX]+)\s*\u2014\s*(.+)$", line)
        if m:
            story += [PageBreak(),
                      Spacer(1, doc.height * 0.30),
                      Paragraph(m.group(1), ss["PlateNumber"]),
                      Spacer(1, 5 * mm),
                      Paragraph(m.group(2).title(), ss["PlateTitle"])]
            p = BOOK_PLATE.get(m.group(1))
            if p and (PLATES / p).exists():
                # Square plate: bound by the shorter frame dimension, not width.
                side = min(w, doc.height) - 2 * mm
                story += [PageBreak(),
                          Image(str(PLATES / p), width=side, height=side,
                                kind="proportional")]
            story.append(PageBreak())
            continue

        m = re.match(r"^##\s+(.+)$", line)
        if m:
            story.append(Paragraph(strip_inline(m.group(1)), ss["H2"]))
            continue

        story.append(Paragraph(strip_inline(line), ss["Body"]))

    doc.build(story)
    return OUT / "AFRA_BIBLE_COFFEE_TABLE.pdf"


def main() -> int:
    made, failed = [], []
    for fn in (plate_orchard, plate_separation, plate_gate, plate_inheritance):
        try:
            p = fn()
            made.append(p)
            print(f"OK   plate {p.name}")
        except ConceptualDiagramError as e:
            failed.append(fn.__name__)
            print(f"FAIL {fn.__name__}: {e}")

    pdf = build()
    size = pdf.stat().st_size / 1024 / 1024
    print(f"\nplates : {len(made)} built, {len(failed)} refused")
    print(f"volume : {pdf.relative_to(ROOT.parent)}  {size:.1f} MB")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
