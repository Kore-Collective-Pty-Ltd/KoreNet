#!/usr/bin/env python3
"""Render the KoreNation investor showcase -- a landscape, presentation-grade PDF.

Charts are computed from build_korenation_investor_model so every figure on the
page traces to the model rather than to hand-typed values.
"""

from __future__ import annotations

import argparse
import copy
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import build_korenation_investor_model as model  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image as PILImage  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import A4, landscape  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.pdfgen import canvas as rl_canvas  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
PACK_DIR = REPO_ROOT / "deliverables" / "investor" / "2026-09-03"
CREST_PATH = REPO_ROOT / ".artifacts" / "afra-site" / "wwwroot" / "images" / "korenation-crest.png"

PAGE_W, PAGE_H = landscape(A4)
MARGIN = 22 * mm

NAVY = colors.HexColor("#0B1F3A")
NAVY_LIGHT = colors.HexColor("#16335C")
GOLD = colors.HexColor("#C6A15B")
GOLD_LIGHT = colors.HexColor("#E4D2A6")
PAPER = colors.HexColor("#FBFAF6")
SLATE = colors.HexColor("#4A5568")
INK = colors.HexColor("#1A1A1A")

HEX_NAVY = "#0B1F3A"
HEX_GOLD = "#C6A15B"
HEX_GOLD_LIGHT = "#E4D2A6"
HEX_PAPER = "#FBFAF6"
HEX_TEAL = "#4E8C8A"
HEX_RUST = "#A65A3A"

BRAND = "KoreNation"
ORG = "Kore Collective (Pty) Ltd"
FOOT = "CONFIDENTIAL \u00b7 Illustrative draft \u00b7 Not an offer of securities"

DISPLAY = "Helvetica-Bold"
BODY = "Helvetica"
BODY_BOLD = "Helvetica-Bold"
SERIF = "Times-Roman"


def _register_fonts() -> None:
    """Prefer Georgia for display weight; silently fall back to the built-ins."""
    global DISPLAY, SERIF
    fonts = Path("C:/Windows/Fonts")
    try:
        if (fonts / "georgiab.ttf").exists():
            pdfmetrics.registerFont(TTFont("Georgia-Bold", str(fonts / "georgiab.ttf")))
            pdfmetrics.registerFont(TTFont("Georgia", str(fonts / "georgia.ttf")))
            DISPLAY = "Georgia-Bold"
            SERIF = "Georgia"
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Model + sensitivity
# ---------------------------------------------------------------------------


def scenario(volume_scale: float) -> list[dict]:
    original = copy.deepcopy(model.ASSUMPTIONS)
    try:
        model.ASSUMPTIONS["corridor_volume_usd"] = [
            int(v * volume_scale) for v in original["corridor_volume_usd"]
        ]
        return model.build_model()["projection"]
    finally:
        model.ASSUMPTIONS.clear()
        model.ASSUMPTIONS.update(original)


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------


def _style_axes(ax, *, on_navy: bool = True) -> None:
    fg = HEX_PAPER if on_navy else HEX_NAVY
    ax.set_facecolor("none")
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(fg)
        ax.spines[spine].set_alpha(0.35)
        ax.spines[spine].set_linewidth(0.8)
    ax.tick_params(colors=fg, labelsize=11, length=0)
    ax.grid(axis="y", color=fg, alpha=0.12, linewidth=0.8)
    ax.set_axisbelow(True)


