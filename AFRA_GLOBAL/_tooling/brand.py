#!/usr/bin/env python3
"""AFRA Global design system - KoreNation identity.

Palette is sourced from the live AFRA surface (AFRA.Module/wwwroot/css/site.css).
It is not invented, and it is not the Kore Collective navy/green in
branding/kore_collective_branding.py - that is a different brand.

Also provides the infographic layer. Charts here REFUSE to render without a cited
source, because Charter Article 3.1 forbids unsourced figures and a chart is the
easiest place in a document to smuggle one in.
"""

from __future__ import annotations

import glob
import os
from dataclasses import dataclass
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, StyleSheet1
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# --------------------------------------------------------------------------
# Palette - KoreNation. Source: AFRA.Module/wwwroot/css/site.css
# --------------------------------------------------------------------------

INK = colors.HexColor("#16201c")
FOREST = colors.HexColor("#163f34")
FOREST_DEEP = colors.HexColor("#0c2c25")
COPPER = colors.HexColor("#b85c38")
GOLD = colors.HexColor("#cda349")
PAPER = colors.HexColor("#f4f1e9")
PAPER_DEEP = colors.HexColor("#e9e4d8")
WHITE = colors.HexColor("#fffdf8")
MUTED = colors.HexColor("#66716b")
LINE = colors.HexColor("#cfc9bc")

HEX = {
    "ink": "#16201c", "forest": "#163f34", "forest-deep": "#0c2c25",
    "copper": "#b85c38", "gold": "#cda349", "paper": "#f4f1e9",
    "paper-deep": "#e9e4d8", "white": "#fffdf8", "muted": "#66716b",
    "line": "#cfc9bc",
}

# Ordered sequence for categorical charts. Forest first, gold as the accent.
SEQUENCE = ["#163f34", "#cda349", "#b85c38", "#66716b", "#0c2c25", "#cfc9bc"]

# Reserved: data that is absent is rendered in this hatch, never as zero (ATL-08).
MISSING_FILL = "#e9e4d8"
MISSING_HATCH = "///"


# --------------------------------------------------------------------------
# Typography
# --------------------------------------------------------------------------

WIN_FONTS = Path(r"C:\Windows\Fonts")

_FONT_SETS = [
    # (family, regular, bold, italic, bold-italic)
    ("Georgia", "georgia.ttf", "georgiab.ttf", "georgiai.ttf", "georgiaz.ttf"),
    ("Cambria", "cambria.ttc", "cambriab.ttf", "cambriai.ttf", "cambriaz.ttf"),
]
_SANS_SETS = [
    ("Arial", "arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf"),
]

SERIF = "Times-Roman"
SERIF_B = "Times-Bold"
SERIF_I = "Times-Italic"
SERIF_BI = "Times-BoldItalic"
SANS = "Helvetica"
SANS_B = "Helvetica-Bold"
MONO = "Courier"


def _try_register(family: str, reg: str, bold: str, ital: str, bi: str) -> bool:
    paths = [WIN_FONTS / f for f in (reg, bold, ital, bi)]
    if not all(p.exists() for p in paths):
        return False
    try:
        pdfmetrics.registerFont(TTFont(family, str(paths[0])))
        pdfmetrics.registerFont(TTFont(f"{family}-Bold", str(paths[1])))
        pdfmetrics.registerFont(TTFont(f"{family}-Italic", str(paths[2])))
        pdfmetrics.registerFont(TTFont(f"{family}-BoldItalic", str(paths[3])))
        pdfmetrics.registerFontFamily(
            family, normal=family, bold=f"{family}-Bold",
            italic=f"{family}-Italic", boldItalic=f"{family}-BoldItalic",
        )
        return True
    except Exception:
        return False


def register_fonts() -> dict[str, str]:
    """Register the best available typefaces; fall back to PDF base 14."""
    global SERIF, SERIF_B, SERIF_I, SERIF_BI, SANS, SANS_B
    for fam, *files in _FONT_SETS:
        if _try_register(fam, *files):
            SERIF, SERIF_B = fam, f"{fam}-Bold"
            SERIF_I, SERIF_BI = f"{fam}-Italic", f"{fam}-BoldItalic"
            break
    for fam, *files in _SANS_SETS:
        if _try_register(fam, *files):
            SANS, SANS_B = fam, f"{fam}-Bold"
            break
    return {"serif": SERIF, "sans": SANS}


