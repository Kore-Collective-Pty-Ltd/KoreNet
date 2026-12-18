from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)

OUT_DIR = Path(__file__).resolve().parent

COMPANY_NAME = "ENLOPROX (PTY) LTD"
REG_NO = "2011 / 010916 / 07"
TAX_NO = "9051158237"
ADDRESS_LINES = [
    "NO 5 CHIOS CLOSE",
    "CALYPSO BEACH",
    "LANGEBAAN",
    "WESTERN CAPE",
    "7357",
]
DIRECTORS = [
    "Faldielha Essa (Director)",
    "Barend Petrus Coetzee (Director)",
    "Bridgette Dolores Koeberg (Director)",
]
AUTH_SIGNATORY = "Barend Petrus Coetzee"
AMOUNT = "R29,900,000.00"
PURPOSE = "Fuel Investment"
REFERENCE = "TEST / FUEL INVESTMENT"

# Payslip template palette/style (from payroll payslip HTML template)
COLOR_TEXT = colors.HexColor("#1E293B")
COLOR_MUTED = colors.HexColor("#64748B")
COLOR_SECTION = colors.HexColor("#1A56A0")
COLOR_TH_BG = colors.HexColor("#F1F5F9")
COLOR_BORDER = colors.HexColor("#E2E8F0")
COLOR_ROW_SOFT = colors.HexColor("#F8FAFC")
COLOR_ROW_ACCENT = colors.HexColor("#EFF6FF")


def styles():
    s = getSampleStyleSheet()
    s.add(ParagraphStyle(name="TitleMain", parent=s["Title"], fontName="Helvetica-Bold", fontSize=15.5, textColor=COLOR_TEXT, leading=19, spaceAfter=8))
    s.add(ParagraphStyle(name="Heading", parent=s["Heading2"], fontName="Helvetica-Bold", fontSize=8.5, leading=11, textColor=COLOR_SECTION, spaceBefore=7, spaceAfter=2, uppercase=True))
    s.add(ParagraphStyle(name="Body", parent=s["BodyText"], fontName="Helvetica", fontSize=10, textColor=COLOR_TEXT, leading=14))
    s.add(ParagraphStyle(name="BodyBold", parent=s["Body"], fontName="Helvetica-Bold"))
    s.add(ParagraphStyle(name="Small", parent=s["Body"], fontSize=8.5, textColor=COLOR_MUTED, leading=12))
    s.add(ParagraphStyle(name="Footer", parent=s["Small"], fontSize=8, textColor=colors.HexColor("#94A3B8"), leading=10))
    return s


def section_title(text: str, st):
    line = f"<font color='#1A56A0'><b>{text.upper()}</b></font>"
    underline = "<font color='#1A56A0'>_______________________________________________</font>"
    return [Paragraph(line, st["Heading"]), Paragraph(underline, st["Small"]), Spacer(1, 1)]


def two_col_table(data, col_widths):
    table = Table(data, colWidths=col_widths)
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("BACKGROUND", (0, 0), (0, -1), COLOR_TH_BG),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("TEXTCOLOR", (0, 0), (-1, -1), COLOR_TEXT),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def header_block(st):
    return [
        Paragraph(COMPANY_NAME, st["BodyBold"]),
        Paragraph(f"Registration Number: {REG_NO}", st["Body"]),
        Paragraph(f"Tax Number: {TAX_NO}", st["Body"]),
        Paragraph("<br/>".join(ADDRESS_LINES), st["Body"]),
        Spacer(1, 8),
    ]