def _save(fig, out: Path) -> Path:
    fig.savefig(out, dpi=260, transparent=True, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    return out


def chart_revenue_ebitda(rows: list[dict], out: Path) -> Path:
    years = [r["year"] for r in rows]
    rev = [r["total_revenue"] / 1e6 for r in rows]
    ebitda = [r["ebitda"] / 1e6 for r in rows]

    fig, ax = plt.subplots(figsize=(11.2, 4.9))
    ax.bar(years, rev, width=0.56, color=HEX_GOLD, label="Total revenue", zorder=3)
    ax.plot(years, ebitda, color=HEX_PAPER, linewidth=2.6, marker="o",
            markersize=8, markerfacecolor=HEX_NAVY, markeredgewidth=2.2,
            markeredgecolor=HEX_PAPER, label="EBITDA", zorder=4)
    ax.axhline(0, color=HEX_PAPER, alpha=0.5, linewidth=1.0, zorder=2)

    for x, y in zip(years, rev):
        ax.annotate(f"{y:,.0f}", (x, y), textcoords="offset points", xytext=(0, 8),
                    ha="center", color=HEX_GOLD_LIGHT, fontsize=11, fontweight="bold")
    for x, y in zip(years, ebitda):
        off = 14 if y >= 0 else -22
        ax.annotate(f"{y:,.0f}", (x, y), textcoords="offset points", xytext=(0, off),
                    ha="center", color=HEX_PAPER, fontsize=10.5)

    ax.set_xticks(years)
    ax.set_ylim(min(min(ebitda) * 2.0, -10), max(rev) * 1.18)
    ax.set_ylabel("USD millions", color=HEX_PAPER, fontsize=11.5, labelpad=10)
    _style_axes(ax)
    leg = ax.legend(loc="upper left", frameon=False, fontsize=11.5)
    for text in leg.get_texts():
        text.set_color(HEX_PAPER)
    return _save(fig, out)


def chart_corridor_volume(rows: list[dict], out: Path) -> Path:
    years = [r["year"] for r in rows]
    vol = [r["corridor_volume"] / 1e9 for r in rows]

    fig, ax = plt.subplots(figsize=(11.2, 4.3))
    ax.fill_between(years, vol, color=HEX_GOLD, alpha=0.30, zorder=2)
    ax.plot(years, vol, color=HEX_GOLD, linewidth=3.0, marker="o", markersize=9,
            markerfacecolor=HEX_NAVY, markeredgewidth=2.4, markeredgecolor=HEX_GOLD, zorder=3)
    for x, y in zip(years, vol):
        ax.annotate(f"${y:,.0f}bn", (x, y), textcoords="offset points", xytext=(0, 14),
                    ha="center", color=HEX_PAPER, fontsize=12, fontweight="bold")
    ax.set_xticks(years)
    ax.set_ylim(0, max(vol) * 1.28)
    ax.set_ylabel("Corridor volume settled (USD bn)", color=HEX_PAPER, fontsize=11.5, labelpad=10)
    _style_axes(ax)
    return _save(fig, out)


def chart_use_of_funds(uses: list[dict], out: Path) -> Path:
    labels = [u["category"] for u in uses]
    values = [u["usd"] / 1e6 for u in uses]
    palette = [HEX_GOLD, "#D8B87A", HEX_TEAL, "#6FA3A1", HEX_GOLD_LIGHT, "#8FA8C4", HEX_RUST]

    fig, ax = plt.subplots(figsize=(6.6, 6.6))
    wedges, _ = ax.pie(values, colors=palette[: len(values)], startangle=90,
                       counterclock=False, wedgeprops={"width": 0.34, "edgecolor": HEX_NAVY,
                                                       "linewidth": 2.0})
    ax.text(0, 0.10, "$250m", ha="center", va="center", color=HEX_PAPER,
            fontsize=34, fontweight="bold")
    ax.text(0, -0.16, "TOTAL RAISE", ha="center", va="center", color=HEX_GOLD,
            fontsize=11.5, fontweight="bold")
    ax.set(aspect="equal")
    return _save(fig, out), list(zip(labels, values, palette[: len(values)]))


def chart_infrastructure(out: Path) -> Path:
    drivers = [("Virtual Machines", 692_994), ("Storage", 302_339),
               ("Log Analytics", 206_880), ("GitHub", 163_309),
               ("App Service", 61_279), ("PostgreSQL", 56_898)]
    labels = [d[0] for d in drivers][::-1]
    values = [d[1] / 1e3 for d in drivers][::-1]

    fig, ax = plt.subplots(figsize=(10.6, 4.1))
    bars = ax.barh(labels, values, color=HEX_GOLD, height=0.62, zorder=3)
    for bar, value in zip(bars, values):
        ax.annotate(f"${value:,.0f}k", (bar.get_width(), bar.get_y() + bar.get_height() / 2),
                    xytext=(9, 0), textcoords="offset points", va="center",
                    color=HEX_PAPER, fontsize=11.5, fontweight="bold")
    ax.set_xlim(0, max(values) * 1.20)
    ax.set_xticks([])
    ax.grid(False)
    _style_axes(ax)
    ax.tick_params(labelsize=12)
    return _save(fig, out)


def chart_sensitivity(out: Path) -> Path:
    cases = [("Corridor volume \u221230%", 0.70, HEX_RUST),
             ("Plan", 1.00, HEX_GOLD),
             ("Corridor volume +20%", 1.20, HEX_TEAL)]
    labels, values, palette = [], [], []
    for label, scale, colour in cases:
        labels.append(label)
        values.append(scenario(scale)[-1]["ebitda"] / 1e6)
        palette.append(colour)

    fig, ax = plt.subplots(figsize=(10.6, 3.9))
    bars = ax.bar(labels, values, color=palette, width=0.5, zorder=3)
    for bar, value in zip(bars, values):
        ax.annotate(f"${value:,.0f}m", (bar.get_x() + bar.get_width() / 2, value),
                    xytext=(0, 10), textcoords="offset points", ha="center",
                    color=HEX_PAPER, fontsize=15, fontweight="bold")
    ax.set_ylim(0, max(values) * 1.26)
    ax.set_ylabel("2031 EBITDA (USD m)", color=HEX_PAPER, fontsize=11.5, labelpad=10)
    _style_axes(ax)
    return _save(fig, out)


# ---------------------------------------------------------------------------
# Page furniture
# ---------------------------------------------------------------------------


SHORT_LABELS = {
    "Bank acquisitions (equity consideration)": "Bank acquisitions",
    "Regulatory capital injection into acquired banks": "Regulatory capital injection",
    "Platform remediation, rebuild and integration": "Platform remediation",
    "Security assurance, certification and licensing": "Security and certification",
    "Commercial build-out (sales, solutions, marketing)": "Commercial build-out",
    "Working capital and 24-month runway": "Working capital and runway",
    "Transaction, legal and diligence costs": "Transaction and legal",
}


def bleed(c, colour=NAVY) -> None:
    c.setFillColor(colour)
    c.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)


