#!/usr/bin/env python3
"""
Generate two Kore Collective appointment letters on the official GOLD letterhead
(assets/branding/KoreCollective_Letterhead_v2.dotx), for the Eswatini scoping
engagement:

  1. SbukoAcres Creative Agency (Pty) Ltd  - appointed as service provider
  2. Mr. Mangaliso N. Dlamini            - appointed as independent consultant

Services: Scoping Meeting | Introduction to Eswatini | Research & Recommendations
Issued by: Bryan Maiden, Director - Kore Collective (Pty) Ltd
Output:    docs/correspondence/*.docx
"""

import os
import shutil
import zipfile

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

ROOT = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DOTX = os.path.join(ROOT, "assets", "branding", "KoreCollective_Letterhead_v2.dotx")
SIGNATURE_IMG = os.path.join(ROOT, "assets", "signatures", "bw_maiden_signature.png")
STAMP_IMG = os.path.join(ROOT, "assets", "branding", "kore_collective_stamp.png")
OUT_DIR = os.path.join(ROOT, "docs", "correspondence")

LETTER_DATE = "4 October 2026"
NAVY = RGBColor(0x05, 0x0E, 0x20)
GOLD = RGBColor(0xB2, 0x8B, 0x43)

ESWATINI_ADDRESS = [
    "15 Siphefu Road",
    "Serendipity Lifestyle Complex",
    "Mbabane",
    "Kingdom of Eswatini",
]


def dotx_to_docx(dotx_path):
    """Repack a .dotx as a .docx python-docx can open (patch main content type)."""
    import tempfile

    fd, tmp = tempfile.mkstemp(suffix=".docx")
    os.close(fd)
    with zipfile.ZipFile(dotx_path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.namelist():
            data = zin.read(item)
            if item == "[Content_Types].xml":
                data = data.replace(
                    b"wordprocessingml.template.main+xml",
                    b"wordprocessingml.document.main+xml",
                )
            zout.writestr(item, data)
    return tmp


def para(doc, text="", bold=False, align=None, size=10.5, color=None,
         space_before=0, space_after=6, caps=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
    if align is not None:
        pf.alignment = align
    if text:
        r = p.add_run(text.upper() if caps else text)
        r.bold = bold
        r.font.size = Pt(size)
        r.font.name = "Calibri"
        if color is not None:
            r.font.color.rgb = color
    return p


def clause_heading(doc, text):
    return para(doc, text, bold=True, size=10.5, color=NAVY,
                space_before=8, space_after=3, caps=True)


def set_cell_borders(cell):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    borders = tcPr.makeelement(qn("w:tcBorders"), {})
    for edge in ("top", "left", "bottom", "right"):
        e = borders.makeelement(qn(f"w:{edge}"), {})
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), "4")
        e.set(qn("w:color"), "B28B43")
        borders.append(e)
    tcPr.append(borders)


