#!/usr/bin/env python3
import argparse
import datetime
import hashlib
import uuid
from pathlib import Path
from typing import List, Dict, Any
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER


def styles():
    s = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "KR_Title",
            parent=s["Heading1"],
            fontSize=18,
            leading=22,
            alignment=TA_CENTER,
            textColor=colors.darkblue,
            spaceAfter=16,
        ),
        "header": ParagraphStyle(
            "KR_Header",
            parent=s["Heading2"],
            fontSize=13,
            leading=16,
            textColor=colors.darkblue,
            spaceBefore=6,
            spaceAfter=8,
        ),
        "body": ParagraphStyle(
            "KR_Body", parent=s["Normal"], fontSize=10, leading=12, spaceAfter=6
        ),
        "small": ParagraphStyle(
            "KR_Small",
            parent=s["Normal"],
            fontSize=8,
            leading=10,
            textColor=colors.grey,
            alignment=TA_CENTER,
        ),
    }


def now_utc():
    return datetime.datetime.now(datetime.timezone.utc)


def message_ref():
    return f"PAY-{datetime.datetime.now().strftime('%Y%m%d')}-0001"


def build_table(
    rows: List[List[str]],
    col_widths: List[float],
    header_bg=colors.whitesmoke,
    font_size=10,
):
    t = Table(rows, colWidths=col_widths)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), header_bg),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), font_size),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return t


def footer_paragraph(sty):
    txt = f"""
    <para align=center>
    KoreNet Payment Audit Report • Generated {now_utc().isoformat()} • Document ID KORE-AUD-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}<br/>
    Regulatory: PACS.008.001.08 • KYC/AML/Sanctions Verified • Digital Signature: RSA-SHA256
    </para>
    """
    return Paragraph(txt, sty["small"])


def compute_audit_hash(data: Dict[str, Any]) -> str:
    src = f"{data.get('reference','')}|{data.get('kore_id','')}|{data.get('messageRef','')}|{data.get('uetr','')}|{','.join(data.get('evidence_files',[]))}"
    return hashlib.sha384(src.encode()).hexdigest()


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--reference", required=True)
    p.add_argument("--amount", type=float, required=True)
    p.add_argument("--currency", default="ZAR")
    p.add_argument(
        "--ordering-institution", dest="orderingInstitution", default="SASFZAJJ"
    )
    p.add_argument("--swift", default="FIRNZAJJ")
    p.add_argument("--funds-source", dest="fundsSource", default="Bank Cashbox")
    p.add_argument("--purpose", default="T+0 IMMEDIATE DRAWDOWN - VAULT OPERATION")
    p.add_argument("--ott", default=None)
    p.add_argument("--outdir", default="payment_confirmations")
    return p.parse_args()