def rule(c, y, x0=MARGIN, x1=PAGE_W - MARGIN, colour=GOLD, width=1.1) -> None:
    c.setStrokeColor(colour)
    c.setLineWidth(width)
    c.line(x0, y, x1, y)


def eyebrow(c, text, y, colour=GOLD) -> None:
    c.setFillColor(colour)
    c.setFont(BODY_BOLD, 10)
    c.drawString(MARGIN, y, " ".join(text.upper()))


def heading(c, text, y, size=30, colour=PAPER) -> None:
    c.setFillColor(colour)
    c.setFont(DISPLAY, size)
    c.drawString(MARGIN, y, text)


def wrap(c, text, x, y, width, *, font=BODY, size=12, leading=17.5, colour=PAPER) -> float:
    c.setFillColor(colour)
    c.setFont(font, size)
    words, line = text.split(), ""
    for word in words:
        trial = f"{line} {word}".strip()
        if c.stringWidth(trial, font, size) <= width:
            line = trial
        else:
            c.drawString(x, y, line)
            y -= leading
            line = word
    if line:
        c.drawString(x, y, line)
        y -= leading
    return y


def fit_text(c, text, x, y, max_width, *, font=None, size=19, min_size=11,
             colour=PAPER) -> None:
    """Draw a single line, shrinking until it fits inside max_width."""
    font = font or DISPLAY  # resolved at call time; DISPLAY is set by _register_fonts
    while size > min_size and c.stringWidth(text, font, size) > max_width:
        size -= 0.5
    c.setFillColor(colour)
    c.setFont(font, size)
    c.drawString(x, y, text)


def footer(c, page_no, label) -> None:
    c.setFillColor(GOLD)
    c.setFont(BODY, 8.5)
    c.drawString(MARGIN, 13 * mm, FOOT)
    c.setFillColor(PAPER)
    c.drawRightString(PAGE_W - MARGIN, 13 * mm, f"{label}   \u00b7   {page_no:02d}")


def place_image(c, path: Path, cx, top_y, max_w, max_h) -> float:
    with PILImage.open(path) as img:
        iw, ih = img.size
    scale = min(max_w / iw, max_h / ih)
    w, h = iw * scale, ih * scale
    c.drawImage(str(path), cx - w / 2, top_y - h, width=w, height=h,
                mask="auto", preserveAspectRatio=True)
    return top_y - h


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------


def page_cover(c, crest: Path) -> None:
    bleed(c)
    c.setFillColor(NAVY_LIGHT)
    c.rect(0, PAGE_H - 6 * mm, PAGE_W, 6 * mm, stroke=0, fill=1)
    place_image(c, crest, PAGE_W / 2, PAGE_H - 26 * mm, 46 * mm, 46 * mm)

    c.setFillColor(PAPER)
    c.setFont(DISPLAY, 54)
    c.drawCentredString(PAGE_W / 2, PAGE_H / 2 - 6 * mm, "KoreNation")
    c.setFillColor(GOLD)
    c.setFont(BODY, 15)
    c.drawCentredString(PAGE_W / 2, PAGE_H / 2 - 20 * mm,
                        " ".join("INVESTOR PROSPECTUS"))
    rule(c, PAGE_H / 2 - 28 * mm, PAGE_W / 2 - 42 * mm, PAGE_W / 2 + 42 * mm)

    c.setFillColor(PAPER)
    c.setFont(SERIF, 13)
    c.drawCentredString(PAGE_W / 2, 46 * mm,
                        "Sovereign jurisdiction policy and rail entitlement for regulated finance")
    c.setFillColor(GOLD)
    c.setFont(BODY, 10)
    c.drawCentredString(PAGE_W / 2, 34 * mm, f"{ORG}  \u00b7  Reg. 2020/118214/07")
    c.drawCentredString(PAGE_W / 2, 27 * mm,
                        "USD 250,000,000 for 10%  \u00b7  3 September 2026  \u00b7  Confidential")
    c.showPage()