def build_letter(*, addressee_lines, salutation, counterparty_name,
                 counterparty_short, subject, filename, signatory, pronoun="its"):
    tmp = dotx_to_docx(TEMPLATE_DOTX)
    doc = Document(tmp)

    # Date
    para(doc, f"DATE: {LETTER_DATE.upper()}", bold=True, space_after=10)

    # Addressee
    for i, line in enumerate(addressee_lines):
        para(doc, line, bold=(i == 0), space_after=0, caps=(i == 0))
    doc.paragraphs[-1].paragraph_format.space_after = Pt(10)

    # Subject
    para(doc, f"RE: {subject}", bold=True, color=NAVY, space_after=8, caps=True)

    para(doc, salutation, space_after=6)

    para(
        doc,
        f"Following recent discussions, Kore Collective (Pty) Ltd (\u201cKore Collective\u201d) "
        f"is pleased to confirm the appointment of {counterparty_name} "
        f"(\u201c{counterparty_short}\u201d) for the engagement described below. We believe "
        f"{'your' if salutation.startswith('Dear Mr') else 'its'} skills and expertise will be "
        f"of great value to our Eswatini programme.",
        space_after=6,
    )
    para(doc, "The details of the appointment are outlined below:", space_after=6)

    short_cap = counterparty_short[0].upper() + counterparty_short[1:]

    clause_heading(doc, "1. Nature of Services")
    para(doc, f"{short_cap} is appointed to provide the following services "
              f"to Kore Collective (Pty) Ltd:", space_after=3)
    for i, svc in enumerate(["Scoping Meeting", "Introduction to Eswatini",
                             "Research & Recommendations"]):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Mm(10)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(f"{chr(97 + i)}.  {svc}")
        r.font.size = Pt(10.5)
        r.font.name = "Calibri"

    clause_heading(doc, "2. Duration of Appointment")
    para(doc,
         "This appointment commences on the date of this letter and remains in force "
         "until successful completion and approval of the agreed services, unless "
         "extended or terminated earlier in writing by either party.",
         space_after=6)

    clause_heading(doc, "3. Compensation")
    para(doc,
         f"Fee structure: {short_cap} will be paid in full upon successful "
         "completion and approval of the agreed services.",
         space_after=3)
    para(doc,
         "Payment terms: Invoices shall be submitted upon completion and will be "
         "paid within seven (7) days of receipt of completed work and invoices delivered.",
         space_after=6)

    clause_heading(doc, "4. Independent Contractor Status")
    para(doc,
         f"{short_cap} is engaged as an independent contractor, not an "
         f"employee of Kore Collective (Pty) Ltd. {short_cap} is responsible "
         f"for {pronoun} own income tax, social security and other statutory deductions.",
         space_after=6)

    clause_heading(doc, "5. Confidentiality")
    para(doc,
         f"{short_cap} agrees to keep all Kore Collective (Pty) Ltd "
         "information, including client lists, project details and financial data, "
         "strictly confidential during and after this appointment.",
         space_after=8)

    para(doc,
         "Please confirm acceptance of these terms by signing and returning a copy "
         "of this letter.",
         space_after=8)

    clause_heading(doc, "6. Acceptance")
    para(doc,
         f"{short_cap} accepts this appointment and agrees to the terms and "
         "conditions outlined above.",
         space_after=10)

    # Acceptance signature lines (counterparty)
    para(doc, signatory["block_label"], bold=True, space_after=14, caps=True)
    for label in signatory["lines"]:
        para(doc, label, space_after=10)

    # Kore sign-off
    para(doc, "Yours sincerely,", space_before=10, space_after=4)

    table = doc.add_table(rows=1, cols=2)
    table.autofit = False
    left, right = table.rows[0].cells
    left.width = Mm(120)
    right.width = Mm(60)

    p = left.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    if os.path.exists(SIGNATURE_IMG):
        r = p.add_run()
        r.add_picture(SIGNATURE_IMG, height=Mm(12))
    p2 = left.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    r2 = p2.add_run("BRYAN MAIDEN")
    r2.bold = True
    r2.font.size = Pt(10.5)
    p3 = left.add_paragraph("Director \u2014 Kore Collective (Pty) Ltd")
    p3.paragraph_format.space_after = Pt(0)
    for par in (p2, p3):
        for r_ in par.runs:
            r_.font.size = Pt(10.5)
            r_.font.name = "Calibri"
    p4 = left.add_paragraph(f"Date: {LETTER_DATE}")
    p4.paragraph_format.space_after = Pt(0)
    p4.runs[0].font.size = Pt(10.5)

    if os.path.exists(STAMP_IMG):
        pr = right.paragraphs[0]
        pr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        rr = pr.add_run()
        rr.add_picture(STAMP_IMG, width=Mm(52))

    os.makedirs(OUT_DIR, exist_ok=True)
    out_path = os.path.join(OUT_DIR, filename)
    doc.save(out_path)
    os.unlink(tmp)
    print(f"Generated: {out_path}")
    return out_path


def main():
    build_letter(
        addressee_lines=[
            "SBUKOACRES CREATIVE AGENCY (PTY) LTD",
            *ESWATINI_ADDRESS,
            "ATTENTION: MR. MANGALISO N. DLAMINI (DIRECTOR)",
        ],
        salutation="Dear Mr. Dlamini,",
        counterparty_name="SbukoAcres Creative Agency (Pty) Ltd",
        counterparty_short="SbukoAcres",
        subject="Letter of Appointment of Service Provider",
        filename="KoreCollective_Appointment_SbukoAcres_Creative_Agency_2026-10-04.docx",
        signatory={
            "block_label": "Authorised signatory for SbukoAcres Creative Agency (Pty) Ltd:",
            "lines": [
                "Signature:  _______________________________",
                "Name:  Mangaliso N. Dlamini",
                "Designation:  Director",
                "Date:  ____ / ____ / 2026",
            ],
        },
    )

    build_letter(
        addressee_lines=[
            "MR. MANGALISO N. DLAMINI",
            *ESWATINI_ADDRESS,
        ],
        salutation="Dear Mr. Dlamini,",
        counterparty_name="Mr. Mangaliso N. Dlamini",
        counterparty_short="the Consultant",
        pronoun="his",
        subject="Letter of Appointment \u2014 Independent Consultant",
        filename="KoreCollective_Appointment_Mangaliso_Dlamini_Consultant_2026-10-04.docx",
        signatory={
            "block_label": "Accepted by the Consultant:",
            "lines": [
                "Signature:  _______________________________",
                "Name:  Mangaliso N. Dlamini",
                "Date:  ____ / ____ / 2026",
            ],
        },
    )


if __name__ == "__main__":
    main()