def signature_table(signatories):
    data = [["Name", "Signature", "Date"]]
    for sig in signatories:
        data.append([sig, "_____________________________", "________________"])

    table = Table(data, colWidths=[70 * mm, 80 * mm, 35 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F2F2F2")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#475569")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("GRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("ALIGN", (1, 1), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return table


def build_full_pack(pdf_path: Path):
    st = styles()
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm)
    story = []

    story.append(Paragraph("Controlled Test Transaction Document Pack for First National Bank (FNB)", st["TitleMain"]))
    story.extend(header_block(st))

    # 1. Cover Letter
    story.extend(section_title("1. Cover Letter", st))
    story.append(Paragraph("To: FNB Corporate and Business Banking, First National Bank, South Africa", st["Body"]))
    story.append(Paragraph("Subject: Request to Facilitate Controlled Test Transaction – R29,900,000.00", st["BodyBold"]))
    story.append(Spacer(1, 4))
    story.append(Paragraph(
        f"{COMPANY_NAME} hereby formally requests that First National Bank facilitate a controlled one-time test transaction in the amount of <b>{AMOUNT}</b> for the stated purpose of <b>{PURPOSE}</b>.",
        st["Body"],
    ))
    story.append(Paragraph(
        "This instruction is strictly limited to one execution only. No rollover, extension, repeat execution, or deferred continuation is permitted under this instruction.",
        st["Body"],
    ))
    story.append(Paragraph(
        "The Company requires confirmation that, upon execution and posting, the funds are fully usable, with no administrative hold, technical restriction, compliance freeze, or operational limitation preventing immediate lawful use.",
        st["Body"],
    ))
    story.append(Paragraph("The Company requests written confirmation from FNB confirming:", st["Body"]))
    for line in [
        "1) payment execution was successful;",
        "2) credit posting completed correctly;",
        "3) funds are immediately available for use; and",
        "4) no restrictions, holds, or internal blocks apply.",
    ]:
        story.append(Paragraph(line, st["Small"]))

    story.append(Spacer(1, 8))
    story.append(Paragraph("Yours faithfully," , st["Body"]))
    story.append(Paragraph(f"For and on behalf of {COMPANY_NAME}", st["Body"]))
    story.append(Paragraph(f"Authorised Signatory: {AUTH_SIGNATORY}", st["BodyBold"]))

    # 2. Company Disclosure Summary
    story.extend(section_title("2. Company Disclosure Summary", st))
    disclosure_data = [
        ["Company Name", COMPANY_NAME],
        ["Entity Type", "Private Company (Pty) Ltd"],
        ["Registration Number", REG_NO],
        ["Tax Number", TAX_NO],
        ["Registered Address", "<br/>".join(ADDRESS_LINES)],
        ["Compliance Position", "Instruction issued under formal corporate authority for a legitimate controlled transaction integrity test related to Fuel Investment."],
    ]
    table = two_col_table(disclosure_data, [55 * mm, 115 * mm])
    story.append(table)

    # 3. Directors and Authority Declaration
    story.extend(section_title("3. Directors and Authority Declaration", st))
    for d in DIRECTORS:
        story.append(Paragraph(f"• {d}", st["Body"]))
    story.append(Paragraph(
        f"It is declared and confirmed that <b>{AUTH_SIGNATORY}</b> is duly authorised to sign, submit, and execute all documentation and banking instructions related to the controlled test transaction, including engagement with FNB Corporate/Business Banking.",
        st["Body"],
    ))

    story.append(PageBreak())

    # 4. Pre-filled Board Resolution
    story.extend(section_title("4. Pre-Filled Board Resolution", st))
    story.append(Paragraph(f"<b>{COMPANY_NAME}</b>", st["BodyBold"]))
    story.append(Paragraph(f"Registration Number: {REG_NO}", st["Body"]))
    story.append(Paragraph("Written Board Resolution – Controlled Test Transaction Authorization", st["BodyBold"]))

    for para in [
        "At a duly constituted meeting/written round-robin resolution of the Board of Directors of ENLOPROX (PTY) LTD, it was resolved as follows:",
        "WHEREAS the Company has determined the need to conduct a controlled one-time test transaction for operational validation purposes;",
        f"WHEREAS the approved test amount is {AMOUNT};",
        f"WHEREAS the transaction purpose is {PURPOSE};",
        "WHEREAS the Board requires confirmation of execution, posting, and immediate practical usability of credited funds; and",
        "WHEREAS no rollover, extension, repeat execution, or deferred reprocessing is permitted under this authorization.",
        "NOW THEREFORE IT IS RESOLVED THAT:",
        f"1) The Company approves a one-time controlled test transaction in the amount of {AMOUNT} for {PURPOSE}.",
        f"2) {AUTH_SIGNATORY} is expressly authorised to initiate, approve, and confirm the transaction and engage with FNB on all related operational matters.",
        "3) FNB must provide written confirmation of payment execution, credit posting, immediate usability, and absence of holds/restrictions.",
        "4) This authorization is transaction-specific and applies only to this one-time controlled test transaction.",
        "Date: ______________________",
    ]:
        story.append(Paragraph(para, st["Body"]))

    story.append(Spacer(1, 8))
    story.append(signature_table([
        "Faldielha Essa",
        "Barend Petrus Coetzee",
        "Bridgette Dolores Koeberg",
    ]))

    # 5. Transaction Instruction Sheet
    story.extend(section_title("5. Transaction Instruction Sheet", st))
    tx_data = [
        ["Transaction Type", "Controlled Test Transaction"],
        ["Amount", AMOUNT],
        ["Purpose", PURPOSE],
        ["Reference", REFERENCE],
        ["Nature", "One-time transaction only"],
        ["Rollover/Extension", "Not permitted"],
    ]
    tx_table = two_col_table(tx_data, [55 * mm, 115 * mm])
    story.append(tx_table)
    story.append(Paragraph(
        "FNB is instructed to process this transaction and provide formal written confirmation that settlement has occurred and that credited funds are immediately and fully usable without hold, restriction, or operational limitation.",
        st["Body"],
    ))

    # 6. Compliance and Risk Statement
    story.extend(section_title("6. Compliance and Risk Statement", st))
    story.append(Paragraph(
        "This transaction is a controlled validation instruction intended to verify payment integrity end-to-end, including execution accuracy, settlement reliability, and immediate post-credit usability.",
        st["Body"],
    ))
    story.append(Paragraph(
        "The Company expressly seeks to avoid a paid-but-inoperable outcome. Completion is recognized only when payment execution, credit posting, and immediate usability are all confirmed.",
        st["Body"],
    ))

    # 7. FNB Confirmation Requirements
    story.extend(section_title("7. FNB Confirmation Requirements", st))
    for req in [
        "• Funds are credited.",
        "• Funds are available.",
        "• No restrictions or holds exist.",
        "• Transaction is fully complete operationally.",
    ]:
        story.append(Paragraph(req, st["Body"]))

    # 8. Document Checklist
    story.extend(section_title("8. Document Checklist", st))
    for item in [
        "• CIPC Disclosure Certificate",
        "• Certified IDs",
        "• Proof of address",
        "• Bank confirmation letter / statement",
        "• Signed board resolution",
    ]:
        story.append(Paragraph(item, st["Body"]))

    story.append(Spacer(1, 8))
    story.append(Paragraph("Kore Collective · KoreNet Sovereign Payroll-style template formatting applied for document consistency.", st["Footer"]))

    doc.build(story)


def build_cover_letter(pdf_path: Path):
    st = styles()
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, leftMargin=22 * mm, rightMargin=22 * mm, topMargin=20 * mm, bottomMargin=20 * mm)
    story = []
    story.extend(header_block(st))
    story.extend(section_title("Cover Letter", st))
    story.append(Paragraph("FNB Corporate and Business Banking", st["Body"]))
    story.append(Paragraph("First National Bank, South Africa", st["Body"]))
    story.append(Spacer(1, 10))
    story.append(Paragraph("Subject: Request to Facilitate Controlled Test Transaction – R29,900,000.00", st["BodyBold"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        f"{COMPANY_NAME} formally requests facilitation of a controlled one-time test transaction in the amount of <b>{AMOUNT}</b> for the purpose of <b>{PURPOSE}</b>.",
        st["Body"],
    ))
    story.append(Paragraph(
        "The transaction is one-time only. No rollover or extension is permitted.",
        st["Body"],
    ))
    story.append(Paragraph(
        "Funds must be confirmed as fully usable upon settlement, without hold, restriction, block, or delay.",
        st["Body"],
    ))
    story.append(Paragraph("Written bank confirmation is required for execution, posting, availability, and unrestricted operational completion.", st["Body"]))
    story.append(Spacer(1, 18))
    story.append(Paragraph("Yours faithfully,", st["Body"]))
    story.append(Paragraph(f"For and on behalf of {COMPANY_NAME}", st["Body"]))
    story.append(Paragraph(f"Authorised Signatory: {AUTH_SIGNATORY}", st["BodyBold"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph("Kore Collective · KoreNet Sovereign Payroll-style template formatting applied.", st["Footer"]))
    doc.build(story)


def build_board_resolution(pdf_path: Path):
    st = styles()
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm)
    story = []

    story.append(Paragraph("Board Resolution – Controlled Test Transaction Authorization", st["TitleMain"]))
    story.extend(section_title("Board Resolution", st))
    story.append(Paragraph(f"<b>{COMPANY_NAME}</b>", st["BodyBold"]))
    story.append(Paragraph(f"Registration Number: {REG_NO}", st["Body"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        f"RESOLVED that {COMPANY_NAME} approves a one-time controlled test transaction in the amount of <b>{AMOUNT}</b> for <b>{PURPOSE}</b>, with no rollover or extension permitted.",
        st["Body"],
    ))
    story.append(Paragraph(
        f"RESOLVED FURTHER that <b>{AUTH_SIGNATORY}</b> is duly authorised to initiate and approve the transaction, and to engage with FNB Corporate/Business Banking on behalf of the Company.",
        st["Body"],
    ))
    story.append(Paragraph(
        "RESOLVED FURTHER that written bank confirmation is required for payment execution, credit posting, immediate usability, and confirmation that no restrictions or holds apply.",
        st["Body"],
    ))
    story.append(Spacer(1, 10))
    story.append(Paragraph("Date: ______________________", st["Body"]))
    story.append(Spacer(1, 10))
    story.append(signature_table([
        "Faldielha Essa",
        "Barend Petrus Coetzee",
        "Bridgette Dolores Koeberg",
    ]))

    story.append(Spacer(1, 8))
    story.append(Paragraph("Kore Collective · KoreNet Sovereign Payroll-style template formatting applied.", st["Footer"]))

    doc.build(story)


def main():
    full_pack = OUT_DIR / "ENLOPROX_FNB_Controlled_Test_Transaction_Document_Pack.pdf"
    cover = OUT_DIR / "ENLOPROX_FNB_Cover_Letter.pdf"
    resolution = OUT_DIR / "ENLOPROX_Board_Resolution_Controlled_Test_Transaction.pdf"

    build_full_pack(full_pack)
    build_cover_letter(cover)
    build_board_resolution(resolution)

    print("Created PDFs:")
    print(full_pack)
    print(cover)
    print(resolution)


if __name__ == "__main__":
    main()