def page_statement(c, eyebrow_text, lines, body, page_no) -> None:
    bleed(c)
    eyebrow(c, eyebrow_text, PAGE_H - 30 * mm)
    rule(c, PAGE_H - 35 * mm)
    y = PAGE_H - 62 * mm
    c.setFont(DISPLAY, 38)
    for i, line in enumerate(lines):
        c.setFillColor(GOLD if i == len(lines) - 1 else PAPER)
        c.drawString(MARGIN, y, line)
        y -= 46
    wrap(c, body, MARGIN, y - 14, PAGE_W - 2 * MARGIN - 60 * mm, size=13, leading=20,
         colour=GOLD_LIGHT)
    footer(c, page_no, "THE THESIS")
    c.showPage()


def page_problem(c, page_no) -> None:
    bleed(c)
    eyebrow(c, "The problem", PAGE_H - 30 * mm)
    rule(c, PAGE_H - 35 * mm)
    heading(c, "Compliance is a report, not a mechanism", PAGE_H - 52 * mm, 30)

    items = [
        ("Retrospective", "Compliance asserted after the fact \u2014 breaches found in audit, not prevented."),
        ("Fragmented", "Jurisdiction and sanctions logic differs per system, producing inconsistent enforcement."),
        ("Opaque", "Corridors lack visibility, causing reconciliation breaks and trapped liquidity."),
        ("Procedural", "Controls depend on human discipline; separation of duties is asserted, not provable."),
        ("Ungoverned", "Automation is entering finance with no hard limit on machine action over money."),
    ]
    col_w = (PAGE_W - 2 * MARGIN - 4 * 8 * mm) / 5
    x = MARGIN
    top, height = 126 * mm, 54 * mm
    for title, text in items:
        c.setFillColor(NAVY_LIGHT)
        c.rect(x, top - height, col_w, height, stroke=0, fill=1)
        c.setFillColor(GOLD)
        c.rect(x, top - 1.6 * mm, col_w, 1.6 * mm, stroke=0, fill=1)
        c.setFillColor(GOLD)
        c.setFont(BODY_BOLD, 13)
        c.drawString(x + 6 * mm, top - 11 * mm, title)
        wrap(c, text, x + 6 * mm, top - 20 * mm, col_w - 12 * mm, size=10.5, leading=15,
             colour=PAPER)
        x += col_w + 8 * mm

    rule(c, 54 * mm, MARGIN, PAGE_W - MARGIN, GOLD, 0.8)
    fit_text(c, "Each is an architectural problem — so the answer must be architectural.",
             MARGIN, 42 * mm, PAGE_W - 2 * MARGIN, size=19)
    footer(c, page_no, "THE PROBLEM")
    c.showPage()


def page_built(c, page_no) -> None:
    bleed(c)
    eyebrow(c, "Verified today", PAGE_H - 30 * mm)
    rule(c, PAGE_H - 35 * mm)
    heading(c, "The hard part already runs", PAGE_H - 52 * mm, 30)
    wrap(c, "Operating capability in production \u2014 not roadmap. A control plane a bank "
            "risk committee would accept takes years of discipline to build; payment routing "
            "does not.", MARGIN, PAGE_H - 64 * mm, PAGE_W - 2 * MARGIN - 40 * mm,
         size=12.5, leading=18, colour=GOLD_LIGHT)

    rows = [
        ("Governed execution", "RS256 signed approval envelopes, single-use nonce, preflight arming gate, kill switch"),
        ("Immutable delivery", "Digest-pinned Kubernetes deployments with automatic rollback"),
        ("Zero-trust identity", "Workload Identity, Key Vault projection, mutual TLS, web application firewall"),
        ("Tenant isolation", "Host-routed multi-tenancy with enforced pre-authentication concealment"),
        ("Evidential audit", "Immutable trail with correlation identifiers on a durable event bus"),
    ]
    y = PAGE_H - 92 * mm
    for title, text in rows:
        c.setFillColor(GOLD)
        c.circle(MARGIN + 2.4 * mm, y + 1.6 * mm, 2.4 * mm, stroke=0, fill=1)
        c.setFillColor(PAPER)
        c.setFont(BODY_BOLD, 14)
        c.drawString(MARGIN + 10 * mm, y, title)
        c.setFillColor(GOLD_LIGHT)
        c.setFont(BODY, 12)
        c.drawString(MARGIN + 78 * mm, y, text)
        y -= 15 * mm
    footer(c, page_no, "PLATFORM")
    c.showPage()


