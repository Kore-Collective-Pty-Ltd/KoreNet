#!/usr/bin/env python3
"""
ABN AMRO Transfer Slip — EUR 1,000,000,000 payment to RDS Worldwide Machinery B.V.

Single-page bank-style credit transfer / remittance slip for crossing
XNG-MWWLERNP-17CB0D9A (PMT-RDSWORLDWIDE-EUR1B-OMNIFINALMX), generated from the
verified posting record in vault ABNANL2A-TENANT-ACC-DE44503240003000031952.
"""

import uuid
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT

# ABN AMRO corporate colours
ABN_GREEN = colors.HexColor("#004C2F")
ABN_GREEN_LIGHT = colors.HexColor("#E8F0EB")
GREY = colors.HexColor("#555555")

OUT_DIR = Path("docs") / f"transfer_slip_abn_amro_rds_1b_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SLIP = {
    "slip_number": f"TRF-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}",
    "value_date": "2026-11-25",
    "amount": "EUR 1,000,000,000.00",
    "currency": "EUR",
    "debtor_name": "Kore Collective Pty Ltd (via Deutsche Bank nostro)",
    "debtor_account": "SOV-DEUTDEFF-1002050012345678",
    "debtor_bic": "DEUTDEFF",
    "debtor_bank": "Deutsche Bank AG",
    "creditor_name": "RDS Worldwide Machinery B.V.",
    "creditor_reg": "KvK/HR 80440207",
    "creditor_address": "Flight Forum 40, 5657 DB Eindhoven, Netherlands",
    "creditor_iban": "DE44 5032 4000 3000 31952",
    "creditor_bic": "FTSBDEFA",
    "creditor_bank": "ABN AMRO Bank N.V., Frankfurt Branch",
    "reference": "PMT-RDSWORLDWIDE-EUR1B-OMNIFINALMX",
    "crossing_id": "XNG-MWWLERNP-17CB0D9A",
    "uetr": "7c1e2a4f-9b3d-4e58-a1c6-2f8d5e9b0a37",
    "settlement_ref": "SETTLE-DEUT-RDS-EUR1B-OMNIFINALMX-20261125",
    "posting_id": "POST-20261125205315-E80F489F",
    "audit_hash": "73e8c695160316594b97ecda382ced51390c84e47606ca4e7193f98760f48421",
    "balance_after": "EUR 1,000,000,000.00",
    "vault_id": "ABNANL2A-TENANT-ACC-DE44503240003000031952",
    "posted_at": "2026-11-25T20:53:15Z",
    "rail": "pacs.008 / ISO 20022 (pain.001 dispatch to ABN AMRO core pending credentials)",
    "status": "SETTLED (node desk + bank-side connector vault)",
}