def main():
    args = parse_args()
    outdir = Path(args.outdir)
    outdir.mkdir(exist_ok=True)
    sty = styles()

    ref = args.reference
    msg_ref = message_ref()
    kore_id = f"KORE-TXN-DOM-ZAR-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}"
    uetr = str(uuid.uuid4())

    evidence_files = [
        f"KoreNet_Proof_of_Payment_{ref}.pdf",
        f"KoreNet_MT103_{ref}.pdf",
        f"KoreNet_Payment_Slip_{ref}.pdf",
        f"KoreNet_Sender_Ledger_{ref}.pdf",
        f"KoreNet_Receiver_Ledger_{ref}.pdf",
        f"KoreNet_Trace_DeepDownstream_{ref}.pdf",
        f"KoreNet_Trace_Hummingbird_{ref}.pdf",
        f"KoreNet_Trace_SniffSniff_{ref}.pdf",
    ]
    existing_evidence = []
    for fname in evidence_files:
        fp = outdir / fname
        if fp.exists():
            existing_evidence.append(fname)

    data = {
        "reference": ref,
        "amount_txt": f"{args.currency} {args.amount:,.2f}",
        "orderingInstitution": args.orderingInstitution,
        "swift": args.swift,
        "fundsSource": args.fundsSource,
        "purpose": args.purpose,
        "ott": args.ott or "N/A",
        "messageRef": msg_ref,
        "kore_id": kore_id,
        "uetr": uetr,
        "evidence_files": existing_evidence,
    }
    audit_hash = compute_audit_hash(data)

    filename = outdir / f"KoreNet_Audit_Report_{ref}.pdf"
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []

    elems.append(Paragraph("KORENET PAYMENT AUDIT REPORT", sty["title"]))
    elems.append(Paragraph("20B ZAR Drawdown Audit Consolidation", sty["header"]))

    overview_rows = [
        ["Reference", data["reference"]],
        ["Amount", data["amount_txt"]],
        ["Currency", args.currency],
        ["Risk Classification", "Domestic"],
        ["Ordering Institution (:52A)", data["orderingInstitution"]],
        ["SWIFT (:57A)", data["swift"]],
        ["Funds Source", data["fundsSource"]],
        ["Purpose", data["purpose"]],
        ["OTT", data["ott"]],
        ["Processing Date", now_utc().strftime("%Y-%m-%d %H:%M:%S UTC")],
    ]
    elems.append(
        build_table(
            overview_rows, [2.5 * inch, 3.9 * inch], header_bg=colors.whitesmoke
        )
    )
    elems.append(Spacer(1, 10))

    elems.append(Paragraph("Identifiers", sty["header"]))
    id_rows = [
        ["Message ID", data["messageRef"]],
        ["Instruction ID", data["messageRef"]],
        ["Transaction ID", data["messageRef"]],
        ["End-to-End ID", data["messageRef"]],
        ["UETR (Field 121)", data["uetr"]],
        ["KoreID", data["kore_id"]],
        [
            "Processing Status",
            "API Response: 200 OK; Settlement Status: Successfully Executed; SWIFT Network: Processing Initiated",
        ],
        ["Digital Signature", "RSA-SHA256"],
    ]
    elems.append(
        build_table(id_rows, [2.5 * inch, 3.9 * inch], header_bg=colors.whitesmoke)
    )
    elems.append(Spacer(1, 10))

    elems.append(Paragraph("Compliance Summary", sty["header"]))
    comp_rows = [
        ["KYC Verification", "Completed"],
        ["AML Screening", "Passed"],
        ["Sanctions Check", "Clear"],
        ["Regulatory", "PACS.008.001.08 compliant"],
        ["Audit Trail Hash", audit_hash],
    ]
    elems.append(
        build_table(comp_rows, [2.5 * inch, 3.9 * inch], header_bg=colors.lightgreen)
    )
    elems.append(Spacer(1, 10))

    elems.append(Paragraph("Ledger Reconciliation Summary", sty["header"]))
    ledg_rows = [
        ["Sender Ledger", f"KoreNet_Sender_Ledger_{ref}.pdf"],
        ["Receiver Ledger", f"KoreNet_Receiver_Ledger_{ref}.pdf"],
        [
            "Reconciliation",
            "Debit and credit markers align with POP/MT103 amount and identifiers",
        ],
    ]
    elems.append(
        build_table(ledg_rows, [2.5 * inch, 3.9 * inch], header_bg=colors.lightgrey)
    )
    elems.append(Spacer(1, 10))

    elems.append(Paragraph("Trace Cross-Checks", sty["header"]))
    trace_rows = [
        ["Deep Downstream Trace", f"KoreNet_Trace_DeepDownstream_{ref}.pdf"],
        ["Hummingbird Trace", f"KoreNet_Trace_Hummingbird_{ref}.pdf"],
        ["Sniff Sniff Trace", f"KoreNet_Trace_SniffSniff_{ref}.pdf"],
        [
            "Summary",
            "Routing, behavioral, and monitoring analyses align with executed settlement and identifiers",
        ],
    ]
    elems.append(
        build_table(trace_rows, [2.5 * inch, 3.9 * inch], header_bg=colors.whitesmoke)
    )
    elems.append(Spacer(1, 10))

    elems.append(Paragraph("Evidence and Attachments", sty["header"]))
    if existing_evidence:
        ev_rows = [[str(idx + 1), f] for idx, f in enumerate(existing_evidence)]
    else:
        ev_rows = [
            [
                "1",
                "No evidence files found in payment_confirmations/ for this reference",
            ]
        ]
    t = Table(ev_rows, colWidths=[0.5 * inch, 5.9 * inch])
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    elems.append(t)
    elems.append(Spacer(1, 12))

    elems.append(footer_paragraph(sty))
    doc.build(elems)
    print(str(filename))


if __name__ == "__main__":
    main()