# --------------------------------------------------------------------------
# Page geometry
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class PageSpec:
    size: tuple
    left: float
    right: float
    top: float
    bottom: float
    name: str


# Report: asymmetric margins, generous outer edge for marginalia.
REPORT = PageSpec(A4, 26 * mm, 22 * mm, 26 * mm, 22 * mm, "report")

# Coffee-table: square-ish landscape, wide margins, image-led.
PLATE = PageSpec((260 * mm, 260 * mm), 22 * mm, 22 * mm, 24 * mm, 22 * mm, "plate")


# --------------------------------------------------------------------------
# Styles
# --------------------------------------------------------------------------

def stylesheet(scale: float = 1.0) -> StyleSheet1:
    register_fonts()
    ss = StyleSheet1()

    def add(name, **kw):
        ss.add(ParagraphStyle(name, **kw))

    add("Body", fontName=SERIF, fontSize=10.2 * scale, leading=15.4 * scale,
        textColor=INK, alignment=TA_JUSTIFY, spaceAfter=6.5 * scale,
        hyphenationLang="en_GB")
    add("BodyFirst", parent=ss["Body"], firstLineIndent=0)
    add("Lead", parent=ss["Body"], fontSize=12.4 * scale, leading=18.6 * scale,
        textColor=FOREST_DEEP, spaceAfter=9 * scale, alignment=TA_LEFT)

    add("H1", fontName=SERIF_B, fontSize=25 * scale, leading=29 * scale,
        textColor=FOREST_DEEP, spaceBefore=0, spaceAfter=11 * scale)
    add("H2", fontName=SERIF_B, fontSize=15.5 * scale, leading=19 * scale,
        textColor=FOREST, spaceBefore=15 * scale, spaceAfter=6 * scale)
    add("H3", fontName=SERIF_B, fontSize=11.8 * scale, leading=15 * scale,
        textColor=FOREST, spaceBefore=11 * scale, spaceAfter=4 * scale)
    add("H4", fontName=SANS_B, fontSize=8.8 * scale, leading=12 * scale,
        textColor=COPPER, spaceBefore=9 * scale, spaceAfter=3 * scale)

    add("Eyebrow", fontName=SANS_B, fontSize=7.4 * scale, leading=10 * scale,
        textColor=COPPER, spaceAfter=4 * scale)
    add("Bullet", parent=ss["Body"], leftIndent=11 * scale,
        bulletIndent=2 * scale, spaceAfter=3.2 * scale, alignment=TA_LEFT)
    add("Quote", parent=ss["Body"], leftIndent=13 * scale,
        rightIndent=7 * scale, fontName=SERIF_I, textColor=FOREST_DEEP,
        borderPadding=0, spaceBefore=7 * scale, spaceAfter=7 * scale)
    add("Code", fontName=MONO, fontSize=7.9 * scale, leading=10.6 * scale,
        textColor=FOREST_DEEP, backColor=PAPER_DEEP, borderPadding=5,
        spaceBefore=5 * scale, spaceAfter=7 * scale)
    add("Caption", fontName=SANS, fontSize=7.2 * scale, leading=9.6 * scale,
        textColor=MUTED, spaceBefore=3 * scale, spaceAfter=8 * scale)
    add("Source", fontName=SANS, fontSize=6.6 * scale, leading=8.8 * scale,
        textColor=MUTED, spaceAfter=8 * scale)

    add("TableCell", fontName=SERIF, fontSize=8.4 * scale,
        leading=11.2 * scale, textColor=INK)
    add("TableHead", fontName=SANS_B, fontSize=7.4 * scale,
        leading=10 * scale, textColor=WHITE)

    add("CoverTitle", fontName=SERIF_B, fontSize=42 * scale,
        leading=46 * scale, textColor=WHITE, alignment=TA_LEFT)
    add("CoverSub", fontName=SERIF_I, fontSize=14 * scale, leading=19 * scale,
        textColor=GOLD, alignment=TA_LEFT)
    add("CoverMeta", fontName=SANS, fontSize=8 * scale, leading=12 * scale,
        textColor=PAPER_DEEP, alignment=TA_LEFT)

    add("PlateTitle", fontName=SERIF_B, fontSize=30 * scale,
        leading=34 * scale, textColor=FOREST_DEEP, alignment=TA_LEFT)
    add("PlateNumber", fontName=SANS_B, fontSize=8 * scale,
        leading=11 * scale, textColor=GOLD, alignment=TA_LEFT)
    return ss