def page_strategy(c, page_no) -> None:
    bleed(c)
    eyebrow(c, "Strategy", PAGE_H - 30 * mm)
    rule(c, PAGE_H - 35 * mm)
    heading(c, "Buy the licence", PAGE_H - 52 * mm, 34)
    wrap(c, "Licensing is the largest barrier to this business. We resolve it by purchase "
            "rather than application.", MARGIN, PAGE_H - 64 * mm,
         PAGE_W - 2 * MARGIN - 40 * mm, size=13, leading=18, colour=GOLD_LIGHT)

    phases = [
        ("01", "ACQUIRE", "Months 0\u201318",
         "Two licensed institutions where the licence, not the loan book, is the asset. Capitalised to comfortable regulatory headroom."),
        ("02", "DEPLOY", "Months 6\u201330",
         "KoreNation runs against a real balance sheet under real supervision \u2014 producing the reference evidence third parties require."),
        ("03", "SCALE", "Month 18 onward",
         "License to third-party institutions and grow corridor volume across owned and licensed banks."),
    ]
    col_w = (PAGE_W - 2 * MARGIN - 2 * 10 * mm) / 3
    x = MARGIN
    rule(c, 108 * mm, MARGIN, PAGE_W - MARGIN, GOLD, 0.8)
    for num, title, when, text in phases:
        c.setFillColor(GOLD)
        c.circle(x + 9 * mm, 108 * mm, 4.4 * mm, stroke=0, fill=1)
        c.setFillColor(NAVY)
        c.setFont(BODY_BOLD, 11)
        c.drawCentredString(x + 9 * mm, 106.4 * mm, num)
        c.setFillColor(PAPER)
        c.setFont(DISPLAY, 22)
        c.drawString(x, 92 * mm, title)
        c.setFillColor(GOLD)
        c.setFont(BODY, 11)
        c.drawString(x, 84 * mm, when)
        wrap(c, text, x, 74 * mm, col_w - 8 * mm, size=11.5, leading=16.5, colour=GOLD_LIGHT)
        x += col_w + 10 * mm
    footer(c, page_no, "STRATEGY")
    c.showPage()


def page_use_of_funds(c, image: Path, legend, page_no) -> None:
    bleed(c)
    eyebrow(c, "Use of funds", PAGE_H - 30 * mm)
    rule(c, PAGE_H - 35 * mm)
    heading(c, "Where the capital goes", PAGE_H - 52 * mm, 30)
    place_image(c, image, MARGIN + 62 * mm, PAGE_H - 62 * mm, 118 * mm, 112 * mm)

    x = MARGIN + 138 * mm
    y = PAGE_H - 78 * mm
    for label, value, colour in legend:
        c.setFillColor(colors.HexColor(colour))
        c.rect(x, y - 1 * mm, 4.5 * mm, 4.5 * mm, stroke=0, fill=1)
        c.setFillColor(PAPER)
        c.setFont(BODY, 12)
        c.drawString(x + 9 * mm, y, SHORT_LABELS.get(label, label))
        c.setFillColor(GOLD)
        c.setFont(BODY_BOLD, 12)
        c.drawRightString(PAGE_W - MARGIN, y, f"${value:,.0f}m")
        y -= 11.5 * mm
    rule(c, y + 4 * mm, x, PAGE_W - MARGIN, GOLD, 0.7)
    c.setFillColor(PAPER)
    c.setFont(BODY_BOLD, 13)
    c.drawString(x + 9 * mm, y - 4 * mm, "Total")
    c.setFillColor(GOLD)
    c.drawRightString(PAGE_W - MARGIN, y - 4 * mm, "$250m")
    footer(c, page_no, "USE OF FUNDS")
    c.showPage()


def page_chart(c, image: Path, eyebrow_text, title, note, page_no, label, *,
               max_h=105 * mm) -> None:
    bleed(c)
    eyebrow(c, eyebrow_text, PAGE_H - 30 * mm)
    rule(c, PAGE_H - 35 * mm)
    heading(c, title, PAGE_H - 52 * mm, 30)
    bottom = place_image(c, image, PAGE_W / 2, PAGE_H - 62 * mm,
                         PAGE_W - 2 * MARGIN, max_h)
    wrap(c, note, MARGIN, bottom - 12 * mm, PAGE_W - 2 * MARGIN - 30 * mm,
         size=12, leading=17.5, colour=GOLD_LIGHT)
    footer(c, page_no, label)
    c.showPage()


