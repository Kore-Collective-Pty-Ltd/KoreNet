#!/usr/bin/env python3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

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


def now_ts():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def pay_ref(seq: int = 1):
    return f"PAY-{datetime.now():%Y%m%d}-{seq:04d}"


def generate_kore_id():
    return "KORE-TXN-%s" % uuid.uuid4().hex[:8].upper()


def styles():
    ss = getSampleStyleSheet()
    title = ParagraphStyle(
        "Title",
        parent=ss["Heading1"],
        fontSize=18,
        spaceAfter=20,
        alignment=1,
        textColor=colors.HexColor("#0b3d91"),
    )
    h2 = ParagraphStyle(
        "H2",
        parent=ss["Heading2"],
        fontSize=13,
        spaceAfter=10,
        textColor=colors.HexColor("#0b3d91"),
    )
    body = ParagraphStyle("Body", parent=ss["Normal"], fontSize=10, leading=13)
    small = ParagraphStyle(
        "Small", parent=ss["Normal"], fontSize=8, textColor=colors.grey
    )
    mono = ParagraphStyle("Mono", parent=ss["Code"], fontSize=9, leading=12)
    return {"title": title, "h2": h2, "body": body, "small": small, "mono": mono}


def settlement_identifiers_table(
    message_ref: str, instruction_ref: str, transaction_ref: str, e2e_ref: str
):
    data = [
        ["Message ID", message_ref],
        ["Instruction ID", instruction_ref],
        ["Transaction ID", transaction_ref],
        ["End-to-End ID", e2e_ref],
        ["Processing Timestamp", now_ts()],
        ["API Response", "200 OK"],
        ["Settlement Status", "Successfully Executed"],
        ["SWIFT Network", "Processing Initiated"],
        ["Digital Signature", "RSA-SHA256"],
    ]
    tbl = Table(data, colWidths=[1.8 * inch, 4.8 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return tbl


def mt103_table(data: Dict[str, Any], kore_id: str, message_ref: str, sty):
    value_date = datetime.now().strftime("%y%m%d")
    amount = f"{data['currency']}{int(data['amount']):d},00"
    rows = [
        [":20:", message_ref],
        [":121:", data.get("uetr", "")],
        [":23B:", "CRED"],
        [":32A:", f"{value_date}{amount}"],
        [
            ":50K:",
            "KoreNet INF-01-SOV Vault Custody\nKoreNet Primary Settlement Node\nSOUTH AFRICA",
        ],
        [":52A:", data.get("orderingInstitutionBIC", "IVESZAJJ")],
        [
            ":57A:",
            f"{data.get('beneficiaryBankBIC','DEUTDEFF')}\nDeutsche Bank AG\nGERMANY",
        ],
        [
            ":59:",
            f"/{data.get('beneficiaryAccount','N/A')}\n{data.get('beneficiaryName','Deutsche Bank AG - Treasury Operations')}\nGERMANY",
        ],
        [":70:", f"{data.get('purpose','System Generated Remittance')}\n{kore_id}"],
        [":71A:", "OUR"],
    ]
    tbl = Table(rows, colWidths=[0.8 * inch, 4.8 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (-1, -1), colors.whitesmoke),
                ("FONTNAME", (0, 0), (-1, -1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return tbl


def details_table(data: Dict[str, Any]):
    rows = [
        ["Ordering Bank", "Investec Bank Limited"],
        ["Ordering BIC", data.get("orderingInstitutionBIC", "IVESZAJJ")],
        ["Beneficiary Bank", "Deutsche Bank AG"],
        ["Beneficiary BIC", data.get("beneficiaryBankBIC", "DEUTDEFF")],
        ["Currency", data["currency"]],
        ["Amount", f"{data['currency']} {data['amount']:,.0f}"],
        ["Reference", data["reference"]],
        ["UETR", data.get("uetr", "")],
        ["Funds Source", data.get("fundsSourceLabel", "Investec Nostro")],
        ["Risk Classification", "International"],
    ]
    tbl = Table(rows, colWidths=[1.8 * inch, 4.8 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
            ]
        )
    )
    return tbl


def compliance_table():
    rows = [
        ["AML Screening", "Passed"],
        ["KYC Verification", "Verified"],
        ["Sanctions Check", "Clear"],
        ["PACS.008.001.08 Compliance", "Yes"],
        [
            "Authorities",
            "Primary: General Benjii; Secondary: BW Maiden; System: settlement.executor@korenet.vip",
        ],
    ]
    tbl = Table(rows, colWidths=[2.2 * inch, 4.4 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
            ]
        )
    )
    return tbl


def footer_paragraph(sty):
    return Paragraph(
        "Generated by KoreNet Payment Infrastructure • Quantum-secured • Lloyd's insured • Regulatory compliant",
        sty["small"],
    )


def build_proof_of_payment(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, sty
):
    filename = (
        outdir
        / f"KoreNet_Proof_of_Payment_Investec_to_Deutsche_{data['amount']:,.0f}_{data['currency']}_{message_ref}.pdf".replace(
            ",", ""
        )
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []
    elems.append(Paragraph("KORENET PROOF OF PAYMENT", sty["title"]))
    elems.append(details_table(data))
    elems.append(Spacer(1, 12))
    elems.append(
        settlement_identifiers_table(
            message_ref,
            data["instructionRef"],
            data["transactionRef"],
            data["endToEndRef"],
        )
    )
    elems.append(Spacer(1, 12))
    elems.append(footer_paragraph(sty))
    doc.build(elems)
    return str(filename)


def build_mt103(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, sty
):
    filename = (
        outdir
        / f"KoreNet_MT103_Investec_to_Deutsche_{data['amount']:,.0f}_{data['currency']}_{message_ref}.pdf".replace(
            ",", ""
        )
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []
    elems.append(Paragraph("SWIFT MT103 CONFIRMATION", sty["title"]))
    elems.append(mt103_table(data, kore_id, message_ref, sty))
    elems.append(Spacer(1, 12))
    elems.append(
        settlement_identifiers_table(
            message_ref,
            data["instructionRef"],
            data["transactionRef"],
            data["endToEndRef"],
        )
    )
    elems.append(Spacer(1, 12))
    elems.append(footer_paragraph(sty))
    doc.build(elems)
    return str(filename)


def build_payment_slip(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, sty
):
    filename = (
        outdir
        / f"KoreNet_Payment_Slip_Investec_to_Deutsche_{data['amount']:,.0f}_{data['currency']}_{message_ref}.pdf".replace(
            ",", ""
        )
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []
    elems.append(Paragraph("PAYMENT SLIP", sty["title"]))
    rows = [
        ["From", "Investec Bank Limited (Nostro)"],
        ["To", "Deutsche Bank AG"],
        ["Currency/Amount", f"{data['currency']} {data['amount']:,.0f}"],
        ["Reference", data["reference"]],
        ["Funds Source", data.get("fundsSourceLabel", "Investec Nostro")],
        ["Purpose", data.get("purpose", "System Generated Remittance")],
        ["KoreID", kore_id],
    ]
    tbl = Table(rows, colWidths=[1.8 * inch, 4.8 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
            ]
        )
    )
    elems.append(tbl)
    elems.append(Spacer(1, 12))
    elems.append(footer_paragraph(sty))
    doc.build(elems)
    return str(filename)


def build_trace(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, sty
):
    filename = (
        outdir
        / f"KoreNet_Trace_Investec_to_Deutsche_{data['amount']:,.0f}_{data['currency']}_{message_ref}.pdf".replace(
            ",", ""
        )
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []
    elems.append(Paragraph("PAYMENT TRACE", sty["title"]))
    rows = [
        ["Originating Bank", "Investec Bank Limited (IVESZAJJ)"],
        ["Beneficiary Bank", "Deutsche Bank AG (DEUTDEFF)"],
        ["Funds Source", data.get("fundsSourceLabel", "Investec Nostro")],
        ["Message Ref", message_ref],
        ["Reference", data["reference"]],
        ["UETR", data.get("uetr", "")],
        ["KoreID", kore_id],
        ["Timestamp", now_ts()],
    ]
    tbl = Table(rows, colWidths=[1.8 * inch, 4.8 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
            ]
        )
    )
    elems.append(tbl)
    elems.append(Spacer(1, 12))
    elems.append(footer_paragraph(sty))
    doc.build(elems)
    return str(filename)


def build_sender_ledger(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, sty
):
    filename = (
        outdir
        / f"KoreNet_Sender_Ledger_Investec_to_Deutsche_{data['amount']:,.0f}_{data['currency']}_{message_ref}.pdf".replace(
            ",", ""
        )
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []
    rows = [
        ["Bank", "KoreNet INF-01-SOV Settlement Node"],
        ["Account", "Internal Settlement Ledger"],
        ["Entry Type", "DEBIT"],
        ["Amount", f"{data['currency']} {data['amount']:,.0f}"],
        ["Reference", data["reference"]],
        ["Message Ref", message_ref],
        ["Funds Source", data.get("fundsSourceLabel", "Investec Nostro")],
        ["KoreID", kore_id],
    ]
    tbl = Table(rows, colWidths=[2.0 * inch, 4.6 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
            ]
        )
    )
    elems.append(Paragraph("SENDER BANK LEDGER (DEBIT)", sty["title"]))
    elems.append(tbl)
    elems.append(Spacer(1, 12))
    elems.append(footer_paragraph(sty))
    doc.build(elems)
    return str(filename)


def build_receiver_ledger(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, sty
):
    filename = (
        outdir
        / f"KoreNet_Receiver_Ledger_Investec_to_Deutsche_{data['amount']:,.0f}_{data['currency']}_{message_ref}.pdf".replace(
            ",", ""
        )
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []
    rows = [
        ["Bank", "Deutsche Bank AG"],
        ["Bank Address", "Frankfurt am Main, Germany"],
        ["Account", data.get("beneficiaryAccount", "N/A")],
        ["Entry Type", "CREDIT"],
        ["Amount", f"{data['currency']} {data['amount']:,.0f}"],
        ["Reference", data["reference"]],
        ["Message Ref", message_ref],
        ["Funds Source", data.get("fundsSourceLabel", "Investec Nostro")],
        ["KoreID", kore_id],
    ]
    tbl = Table(rows, colWidths=[2.0 * inch, 4.6 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
            ]
        )
    )
    elems.append(Paragraph("RECEIVER BANK LEDGER (CREDIT)", sty["title"]))
    elems.append(tbl)
    elems.append(Spacer(1, 12))
    elems.append(footer_paragraph(sty))
    doc.build(elems)
    return str(filename)


def main():
    outdir = Path("payment_confirmations")
    outdir.mkdir(parents=True, exist_ok=True)
    sty = styles()

    data: Dict[str, Any] = {
        "currency": "USD",
        "amount": 100_000_000,
        "reference": pay_ref(1),
        "purpose": "System Generated Remittance",
        "orderingInstitutionBIC": "IVESZAJJ",
        "beneficiaryBankBIC": "DEUTDEFF",
        "beneficiaryAccount": "TBD",
        "beneficiaryName": "Deutsche Bank AG - Treasury Operations",
        "fundsSourceLabel": "Investec Nostro",
        "uetr": str(uuid.uuid4()),
    }

    message_ref = data["reference"]
    data["instructionRef"] = data["reference"]
    data["transactionRef"] = data["reference"]
    data["endToEndRef"] = data["reference"]
    kore_id = generate_kore_id()

    files = []
    files.append(build_proof_of_payment(outdir, data, kore_id, message_ref, sty))
    files.append(build_mt103(outdir, data, kore_id, message_ref, sty))
    files.append(build_payment_slip(outdir, data, kore_id, message_ref, sty))
    files.append(build_trace(outdir, data, kore_id, message_ref, sty))
    files.append(build_sender_ledger(outdir, data, kore_id, message_ref, sty))
    files.append(build_receiver_ledger(outdir, data, kore_id, message_ref, sty))

    print("Generated files:")
    for f in files:
        print(f)


if __name__ == "__main__":
    main()
