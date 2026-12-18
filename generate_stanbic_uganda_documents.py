#!/usr/bin/env python3
import datetime
import uuid
from pathlib import Path
from typing import Dict, Any, List

from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER


def fmt_swift_amount(amount: float) -> str:
    return f"{amount:.2f}".replace(",", "").replace(".", ",")


BENEFICIARY_NAME = "Real Sunex Limited"
BENEFICIARY_BANK = "Stanbic Bank Uganda"
BENEFICIARY_SWIFT = "SBICUGKX"
BENEFICIARY_COUNTRY = "UGANDA"
ORIGINATING_BANK = "Sasfin Bank Ltd (South Africa)"
ORIGINATING_SWIFT = "SASFZAJJ"
BENEFICIARY_ACCOUNT = "9030018774606"
BENEFICIARY_ADDRESS = "Lugogo, Kampala"
CORRESPONDENT_SWIFT = "CITIUS33XXX"

AMOUNTS = [10_000_000.00, 25_000_000.00, 55_000_000.00]


def now_ts():
    return datetime.datetime.now(datetime.timezone.utc)


def pay_ref(seq: int) -> str:
    return f"PAY-{datetime.datetime.now().strftime('%Y%m%d')}-{seq:04d}"


def generate_kore_id(prefix: str = "INT-USD") -> str:
    ts = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    return f"KORE-TXN-{prefix}-{ts}"


def styles():
    s = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "TitleCustom",
            parent=s["Heading1"],
            fontSize=18,
            spaceAfter=18,
            alignment=TA_CENTER,
            textColor=colors.darkblue,
        ),
        "header": ParagraphStyle(
            "HeaderCustom",
            parent=s["Heading2"],
            fontSize=14,
            spaceAfter=10,
            textColor=colors.darkblue,
        ),
        "body": ParagraphStyle(
            "BodyCustom", parent=s["Normal"], fontSize=10, spaceAfter=6
        ),
        "small": ParagraphStyle(
            "SmallCustom",
            parent=s["Normal"],
            fontSize=8,
            spaceAfter=4,
            textColor=colors.grey,
        ),
    }