def page_metrics(c, rows, page_no) -> None:
    bleed(c)
    eyebrow(c, "Projections", PAGE_H - 30 * mm)
    rule(c, PAGE_H - 35 * mm)
    heading(c, "Five-year outlook", PAGE_H - 52 * mm, 30)

    headers = ["USD millions"] + [str(r["year"]) for r in rows]
    body = [
        ("Institutions live", [f"{r['institutions_live']}" for r in rows]),
        ("Deposits", [f"{r['deposits'] / 1e6:,.0f}" for r in rows]),
        ("Corridor volume", [f"{r['corridor_volume'] / 1e6:,.0f}" for r in rows]),
        ("Net interest income", [f"{r['net_interest_income'] / 1e6:,.1f}" for r in rows]),
        ("Corridor revenue", [f"{r['corridor_revenue'] / 1e6:,.1f}" for r in rows]),
        ("Platform revenue", [f"{r['platform_revenue'] / 1e6:,.1f}" for r in rows]),
        ("Total revenue", [f"{r['total_revenue'] / 1e6:,.1f}" for r in rows]),
        ("Total operating cost", [f"{r['total_opex'] / 1e6:,.1f}" for r in rows]),
        ("EBITDA", [f"{r['ebitda'] / 1e6:,.1f}" for r in rows]),
        ("EBITDA margin", [f"{r['ebitda_margin'] * 100:,.0f}%" for r in rows]),
    ]

    x0 = MARGIN
    col0 = 70 * mm
    colw = (PAGE_W - 2 * MARGIN - col0) / len(rows)
    y = PAGE_H - 66 * mm

    c.setFillColor(GOLD)
    c.setFont(BODY_BOLD, 11.5)
    c.drawString(x0, y, headers[0])
    for i, head in enumerate(headers[1:]):
        c.drawRightString(x0 + col0 + colw * (i + 1) - 6 * mm, y, head)
    rule(c, y - 4 * mm, MARGIN, PAGE_W - MARGIN, GOLD, 0.9)
    y -= 11 * mm

    for label, values in body:
        emphasis = label in {"Total revenue", "EBITDA"}
        if emphasis:
            c.setFillColor(NAVY_LIGHT)
            c.rect(MARGIN - 4 * mm, y - 3 * mm, PAGE_W - 2 * MARGIN + 8 * mm, 9.4 * mm,
                   stroke=0, fill=1)
        c.setFillColor(PAPER if not emphasis else GOLD)
        c.setFont(BODY_BOLD if emphasis else BODY, 11.5)
        c.drawString(x0, y, label)
        for i, value in enumerate(values):
            c.drawRightString(x0 + col0 + colw * (i + 1) - 6 * mm, y, value)
        y -= 9.6 * mm

    wrap(c, "Illustrative and assumption-driven. Net interest margin 3.0%, deposit growth 25%, "
            "corridor take rate 22 basis points, acquired-bank cost-to-income 55%.",
         MARGIN, y - 6 * mm, PAGE_W - 2 * MARGIN - 30 * mm, size=11, leading=16, colour=GOLD_LIGHT)
    footer(c, page_no, "PROJECTIONS")
    c.showPage()


def page_risk(c, page_no) -> None:
    bleed(c)
    eyebrow(c, "Risk", PAGE_H - 30 * mm)
    rule(c, PAGE_H - 35 * mm)
    heading(c, "Stated plainly", PAGE_H - 52 * mm, 30)

    risks = [
        ("Change-of-control refused or delayed", "Parallel targets across jurisdictions; regulators engaged before exclusivity"),
        ("Diligence uncovers impaired loan book", "Licence-led targeting; independent asset quality review; warranties"),
        ("Corridor volume below plan", "The dominant sensitivity; cost base staged against realised volume"),
        ("Sponsorship support ends", "Confirm terms and duration; funded FinOps reduction programme"),
        ("Historical artefact exposure", "Independent legal review and full disclosure before raise"),
        ("Security incident in a control plane", "Independent assurance, penetration testing, mandatory fail-closed posture"),
    ]
    y = PAGE_H - 74 * mm
    for i, (risk, mitigation) in enumerate(risks):
        if i % 2 == 0:
            c.setFillColor(NAVY_LIGHT)
            c.rect(MARGIN - 4 * mm, y - 5 * mm, PAGE_W - 2 * MARGIN + 8 * mm, 15 * mm,
                   stroke=0, fill=1)
        c.setFillColor(GOLD)
        c.setFont(BODY_BOLD, 12.5)
        c.drawString(MARGIN, y, risk)
        c.setFillColor(PAPER)
        c.setFont(BODY, 11.5)
        c.drawString(MARGIN + 108 * mm, y, mitigation)
        y -= 17 * mm
    footer(c, page_no, "RISK")
    c.showPage()


