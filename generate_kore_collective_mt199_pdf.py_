#!/usr/bin/env python3
import argparse
import json
import os
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from branding.kore_collective_branding import on_first_page, on_later_pages


def styleset():
    s = getSampleStyleSheet()
    s.add(
        ParagraphStyle(
            name="TitleK", parent=s["Title"], textColor=colors.HexColor("#003366")
        )
    )
    s.add(
        ParagraphStyle(
            name="H2K", parent=s["Heading2"], textColor=colors.HexColor("#003366")
        )
    )
    s.add(
        ParagraphStyle(name="NormalSmall", parent=s["Normal"], fontSize=9, leading=12)
    )
    return s


def kv_table(rows):
    t = Table(rows, colWidths=[2.2 * inch, 4.6 * inch])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.whitesmoke, colors.lightgrey],
                ),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return t


def build_pdf(input_json_path, out_pdf_path):
    with open(input_json_path, "r") as f:
        data = json.load(f)
    req = data.get("request", {})
    msg = req.get("mt199Message", {})
    meta = msg.get("meta", {})
    hdr = msg.get("messageHeader", {})
    txt = msg.get("messageText", {})
    mode = data.get("mode", "offline")
    responses = data.get("responses", [])

    s = styleset()
    doc = SimpleDocTemplate(out_pdf_path, pagesize=A4)
    elems = []

    elems.append(
        Paragraph("Kore Collective – Official SWIFT MT199 Confirmation", s["TitleK"])
    )
    elems.append(Spacer(1, 8))
    elems.append(
        Paragraph(
            f"Generation Time: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
            s["NormalSmall"],
        )
    )
    elems.append(
        Paragraph(
            f"Status: {'Online Confirmation' if mode=='online' else 'Offline Generation – Awaiting Server Confirmation'}",
            s["NormalSmall"],
        )
    )
    elems.append(Spacer(1, 12))

    rows_mt199 = [
        ["Message Type", msg.get("messageType", "")],
        ["UETR", meta.get("uetr", "")],
        ["Transaction Ref", meta.get("transaction_ref", "")],
        ["Amount", f"{meta.get('currency','')} {int(meta.get('amount',0)):,}"],
        ["Bank", meta.get("bank", "")],
        ["Receiver BIC", meta.get("swift", "")],
        [
            "Beneficiary",
            f"{meta.get('beneficiary_name','')} / {meta.get('beneficiary_account','')}",
        ],
    ]
    elems.append(Paragraph("MT199 Summary", s["H2K"]))
    elems.append(kv_table([["Field", "Value"]] + rows_mt199))
    elems.append(Spacer(1, 10))

    rows_hdr = [
        [
            "Application Header.messageType",
            hdr.get("applicationHeader", {}).get("messageType", ""),
        ],
        [
            "Application Header.destinationAddress",
            hdr.get("applicationHeader", {}).get("destinationAddress", ""),
        ],
        [
            "User Header.serviceIdentifier",
            hdr.get("userHeader", {}).get("serviceIdentifier", ""),
        ],
        [
            "User Header.messageUserReference",
            hdr.get("userHeader", {}).get("messageUserReference", ""),
        ],
    ]
    elems.append(Paragraph("SWIFT Headers", s["H2K"]))
    elems.append(kv_table([["Field", "Value"]] + rows_hdr))
    elems.append(Spacer(1, 10))

    rows_txt = [
        ["20", txt.get("field20", "")],
        ["21", txt.get("field21", "")],
        ["25", txt.get("field25", "")],
        ["32A", txt.get("field32A", "")],
        ["50K", txt.get("field50K", "")],
        ["57A", txt.get("field57A", "")],
        ["59", txt.get("field59", "")],
        ["70", txt.get("field70", "")],
        ["71A", txt.get("field71A", "")],
        ["72", txt.get("field72", "")],
    ]
    elems.append(Paragraph("SWIFT MT199 Fields", s["H2K"]))
    elems.append(kv_table([["Field", "Value"]] + rows_txt))
    elems.append(Spacer(1, 10))

    elems.append(Paragraph("Nudge/Force Credit Metadata", s["H2K"]))
    nud = msg.get("nudgeInstructions", {})
    rows_nudge = [
        ["Nudge Type", nud.get("nudgeType", "")],
        ["Priority", nud.get("priority", "")],
        ["Force Execution", str(nud.get("forceExecution", ""))],
        ["Account Nudge", str(nud.get("accountNudge", ""))],
        ["Settlement Instruction", nud.get("settlementInstruction", "")],
    ]
    elems.append(kv_table([["Field", "Value"]] + rows_nudge))
    elems.append(Spacer(1, 10))

    if responses:
        elems.append(Paragraph("API Responses", s["H2K"]))
        rows_resp = [["Endpoint", "Code", "Status"]]
        for r in responses:
            rows_resp.append(
                [r.get("endpoint", ""), str(r.get("code", "")), r.get("status", "")]
            )
        elems.append(kv_table(rows_resp))
        elems.append(Spacer(1, 10))

    elems.append(PageBreak())
    elems.append(Paragraph("Kore Collective Payment Confirmation", s["H2K"]))
    elems.append(
        Paragraph(
            "This document records the details of the MT199 nudge and force credit instruction issued for the Equity Bank 10,000,000 USD operation.",
            s["NormalSmall"],
        )
    )

    doc.build(elems, onFirstPage=on_first_page, onLaterPages=on_later_pages)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input-json", required=True)
    ap.add_argument("--out-pdf", required=True)
    args = ap.parse_args()
    build_pdf(args.input_json, args.out_pdf)
    print(args.out_pdf)


if __name__ == "__main__":
    main()
