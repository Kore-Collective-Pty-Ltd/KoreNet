from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[2]
OUT = (
    ROOT
    / "docs/partners/peoples-bank-china/USETTL_ACTIVATION_ADMIN_UPDATE_PBOC_2026-12-25.pdf"
)

pdfmetrics.registerFont(TTFont("Arial", "C:/Windows/Fonts/arial.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Bold", "C:/Windows/Fonts/arialbd.ttf"))

navy = colors.HexColor("#0d1b3e")
gold = colors.HexColor("#b08d3c")
grey = colors.HexColor("#5a5a5a")
light = colors.HexColor("#f2f4f8")
line = colors.HexColor("#d8dce6")

styles = getSampleStyleSheet()
styles.add(
    ParagraphStyle(
        name="KoraTitle",
        fontName="Arial-Bold",
        fontSize=15,
        leading=19,
        textColor=navy,
        spaceAfter=7,
    )
)
styles.add(
    ParagraphStyle(
        name="KoraH",
        fontName="Arial-Bold",
        fontSize=11,
        leading=14,
        textColor=navy,
        spaceBefore=7,
        spaceAfter=4,
    )
)
styles.add(
    ParagraphStyle(
        name="KoraBody",
        fontName="Arial",
        fontSize=9.2,
        leading=12.4,
        textColor=colors.HexColor("#202020"),
        spaceAfter=5,
    )
)
styles.add(
    ParagraphStyle(
        name="KoraSmall", fontName="Arial", fontSize=8, leading=10, textColor=grey
    )
)
styles.add(
    ParagraphStyle(
        name="KoraCenter",
        fontName="Arial-Bold",
        fontSize=10,
        leading=13,
        alignment=TA_CENTER,
        textColor=navy,
    )
)


def header_footer(canvas, doc):
    canvas.saveState()
    width, height = A4
    canvas.setFillColor(navy)
    canvas.rect(0, height - 20 * mm, width, 20 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Arial-Bold", 13)
    canvas.drawString(12 * mm, height - 10 * mm, "KORENATION")
    canvas.setFont("Arial", 7.5)
    canvas.setFillColor(colors.HexColor("#c8cddc"))
    canvas.drawString(
        12 * mm,
        height - 15 * mm,
        "Kore Collective (Pty) Ltd  |  Universal Settlement (USETTL)  |  KoreNet Sovereign Rail",
    )
    canvas.setFillColor(grey)
    canvas.setFont("Arial", 7)
    canvas.drawCentredString(
        width / 2,
        10 * mm,
        "Kore Collective (Pty) Ltd - South Africa - KoreNet Sovereign Treasury - CONFIDENTIAL",
    )
    canvas.drawCentredString(
        width / 2, 6 * mm, f"Ref: USETTL-PBOC-ADMIN-UPDATE-20261225   p{doc.page}"
    )
    canvas.restoreState()


def paragraph(text, style="KoraBody"):
    return Paragraph(text, styles[style])


def heading(text):
    return Paragraph(escape(text), styles["KoraH"])


def cell(text, bold=False):
    if bold:
        text = f"<b>{escape(text)}</b>"
    else:
        text = escape(text)
    return Paragraph(text, styles["KoraSmall"])


def styled_table(rows, widths, header=False):
    table = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    commands = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, line),
        ("BOX", (0, 0), (-1, -1), 0.4, line),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    if header:
        commands.append(("BACKGROUND", (0, 0), (-1, 0), light))
    table.setStyle(TableStyle(commands))
    return table