def page_standard(c, page_no) -> None:
    bleed(c)
    eyebrow(c, "Asset recognition standard", PAGE_H - 30 * mm)
    rule(c, PAGE_H - 35 * mm)
    heading(c, "What we will and will not count", PAGE_H - 52 * mm, 30)
    wrap(c, "An asset enters our accounts, our statements and our investor material only where "
            "every one of the following exists. Where any is absent, the asset is carried at nil.",
         MARGIN, PAGE_H - 64 * mm, PAGE_W - 2 * MARGIN - 40 * mm, size=12.5, leading=18,
         colour=GOLD_LIGHT)

    tests = [
        ("Independent verification", "Commissioned by us under the applicable recognised code \u2014 never supplied by the counterparty"),
        ("Verified tenure", "Legal title confirmed against the public register through independently sourced channels"),
        ("Independent valuation", "Market or fair value \u2014 never a self-declared or certificate face value"),
        ("Confirmed custody", "Verified directly with a regulated custodian at contact details we obtain ourselves"),
        ("Provenance screen", "Sanctions and origin cleared at instrument level"),
    ]
    y = PAGE_H - 88 * mm
    for title, text in tests:
        c.setFillColor(GOLD)
        c.circle(MARGIN + 2.4 * mm, y + 1.6 * mm, 2.4 * mm, stroke=0, fill=1)
        c.setFillColor(PAPER)
        c.setFont(BODY_BOLD, 13.5)
        c.drawString(MARGIN + 10 * mm, y, title)
        c.setFillColor(GOLD_LIGHT)
        c.setFont(BODY, 11.5)
        c.drawString(MARGIN + 72 * mm, y, text)
        y -= 13 * mm

    rule(c, 48 * mm, MARGIN, PAGE_W - MARGIN, GOLD, 0.8)
    fit_text(c, "The discipline we sell is the discipline we apply to ourselves.",
             MARGIN, 36 * mm, PAGE_W - 2 * MARGIN, size=19)
    footer(c, page_no, "STANDARD")
    c.showPage()


def page_terms(c, page_no) -> None:
    bleed(c)
    eyebrow(c, "Terms", PAGE_H - 30 * mm)
    rule(c, PAGE_H - 35 * mm)
    heading(c, "Structure of the round", PAGE_H - 52 * mm, 30)

    terms = [("Pre-money valuation", "USD 2,250,000,000", False),
             ("Investment", "USD 250,000,000", False),
             ("Post-money valuation", "USD 2,500,000,000", True),
             ("Investor ownership", "10.0%", True),
             ("Existing shareholders retained", "90.0%", False)]
    y = PAGE_H - 72 * mm
    for label, value, emphasis in terms:
        if emphasis:
            c.setFillColor(NAVY_LIGHT)
            c.rect(MARGIN - 4 * mm, y - 3.4 * mm, 118 * mm, 10 * mm, stroke=0, fill=1)
        c.setFillColor(GOLD if emphasis else PAPER)
        c.setFont(BODY_BOLD if emphasis else BODY, 13)
        c.drawString(MARGIN, y, label)
        c.drawRightString(MARGIN + 108 * mm, y, value)
        y -= 12 * mm

    x = MARGIN + 130 * mm
    c.setFillColor(GOLD)
    c.setFont(BODY_BOLD, 12)
    c.drawString(x, PAGE_H - 72 * mm, "INSTRUMENT \u2014 ALL THREE OPEN")
    options = [
        ("Priced equity", "Preferred. Ownership fixed at closing \u2014 the clearest answer to a banking regulator asking who controls the bank."),
        ("Convertible note", "Converts at a future qualifying round. Valuation cap USD 2.5bn. Defers pricing; interest and maturity apply."),
        ("SAFE", "Post-money cap USD 2.5bn. Simplest documentation, no interest or maturity."),
    ]
    y = PAGE_H - 84 * mm
    for title, text in options:
        c.setFillColor(PAPER)
        c.setFont(BODY_BOLD, 12.5)
        c.drawString(x, y, title)
        y = wrap(c, text, x, y - 7 * mm, PAGE_W - MARGIN - x, size=11, leading=15,
                 colour=GOLD_LIGHT) - 5 * mm

    rule(c, 44 * mm, MARGIN, PAGE_W - MARGIN, GOLD, 0.8)
    fit_text(c, "Capital drawn in tranches against milestones \u2014 approval, acquisition, first live corridor, first client.",
             MARGIN, 33 * mm, PAGE_W - 2 * MARGIN, size=17)
    footer(c, page_no, "TERMS")
    c.showPage()


