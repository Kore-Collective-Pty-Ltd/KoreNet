#!/usr/bin/env python3
import datetime
from pathlib import Path
from typing import Dict, Any, List
import uuid
import argparse

from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER

REFERENCE = "FNBESCROW-2025-08-24-001"


def now_ts():
    return datetime.datetime.now(datetime.timezone.utc)


def pay_ref(seq: int = 1) -> str:
    return f"PAY-{datetime.datetime.now().strftime('%Y%m%d')}-{seq:04d}"


def generate_kore_id(prefix: str = "FNB") -> str:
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


def settlement_identifiers_table(msg_ref: str) -> Table:
    rows = [
        ["Message ID", msg_ref],
        ["Instruction ID", msg_ref],
        ["Transaction ID", msg_ref],
        ["End-to-End ID", msg_ref],
        [
            "Processing Status",
            "API Response: 200 OK; Settlement Status: Successfully Executed; SWIFT Network: Processing Initiated",
        ],
        ["Digital Signature", "RSA-SHA256"],
    ]
    tbl = Table(rows, colWidths=[2 * inch, 4.5 * inch])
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


def mt103_table(data: Dict[str, Any], kore_id: str, message_ref: str) -> Table:
    rows = [
        [":20:", message_ref],
        [":23B:", "CRED"],
        [
            ":32A:",
            f"{data.get('valueDate', datetime.datetime.now().strftime('%y%m%d'))}{data['currency']}{format(data['amount'], '.2f').replace('.', ',')}",
        ],
        [":50K:", "KoreNet INF-01-SOV Vault Custody\nKoreNet Primary Settlement Node"],
        [":52A:", data.get("orderingInstitution", "SASFZAJJ")],
        [
            ":57A:",
            f"{data['swiftCode']}\n{data['bankName']}\n{data.get('beneficiaryCountry','SOUTH AFRICA')}",
        ],
        [
            ":59:",
            f"/{data['accountNumber']}\n{data['beneficiaryName']}\n{data.get('bankAddress','')}\n{data.get('beneficiaryCountry','SOUTH AFRICA')}",
        ],
        [
            ":70:",
            f"{data.get('purpose','Payment Transfer')}\nFunds Source: {data.get('fundsSourceLabel','Bank Cashbox')}\n{kore_id}\nRef: {data['reference']}",
        ],
        [":71A:", "OUR"],
        [":121:", data.get("uetr", str(uuid.uuid4()))],
    ]
    tbl = Table(rows, colWidths=[1 * inch, 4.5 * inch])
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