TABLE_STYLE = [
    ("BACKGROUND", (0, 0), (-1, 0), FOREST),
    ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("TOPPADDING", (0, 0), (-1, -1), 4.5),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
    ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ("LINEBELOW", (0, 0), (-1, -2), 0.35, LINE),
    ("LINEBELOW", (0, -1), (-1, -1), 0.7, FOREST),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, PAPER]),
]


# --------------------------------------------------------------------------
# Infographics - evidence-gated
# --------------------------------------------------------------------------

class UnsourcedChartError(RuntimeError):
    """Raised when a chart is requested without a citable source.

    Charter Article 3.1: no figure may be stated without a traceable source.
    A chart is a figure. This makes the rule structural rather than advisory.
    """


@dataclass
class Source:
    """Provenance for a chart. All four fields are mandatory (ATL-02)."""
    publisher: str
    series: str
    vintage: str
    licence: str

    def __post_init__(self):
        missing = [f for f in ("publisher", "series", "vintage", "licence")
                   if not str(getattr(self, f)).strip()]
        if missing:
            raise UnsourcedChartError(
                f"Source is incomplete - missing {', '.join(missing)}. "
                "Charter ATL-02 requires publisher, series, vintage and licence "
                "on every figure."
            )

    def caption(self) -> str:
        return (f"Source: {self.publisher}, {self.series} ({self.vintage}). "
                f"Licence: {self.licence}.")


def apply_mpl_theme() -> None:
    import matplotlib as mpl
    mpl.rcParams.update({
        "figure.facecolor": HEX["white"],
        "axes.facecolor": HEX["white"],
        "axes.edgecolor": HEX["line"],
        "axes.labelcolor": HEX["ink"],
        "axes.titlecolor": HEX["forest-deep"],
        "axes.grid": True,
        "axes.axisbelow": True,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "grid.color": HEX["line"],
        "grid.linewidth": 0.5,
        "text.color": HEX["ink"],
        "xtick.color": HEX["muted"],
        "ytick.color": HEX["muted"],
        "font.family": "serif",
        "font.serif": ["Georgia", "Cambria", "DejaVu Serif"],
        "font.size": 8.5,
        "axes.prop_cycle": mpl.cycler(color=SEQUENCE),
        "figure.dpi": 200,
        "savefig.dpi": 200,
        "savefig.facecolor": HEX["white"],
        "savefig.bbox": "tight",
    })


def chart(fn):
    """Decorator enforcing that every chart carries a complete Source.

    Wrapped functions must accept `source: Source`. Rendering without one
    raises rather than silently producing an uncited figure.
    """
    def wrapper(*args, source: Source | None = None, **kw):
        if source is None:
            raise UnsourcedChartError(
                f"{fn.__name__}() requires source=Source(...). "
                "Charter Article 3.1 forbids unsourced figures; a chart is a "
                "figure. If no source exists, the honest output is the words "
                "'This cannot be determined from the available data.'"
            )
        apply_mpl_theme()
        return fn(*args, source=source, **kw)
    wrapper.__name__ = fn.__name__
    wrapper.__doc__ = fn.__doc__
    return wrapper


def missing_data_panel(ax, message: str = "Data not yet licensed") -> None:
    """Render absence as absence. Never as zero (ATL-08)."""
    ax.set_facecolor(MISSING_FILL)
    ax.text(0.5, 0.5, f"{message}\n(Charter gap E6)", ha="center", va="center",
            transform=ax.transAxes, color=HEX["muted"], fontsize=9,
            fontstyle="italic")
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_edgecolor(HEX["line"])


def crest_path() -> Path | None:
    """Locate the KoreNation crest if it is present in the repo."""
    repo = Path(__file__).resolve().parents[2]
    for pat in ("**/korenation-crest.png", "**/korenation_crest.png"):
        hits = glob.glob(str(repo / pat), recursive=True)
        hits = [h for h in hits if "node_modules" not in h]
        if hits:
            return Path(hits[0])
    return None


__all__ = [
    "INK", "FOREST", "FOREST_DEEP", "COPPER", "GOLD", "PAPER", "PAPER_DEEP",
    "WHITE", "MUTED", "LINE", "HEX", "SEQUENCE", "PageSpec", "REPORT", "PLATE",
    "stylesheet", "register_fonts", "TABLE_STYLE", "Source", "chart",
    "UnsourcedChartError", "apply_mpl_theme", "missing_data_panel",
    "crest_path", "SERIF", "SERIF_B", "SERIF_I", "SANS", "SANS_B", "MONO",
]