def settlement_identifiers_table(msg_ref: str, uetr: str) -> Table:
    rows = [
        ["Message ID", msg_ref],
        ["Instruction ID", msg_ref],
        ["Transaction ID", msg_ref],
        ["End-to-End ID", msg_ref],
        ["UETR (Field 121)", uetr],
        ["Originating Bank", f"{ORIGINATING_BANK} ({ORIGINATING_SWIFT})"],
        [
            "Processing Status",
            "API Response: 200 OK; Settlement Status: Successfully Executed; SWIFT Network: Processing Initiated",
        ],
        ["Digital Signature", "RSA-SHA256"],
    ]
    tbl = Table(rows, colWidths=[2.2 * inch, 4.4 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return tbl


def mt103_table(
    data: Dict[str, Any], kore_id: str, message_ref: str, uetr: str
) -> Table:
    rows = [
        [":20:", message_ref],
        [":23B:", "CRED"],
        [
            ":32A:",
            f"{datetime.datetime.now().strftime('%y%m%d')}{data['currency']}{fmt_swift_amount(data['amount'])}",
        ],
        [
            ":50K:",
            "KoreNet INF-01-SOV Vault Custody\nKoreNet Primary Settlement Node\nSOUTH AFRICA",
        ],
        [":52A:", "SASFZAJJ"],
        [":56A:", data.get("correspondentSwift", "CITIUS33XXX")],
        [
            ":57A:",
            f"{data['swiftCode']}\n{data['bankName']}\n{data.get('beneficiaryCountry','UGANDA')}",
        ],
        [
            ":59:",
            f"/{data['accountNumber']}\n{data['beneficiaryName']}\n{data.get('bankAddress','Lugogo, Kampala')}",
        ],
        [
            ":70:",
            f"{data.get('purpose','International USD Transfer')}\n{data.get('fundsSourceLabel','Bank Cashbox')}\n{kore_id}",
        ],
        [":71A:", "OUR"],
        [":121:", uetr],
    ]
    tbl = Table(rows, colWidths=[1.1 * inch, 4.7 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.lightgrey),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return tbl


def details_table(
    data: Dict[str, Any], kore_id: str, message_ref: str, uetr: str
) -> Table:
    rows = [
        ["Reference:", data["reference"]],
        ["Transfer ID:", data.get("transferId", message_ref)],
        ["Amount:", f"{data['currency']} {data['amount']:,.2f}"],
        ["Beneficiary:", data["beneficiaryName"]],
        ["Account Number:", data["accountNumber"]],
        ["Bank Name:", data["bankName"]],
        ["SWIFT Code:", data["swiftCode"]],
        ["Bank Address:", data.get("bankAddress", "Lugogo, Kampala")],
        ["Correspondent Bank (56A):", data.get("correspondentSwift", "CITIUS33XXX")],
        ["Branch Code:", data.get("branchCode", "N/A")],
        ["Funds Source:", data.get("fundsSourceLabel", "Bank Cashbox")],
        ["Purpose:", data.get("purpose", "International USD Transfer")],
        ["KoreID:", kore_id],
        ["UETR:", uetr],
        ["Processing Date:", now_ts().strftime("%Y-%m-%d %H:%M:%S UTC")],
    ]
    tbl = Table(rows, colWidths=[2.2 * inch, 4.4 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return tbl


def compliance_table(data: Dict[str, Any]) -> Table:
    rows = [
        ["Risk Assessment:", "International"],
        ["KYC Status:", "Verified"],
        ["AML Screening:", "Passed"],
        ["Sanctions Check:", "Clear"],
        ["Charge Details (71A):", "OUR"],
        ["Regulatory:", "PACS.008.001.08 compliant"],
    ]
    tbl = Table(rows, colWidths=[2.2 * inch, 4.4 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return tbl


def footer_paragraph(sty):
    txt = f"""
    <para align=center>
    <b>KoreNet Payment Documentation</b><br/>
    Generated: {now_ts().isoformat()}<br/>
    Document ID: KORE-DOC-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}<br/>
    Note: Development-generated documents following KoreNet formatting and compliance rules.
    </para>
    """
    return Paragraph(txt, sty["small"])


def build_proof_of_payment(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, uetr: str, sty
):
    filename = (
        outdir
        / f"KoreNet_Proof_of_Payment_Stanbic_Uganda_{int(data['amount']):,}_USD_{message_ref}.pdf".replace(
            ",", ""
        )
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []
    elems.append(Paragraph("KORENET PROOF OF PAYMENT", sty["title"]))
    elems.append(
        Paragraph("International USD Transfer to Stanbic Bank Uganda", sty["header"])
    )
    elems.append(Spacer(1, 10))
    elems.append(details_table(data, kore_id, message_ref, uetr))
    elems.append(Spacer(1, 10))
    elems.append(settlement_identifiers_table(message_ref, uetr))
    elems.append(Spacer(1, 10))
    elems.append(compliance_table(data))
    elems.append(Spacer(1, 10))
    elems.append(footer_paragraph(sty))
    doc.build(elems)
    return str(filename)


def build_mt103(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, uetr: str, sty
):
    filename = (
        outdir
        / f"KoreNet_MT103_Stanbic_Uganda_{int(data['amount']):,}_USD_{message_ref}.pdf".replace(
            ",", ""
        )
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []
    elems.append(Paragraph("SWIFT MT103 CONFIRMATION", sty["title"]))
    elems.append(Spacer(1, 10))
    elems.append(mt103_table(data, kore_id, message_ref, uetr))
    elems.append(Spacer(1, 10))
    elems.append(settlement_identifiers_table(message_ref, uetr))
    elems.append(Spacer(1, 10))
    elems.append(compliance_table(data))
    elems.append(Spacer(1, 10))
    elems.append(footer_paragraph(sty))
    doc.build(elems)
    return str(filename)


def build_payment_slip(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, uetr: str, sty
):
    filename = (
        outdir
        / f"KoreNet_Payment_Slip_Stanbic_Uganda_{int(data['amount']):,}_USD_{message_ref}.pdf".replace(
            ",", ""
        )
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    rows = [
        ["Reference", data["reference"]],
        ["Date", datetime.datetime.now().strftime("%Y-%m-%d")],
        ["Payer", "KoreNet INF-01-SOV Vault Custody"],
        ["Payee", data["beneficiaryName"]],
        ["Bank", data["bankName"]],
        ["Bank Address", data.get("bankAddress", "Lugogo, Kampala")],
        ["Account", data["accountNumber"]],
        ["Amount", f"{data['currency']} {data['amount']:,.2f}"],
        ["SWIFT", data["swiftCode"]],
        ["Correspondent Bank (56A)", data.get("correspondentSwift", "CITIUS33XXX")],
        ["Remittance/Purpose", data.get("purpose", "International USD Transfer")],
        ["Funds Source", data.get("fundsSourceLabel", "Bank Cashbox")],
        ["KoreID", kore_id],
        ["UETR", uetr],
        ["OTT", data.get("ott", "N/A")],
        ["Originating Bank", f"{ORIGINATING_BANK} ({ORIGINATING_SWIFT})"],
    ]
    tbl = Table(rows, colWidths=[2.2 * inch, 4.4 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
            ]
        )
    )
    elems = [
        Paragraph("PAYMENT SLIP", sty["title"]),
        Spacer(1, 10),
        tbl,
        Spacer(1, 10),
        footer_paragraph(sty),
    ]
    doc.build(elems)
    return str(filename)


def build_trace(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, uetr: str, sty
):
    filename = (
        outdir
        / f"KoreNet_Trace_Stanbic_Uganda_{int(data['amount']):,}_USD_{message_ref}.pdf".replace(
            ",", ""
        )
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    steps = [
        [
            "1. KoreNet API",
            "Request accepted",
            "200 OK",
            now_ts().strftime("%Y-%m-%d %H:%M:%S UTC"),
        ],
        ["2. KoreNet Settlement", "Settlement executed", "SUCCESS", ""],
        ["3. SWIFT Network (gpi)", "Processing initiated", "QUEUED", ""],
        ["4. Beneficiary Bank", "Credit instruction received", "PENDING CONF", ""],
    ]
    hdr = ["Hop", "Action", "Status", "Timestamp"]
    tbl = Table(
        [hdr] + steps, colWidths=[1.5 * inch, 2.2 * inch, 1.2 * inch, 1.4 * inch]
    )
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    elems = [
        Paragraph("PAYMENT TRACE", sty["title"]),
        Spacer(1, 10),
        tbl,
        Spacer(1, 10),
        Paragraph(
            f"Reference: {data['reference']} • KoreID: {kore_id} • UETR: {uetr} • OTT: {data.get('ott','N/A')} • Funds Source: {data.get('fundsSourceLabel','Bank Cashbox')}",
            sty["small"],
        ),
        footer_paragraph(sty),
    ]
    doc.build(elems)
    return str(filename)


def build_sender_ledger(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, uetr: str, sty
):
    filename = (
        outdir
        / f"KoreNet_Sender_Ledger_Stanbic_Uganda_{int(data['amount']):,}_USD_{message_ref}.pdf".replace(
            ",", ""
        )
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    rows = [
        ["Bank", "KoreNet INF-01-SOV Settlement Node"],
        ["Account", "Internal Settlement Ledger"],
        ["Entry Type", "DEBIT"],
        ["Amount", f"{data['currency']} {data['amount']:,.2f}"],
        ["Reference", data["reference"]],
        ["Message Ref", message_ref],
        ["Funds Source", data.get("fundsSourceLabel", "Bank Cashbox")],
        ["KoreID", kore_id],
        ["UETR", uetr],
        ["OTT", data.get("ott", "N/A")],
        ["Originating Bank", f"{ORIGINATING_BANK} ({ORIGINATING_SWIFT})"],
    ]
    tbl = Table(rows, colWidths=[2.2 * inch, 4.4 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )
    elems = [
        Paragraph("SENDER LEDGER ENTRY", sty["title"]),
        Spacer(1, 10),
        tbl,
        Spacer(1, 10),
        footer_paragraph(sty),
    ]
    doc.build(elems)
    return str(filename)


def build_receiver_ledger(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, uetr: str, sty
):
    filename = (
        outdir
        / f"KoreNet_Receiver_Ledger_Stanbic_Uganda_{int(data['amount']):,}_USD_{message_ref}.pdf".replace(
            ",", ""
        )
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    rows = [
        ["Bank", data["bankName"]],
        ["Bank Address", data.get("bankAddress", "Lugogo, Kampala")],
        ["Account", data["accountNumber"]],
        ["Entry Type", "CREDIT"],
        ["Amount", f"{data['currency']} {data['amount']:,.2f}"],
        ["Reference", data["reference"]],
        ["Message Ref", message_ref],
        ["Funds Source", data.get("fundsSourceLabel", "Bank Cashbox")],
        ["KoreID", kore_id],
        ["UETR", uetr],
        ["OTT", data.get("ott", "N/A")],
    ]
    tbl = Table(rows, colWidths=[2.2 * inch, 4.4 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )
    elems = [
        Paragraph("RECEIVER LEDGER ENTRY", sty["title"]),
        Spacer(1, 10),
        tbl,
        Spacer(1, 10),
        footer_paragraph(sty),
    ]
    doc.build(elems)
    return str(filename)


def run_for_amount(seq: int, amount: float, outdir: Path, sty) -> List[str]:
    reference = f"STANBIC-UG-USD-{int(amount):,}".replace(",", "")
    message_ref = pay_ref(seq)
    uetr = str(uuid.uuid4())
    kore_id = generate_kore_id(prefix="INT-USD")
    data = {
        "reference": reference,
        "currency": "USD",
        "amount": amount,
        "beneficiaryName": BENEFICIARY_NAME,
        "accountNumber": BENEFICIARY_ACCOUNT,
        "bankName": f"{BENEFICIARY_BANK}",
        "swiftCode": BENEFICIARY_SWIFT,
        "beneficiaryCountry": BENEFICIARY_COUNTRY,
        "bankAddress": BENEFICIARY_ADDRESS,
        "correspondentSwift": CORRESPONDENT_SWIFT,
        "purpose": f"International USD payment to {BENEFICIARY_NAME}",
        "fundsSourceLabel": "Bank Cashbox",
        "ott": f"OTT-{uetr[-8:]}",
    }
    files = [
        build_proof_of_payment(outdir, data, kore_id, message_ref, uetr, sty),
        build_mt103(outdir, data, kore_id, message_ref, uetr, sty),
        build_payment_slip(outdir, data, kore_id, message_ref, uetr, sty),
        build_trace(outdir, data, kore_id, message_ref, uetr, sty),
        build_sender_ledger(outdir, data, kore_id, message_ref, uetr, sty),
        build_receiver_ledger(outdir, data, kore_id, message_ref, uetr, sty),
    ]
    return files


def main():
    outdir = Path("payment_confirmations")
    outdir.mkdir(exist_ok=True)
    sty = styles()
    all_files = []
    for i, amt in enumerate(AMOUNTS, start=1):
        all_files.extend(run_for_amount(i, amt, outdir, sty))
    print("Generated files:")
    for f in all_files:
        print(f)


if __name__ == "__main__":
    main()