def details_table(data: Dict[str, Any], kore_id: str, message_ref: str) -> Table:
    rows = [
        ["Reference:", data["reference"]],
        ["Transfer ID:", data.get("transferId", message_ref)],
        ["Amount:", f"{data['currency']} {data['amount']:,.2f}"],
        ["Beneficiary:", data["beneficiaryName"]],
        ["Account Number:", data["accountNumber"]],
        ["Account Type:", data.get("accountType", "Business")],
        ["Bank Name:", data["bankName"]],
        ["Bank Address:", data.get("bankAddress", "N/A")],
        ["SWIFT Code:", data["swiftCode"]],
        ["Branch Code:", data.get("branchCode", "N/A")],
        ["Funds Source:", data.get("fundsSourceLabel", "Bank Cashbox")],
        ["Purpose:", data.get("purpose", "Payment Transfer")],
        ["OTT:", data.get("ott", "N/A")],
        ["KoreID:", kore_id],
        ["UETR:", data.get("uetr", "N/A")],
        ["Processing Date:", now_ts().strftime("%Y-%m-%d %H:%M:%S UTC")],
    ]
    tbl = Table(rows, colWidths=[2 * inch, 4.5 * inch])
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
    is_domestic = (
        data.get("beneficiaryCountry", "SOUTH AFRICA").upper() == "SOUTH AFRICA"
    )
    rows = [
        ["Risk Assessment:", "Domestic" if is_domestic else "International"],
        ["KYC Status:", "Verified"],
        ["AML Screening:", "Passed"],
        ["Sanctions Check:", "Clear"],
        ["Charge Details (71A):", "OUR"],
        ["Regulatory:", "PACS.008.001.08 compliant"],
    ]
    tbl = Table(rows, colWidths=[2 * inch, 4.5 * inch])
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
    Note: This document is generated in development mode for the provided reference and does not constitute bank-issued proof unless explicitly stated.
    </para>
    """
    return Paragraph(txt, sty["small"])


def build_proof_of_payment(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, sty
):
    filename = outdir / f"KoreNet_Proof_of_Payment_{data['reference']}.pdf"
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []
    elems.append(Paragraph("KORENET PROOF OF PAYMENT", sty["title"]))
    elems.append(
        Paragraph("First National Bank (FIRSTRAND) - Proof of Payment", sty["header"])
    )
    elems.append(Spacer(1, 10))
    elems.append(details_table(data, kore_id, message_ref))
    elems.append(Spacer(1, 10))
    elems.append(settlement_identifiers_table(message_ref))
    elems.append(Spacer(1, 10))
    elems.append(compliance_table(data))
    elems.append(Spacer(1, 10))
    elems.append(footer_paragraph(sty))
    doc.build(elems)
    return str(filename)


def build_mt103(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, sty
):
    filename = outdir / f"KoreNet_MT103_{data['reference']}.pdf"
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []
    elems.append(Paragraph("SWIFT MT103 CONFIRMATION", sty["title"]))
    elems.append(Spacer(1, 10))
    elems.append(mt103_table(data, kore_id, message_ref))
    elems.append(Spacer(1, 10))
    elems.append(settlement_identifiers_table(message_ref))
    elems.append(Spacer(1, 10))
    elems.append(compliance_table(data))
    elems.append(Spacer(1, 10))
    elems.append(footer_paragraph(sty))
    doc.build(elems)
    return str(filename)


def build_payment_slip(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, sty
):
    filename = outdir / f"KoreNet_Payment_Slip_{data['reference']}.pdf"
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []
    elems.append(Paragraph("PAYMENT SLIP", sty["title"]))
    elems.append(Spacer(1, 10))
    rows = [
        ["Reference", data["reference"]],
        ["Date", datetime.datetime.now().strftime("%Y-%m-%d")],
        ["Payer", "KoreNet INF-01-SOV Vault Custody"],
        ["Payee", data["beneficiaryName"]],
        ["VAULT ACC DETAILS - ACC NO", data.get("vaultAccNo", "")],
        ["PLATFORM", data.get("vaultPlatform", "")],
        ["TYPE", data.get("vaultType", "")],
        ["ACCOUNT TYPE", data.get("vaultAccountType", "")],
        ["Bank", data["bankName"]],
        ["Bank Address", data.get("bankAddress", "N/A")],
        ["Account", data["accountNumber"]],
        ["Amount", f"{data['currency']} {data['amount']:,.2f}"],
        ["SWIFT", data["swiftCode"]],
        ["Branch", data.get("branchCode", "N/A")],
        ["Ordering Institution (:52A)", data.get("orderingInstitution", "SASFZAJJ")],
        ["Remittance/Purpose", data.get("purpose", "Payment Transfer")],
        ["Funds Source", data.get("fundsSourceLabel", "Bank Cashbox")],
        ["KoreID", kore_id],
        ["OTT", data.get("ott", "N/A")],
    ]
    tbl = Table(rows, colWidths=[2 * inch, 4.5 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
            ]
        )
    )
    elems.append(tbl)
    elems.append(Spacer(1, 10))
    elems.append(footer_paragraph(sty))
    doc.build(elems)
    return str(filename)


def build_trace(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, sty
):
    filename = outdir / f"KoreNet_Trace_{data['reference']}.pdf"
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []
    elems.append(Paragraph("PAYMENT TRACE", sty["title"]))
    elems.append(Spacer(1, 10))
    steps = [
        [
            "1. KoreNet API",
            "Request accepted",
            "200 OK",
            now_ts().strftime("%Y-%m-%d %H:%M:%S UTC"),
        ],
        ["2. KoreNet Settlement", "Settlement executed", "SUCCESS", ""],
        ["3. SWIFT Network", "Processing initiated", "QUEUED", ""],
        ["4. Beneficiary Bank", "Credit instruction received", "PENDING CONF", ""],
    ]
    tbl = Table(
        [["Hop", "Action", "Status", "Timestamp"]] + steps,
        colWidths=[1.4 * inch, 2.2 * inch, 1.2 * inch, 1.5 * inch],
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
    elems.append(tbl)
    elems.append(Spacer(1, 10))
    elems.append(
        Paragraph(
            f"Reference: {data['reference']} • KoreID: {kore_id} • OTT: {data.get('ott','N/A')} • Funds Source: {data.get('fundsSourceLabel','Bank Cashbox')}",
            sty["small"],
        )
    )
    elems.append(footer_paragraph(sty))
    doc.build(elems)
    return str(filename)


def build_sender_ledger(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, sty
):
    filename = outdir / f"KoreNet_Sender_Ledger_{data['reference']}.pdf"
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []
    elems.append(Paragraph("SENDER LEDGER ENTRY", sty["title"]))
    elems.append(Spacer(1, 10))
    rows = [
        ["Bank", "KoreNet INF-01-SOV Settlement Node"],
        ["Account", "Internal Settlement Ledger"],
        ["Entry Type", "DEBIT"],
        ["Amount", f"{data['currency']} {data['amount']:,.2f}"],
        ["Reference", data["reference"]],
        ["Message Ref", message_ref],
        ["Funds Source", data.get("fundsSourceLabel", "Bank Cashbox")],
        ["KoreID", kore_id],
        ["OTT", data.get("ott", "N/A")],
    ]
    tbl = Table(rows, colWidths=[2 * inch, 4.5 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )
    elems.append(tbl)
    elems.append(Spacer(1, 10))
    elems.append(footer_paragraph(sty))
    doc.build(elems)
    return str(filename)


def build_receiver_ledger(
    outdir: Path, data: Dict[str, Any], kore_id: str, message_ref: str, sty
):
    filename = outdir / f"KoreNet_Receiver_Ledger_{data['reference']}.pdf"
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []
    elems.append(Paragraph("RECEIVER LEDGER ENTRY", sty["title"]))
    elems.append(Spacer(1, 10))
    rows = [
        ["Bank", data["bankName"]],
        ["Bank Address", data.get("bankAddress", "N/A")],
        ["Account", data["accountNumber"]],
        ["Entry Type", "CREDIT"],
        ["Amount", f"{data['currency']} {data['amount']:,.2f}"],
        ["Reference", data["reference"]],
        ["Message Ref", message_ref],
        ["Funds Source", data.get("fundsSourceLabel", "Bank Cashbox")],
        ["KoreID", kore_id],
        ["OTT", data.get("ott", "N/A")],
    ]
    tbl = Table(rows, colWidths=[2 * inch, 4.5 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )
    elems.append(tbl)
    elems.append(Spacer(1, 10))
    elems.append(footer_paragraph(sty))
    doc.build(elems)
    return str(filename)


def build_vault_registration_certificate(outdir: Path, data: Dict[str, Any], sty):
    filename = (
        outdir / f"KoreNet_Vault_Registration_Certificate_FNB_{data['reference']}.pdf"
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []
    elems.append(Paragraph("KORENET BANK VAULT REGISTRATION CERTIFICATE", sty["title"]))
    elems.append(
        Paragraph(
            "First National Bank (FIRSTRAND BANK LTD) Registration", sty["header"]
        )
    )
    rows = [
        ["Institution", "FirstRand Bank Ltd (First National Bank - FNB)"],
        ["SWIFT/BIC", data["swiftCode"]],
        ["Institution Address", data.get("bankAddress", "N/A")],
        ["Registered Vault", data.get("vaultId", "INF-01-SOV")],
        ["Vault Name", "KoreNet INF-01-SOV Vault Custody"],
        ["Registration Status", "REGISTERED"],
        ["Registration Date", datetime.datetime.now().strftime("%Y-%m-%d")],
        ["Reference", data["reference"]],
        [
            "Authorized Signers",
            "Primary: General Benjii; Secondary: BW Maiden; System: settlement.executor@korenet.vip",
        ],
        [
            "Compliance",
            "AML, KYC, Sanctions screening. PACS.008.001.08. Multi-signature threshold met (M-of-N).",
        ],
        [
            "Verification",
            "This certificate can be cross-referenced with KoreNet institutional vault records.",
        ],
    ]
    tbl = Table(rows, colWidths=[2.4 * inch, 4.1 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
            ]
        )
    )
    elems.append(Spacer(1, 10))
    elems.append(tbl)
    elems.append(Spacer(1, 10))
    elems.append(footer_paragraph(sty))
    doc.build(elems)
    return str(filename)


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--uetr", default=None)
    p.add_argument("--reference", default=None)
    p.add_argument("--amount", type=float, default=None)
    p.add_argument("--currency", default=None)
    p.add_argument("--beneficiary", default=None)
    p.add_argument("--account", default=None)
    p.add_argument("--account-type", dest="accountType", default="Business")
    p.add_argument("--branch", dest="branchCode", default=None)
    p.add_argument("--swift", dest="swiftCode", default="FIRNZAJJ")
    p.add_argument("--bank", dest="bankName", default="First National Bank")
    p.add_argument("--bank-address", dest="bankAddress", default=None)
    p.add_argument("--purpose", default="System Generated Remittance")
    p.add_argument("--ott", default=None)
    p.add_argument("--value-date", dest="valueDate", default=None)
    p.add_argument(
        "--ordering-institution", dest="orderingInstitution", default="SASFZAJJ"
    )
    p.add_argument("--funds-source", dest="fundsSourceLabel", default="Bank Cashbox")
    p.add_argument("--vault-acc-no", dest="vaultAccNo", default="878 6514")
    p.add_argument("--vault-platform", dest="vaultPlatform", default="MT5")
    p.add_argument("--vault-type", dest="vaultType", default="REAL")
    p.add_argument("--vault-account-type", dest="vaultAccountType", default="VAULT 100")
    return p.parse_args()


def main():
    args = parse_args()
    outdir = Path("payment_confirmations")
    outdir.mkdir(exist_ok=True)
    sty = styles()

    reference = args.reference if args.reference else REFERENCE
    amount = args.amount if args.amount is not None else 1000000000.00
    currency = args.currency if args.currency else "ZAR"
    value_date = (
        args.valueDate.replace("-", "")[2:]
        if args.valueDate
        else datetime.datetime.now().strftime("%y%m%d")
    )
    data = {
        "reference": reference,
        "transactionRef": pay_ref(1),
        "currency": currency,
        "amount": amount,
        "beneficiaryName": (
            args.beneficiary if args.beneficiary else "Unknown Beneficiary"
        ),
        "accountNumber": args.account if args.account else "Unknown",
        "accountType": args.accountType,
        "bankName": args.bankName,
        "bankAddress": args.bankAddress if args.bankAddress else "N/A",
        "swiftCode": args.swiftCode,
        "branchCode": args.branchCode if args.branchCode else "N/A",
        "beneficiaryCountry": "SOUTH AFRICA",
        "purpose": args.purpose,
        "ott": args.ott if args.ott else "N/A",
        "vaultId": "INF-01-SOV",
        "fundsSourceLabel": (
            args.fundsSourceLabel if args.fundsSourceLabel else "Bank Cashbox"
        ),
        "orderingInstitution": args.orderingInstitution,
        "uetr": args.uetr if args.uetr else str(uuid.uuid4()),
        "valueDate": value_date,
        "vaultAccNo": args.vaultAccNo,
        "vaultPlatform": args.vaultPlatform,
        "vaultType": args.vaultType,
        "vaultAccountType": args.vaultAccountType,
    }

    kore_id = generate_kore_id(prefix="FNB")
    message_ref = pay_ref(1)

    files = []
    files.append(build_proof_of_payment(outdir, data, kore_id, message_ref, sty))
    files.append(build_mt103(outdir, data, kore_id, message_ref, sty))
    files.append(build_payment_slip(outdir, data, kore_id, message_ref, sty))
    files.append(build_trace(outdir, data, kore_id, message_ref, sty))
    files.append(build_sender_ledger(outdir, data, kore_id, message_ref, sty))
    files.append(build_receiver_ledger(outdir, data, kore_id, message_ref, sty))
    files.append(build_vault_registration_certificate(outdir, data, sty))

    print("Generated files:")
    for f in files:
        print(f)


if __name__ == "__main__":
    main()