def build():
    doc = SimpleDocTemplate(
        str(OUT),
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=27 * mm,
        bottomMargin=18 * mm,
    )
    story = [
        Paragraph(
            "USETTL Activation Administrative Update<br/>People's Bank of China",
            styles["KoraTitle"],
        ),
        paragraph(
            "<b>OWNER-APPROVED UPDATE - SUPERSEDES TRANSMISSION-STATUS LEGEND ONLY</b>",
            "KoraCenter",
        ),
        Spacer(1, 3 * mm),
    ]

    meta = [
        ("Prepared by", "Kore Collective (Pty) Ltd - Registration 2020/118214/07"),
        ("Contact", "bryan@korecollective.co.za | +27 73 855 5959"),
        ("Date", "25 December 2026"),
        (
            "Recipient",
            "People's Bank of China, No. 32 Chengfang Street, Xicheng District, Beijing 100800, People's Republic of China",
        ),
        ("SWIFT/BIC", "PBOCCNBJ"),
        ("Attention", "The Governor"),
        (
            "Cc",
            "International Department / Payment Systems / Financial Institutions / Treasury Operations",
        ),
    ]
    meta_rows = [[cell(key, bold=True), cell(value)] for key, value in meta]
    story.append(styled_table(meta_rows, [34 * mm, 132 * mm]))
    story.append(Spacer(1, 4 * mm))

    story.append(
        heading(
            "Re: Administrative clarification to the USETTL Activation and CNY Nostro Request dated 23 December 2026"
        )
    )
    story.append(
        paragraph(
            "Kore Collective (Pty) Ltd (<b>KCPL</b>) refers to its letter titled "
            '<b>"USETTL Activation and CNY Nostro Request - People\'s Bank of China"</b> dated 23 December 2026 '
            "(the <b>Activation Request</b>), concerning USETTL pairing <b>BAP-PBOCCNBJ-KORE-TREASURY-CN-001</b> "
            "and the proposed CNY nostro/vostro arrangement."
        )
    )

    sections = [
        (
            "1. Transmission-status clarification",
            [
                'The Activation Request was initially prepared with the internal legend <b>"DRAFT - FOR OWNER REVIEW. NOT SENT."</b> '
                "KCPL records that the Activation Request pack has subsequently been provided for the People's Bank of China's review. "
                "That draft/not-sent legend is therefore superseded as a transmission-status label.",
                "This clarification is administrative only. It does not retroactively alter the copy first prepared, and it does not amend the substance of the Activation Request.",
            ],
        ),
        (
            "2. No substantive amendment",
            [
                "No identifier, requested evidence, declared amount, account reference, pairing reference, legal qualification, compliance qualification or authorization limitation in the Activation Request is amended by this update.",
                "In particular, the Activation Request remains an onboarding and evidence request only. It is not a payment instruction, settlement instruction, guarantee issuance, funds-release request or representation that the People's Bank of China has agreed to participate.",
            ],
        ),
        (
            "3. Activation remains evidence-gated",
            [
                "The base pairing manifest and activation addendum for <b>BAP-PBOCCNBJ-KORE-TREASURY-CN-001</b> remain subject to authorized bank signature and completion of the evidence items requested in the Activation Request. Activation remains subject to executed legal documentation, PBoC approval, KCPL governance controls, technical certification and separate explicit authorization.",
                "No statement in this administrative update is a representation of bank agreement, bank-side account issuance, settlement finality, guarantee effectiveness or availability of funds.",
            ],
        ),
    ]
    for title, paragraphs in sections:
        story.append(heading(title))
        for text in paragraphs:
            story.append(paragraph(text))

    story.append(heading("4. Artifact integrity references"))
    story.append(
        paragraph(
            "For document-control purposes, KCPL records the following SHA-256 integrity references for the artifact set:"
        )
    )
    artifact_rows = [
        (
            "USETTL_ACTIVATION_LETTER_PBOC_2026-12-23.pdf",
            "4d1b09e9a8858386a93acb304440b95dbcdba6013a850749e678097fa20f2e36",
        ),
        (
            "USETTL_ACTIVATION_LETTER_PBOC_2026-12-23.docx",
            "a9d371e6dd6783e267024331793700e30bd42e4ac00bf858809467311c32fa7f",
        ),
        (
            "peoples-bank-china.json base pairing manifest",
            "0d69d9ea4ca66545e49fc0fe01ae22e53fa47673a97886ba6d97884ba8e380a4",
        ),
        (
            "peoples-bank-china.activation-addendum.json",
            "7e45b4ecb81d333d028527e7c0fae650a9753b72799142239266cc5f09a92a5a",
        ),
        (
            "peoples-bank-china-cny-seed-pair-declaration.yaml",
            "f00b45362b6e3f2eb7cb69268e4c6860f69ffd49481b5b240de542118eaec8be",
        ),
    ]
    table_rows = [[cell("Artifact", bold=True), cell("SHA-256", bold=True)]]
    for artifact, digest in artifact_rows:
        table_rows.append(
            [
                cell(artifact),
                Paragraph(f'<font size="6.8">{digest}</font>', styles["KoraSmall"]),
            ]
        )
    story.append(styled_table(table_rows, [76 * mm, 90 * mm], header=True))
    story.append(Spacer(1, 3 * mm))

    story.append(heading("5. Requested treatment"))
    story.append(
        paragraph(
            "KCPL respectfully requests that this administrative update be read together with the Activation Request and retained with the same document-control file. "
            "If the Activation Request reached the wrong desk, KCPL remains grateful for redirection to the appropriate department or officer."
        )
    )
    story.append(Spacer(1, 4 * mm))
    story.append(paragraph("Yours faithfully,"))
    story.append(paragraph("For and on behalf of <b>Kore Collective (Pty) Ltd</b>:"))
    signature_rows = [
        [
            cell("Signatory", bold=True),
            cell("Capacity", bold=True),
            cell("Signature", bold=True),
            cell("Date", bold=True),
        ],
        [
            cell("Bryan Wayne Maiden"),
            cell("CEO - Kore Collective (Pty) Ltd"),
            cell("_________________________"),
            cell("_____________"),
        ],
    ]
    story.append(
        styled_table(signature_rows, [38 * mm, 52 * mm, 50 * mm, 26 * mm], header=True)
    )
    story.append(Spacer(1, 4 * mm))
    story.append(
        paragraph(
            "<b>Document reference:</b> USETTL-PBOC-ADMIN-UPDATE-20261225<br/>"
            "<b>Document status:</b> owner-approved administrative update for transmission; not a payment or settlement instruction.",
            "KoraSmall",
        )
    )
    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    print(OUT)


if __name__ == "__main__":
    build()
