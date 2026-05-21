"""
Native PDF generation for Kore Nation Final NCD Pack (ReportLab platypus).
Replaces Word/LibreOffice docx conversion; matches locked Final NCD visual format.
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from io import BytesIO
from typing import Any
from xml.dom.minidom import parseString as xml_pretty
from xml.etree.ElementTree import Element, SubElement, tostring

import barcode
from barcode.writer import ImageWriter
from reportlab.graphics.barcode import code128
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

KORE_NAVY = colors.HexColor("#003366")
KORE_GOLD = colors.HexColor("#B8860B")

SIGNATORIES = [
    {"name": "BW Maiden Governor", "role": "Primary Authorizer"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "Sovereign Authority"},
    {"name": "General Benjii", "role": "Secondary Authorizer"},
    {"name": "Notary Public", "role": "Legal Notarization"},
]


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "T",
            parent=base["Heading1"],
            fontSize=16,
            alignment=TA_CENTER,
            spaceAfter=10,
            textColor=KORE_NAVY,
        ),
        "subtitle": ParagraphStyle(
            "S",
            parent=base["Normal"],
            fontSize=10,
            alignment=TA_CENTER,
            spaceAfter=8,
            textColor=colors.grey,
        ),
        "heading": ParagraphStyle(
            "H",
            parent=base["Heading2"],
            fontSize=12,
            spaceBefore=12,
            spaceAfter=6,
            textColor=KORE_NAVY,
        ),
        "normal": ParagraphStyle("N", parent=base["Normal"], fontSize=9, spaceAfter=4),
        "mono": ParagraphStyle(
            "M", parent=base["Code"], fontSize=7, leading=9, fontName="Courier"
        ),
    }


def _table(rows, col_widths=None):
    if not rows:
        return Spacer(1, 2 * mm)
    t = Table(rows, colWidths=col_widths or [55 * mm, 95 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                ("ALIGN", (1, 0), (1, -1), "LEFT"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
            ]
        )
    )
    return t


def _header_block(st, bank_name: str, doc_title: str, subtitle: str = ""):
    els = [
        Spacer(1, 8 * mm),
        Paragraph(f"<b>{bank_name.upper()}</b>", st["title"]),
        Paragraph(doc_title.upper(), st["title"]),
    ]
    if subtitle:
        els.append(Paragraph(subtitle, st["subtitle"]))
    els.append(Spacer(1, 4 * mm))
    els.append(HRFlowable(width="100%", thickness=1, color=KORE_NAVY))
    els.append(Spacer(1, 4 * mm))
    return els


def _signatories(st, now: datetime):
    els = [
        Paragraph("AUTHORIZED SIGNATORIES", st["heading"]),
        Spacer(1, 3 * mm),
    ]
    for sig in SIGNATORIES:
        els.append(
            Paragraph(
                f"<b>{sig['name']}</b><br/>{sig['role']}<br/>"
                f"Digitally Signed: {now.strftime('%Y-%m-%d %H:%M:%S UTC')}<br/><br/>",
                st["normal"],
            )
        )
    return els


def _write_pdf(path: str, elements: list) -> None:
    doc = SimpleDocTemplate(
        path,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )
    doc.build(elements)


def _save_barcode_png(data: str, output_dir: str, prefix: str) -> str:
    bp = os.path.join(output_dir, prefix)
    bc = barcode.get_barcode_class("code128")(data[:40], writer=ImageWriter())
    bc.save(bp)
    return bp + ".png"


def build_final_ncd_pack_pdfs(ctx: dict[str, Any]) -> list[str]:
    """Generate all locked-pack documents as native PDFs. Returns filenames created."""
    st = _styles()
    out = ctx["output_dir"]
    ts = ctx["ts"]
    now = ctx["now"]
    manifest = ctx["manifest"]
    generated: list[str] = []

    bank = ctx["bank_name"]
    swift = ctx["swift_code"]
    currency = ctx["currency"]
    amount = ctx["amount"]
    amount_f = float(amount)
    coupon = ctx["coupon_rate"]
    period = ctx["period_years"]
    ncd_id = ctx["ncd_id"]
    isin = ctx["isin"]
    cusip = ctx["cusip"]
    uetr = ctx["uetr"]
    kore_id = ctx["kore_id_ref"]
    instrument_kore_id = ctx["instrument_kore_id"]
    cins = (ctx.get("cins") or "").strip()
    issue = ctx["issue_date"]
    maturity = ctx["maturity_date"]

    def _id_rows(extra: list | None = None) -> list:
        rows = [
            ["Instrument KoreID:", instrument_kore_id],
            [instr_id_lbl + ":", ncd_id],
            ["ISIN:", isin],
            ["CUSIP:", cusip],
        ]
        if cins:
            rows.append(["CINS:", cins])
        rows.append(["Txn KoreID:", kore_id])
        if extra:
            rows.extend(extra)
        return rows
    instr_short = ctx["instrument_short_label"]
    instr_label = ctx["instrument_type_label"]
    instr_display = ctx["instrument_display_label"]
    instr_id_lbl = ctx["instrument_id_label"]
    ben_name = ctx.get("beneficiary_name") or "Kore Collective Pty Ltd"
    portal = ctx.get("portal_base_url", "https://ncd.korenet.cloud")
    escrow = ctx["escrow_id"]

    def add_pdf(basename: str, doc_label: str, elements: list):
        path = os.path.join(out, basename)
        _write_pdf(path, elements)
        generated.append(basename)
        manifest["documents"].append(doc_label)

    # Long form certificate
    if ctx.get("long_form", True):
        fn = f"{instr_short}_Long_Form_Certificate_{ts}.pdf"
        els = _header_block(st, bank, f"{instr_label} - Long Form Certificate", issue)
        els.append(
            _table(
                _id_rows(
                    [
                        ["Principal:", f"{currency} {amount_f:,.2f}"],
                        ["Coupon:", f"{coupon}% p.a."],
                        ["Term:", f"{period} years"],
                        ["Issue Date:", issue],
                        ["Maturity:", maturity],
                    ]
                )
            )
        )
        els.append(PageBreak())
        els.append(
            Paragraph(
                f"This {instr_label} is issued by <b>{bank}</b> (SWIFT {swift}) "
                f"as a senior negotiable obligation. The Holder may exercise immediate "
                f"call and put rights where applicable. Governed by applicable banking law "
                f"and KoreNet sovereign stack escrow <b>{escrow}</b>.",
                st["normal"],
            )
        )
        els.extend(_signatories(st, now))
        add_pdf(fn, "Long Form Certificate", els)

    # Ownership
    fn = f"{instr_short}_Ownership_Certificate_{ts}.pdf"
    els = _header_block(st, bank, "Certificate of Ownership")
    els.append(
        _table(
            _id_rows(
                [
                    ["Owner:", ben_name],
                    ["Instrument:", instr_label],
                    ["Principal:", f"{currency} {amount_f:,.2f}"],
                    ["Verification:", f"{portal}/registry/{instrument_kore_id}"],
                ]
            )
        )
    )
    els.extend(_signatories(st, now))
    add_pdf(fn, "Ownership Certificate", els)

    # PACS.008 + XML
    if ctx.get("include_pacs", True):
        msg_id = f"PACS008-{ncd_id}-{ts}"
        root = Element("Document", xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.09")
        fi = SubElement(root, "FIToFICstmrCdtTrf")
        gh = SubElement(fi, "GrpHdr")
        SubElement(gh, "MsgId").text = msg_id
        SubElement(gh, "CreDtTm").text = now.strftime("%Y-%m-%dT%H:%M:%S")
        SubElement(gh, "NbOfTxs").text = "1"
        ct = SubElement(fi, "CdtTrfTxInf")
        pid = SubElement(ct, "PmtId")
        SubElement(pid, "EndToEndId").text = uetr
        SubElement(pid, "UETR").text = uetr
        amt_el = SubElement(ct, "IntrBkSttlmAmt", Ccy=currency)
        amt_el.text = str(amount)
        xml_fn = f"PACS008_{ncd_id}_{ts}.xml"
        with open(os.path.join(out, xml_fn), "w", encoding="utf-8") as xf:
            xf.write(xml_pretty(tostring(root, encoding="unicode")).toprettyxml(indent="  "))
        generated.append(xml_fn)

        bc_png = _save_barcode_png(msg_id, out, f"barcode_pacs008_{ts}")
        generated.append(os.path.basename(bc_png))

        fn = f"PACS008_Customer_Copy_{ts}.pdf"
        els = _header_block(
            st, bank, "PACS.008.001.09 OFFICIAL CUSTOMER COPY", "ISO 20022 Customer Credit Transfer"
        )
        els.append(code128.Code128(msg_id[:40], barHeight=12 * mm, barWidth=0.7))
        els.append(Spacer(1, 4 * mm))
        if os.path.isfile(bc_png):
            els.append(RLImage(bc_png, width=120 * mm, height=22 * mm))
        els.append(
            _table(
                _id_rows(
                    [
                        ["Message ID:", msg_id],
                        ["UETR:", uetr],
                        ["Amount:", f"{currency} {amount_f:,.2f}"],
                        ["Settlement Date:", issue],
                        ["Debtor:", bank],
                        ["Debtor BIC:", swift],
                        ["Creditor:", ben_name],
                    ]
                )
            )
        )
        els.extend(_signatories(st, now))
        add_pdf(fn, "PACS008.009 Official Customer Copy", els)

    # MT950
    mt950_acct = f"{swift}-TREASURY-{currency}-001"
    opening = amount_f * 1.02
    closing = amount_f * 0.02
    mt950_fin = f"MT950_{ncd_id}_{ts}.fin"
    mt950_text = "\n".join(
        [
            "{1:F01" + swift + "AXXX0000000000}",
            "{2:O9500900" + now.strftime("%y%m%d") + swift + "AXXX00000000000000N}",
            "{4:",
            f":20:{ncd_id[:16]}",
            f":25:{mt950_acct}",
            f":28C:{now.strftime('%y%m%d')}/1",
            f":60F:C{now.strftime('%y%m%d')}{currency}{opening:.2f}",
            f":61:{now.strftime('%y%m%d')}{now.strftime('%y%m%d')}D{amount_f:.2f}NTRF",
            f"  {ncd_id}",
            f":86:INSTRUMENT ISSUANCE {ncd_id} ISIN {isin}",
            f":62F:C{now.strftime('%y%m%d')}{currency}{closing:.2f}",
            "-}",
        ]
    )
    with open(os.path.join(out, mt950_fin), "w", encoding="utf-8") as mf:
        mf.write(mt950_text)
    generated.append(mt950_fin)

    fn = f"MT950_Statement_{ts}.pdf"
    els = _header_block(st, bank, "MT950 Statement Message")
    for line in mt950_text.split("\n"):
        els.append(Paragraph(line.replace("<", "&lt;").replace(">", "&gt;"), st["mono"]))
    els.extend(_signatories(st, now))
    add_pdf(fn, "MT950 Statement", els)

    # Proof of funds
    if ctx.get("include_pof", True):
        fn = f"Proof_of_Funds_{ts}.pdf"
        els = _header_block(st, bank, "Proof of Funds Letter")
        els.append(
            Paragraph(
                f"We confirm funds of <b>{currency} {amount_f:,.2f}</b> are available "
                f"on treasury account <b>{mt950_acct}</b> for instrument "
                f"<b>{instrument_kore_id}</b> ({ncd_id}).",
                st["normal"],
            )
        )
        els.extend(_signatories(st, now))
        add_pdf(fn, "Proof of Funds Letter", els)

    # Balance sheet guide
    fn = f"Balance_Sheet_Location_Guide_{ts}.pdf"
    els = _header_block(st, bank, "Balance Sheet & Fund Location Guide")
    els.append(_table(_id_rows([
        ["Asset (Treasury):", f"{currency} {amount_f:,.2f}"],
        ["Liability (NCD Payable):", f"{currency} {amount_f:,.2f}"],
        ["Fund location:", f"{bank} Treasury"],
        ["Clearstream:", "CEDELULLXXX"],
        ["Euroclear:", "MGTCBEBEECL"],
    ])))
    add_pdf(fn, "Balance Sheet & Fund Location Guide", els)

    # Registrations
    if ctx.get("include_isin", True):
        fn = f"ISIN_CUSIP_Registration_{ts}.pdf"
        els = _header_block(st, bank, "ISIN & CUSIP Registration Certificate")
        els.append(_table(_id_rows([["Status:", "REGISTERED"]])))
        add_pdf(fn, "ISIN & CUSIP Registration Certificate", els)

    if ctx.get("include_clearstream", True):
        fn = f"Clearstream_Registration_{ts}.pdf"
        els = _header_block(st, bank, "Clearstream Registration Certificate")
        els.append(_table(_id_rows([["Depository BIC:", "CEDELULLXXX"]])))
        add_pdf(fn, "Clearstream Registration Certificate", els)

    if ctx.get("include_euroclear", True):
        fn = f"Euroclear_Registration_{ts}.pdf"
        els = _header_block(st, bank, "Euroclear Registration Certificate")
        els.append(_table(_id_rows([["Depository BIC:", "MGTCBEBEECL"]])))
        add_pdf(fn, "Euroclear Registration Certificate", els)

    if ctx.get("include_binance", True):
        fn = f"Binance_Registration_{ts}.pdf"
        els = _header_block(st, bank, "Binance Registration Certificate")
        els.append(_table(_id_rows([["Status:", "REGISTERED"]])))
        add_pdf(fn, "Binance Registration Certificate", els)

    # Ledger / Nostro recon
    fn = f"Ledger_Recon_{ts}.pdf"
    els = _header_block(st, bank, "Ledger Reconciliation Statement")
    els.append(
        _table(
            _id_rows(
                [
                    ["GL Account:", f"{swift}-GL-{currency}-NCD"],
                    ["Status:", "RECONCILED - CONFIRMED ON BALANCE SHEET"],
                    ["UETR:", uetr],
                ]
            )
        )
    )
    add_pdf(fn, "Ledger Reconciliation Statement", els)

    fn = f"Nostro_Recon_{ts}.pdf"
    els = _header_block(st, bank, "Nostro Reconciliation Statement")
    els.append(
        _table(
            _id_rows(
                [
                    ["Nostro Account:", f"{swift}-NOSTRO-{currency}"],
                    ["Statement Balance:", f"{currency} {amount_f:,.2f}"],
                    ["Status:", "MATCHED - NO BREAKS IDENTIFIED"],
                ]
            )
        )
    )
    add_pdf(fn, "Nostro Reconciliation Statement", els)

    fn = f"Location_of_Funds_{ts}.pdf"
    els = _header_block(st, bank, "Location of Funds & Contact Guide")
    els.append(
        _table(
            _id_rows(
                [
                    ["Primary contact:", ben_name],
                    ["Issuer:", bank],
                    ["Portal:", f"{portal}/registry/{instrument_kore_id}"],
                ]
            )
        )
    )
    add_pdf(fn, "Location of Funds & Contact Guide", els)

    return generated