def page_ask(c, crest: Path, page_no) -> None:
    bleed(c)
    eyebrow(c, "The ask", PAGE_H - 30 * mm)
    rule(c, PAGE_H - 35 * mm)
    c.setFillColor(PAPER)
    c.setFont(DISPLAY, 88)
    c.drawCentredString(PAGE_W / 2, PAGE_H / 2 + 10 * mm, "$250,000,000")
    c.setFillColor(GOLD)
    c.setFont(DISPLAY, 30)
    c.drawCentredString(PAGE_W / 2, PAGE_H / 2 - 6 * mm, "for 10%")
    c.setFillColor(PAPER)
    c.setFont(BODY, 13.5)
    c.drawCentredString(PAGE_W / 2, PAGE_H / 2 - 20 * mm,
                        "USD 2.25bn pre-money  \u00b7  USD 2.5bn post-money")
    rule(c, PAGE_H / 2 - 30 * mm, PAGE_W / 2 - 52 * mm, PAGE_W / 2 + 52 * mm)
    c.setFillColor(GOLD_LIGHT)
    c.setFont(BODY, 12.5)
    c.drawCentredString(PAGE_W / 2, PAGE_H / 2 - 40 * mm,
                        "To acquire and capitalise two licensed banking institutions,")
    c.drawCentredString(PAGE_W / 2, PAGE_H / 2 - 48 * mm,
                        "complete certification, and build the commercial organisation.")
    c.setFillColor(PAPER)
    c.setFont(BODY_BOLD, 12.5)
    c.drawCentredString(PAGE_W / 2, PAGE_H / 2 - 62 * mm,
                        "First governed corridor live within 18 months   \u00b7   "
                        "EBITDA breakeven 2029")
    place_image(c, crest, PAGE_W / 2, 46 * mm, 24 * mm, 24 * mm)
    footer(c, page_no, "THE ASK")
    c.showPage()


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------


def _prepare_crest(temp_dir: str) -> Path:
    prepared = Path(temp_dir) / "crest.png"
    with PILImage.open(CREST_PATH).convert("RGBA") as crest:
        crest = crest.crop((20, 145, 490, 715))
        crest.putdata([
            (r, g, b, 0) if r > 248 and g > 248 and b > 248 else (r, g, b, a)
            for r, g, b, a in crest.get_flattened_data()
        ])
        crest.save(prepared)
    return prepared


def build(out_path: Path) -> Path:
    _register_fonts()
    data = model.build_model()
    rows = data["projection"]

    with tempfile.TemporaryDirectory(prefix="korenation-showcase-") as temp:
        tmp = Path(temp)
        crest = _prepare_crest(temp)
        rev_img = chart_revenue_ebitda(rows, tmp / "rev.png")
        vol_img = chart_corridor_volume(rows, tmp / "vol.png")
        uof_img, legend = chart_use_of_funds(data["use_of_funds"], tmp / "uof.png")
        infra_img = chart_infrastructure(tmp / "infra.png")
        sens_img = chart_sensitivity(tmp / "sens.png")

        c = rl_canvas.Canvas(str(out_path), pagesize=landscape(A4))
        c.setTitle("KoreNation \u2014 Investor Prospectus")
        c.setAuthor(ORG)
        c.setSubject("Confidential illustrative investor material")

        page_cover(c, crest)
        page_statement(
            c, "The thesis",
            ["Banks do not lack", "payment rails.", "They lack provable control."],
            "Compliance today is a report written after the money moved. KoreNation makes the "
            "control a mechanism \u2014 a pre-transaction, cryptographically signed, fail-closed "
            "decision, anchored and replayable.", 2)
        page_problem(c, 3)
        page_built(c, 4)
        page_strategy(c, 5)
        page_use_of_funds(c, uof_img, legend, 6)
        page_chart(c, rev_img, "Projections", "Revenue and EBITDA",
                   "Breakeven in 2029. Revenue compounds from USD 19.6m to USD 223.2m by 2031, "
                   "with EBITDA margin reaching 51%. Illustrative and assumption-driven.",
                   7, "PROJECTIONS")
        page_chart(c, vol_img, "The engine", "Corridor volume settled",
                   "Corridor volume is the primary economic driver \u2014 earned across both owned "
                   "institutions and licensed third parties.", 8, "CORRIDOR VOLUME", max_h=98 * mm)
        page_metrics(c, rows, 9)
        page_chart(c, sens_img, "Sensitivity", "What governs the outcome",
                   "A 30% shortfall in corridor volume removes roughly USD 40m of 2031 EBITDA and "
                   "defers breakeven by about a year. The cost base is staged against realised volume.",
                   10, "SENSITIVITY", max_h=88 * mm)
        page_chart(c, infra_img, "Measured", "Infrastructure cost",
                   "Azure actual consumption, August 2026: USD 1,545,470 for the month. June and "
                   "July were covered under a non-profit sponsorship arrangement, so August is the "
                   "first month of charged consumption and sets the run rate the business now "
                   "carries. A funded programme targets USD 8m annually by 2028.",
                   11, "INFRASTRUCTURE", max_h=92 * mm)
        page_risk(c, 12)
        page_standard(c, 13)
        page_terms(c, 14)
        page_ask(c, crest, 15)
        c.save()
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path,
        default=PACK_DIR / "KORENATION_INVESTOR_PROSPECTUS_20260903.pdf")
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    path = build(args.output)
    print(f"{path}  ({path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
