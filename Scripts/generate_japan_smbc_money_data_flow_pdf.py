from pathlib import Path
import tempfile

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Image,
    PageBreak,
    Table,
    TableStyle,
    KeepTogether,
)

from kore_gold_letterhead import draw_gold_letterhead

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "reports" / "japan-smbc-300t-money-data-flows-2026-12-18.pdf"

FONT_PATH = Path(r"C:\Windows\Fonts\DejaVuSans.ttf")
FONT_BOLD_PATH = Path(r"C:\Windows\Fonts\DejaVuSans-Bold.ttf")
SERIF_PATH = Path(r"C:\Windows\Fonts\DejaVuSerif.ttf")
if FONT_PATH.exists():
    pdfmetrics.registerFont(TTFont("DejaVu", str(FONT_PATH)))
    pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(FONT_BOLD_PATH)))
    BASE_FONT = "DejaVu"
    BOLD_FONT = "DejaVu-Bold"
else:
    BASE_FONT = "Helvetica"
    BOLD_FONT = "Helvetica-Bold"
if SERIF_PATH.exists():
    pdfmetrics.registerFont(TTFont("DejaVuSerif", str(SERIF_PATH)))
    SERIF_FONT = "DejaVuSerif"
else:
    SERIF_FONT = "Times-Roman"


def add_box(ax, xy, w, h, text, fc="#F5F9FF", ec="#1F4E79", fontsize=9.5, lw=1.6):
    x, y = xy
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.012,rounding_size=0.018",
        linewidth=lw,
        edgecolor=ec,
        facecolor=fc,
    )
    ax.add_patch(box)
    ax.text(
        x + w / 2, y + h / 2, text,
        ha="center", va="center", fontsize=fontsize,
        color="#102A43", fontweight="bold", wrap=True,
    )
    return box


def arrow(ax, start, end, color="#334E68", lw=1.8, style="-|>", connectionstyle="arc3,rad=0.0", ls="solid"):
    arr = FancyArrowPatch(
        start, end,
        arrowstyle=style,
        mutation_scale=14,
        linewidth=lw,
        color=color,
        linestyle=ls,
        connectionstyle=connectionstyle,
    )
    ax.add_patch(arr)
    return arr


def label(ax, x, y, text, color="#334E68", fontsize=8.5, weight="normal"):
    ax.text(x, y, text, ha="center", va="center", fontsize=fontsize, color=color, fontweight=weight)


