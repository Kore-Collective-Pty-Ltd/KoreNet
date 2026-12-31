from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage

from kore_gold_letterhead import draw_gold_letterhead

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "correspondence" / "2026-12-18-emperor-imperial-assistance-signed.pdf"

FONT = "Helvetica"
BOLD = "Helvetica-Bold"
SERIF = "Times-Roman"
SERIF_BOLD = "Times-Bold"
for name, candidate in [
    ("DejaVuSerif", r"C:\Windows\Fonts\DejaVuSerif.ttf"),
    ("DejaVuSerif-Bold", r"C:\Windows\Fonts\DejaVuSerif-Bold.ttf"),
    ("DejaVuSans", r"C:\Windows\Fonts\DejaVuSans.ttf"),
    ("DejaVuSans-Bold", r"C:\Windows\Fonts\DejaVuSans-Bold.ttf"),
]:
    p = Path(candidate)
    if p.exists():
        pdfmetrics.registerFont(TTFont(name, str(p)))
if "DejaVuSerif" in pdfmetrics.getRegisteredFontNames():
    SERIF = "DejaVuSerif"
    SERIF_BOLD = "DejaVuSerif-Bold"
if "DejaVuSans" in pdfmetrics.getRegisteredFontNames():
    FONT = "DejaVuSans"
    BOLD = "DejaVuSans-Bold"


def footer(canvas, doc):
    draw_gold_letterhead(
        canvas,
        doc,
        "Document control: signature image applied 2026-12-18 — not yet externally transmitted",
        serif_font=SERIF,
        sans_font=FONT,
        compact=False,
    )


