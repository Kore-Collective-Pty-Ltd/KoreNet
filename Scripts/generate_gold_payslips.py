# -*- coding: utf-8 -*-
"""Gold-letterhead payslips: current payslip body format on the New Letterhead
Template (gold script Kore Collective header + footer)."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

GOLD_TEMPLATE = Path(r"C:\Users\BryanMaiden\Downloads\New Letterhead Template.dotx")
OUT_DIR = Path(r"C:\Code\KoreNetFinal\KoreNet\payment_packs\payslips")

EMPLOYEES = [
    {
        "name": "Jabulani Beau Dada",
        "employee_id": "EMP-SAL-20261111",
        "id_number": "6607095771081",
        "position": "Salary Disbursement",
        "department": "KoreNet Payroll",
        "bank": "Nedbank MiGoals",
        "bic": "NEDSZAJJ",
        "account": "13445880025",
        "amount": Decimal("1200000.00"),
        "payment_id": "1a4af1b5-6e50-4f8c-b86c-aed36ad36ae2",
        "rtn": "RTN-DLT-8E9F425B33",
        "anchor": "korechain-20d28c8e9f425b33",
        "address": "11A Chester Road, Parkwood, Johannesburg 2193",
    },
    {
        "name": "Paul Mathye",
        "employee_id": "EMP-SAL-20261112",
        "id_number": "7701305395085",
        "position": "Salary Disbursement",
        "department": "KoreNet Payroll",
        "bank": "Capitec Bank",
        "bic": "CABLZAJJ",
        "account": "1727550143",
        "amount": Decimal("1200000.00"),
        "payment_id": "8bd9aa3a-a825-453e-afd6-9b77fdbf3588",
        "rtn": "RTN-DLT-521B0564B0",
        "anchor": "korechain-807b05d521b0564b",
        "address": "3 DeWalt STR, Birchleigh North, Kempton Park 1618",
    },
    {
        "name": "Lucas Modiselle",
        "employee_id": "EMP-SAL-20261113",
        "id_number": "7708205576086",
        "position": "Salary Disbursement",
        "department": "KoreNet Payroll",
        "bank": "Nedbank (Acadia)",
        "bic": "NEDSZAJJ",
        "account": "1684179092",
        "amount": Decimal("1200000.00"),
        "payment_id": "199843c1-db12-49a8-b187-a0c1fcca2c9c",
        "rtn": "RTN-DLT-E32E40866E",
        "anchor": "korechain-41e32e40866e5c70",
        "address": "1703 Salie Street, Thorn Valley, Chantelle 0182",
    },
    {
        "name": "Thoko Gertrude Getty Bukhosini",
        "employee_id": "EMP-SAL-20261114",
        "id_number": "5805080936088",
        "position": "Salary Disbursement",
        "department": "KoreNet Payroll",
        "bank": "Standard Bank",
        "bic": "SBZAZAJJ",
        "account": "050782401",
        "amount": Decimal("1200000.00"),
        "payment_id": "7c7d0b2b-997c-4d23-80b0-f7499a691b08",
        "rtn": "RTN-DLT-4824FB5126",
        "anchor": "korechain-873d494824fb5126",
        "address": "113 Acutt Avenue, Rosehill, Durban North",
    },
]

PERIOD = "November 2026"
PAY_DATE = "12 November 2026"
EMPLOYER = "KORE COLLECTIVE (PTY) LTD"
REG = "2020/118214/07"
GOLD = "B8860B"  # gold accent for emphasis rows


def fmt(v: Decimal) -> str:
    return f"R {v:,.2f}"


def _prepare_body(doc):
    from docx.shared import Inches

    body = doc.element.body
    sect_pr = body[-1]
    for child in list(body):
        if child is sect_pr:
            continue
        body.remove(child)
    for section in doc.sections:
        section.top_margin = Inches(0.35)
        section.bottom_margin = Inches(0.5)
        section.left_margin = Inches(0.6)
        section.right_margin = Inches(0.6)
        section.footer_distance = Inches(0.25)


def _insert_before_footer(doc, element):
    body = doc.element.body
    sect_pr = body[-1]
    body.insert(list(body).index(sect_pr), element)


def _shade(cell, fill):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(shd)


def _cell_text(cell, text, *, bold=False, right=False, size=9, color=None):
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor

    cell.text = ""
    para = cell.paragraphs[0]
    if right:
        para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = para.add_run(text)
    run.bold = bold
    run.font.size = Pt(size)
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def _heading(doc, title):
    from docx.shared import Pt, RGBColor

    para = doc.add_paragraph()
    para.paragraph_format.space_before = Pt(4)
    para.paragraph_format.space_after = Pt(1)
    run = para.add_run(title.upper())
    run.bold = True
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor.from_string(GOLD)
    _insert_before_footer(doc, para._p)


def _amounts_table(doc, rows, *, emphasis=()):
    from docx.shared import Inches

    t = doc.add_table(rows=1 + len(rows), cols=2)
    t.style = "Table Grid"
    t.autofit = False
    t.columns[0].width = Inches(4.0)
    t.columns[1].width = Inches(2.4)
    _cell_text(t.rows[0].cells[0], "Description", bold=True, size=8)
    _cell_text(t.rows[0].cells[1], "Amount", bold=True, right=True, size=8)
    _shade(t.rows[0].cells[0], "F8FAFC")
    _shade(t.rows[0].cells[1], "F8FAFC")
    for i, (label, amount) in enumerate(rows, start=1):
        em = label in emphasis
        _cell_text(t.rows[i].cells[0], label, bold=em, size=10 if em else 9)
        _cell_text(
            t.rows[i].cells[1], amount, bold=em, right=True, size=10 if em else 9,
            color=GOLD if em else None,
        )
        if em:
            _shade(t.rows[i].cells[0], "FDF6E3")
            _shade(t.rows[i].cells[1], "FDF6E3")
    _insert_before_footer(doc, t._tbl)


def _info_grid(doc, e, ctx):
    t = doc.add_table(rows=3, cols=2)
    t.style = "Table Grid"
    grid = [
        [
            ("Employee", f"{e['name']} · {e['employee_id']}"),
            ("Position", f"{e['position']} · {e['department']}"),
        ],
        [
            ("Employer", f"{EMPLOYER} · Reg {REG}"),
            ("Pay period", f"{PERIOD} · Pay date {PAY_DATE}"),
        ],
        [
            ("Pay currency", "ZAR"),
            ("Tax jurisdiction", "ZA · SARS PAYE (employer-remitted)"),
        ],
    ]
    from docx.shared import Pt

    for r, row in enumerate(grid):
        for c, (label, value) in enumerate(row):
            cell = t.rows[r].cells[c]
            cell.text = ""
            r0 = cell.paragraphs[0].add_run(f"{label}\n")
            r0.bold = True
            r0.font.size = Pt(7)
            r1 = cell.add_paragraph().add_run(value)
            r1.font.size = Pt(8)
            _shade(cell, "F8FAFC")
    _insert_before_footer(doc, t._tbl)


def _small_note(doc, text):
    from docx.shared import Pt

    p = doc.add_paragraph()
    r = p.add_run(text)
    r.font.size = Pt(7)
    r.italic = True
    _insert_before_footer(doc, p._p)


def _dotx_to_docx(src: Path, dst: Path) -> None:
    tmp = dst.with_suffix(".pkg.tmp")
    with zipfile.ZipFile(src, "r") as zin, zipfile.ZipFile(tmp, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "[Content_Types].xml":
                data = data.replace(
                    b"wordprocessingml.template.main+xml",
                    b"wordprocessingml.document.main+xml",
                )
            zout.writestr(item, data)
    tmp.replace(dst)


def generate(e):
    from docx import Document

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    slug = e["name"].replace(" ", "_")
    docx_path = OUT_DIR / f"Payslip_{slug}_{e['employee_id']}.docx"
    pdf_path = docx_path.with_suffix(".pdf")
    _dotx_to_docx(GOLD_TEMPLATE, docx_path)

    doc = Document(str(docx_path))
    _prepare_body(doc)

    _info_grid(doc, e, {})

    net = fmt(e["amount"])
    _heading(doc, "Earnings")
    _amounts_table(
        doc,
        [
            ("Net salary (as paid)", net),
            ("Gross earnings", net),
        ],
        emphasis={"Gross earnings"},
    )
    _heading(doc, "Deductions")
    _amounts_table(
        doc,
        [
            ("No statutory withholdings this period", "—"),
            ("Total deductions", fmt(Decimal("0"))),
        ],
        emphasis={"Total deductions"},
    )
    _heading(doc, "Net pay")
    _amounts_table(
        doc,
        [("Net pay (paid to employee)", net)],
        emphasis={"Net pay (paid to employee)"},
    )
    _heading(doc, "Payment")
    _amounts_table(
        doc,
        [
            ("Purpose", "SOV-SALARY"),
            ("From", "KoreNet · Kore Collective Pty Ltd · OMEGA777-NOSTRO-CABLZAJJ-ZAR"),
            ("To", f"{e['bank']} · {e['account']}"),
            ("Reference", e["payment_id"]),
            ("DLT anchor", f"{e['anchor']} · {e['rtn']}"),
            ("Employee ID number", e["id_number"]),
            ("Employee address", e["address"]),
        ],
    )
    _heading(doc, "Enrolled benefits")
    _small_note(
        doc,
        "Current CRM enrolment values; not additional payment or proof of insurer cover.",
    )
    _small_note(doc, "None")
    _small_note(
        doc,
        "Net pay = gross earnings minus statutory withholdings (none this period). "
        "Jurisdiction: ZA. Employee paid net only. Settlement finalised via USETTLE; "
        "DLT-anchored and ledger-mirrored.",
    )
    doc.save(str(docx_path))

    # header date patch (gold header may contain a date line)
    return docx_path, pdf_path


def to_pdf(docx_path: Path, pdf_path: Path):
    soffice = Path(r"C:\Program Files\LibreOffice\program\soffice.exe")
    proc = subprocess.run(
        [str(soffice), "--headless", "--convert-to", "pdf", "--outdir",
         str(pdf_path.parent), str(docx_path)],
        capture_output=True, text=True, timeout=120,
    )
    produced = pdf_path.parent / f"{docx_path.stem}.pdf"
    if produced.is_file() and produced != pdf_path:
        produced.replace(pdf_path)
    return pdf_path.is_file()


def main():
    results = []
    for e in EMPLOYEES:
        try:
            docx_path, pdf_path = generate(e)
            ok = to_pdf(docx_path, pdf_path)
            results.append((e["name"], str(pdf_path), ok))
            print(("OK " if ok else "DOCX-ONLY ") + e["name"], flush=True)
        except Exception as ex:
            results.append((e["name"], "ERR " + str(ex)[:120], False))
            print("FAIL", e["name"], ex, flush=True)
    print("DONE", sum(1 for r in results if r[2]), "of", len(EMPLOYEES))


if __name__ == "__main__":
    main()