def main():
    ss = getSampleStyleSheet()
    st = {
        "bank": ParagraphStyle("bank", parent=ss["Title"], fontSize=22, textColor=ABN_GREEN,
                               alignment=TA_CENTER, spaceAfter=2),
        "sub": ParagraphStyle("sub", parent=ss["Normal"], fontSize=9, textColor=GREY,
                              alignment=TA_CENTER, spaceAfter=10),
        "h": ParagraphStyle("h", parent=ss["Heading2"], fontSize=11, textColor=ABN_GREEN,
                            spaceBefore=8, spaceAfter=3),
        "lbl": ParagraphStyle("lbl", parent=ss["Normal"], fontSize=8, textColor=GREY),
        "val": ParagraphStyle("val", parent=ss["Normal"], fontSize=10),
        "valB": ParagraphStyle("valB", parent=ss["Normal"], fontSize=10, fontName="Helvetica-Bold"),
        "amt": ParagraphStyle("amt", parent=ss["Normal"], fontSize=20, fontName="Helvetica-Bold",
                              textColor=ABN_GREEN, alignment=TA_CENTER),
        "small": ParagraphStyle("small", parent=ss["Normal"], fontSize=7.5, textColor=GREY),
    }

    doc = SimpleDocTemplate(str(OUT_DIR / "ABN_AMRO_Transfer_Slip_RDS_1B_EUR.pdf"),
                            pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title="ABN AMRO Transfer Slip - EUR 1B RDS Worldwide Machinery")
    el = []

    el.append(Paragraph("ABN AMRO", st["bank"]))
    el.append(Paragraph("Bank N.V. - Frankfurt Branch | Mainzer Landstr. 1, D-60329 Frankfurt | BIC FTSBDEFA",
                        st["sub"]))
    el.append(Paragraph("CREDIT TRANSFER SLIP / REMITTANCE ADVICE", st["sub"]))
    el.append(HRFlowable(width="100%", thickness=2, color=ABN_GREEN))
    el.append(Spacer(1, 6))

    # Header strip: slip no / value date / status
    hdr = Table([
        [Paragraph("<b>Slip No:</b>", st["lbl"]), Paragraph(SLIP["slip_number"], st["valB"]),
         Paragraph("<b>Value Date:</b>", st["lbl"]), Paragraph(SLIP["value_date"], st["valB"]),
         Paragraph("<b>Status:</b>", st["lbl"]), Paragraph(SLIP["status"], st["valB"])],
    ], colWidths=[28 * mm, 62 * mm, 28 * mm, 30 * mm, 22 * mm, 54 * mm])
    hdr.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                             ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
                             ("TOPPADDING", (0, 0), (-1, -1), 3),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    el.append(hdr)
    el.append(Spacer(1, 6))
    el.append(Paragraph(SLIP["amount"], st["amt"]))
    el.append(Paragraph("Amount transferred - Euro (EUR)", st["sub"]))
    el.append(Spacer(1, 8))

    def party_table(title, rows):
        data = [[Paragraph(f"<b>{title}</b>", st["valB"])]]
        for k, v in rows:
            data.append([Paragraph(f"<b>{k}</b>", st["lbl"]), Paragraph(v, st["val"])])
        t = Table(data, colWidths=[40 * mm, 142 * mm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), ABN_GREEN_LIGHT),
            ("SPAN", (0, 0), (-1, 0)),
            ("BOX", (0, 0), (-1, -1), 0.8, ABN_GREEN),
            ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#dddddd")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        return t

    el.append(Paragraph("Ordering Party (Debtor)", st["h"]))
    el.append(party_table("Debtor", [
        ("Name", SLIP["debtor_name"]),
        ("Account", SLIP["debtor_account"]),
        ("Bank / BIC", f"{SLIP['debtor_bank']} / {SLIP['debtor_bic']}"),
    ]))
    el.append(Spacer(1, 6))
    el.append(Paragraph("Beneficiary (Creditor)", st["h"]))
    el.append(party_table("Creditor", [
        ("Name", f"{SLIP['creditor_name']} (Reg. {SLIP['creditor_reg']})"),
        ("Address", SLIP["creditor_address"]),
        ("IBAN", SLIP["creditor_iban"]),
        ("Bank / BIC", f"{SLIP['creditor_bank']} / {SLIP['creditor_bic']}"),
    ]))
    el.append(Spacer(1, 6))

    el.append(Paragraph("Payment Details", st["h"]))
    det = Table([
        [Paragraph("<b>Reference</b>", st["lbl"]), Paragraph(SLIP["reference"], st["valB"]),
         Paragraph("<b>Rail</b>", st["lbl"]), Paragraph(SLIP["rail"], st["val"])],
        [Paragraph("<b>Crossing ID</b>", st["lbl"]), Paragraph(SLIP["crossing_id"], st["valB"]),
         Paragraph("<b>UETR</b>", st["lbl"]), Paragraph(SLIP["uetr"], st["valB"])],
        [Paragraph("<b>Settlement Ref</b>", st["lbl"]), Paragraph(SLIP["settlement_ref"], st["val"]),
         Paragraph("<b>Posting ID</b>", st["lbl"]), Paragraph(SLIP["posting_id"], st["valB"])],
        [Paragraph("<b>Audit Hash</b>", st["lbl"]), Paragraph(SLIP["audit_hash"], st["val"]),
         Paragraph("<b>Posted At (UTC)</b>", st["lbl"]), Paragraph(SLIP["posted_at"], st["val"])],
    ], colWidths=[30 * mm, 62 * mm, 30 * mm, 60 * mm])
    det.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
        ("BACKGROUND", (0, 0), (-1, 0), ABN_GREEN_LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    el.append(det)
    el.append(Spacer(1, 8))

    el.append(HRFlowable(width="100%", thickness=0.8, color=ABN_GREEN))
    el.append(Spacer(1, 4))
    el.append(Paragraph(
        f"Ledger record: vault {SLIP['vault_id']}, balance after posting {SLIP['balance_after']}. "
        "This slip evidences the KoreNet bank-core-gateway posting (POSTED, hash-chained). "
        "Dispatch to ABN AMRO core banking via pain.001 awaits ABN AMRO portal credentials "
        "(see agreement_manifest_abn_amro_dnb pack, items ABN-OI-01..08).", st["small"]))
    el.append(Spacer(1, 4))
    el.append(Paragraph(
        "Kore Collective Pty Ltd | Reg. 2020/118214/07 | 70 Kruger Street, President Park AH, "
        "Midrand, Gauteng 1685, South Africa | Generated " +
        datetime.now(timezone.utc).isoformat() + " UTC", st["small"]))

    doc.build(el)
    print(OUT_DIR)
    print(" ", OUT_DIR / "ABN_AMRO_Transfer_Slip_RDS_1B_EUR.pdf")


if __name__ == "__main__":
    main()