def build():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(OUT),
        pagesize=A4,
        leftMargin=21 * mm,
        rightMargin=21 * mm,
        topMargin=47 * mm,
        bottomMargin=33 * mm,
        title="Letter to His Majesty the Emperor of Japan — Imperial Assistance Request",
        author="Bryan Wayne Maiden — Kore Collective Pty Ltd",
        subject="Request for official assistance with BOJ/SMBC confirmation, Ministry of Finance approval, and API/H2H technical enablement",
    )
    styles = getSampleStyleSheet()
    sender = ParagraphStyle(
        "sender", parent=styles["Normal"], fontName=FONT, fontSize=8.6,
        leading=11.5, alignment=TA_LEFT, textColor=colors.HexColor("#334155"),
    )
    recipient = ParagraphStyle(
        "recipient", parent=styles["Normal"], fontName=SERIF, fontSize=10.2,
        leading=14.2, alignment=TA_LEFT, textColor=colors.HexColor("#111827"),
    )
    subject = ParagraphStyle(
        "subject", parent=styles["Normal"], fontName=SERIF_BOLD, fontSize=10.3,
        leading=14, alignment=TA_LEFT, textColor=colors.HexColor("#111827"), spaceBefore=5, spaceAfter=7,
    )
    body = ParagraphStyle(
        "body", parent=styles["BodyText"], fontName=SERIF, fontSize=9.8,
        leading=13.8, alignment=TA_LEFT, textColor=colors.HexColor("#111827"), spaceAfter=5.2,
    )
    bullet = ParagraphStyle(
        "bullet", parent=body, leftIndent=7 * mm, firstLineIndent=-4 * mm, spaceAfter=5,
    )
    sig = ParagraphStyle(
        "sig", parent=body, fontName=SERIF_BOLD, fontSize=11.2, leading=15,
        spaceBefore=5, spaceAfter=1,
    )
    small = ParagraphStyle(
        "small", parent=sender, fontSize=7.6, leading=9.5, textColor=colors.HexColor("#64748B"),
    )
    letterhead = ParagraphStyle(
        "letterhead", parent=styles["Normal"], fontName=BOLD, fontSize=12.5,
        leading=15, alignment=TA_RIGHT, textColor=colors.HexColor("#1F4E79"),
    )

    story = []
    story.append(Spacer(1, 1 * mm))

    sender_table = Table(
        [[Paragraph("Bryan Wayne Maiden<br/>Kore Collective Pty Ltd<br/>KoreNet Platform Operations<br/>Email: bryan@korenet.cloud<br/>Tel: +27 73 855 5959", sender),
          Paragraph("18 December 2026", ParagraphStyle("date", parent=sender, alignment=TA_RIGHT))]],
        colWidths=[115 * mm, 45 * mm],
    )
    sender_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(sender_table)
    story.append(Spacer(1, 8 * mm))

    story.append(Paragraph("His Majesty the Emperor of Japan<br/>c/o Imperial Household Agency<br/>Tokyo, Japan", recipient))
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph("Request for gracious assistance with official confirmation and technical enablement for an exceptional Japan treasury settlement matter", subject))

    paragraphs = [
        "<b>Your Majesty,</b>",
        "I write to Your Majesty with deep respect and humility to request gracious assistance, within the proper constitutional and administrative channels of Japan, in resolving the final external confirmations and technical arrangements required for an exceptional treasury settlement matter involving Sumitomo Mitsui Banking Corporation (“SMBC”), the Bank of Japan, and the Ministry of Finance.",
        "I represent Kore Collective Pty Ltd, a South African incorporated company operating the KoreNet treasury and settlement-orchestration platform. Our internal records concern an exceptional Japan treasury package of <b>USD 300,000,000,000,000</b>, intended to be distributed as three separate allocations of <b>USD 100,000,000,000,000</b> each:",
    ]
    for p in paragraphs:
        story.append(Paragraph(p, body))

    alloc = Table([
        ["1", "Koichi Tsuda — SMBC branch 226, account 226-****7429", "USD 100 trillion"],
        ["2", "Marine Foundation — SMBC Head Office branch 200, account ending 8061", "USD 100 trillion"],
        ["3", "Kore Collective account to be opened and bank-verified at SMBC", "USD 100 trillion"],
    ], colWidths=[8 * mm, 116 * mm, 34 * mm])
    alloc.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), FONT),
        ("FONTSIZE", (0, 0), (-1, -1), 8.4),
        ("LEADING", (0, 0), (-1, -1), 10.5),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(alloc)
    story.append(Spacer(1, 4 * mm))

    more = [
        "I expressly acknowledge that internal records are not bank confirmation and that no balance may be treated as active, spendable, or final unless confirmed through authorised bank-originated evidence.",
        "Due to the exceptional size and sensitivity of the transaction, our system processes cannot properly conclude unless several external matters are satisfied through the correct Japanese official and banking channels. I therefore humbly request Your Majesty’s gracious assistance in causing this matter to be referred, through appropriate channels, so that the following may occur expeditiously:",
    ]
    for p in more:
        story.append(Paragraph(p, body))

    bullets = [
        "<b>1. Bank of Japan notification to SMBC officers.</b> We respectfully request that the Bank of Japan contact the relevant authorised SMBC bank officers, including the two officers required by our verification process, to notify them of the transaction and request their confirmation of the total package and the three intended account-level allocations.",
        "<b>2. Written approval or support from the Minister of Finance.</b> We respectfully request a written letter from the Minister of Finance approving or supporting the transaction and its official processing, in a form that can be independently verified through an official channel.",
        "<b>3. Technical introduction for API or host-to-host configuration.</b> We respectfully request introduction to an appropriate technical implementation person or team at SMBC, or through the relevant official channel, who can assist us with the secure configuration of either API connectivity or host-to-host connectivity. This technical assistance is needed so that account evidence, confirmations, status information, and final bank-originated credit evidence can be exchanged securely and without unnecessary delay.",
    ]
    for b in bullets:
        story.append(Paragraph(b, bullet))

    closing = [
        "We do not seek any bypass of law, regulation, banking controls, compliance review, sanctions screening, source-of-funds verification, or SMBC’s internal approval requirements. We seek only the correct official support, verified communication, and technical cooperation required to complete the process properly.",
        "I am prepared to provide any corporate records, identity documents, beneficial-ownership evidence, mandates, compliance records, technical specifications, security materials, source-of-funds evidence, or further written explanation required by the Ministry of Finance, the Bank of Japan, or SMBC.",
        "I am also happy to fly to Japan immediately, at short notice, to assist personally in resolving any outstanding matter, meeting the relevant officials or bank representatives, completing documentation, and supporting the technical work required to conclude this matter expeditiously and transparently.",
        "Your Majesty, I make this request with sincere respect and with the hope that, through the proper institutions of Japan, this exceptional matter may be brought to a secure, lawful, and properly evidenced conclusion.",
        "With deepest respect,",
    ]
    for p in closing:
        story.append(Paragraph(p, body))

    story.append(Spacer(1, 5 * mm))
    signature_path = ROOT / "assets" / "signatures" / "bryan_wayne_maiden_signature_owner_supplied_cropped.png"
    if signature_path.exists():
        story.append(RLImage(str(signature_path), width=42 * mm, height=17.5 * mm))
    else:
        story.append(Paragraph("/s/ Bryan Wayne Maiden", sig))
    story.append(Spacer(1, 1 * mm))
    story.append(Paragraph("Bryan Wayne Maiden<br/>For and on behalf of <b>Kore Collective Pty Ltd</b><br/>KoreNet Platform Operations<br/>Email: bryan@korenet.cloud<br/>Tel: +27 73 855 5959", body))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("Signature image applied at owner instruction on 2026-12-18. This document has not yet been externally transmitted.", small))

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return OUT


if __name__ == "__main__":
    print(build())
