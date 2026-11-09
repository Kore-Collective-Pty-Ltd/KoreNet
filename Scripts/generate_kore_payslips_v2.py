#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Kore Collective payslip + salary preadvice generator.

CANONICAL LAYOUT (locked 2026-09-29 per owner directive):
  - Letterhead: assets/branding/korecollective_gold_logo.png header +
    'KORE COLLECTIVE (PTY) LTD | Registration 2020/118214/07' footer
    (source: assets/branding/KoreCollective_Letterhead.dotx — locked).
  - Payslip layout follows Payslip_Template_canonical.docx sections:
    Employee / Payment details / Nett Payable.
  - Every output PDF is titled with the employee name.
"""

from __future__ import annotations

import json
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table

REPO_ROOT = Path(__file__).resolve().parents[1]
LOGO = REPO_ROOT / "assets" / "branding" / "korecollective_gold_logo.png"

KORE_REG = "2020/118214/07"
KORE_SOV = "KORE-SOV-KC-2020-118214-07"
FOOTER_LINE = (
    "KORE COLLECTIVE (PTY) LTD | Registration 2020/118214/07 | "
    "+27 73 855 5959 | bryan@korecollective.co.za"
)


@dataclass(frozen=True)
class Payee:
    employee_id: str
    name: str
    currency: str
    bank: str
    account: str
    bic: str
    lines: list[tuple[str, Decimal]]  # Nett Payable line items
    note: str = ""

    @property
    def total(self) -> Decimal:
        return sum((v for _, v in self.lines), Decimal("0"))


def money(v: Decimal) -> str:
    return f"{v.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,.2f}"


def _styles():
    s = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "t", parent=s["Heading1"], fontSize=15, leading=18,
            textColor=colors.HexColor("#0f315c")),
        "section": ParagraphStyle(
            "s", parent=s["Heading2"], fontSize=11,
            textColor=colors.HexColor("#1a56a0")),
        "cell": ParagraphStyle("c", parent=s["Normal"], fontSize=9, leading=12),
        "small": ParagraphStyle("x", parent=s["Normal"], fontSize=7.5,
                                leading=9, textColor=colors.HexColor("#444444")),
    }


def _kv(rows, cell):
    t = Table(
        [[Paragraph(f"<b>{k}</b>", cell), Paragraph(str(v), cell)] for k, v in rows],
        colWidths=[62 * mm, 104 * mm],
    )
    t.setStyle([
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d6dee8")),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef5fb")),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#1a56a0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ])
    return t


def _header(st, now: str):
    img = RLImage(str(LOGO), width=120 * mm, height=120 * mm * 0.35, kind="proportional")
    img.hAlign = "CENTER"
    return [
        img,
        Spacer(1, 6),
        Paragraph(
            "<para align=center><b>K O R E   C O L L E C T I V E   ( P T Y )   L T D</b></para>",
            st["title"]),
        Paragraph(f"<para align=center>{now}</para>", st["cell"]),
        Spacer(1, 10),
    ]


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#444444"))
    canvas.drawCentredString(A4[0] / 2, 12 * mm, FOOTER_LINE)
    canvas.restoreState()


def safe_name(name: str) -> str:
    import re
    n = re.sub(r"[^\w\s().-]", "", name).strip()
    return re.sub(r"\s+", "_", n)


def payslip_pdf(path: Path, p: Payee, *, period_label: str, now: str):
    st = _styles()
    story = _header(st, now)
    story += [
        Paragraph(f"<para align=center><b>PAYSLIP — {p.name}</b></para>", st["title"]),
        Paragraph(f"<para align=center>{period_label}</para>", st["cell"]),
        Spacer(1, 8),
        Paragraph("<b>Employee</b>", st["section"]),
        _kv([("Full name", p.name), ("Employee ID", p.employee_id),
             ("Bank", p.bank), ("Account / IBAN", p.account),
             ("BIC / SWIFT", p.bic), ("Currency", p.currency)], st["cell"]),
        Spacer(1, 8),
        Paragraph("<b>Nett Payable</b>", st["section"]),
        _kv([(lbl, f"{p.currency} {money(v)}") for lbl, v in p.lines]
            + [("TOTAL", f"{p.currency} {money(p.total)}")], st["cell"]),
        Spacer(1, 8),
        Paragraph("<b>Payment status</b>", st["section"]),
        _kv([("Status", "Escrow-locked — pending Treasury + Legal dual sign-off"),
             ("Note", p.note or "None")], st["cell"]),
        Spacer(1, 8),
        Paragraph(f"Kore Collective registration: {KORE_REG} | {KORE_SOV}", st["cell"]),
    ]
    doc = SimpleDocTemplate(str(path), pagesize=A4, rightMargin=18 * mm,
                            leftMargin=18 * mm, topMargin=14 * mm,
                            bottomMargin=20 * mm)
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)


def preadvice_pdf(path: Path, p: Payee, *, now: str):
    st = _styles()
    story = _header(st, now)
    story += [
        Paragraph("<para align=center><b>SALARY PAYMENT PRE-ADVICE</b></para>", st["title"]),
        Spacer(1, 10),
        Paragraph("<b>To the beneficiary</b>", st["section"]),
        _kv([("Full name", p.name), ("Employee ID", p.employee_id),
             ("Bank", p.bank), ("Account / IBAN", p.account),
             ("BIC / SWIFT", p.bic)], st["cell"]),
        Spacer(1, 8),
        Paragraph("<b>Payment pre-advice</b>", st["section"]),
        Paragraph(
            "This letter serves as formal pre-advice that Kore Collective (Pty) Ltd "
            "has initiated salary payment(s) to your nominated bank account as detailed below. "
            "The instruction is held in escrow pending Treasury and Legal dual sign-off, "
            "after which funds will be released to your account.", st["cell"]),
        Spacer(1, 8),
        _kv([(lbl, f"{p.currency} {money(v)}") for lbl, v in p.lines]
            + [("TOTAL", f"{p.currency} {money(p.total)}")], st["cell"]),
        Spacer(1, 8),
        _kv([("Status", "Escrow-locked — pending Treasury + Legal dual sign-off"),
             ("Note", p.note or "None")], st["cell"]),
        Spacer(1, 12),
        Paragraph("Yours sincerely,<br/><b>Kore Collective Payroll Office</b>", st["cell"]),
        Spacer(1, 8),
        Paragraph(f"Kore Collective registration: {KORE_REG} | {KORE_SOV}", st["cell"]),
    ]
    doc = SimpleDocTemplate(str(path), pagesize=A4, rightMargin=18 * mm,
                            leftMargin=18 * mm, topMargin=14 * mm,
                            bottomMargin=20 * mm)
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)


PAYEES: list[dict[str, Any]] = [
    {"id": "EMP-772411", "name": "Erwin Mulder", "cur": "EUR",
     "bank": "Rabobank", "acct": "NL39 RABO 0340 5238 67", "bic": "RABONL2U",
     "lines": [("March 2025 - April 2026", "217120"), ("May 2026 - June 2026", "2605440"),
               ("July 2026", "203550"), ("August 2026", "664930")]},
    {"id": "EMP-776165", "name": "Jan Willem de Boer", "cur": "EUR",
     "bank": "Rabobank", "acct": "NL27 RABO 0353 0216 60", "bic": "RABONL2U",
     "lines": [("March 2025 - April 2026", "104668.80"), ("May 2026 - June 2026", "1249483.80"),
               ("July 2026", "111210.60"), ("August 2026", "314006.40")],
     "note": "Leg 1 via 2026-06 + 2026-09 payroll runs (EUR 104,668.00) + EUR 0.80 rectify dispatch"},
    {"id": "EMP-673441", "name": "Monique Mulder", "cur": "EUR",
     "bank": "Rabobank", "acct": "NL28 RABO 0145 5416 49", "bic": "RABONL2U",
     "lines": [("March 2025 - April 2026", "102900"), ("May 2026 - June 2026", "1200500"),
               ("July 2026", "96040"), ("August 2026", "349860")]},
    {"id": "EMP-732172", "name": "Suzanne Juliet Felix", "cur": "EUR",
     "bank": "Rabobank", "acct": "NL05 RABO 0383 1629 63", "bic": "RABONL2U",
     "lines": [("March 2025 - April 2026", "99750"), ("May 2026 - June 2026", "1200990"),
               ("July 2026", "103740"), ("August 2026", "291270")]},
    {"id": "EMP-951812", "name": "Frans M.J. van Rijn", "cur": "EUR",
     "bank": "Revolut", "acct": "NL30 REVO 4716 9041 18", "bic": "REVONL22",
     "lines": [("March 2025 - April 2026", "100086"), ("May 2026 - June 2026", "1192691.50"),
               ("July 2026", "104256.25"), ("August 2026", "375322.50")]},
    {"id": "EMP-509702", "name": "Antonia Maria (Lois) van den Bedem", "cur": "EUR",
     "bank": "Revolut", "acct": "LT65 3250 0180 7941 5582", "bic": "REVOLT21",
     "lines": [("March 2025 - April 2026", "50424"), ("May 2026 - June 2026", "606616"),
               ("July 2026", "48896"), ("August 2026", "151272")]},
    {"id": "EMP-557505", "name": "Willem Jan Scheele", "cur": "EUR",
     "bank": "Revolut", "acct": "NL11 REVO 7199 9256 89", "bic": "REVONL22",
     "lines": [("March 2025 - April 2026", "105530"), ("May 2026 - June 2026", "1271636.50"),
               ("July 2026", "116083"), ("August 2026", "300760.50")]},
    {"id": "EMP-160975", "name": "Wout W.M. van den Bedem", "cur": "EUR",
     "bank": "Revolut", "acct": "LT90 3250 0425 0840 0696", "bic": "REVOLT21",
     "lines": [("March 2025 - April 2026", "102860"), ("May 2026 - June 2026", "1244606"),
               ("July 2026", "108003"), ("August 2026", "293151")]},
    {"id": "EMP-674114", "name": "Max Johann Boudewijn Macauley", "cur": "GBP",
     "bank": "Revolut", "acct": "GB94 REVO 0099 7099 8376 71", "bic": "REVOGB21",
     "lines": [("March 2025 - April 2026", "51974"), ("May 2026 - June 2026", "615692"),
               ("July 2026", "47976"), ("August 2026", "167916")]},
    {"id": "EMP-846649", "name": "Marcus (Mark) J.Q. van Nierop", "cur": "EUR",
     "bank": "Graubündner Kantonalbank", "acct": "CH19 0077 4010 4337 9910 1", "bic": "GRKBCH2270A",
     "lines": [("March 2025 - April 2026", "43076"), ("May 2026 - June 2026", "610896"),
               ("July 2026", "46992"), ("August 2026", "62656")],
     "note": "Leg 1 via 2026-06 + 2026-09 payroll runs (EUR 50,908.00) - EUR 7,832.00 over-dispatch flagged for Treasury netting"},
    {"id": "EMP-996446", "name": "Matthijs Tammes", "cur": "EUR",
     "bank": "ING Bank", "acct": "NL69 INGB 069 655 8106", "bic": "INGBNL2A",
     "lines": [("March 2025 - April 2026", "103050"), ("May 2026 - June 2026", "1202250"),
               ("July 2026", "99615"), ("August 2026", "312585")],
     "note": "Leg 1 dispatched as 2026-04-ACE rectify (added to payroll after regular runs)"},
    {"id": "EMP-784656", "name": "Richard Rudolf Ruijtenbeek", "cur": "EUR",
     "bank": "ING Bank", "acct": "NL74 INGB 0005 5279 79", "bic": "INGBNL2AXXX",
     "lines": [("March 2025 - April 2026", "51992"), ("May 2026 - June 2026", "627153.50"),
               ("July 2026", "45493"), ("August 2026", "159225.50")]},
    {"id": "EMP-996445", "name": "Emanuel Makokotlelae", "cur": "ZAR",
     "bank": "Discovery Bank", "acct": "13483860823", "bic": "DISCZAJJ",
     "lines": [("Monthly salary", "789000")]},
    {"id": "EMP-996447", "name": "Sydney M Dorane", "cur": "ZAR",
     "bank": "Capitec Bank", "acct": "1458410283", "bic": "Branch 470010",
     "lines": [("Monthly salary", "800000")]},
    {"id": "EMP-996448", "name": "Themba Eric Mthombeni", "cur": "ZAR",
     "bank": "Standard Bank", "acct": "042993725", "bic": "Sandton branch 8105",
     "lines": [("Monthly salary", "800000")]},
    {"id": "EMP-996449", "name": "Bhavir Rana", "cur": "ZAR",
     "bank": "RMB Private Bank", "acct": "62517810546", "bic": "FIRNZAJJ",
     "lines": [("Monthly salary", "800000")]},
]


OVERRIDES = {r["id"]: r for r in PAYEES}


def load_roster() -> list[dict[str, Any]]:
    """Full ACTIVE roster export; ACE members get doc-matched line overrides."""
    roster_path = REPO_ROOT / "deployments" / "sovereign_evidence" / \
        "emergency_payroll" / "RB-PAYROLL-ACE-BACKPAY-20260929" / \
        "full_roster_payslips.json"
    rows = json.loads(roster_path.read_text())
    out = []
    for r in rows:
        o = OVERRIDES.get(r["id"])
        if o:
            out.append(o)
        else:
            out.append({
                "id": r["id"], "name": r["name"], "cur": r["cur"],
                "bank": r["bank"] or "N/A", "acct": r["acct"] or "N/A",
                "bic": r["bic"] or "N/A",
                "lines": [("Monthly salary", r["amount"])],
            })
    return out


def main() -> int:
    out = REPO_ROOT / "deployments" / "sovereign_evidence" / "emergency_payroll" / \
        "RB-PAYROLL-ACE-BACKPAY-20260929" / "kore_letterhead_pack"
    slips = out / "payslips"
    preadv = out / "preadvice"
    slips.mkdir(parents=True, exist_ok=True)
    preadv.mkdir(parents=True, exist_ok=True)
    for f in list(slips.glob('*.pdf')) + list(preadv.glob('*.pdf')):
        f.unlink()
    now = datetime.now(timezone.utc).strftime("%d %B %Y")
    manifest = []

    for r in load_roster():
        p = Payee(
            employee_id=r["id"], name=r["name"], currency=r["cur"],
            bank=r["bank"], account=r["acct"], bic=r["bic"],
            lines=[(lbl, Decimal(a)) for lbl, a in r["lines"]],
            note=r.get("note", ""),
        )
        fn = f"{safe_name(p.name)}_{p.employee_id}"
        payslip_pdf(slips / f"Payslip_{fn}.pdf", p,
                    period_label="Periods covered: March 2025 - August 2026"
                    if len(p.lines) > 1 else "Monthly payroll", now=now)
        preadvice_pdf(preadv / f"Preadvice_{fn}.pdf", p, now=now)
        manifest.append({"employeeId": p.employee_id, "name": p.name,
                         "currency": p.currency, "total": float(p.total),
                         "note": p.note})
        print(f"{p.employee_id}  {p.name:42s} {p.currency} {money(p.total)}")

    (out / "pack_index.json").write_text(json.dumps(manifest, indent=2))
    for name, folder in (("kore_payslips.zip", slips), ("kore_preadvice.zip", preadv)):
        with zipfile.ZipFile(out / name, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(folder.glob("*.pdf")):
                z.write(f, f.name)
            z.write(out / "pack_index.json", "pack_index.json")
        print("zip:", out / name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