def render_money_flow(path):
    fig, ax = plt.subplots(figsize=(16, 9))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("white")

    ax.text(0.5, 0.965, "Japan SMBC USD 300T — Intended Money Flow", ha="center", va="top", fontsize=20, fontweight="bold", color="#102A43")
    ax.text(0.5, 0.928, "Intended distribution only — no active or spendable bank balance is claimed", ha="center", va="top", fontsize=11.5, color="#9B1C1C")

    add_box(ax, (0.025, 0.50), 0.18, 0.19, "KoreNet internal\nallocation records\n\nTOTAL USD 300T", fc="#FFF7E6", ec="#B7791F", fontsize=11)
    add_box(ax, (0.245, 0.50), 0.19, 0.19, "Corrected allocation\n+ governed release\n\n3 × USD 100T\nRS256 / approvals / PNR", fc="#F0F4FF", ec="#3151A3", fontsize=10.2)
    add_box(ax, (0.48, 0.50), 0.18, 0.19, "SMBC exceptional\nbank-core review\n\nBOJ + 2 officers + MoF\nexternal verification", fc="#FFF1F2", ec="#BE123C", fontsize=10.2)
    add_box(ax, (0.705, 0.50), 0.13, 0.19, "SMBC bank-core\nposting\n\nonly after acceptance", fc="#FDF2F8", ec="#9D174D", fontsize=10)

    add_box(ax, (0.865, 0.72), 0.12, 0.15, "Koichi Tsuda\nSMBC branch 226\n226-****7429\n\nUSD 100T", fc="#ECFDF5", ec="#047857", fontsize=9.2)
    add_box(ax, (0.865, 0.46), 0.12, 0.15, "Marine Foundation\nSMBC HO branch 200\nacct ending 8061\n\nUSD 100T", fc="#ECFDF5", ec="#047857", fontsize=9.2)
    add_box(ax, (0.865, 0.20), 0.12, 0.15, "Kore Collective\nSMBC account\nto be opened\n\nUSD 100T", fc="#FFFBEB", ec="#B45309", fontsize=9.2)

    arrow(ax, (0.205, 0.595), (0.245, 0.595), lw=2.4)
    arrow(ax, (0.435, 0.595), (0.48, 0.595), lw=2.4)
    arrow(ax, (0.66, 0.595), (0.705, 0.595), lw=2.4)
    arrow(ax, (0.835, 0.63), (0.865, 0.78), color="#047857", lw=2.0, connectionstyle="arc3,rad=0.12")
    arrow(ax, (0.835, 0.595), (0.865, 0.535), color="#047857", lw=2.0)
    arrow(ax, (0.835, 0.56), (0.865, 0.285), color="#B45309", lw=2.0, connectionstyle="arc3,rad=-0.12")

    label(ax, 0.225, 0.625, "internal scope only", fontsize=8.5)
    label(ax, 0.458, 0.625, "no execution until gates pass", fontsize=8.2)
    label(ax, 0.682, 0.625, "bank acceptance required", fontsize=8.2)
    label(ax, 0.848, 0.76, "intended credit", color="#047857", fontsize=8)
    label(ax, 0.848, 0.565, "intended credit", color="#047857", fontsize=8)
    label(ax, 0.848, 0.34, "blocked until opened", color="#B45309", fontsize=8)

    add_box(ax, (0.055, 0.14), 0.29, 0.17, "EXTERNAL ACTIVATION EVIDENCE\n\nSMBC credit advice / statement line /\navailable-balance confirmation\nmust exist per account", fc="#F0FDFA", ec="#0F766E", fontsize=9.2)
    add_box(ax, (0.39, 0.14), 0.25, 0.17, "IF ANY EVIDENCE IS MISSING\n\nFAIL CLOSED\nnot active / not spendable", fc="#FEF2F2", ec="#B91C1C", fontsize=10)
    arrow(ax, (0.77, 0.50), (0.60, 0.31), color="#B91C1C", lw=1.7, ls="dashed", connectionstyle="arc3,rad=0.25")
    arrow(ax, (0.91, 0.20), (0.60, 0.22), color="#B91C1C", lw=1.4, ls="dashed", connectionstyle="arc3,rad=-0.08")

    ax.text(0.025, 0.045, "Money-flow truth boundary: internal Node Desk or ledger records are not bank-core money. Funds become active only when SMBC-originated evidence proves posting and availability.", ha="left", va="center", fontsize=9.5, color="#7F1D1D")

    fig.savefig(path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def render_data_flow(path):
    fig, ax = plt.subplots(figsize=(16, 10))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("white")

    ax.text(0.5, 0.972, "Japan SMBC USD 300T — Data, Evidence and Connectivity Flow", ha="center", va="top", fontsize=20, fontweight="bold", color="#102A43")
    ax.text(0.5, 0.938, "Official evidence, technical onboarding and governed decision data — separate from money movement", ha="center", va="top", fontsize=11.5, color="#334E68")

    lane_colors = ["#F8FAFC", "#F8FAFC", "#F8FAFC"]
    for y, h, title in [
        (0.67, 0.22, "OFFICIAL / VERIFICATION DATA"),
        (0.38, 0.25, "TECHNICAL / BANK-ONBOARDING DATA"),
        (0.09, 0.25, "KORENET CONTROL / DECISION DATA"),
    ]:
        ax.add_patch(FancyBboxPatch((0.015, y), 0.97, h, boxstyle="round,pad=0.008,rounding_size=0.01", facecolor=lane_colors[0], edgecolor="#CBD5E1", linewidth=1.0))
        ax.text(0.03, y + h - 0.025, title, ha="left", va="top", fontsize=9, fontweight="bold", color="#475569")

    add_box(ax, (0.045, 0.74), 0.14, 0.095, "Owner instruction\n+ correction\n3 × USD 100T", fc="#FFF7ED", ec="#C2410C", fontsize=8.9)
    add_box(ax, (0.225, 0.74), 0.14, 0.095, "Imperial assistance\nrequest letter\nrouting evidence", fc="#FFF7ED", ec="#C2410C", fontsize=8.9)
    add_box(ax, (0.405, 0.74), 0.14, 0.095, "Ministry of Finance\nwritten support\n+ authenticity check", fc="#FFF1F2", ec="#BE123C", fontsize=8.8)
    add_box(ax, (0.585, 0.74), 0.14, 0.095, "Bank of Japan\nliaison / contact log\nofficial channel", fc="#FFF1F2", ec="#BE123C", fontsize=8.8)
    add_box(ax, (0.765, 0.74), 0.18, 0.095, "SMBC officer 1 + officer 2\nindependent confirmations\ntotal + per-account legs", fc="#FFF1F2", ec="#BE123C", fontsize=8.6)

    for x1, x2 in [(0.185, 0.225), (0.365, 0.405), (0.545, 0.585), (0.725, 0.765)]:
        arrow(ax, (x1, 0.787), (x2, 0.787), color="#C2410C", lw=1.7)

    add_box(ax, (0.045, 0.46), 0.14, 0.105, "SMBC implementation\ncontact assigned\nonboarding pack", fc="#EFF6FF", ec="#2563EB", fontsize=8.7)
    add_box(ax, (0.225, 0.46), 0.14, 0.105, "Kore Collective\naccount opening\nKYC / AML / UBO / mandates", fc="#EFF6FF", ec="#2563EB", fontsize=8.5)
    add_box(ax, (0.405, 0.46), 0.14, 0.105, "H2H or API\nsecurity profile\ncerts / keys / IP / scopes", fc="#EFF6FF", ec="#2563EB", fontsize=8.5)
    add_box(ax, (0.585, 0.46), 0.14, 0.105, "Sandbox / certification\ntest evidence\nmessage formats", fc="#EFF6FF", ec="#2563EB", fontsize=8.5)
    add_box(ax, (0.765, 0.46), 0.18, 0.105, "Production evidence interface\nbalance / statement / status /\ncredit advice data", fc="#ECFDF5", ec="#047857", fontsize=8.4)

    for x1, x2 in [(0.185, 0.225), (0.365, 0.405), (0.545, 0.585), (0.725, 0.765)]:
        arrow(ax, (x1, 0.512), (x2, 0.512), color="#2563EB", lw=1.7)

    add_box(ax, (0.045, 0.16), 0.14, 0.105, "Evidence archive\nhash / seal / provenance\nno silent execution", fc="#F5F3FF", ec="#6D28D9", fontsize=8.5)
    add_box(ax, (0.225, 0.16), 0.14, 0.105, "Correct allocation register\n+ parameter-bound runbooks\n3 × USD 100T", fc="#F5F3FF", ec="#6D28D9", fontsize=8.5)
    add_box(ax, (0.405, 0.16), 0.14, 0.105, "Approval envelope\nmaker/checker / RS256\nPNR / kill-switch", fc="#F5F3FF", ec="#6D28D9", fontsize=8.4)
    add_box(ax, (0.585, 0.16), 0.14, 0.105, "Release decision\nexact confirmation\noperator identity", fc="#F5F3FF", ec="#6D28D9", fontsize=8.5)
    add_box(ax, (0.765, 0.16), 0.18, 0.105, "Activation status\nonly after bank-core credit +\navailable-balance evidence", fc="#ECFDF5", ec="#047857", fontsize=8.5)

    for x1, x2 in [(0.185, 0.225), (0.365, 0.405), (0.545, 0.585), (0.725, 0.765)]:
        arrow(ax, (x1, 0.212), (x2, 0.212), color="#6D28D9", lw=1.7)

    arrow(ax, (0.855, 0.74), (0.115, 0.265), color="#6D28D9", lw=1.5, ls="dashed", connectionstyle="arc3,rad=0.2")
    arrow(ax, (0.855, 0.46), (0.115, 0.265), color="#047857", lw=1.5, ls="dashed", connectionstyle="arc3,rad=0.08")
    label(ax, 0.49, 0.69, "official confirmation data", color="#6D28D9", fontsize=8.3)
    label(ax, 0.49, 0.39, "bank-originated technical/account evidence", color="#047857", fontsize=8.3)

    add_box(ax, (0.32, 0.035), 0.36, 0.055, "FAIL-CLOSED RULE — incomplete, unverifiable or inconsistent evidence means no release and no active-balance representation", fc="#FEF2F2", ec="#B91C1C", fontsize=9.0)

    ax.text(0.025, 0.018, "Data-flow truth boundary: connectivity tests, internal approvals and internal ledger states are not bank settlement evidence. Only bank-originated final credit and availability data can activate an account leg.", ha="left", va="center", fontsize=9.2, color="#7F1D1D")

    fig.savefig(path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def para(text, style):
    return Paragraph(text, style)


def footer(canvas, doc):
    draw_gold_letterhead(
        canvas,
        doc,
        "KoreNet internal draft evidence artifact — no active balance claimed — 2026-12-18",
        serif_font=SERIF_FONT,
        sans_font=BASE_FONT,
        compact=True,
    )


def build_pdf():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        money_png = Path(td) / "money_flow.png"
        data_png = Path(td) / "data_flow.png"
        render_money_flow(money_png)
        render_data_flow(data_png)

        doc = SimpleDocTemplate(
            str(OUT),
            pagesize=landscape(A4),
            rightMargin=14 * mm,
            leftMargin=14 * mm,
            topMargin=33 * mm,
            bottomMargin=34 * mm,
            title="Japan SMBC USD 300T Money and Data Flows",
            author="KoreNet Platform Operations",
            subject="Money-flow and data-flow diagrams for exceptional Japan SMBC treasury package",
        )

        styles = getSampleStyleSheet()
        title = ParagraphStyle(
            "Title", parent=styles["Title"], fontName=BOLD_FONT, fontSize=22,
            leading=27, alignment=TA_CENTER, textColor=colors.HexColor("#102A43"), spaceAfter=10,
        )
        subtitle = ParagraphStyle(
            "Subtitle", parent=styles["Normal"], fontName=BASE_FONT, fontSize=11,
            leading=16, alignment=TA_CENTER, textColor=colors.HexColor("#475569"), spaceAfter=7,
        )
        h1 = ParagraphStyle(
            "H1", parent=styles["Heading1"], fontName=BOLD_FONT, fontSize=15,
            leading=19, textColor=colors.HexColor("#102A43"), spaceBefore=5, spaceAfter=7,
        )
        h2 = ParagraphStyle(
            "H2", parent=styles["Heading2"], fontName=BOLD_FONT, fontSize=11.5,
            leading=15, textColor=colors.HexColor("#334155"), spaceBefore=4, spaceAfter=4,
        )
        body = ParagraphStyle(
            "Body", parent=styles["BodyText"], fontName=BASE_FONT, fontSize=9.2,
            leading=13.2, alignment=TA_LEFT, textColor=colors.HexColor("#1E293B"), spaceAfter=5,
        )
        small = ParagraphStyle(
            "Small", parent=body, fontSize=8.2, leading=11.5, textColor=colors.HexColor("#475569"),
        )
        warning = ParagraphStyle(
            "Warning", parent=body, fontSize=9.5, leading=13.5,
            textColor=colors.HexColor("#991B1B"), backColor=colors.HexColor("#FEF2F2"),
            borderColor=colors.HexColor("#FCA5A5"), borderWidth=0.7, borderPadding=5,
        )

        story = []
        story.append(Spacer(1, 8 * mm))
        story.append(para("Japan SMBC USD 300T", title))
        story.append(para("Money-Flow and Data-Flow Diagram Pack", title))
        story.append(Spacer(1, 4 * mm))
        story.append(para("Date: 2026-12-18<br/>Status: Draft internal evidence artifact — not a bank confirmation, not a payment instruction, not proof of funds", subtitle))
        story.append(Spacer(1, 8 * mm))
        story.append(para(
            "<b>Truth boundary:</b> this pack shows intended money movement and required data/evidence flows only. "
            "Internal KoreNet or Node Desk records are not SMBC bank-core money. No allocation is active, spendable, "
            "or final unless SMBC-originated evidence proves posting, credit and available balance for that specific account.",
            warning,
        ))
        story.append(Spacer(1, 8 * mm))

        summary_data = [
            ["Leg", "Receiving account", "Intended amount", "Current status"],
            ["1", "Koichi Tsuda — SMBC branch 226, account 226-****7429", "USD 100T", "Bank verification required"],
            ["2", "Marine Foundation — SMBC Head Office branch 200, account ending 8061", "USD 100T", "Bank verification required"],
            ["3", "Kore Collective account to be opened at SMBC", "USD 100T", "Blocked until opened and verified"],
        ]
        tbl = Table(summary_data, colWidths=[18 * mm, 126 * mm, 35 * mm, 73 * mm])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E79")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), BOLD_FONT),
            ("FONTNAME", (0, 1), (-1, -1), BASE_FONT),
            ("FONTSIZE", (0, 0), (-1, -1), 8.3),
            ("LEADING", (0, 0), (-1, -1), 10.5),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(tbl)
        story.append(Spacer(1, 8 * mm))
        story.append(para(
            "Required exceptional-size verification: Bank of Japan liaison must contact two authorised SMBC officers; "
            "the Ministry of Finance written support letter must be independently verified; and SMBC must provide bank-originated "
            "account, acceptance, credit and available-balance evidence before activation.",
            body,
        ))
        story.append(PageBreak())

        story.append(Image(str(money_png), width=235 * mm, height=132 * mm))
        story.append(PageBreak())

        story.append(Image(str(data_png), width=211 * mm, height=132 * mm))
        story.append(PageBreak())

        story.append(para("3. Interpretation and control checkpoints", h1))
        checkpoints = [
            ("Money-flow checkpoint", "What it means", "Evidence required"),
            ("Internal allocation records", "Intent and internal accounting only", "Corrected/sealed 3 × USD 100T allocation register"),
            ("Governance gate", "KoreNet cannot silently execute", "RS256 approvals, maker/checker, PNR, exact operator confirmation"),
            ("Official verification gate", "Exceptional-size external validation", "MoF letter, BOJ contact log, two independent SMBC officer confirmations"),
            ("SMBC account opening", "Third leg cannot exist before account issuance", "Bank-issued account coordinates, ownership, mandate and USD capability"),
            ("H2H/API technical access", "Evidence and instruction transport only after approval", "Certificate/security setup, sandbox certification, production approval"),
            ("Bank-core posting", "Only meaningful value movement point", "SMBC acceptance and posting evidence"),
            ("Active balance", "Final spendable/available state", "Credit advice, statement line and available-balance confirmation per account"),
        ]
        rows = [[para(f"<b>{c}</b>", small) for c in checkpoints[0]]]
        for row in checkpoints[1:]:
            rows.append([para(row[0], small), para(row[1], small), para(row[2], small)])
        ct = Table(rows, colWidths=[55 * mm, 91 * mm, 111 * mm], repeatRows=1)
        ct.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E79")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(ct)
        story.append(Spacer(1, 6 * mm))

        story.append(para("Fail-closed conditions", h2))
        story.append(para(
            "The package remains not active / not spendable if official routing is unverifiable; the Ministry of Finance letter is absent; "
            "two authorised SMBC officer confirmations are missing; the Kore Collective account is not opened or verified; H2H/API access is not production-approved; "
            "the allocation/runbook scope is inconsistent; or bank-originated credit and available-balance evidence is absent.",
            body,
        ))
        story.append(para("Related artefacts", h2))
        story.append(para(
            "Main brief: docs/reports/japan-smbc-300t-active-balance-process-2026-12-18.md<br/>"
            "Imperial/H2H/API flow: docs/reports/japan-smbc-300t-imperial-assistance-h2h-api-flow-2026-12-18.md<br/>"
            "Draft imperial-assistance letter: docs/correspondence/2026-12-18-imperial-assistance-smbc-h2h-api-request.md",
            body,
        ))

        doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return OUT


if __name__ == "__main__":
    print(build_pdf())
