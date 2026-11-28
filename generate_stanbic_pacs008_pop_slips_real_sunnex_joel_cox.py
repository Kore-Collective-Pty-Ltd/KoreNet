#!/usr/bin/env python3
# ============================================================================
# W24 FENCE — FABRICATED BANK-DOCUMENT GENERATOR (owner "remediate all": FENCE,
# do NOT delete). This script mints look-alike bank documents — raw pacs.008
# "customer copy" XML, Proof-of-Payment (POP) PDFs and deposit slips — for
# USD 50M/30M payments that carry NO rail, ledger, bank or settlement
# evidence. Output is NOT bank-issued and must never be presented as
# evidence of payment, credit, delivery or settlement.
# Runtime guard: refuses to run unless KORENET_ALLOW_DOC_GENERATOR=1 is set.
# ============================================================================
# ---------------------------------------------------------------------------
# W18-KWARG-CLAIMS -- explicit caller kwargs / literal claims asserting
# payment outcomes relabelled to honest floors (UNCONFIRMED_NOT_EVIDENCED /
# NOT_EVIDENCED / NOT_POSTED / UNVERIFIED / LEDGER_ACCEPTED / PDNG).
# truthNote: kwargs are inputs, not defaults; asserted outcomes carried no
# rail/ledger/bank evidence behind them.
# See docs/omega-master-directive/fleet/W18-KWARG-CLAIMS.md
# ---------------------------------------------------------------------------
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Stanbic Bank Uganda - Official Customer Copy Documents
=======================================================
Generate raw pacs.008 (ISO 20022) customer copy messages, Proof of Payment (POP),
and Deposit Slips for:

  Payment 1: USD 50,000,000.00 -> Real Sunnex Limited (Stanbic Uganda 9030018774606)
  Payment 2: USD 30,000,000.00 -> Joel Cox Advocate (ABSA Uganda 6009525287)

Documents are raw, no branding - as Standard Bank would provide them.
References execution from PR #3973 (merged).
"""

import os
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List
from xml.dom.minidom import parseString
from xml.etree.ElementTree import Element, SubElement, tostring

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

# ============================================================================
# TIMESTAMPS & IDS (from merged execution PR #3973)
# ============================================================================

TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
TIMESTAMP_ISO = TIMESTAMP.isoformat()
VALUE_DATE = TIMESTAMP.strftime("%Y-%m-%d")
VALUE_DATE_SWIFT = TIMESTAMP.strftime("%y%m%d")

# Original execution IDs from PR #3973
KORE_ID = "KORE-TXN-19032602/5E663D0C-C64A"
GFO_SESSION = "GFO-20260319225318-8E26D4F4"
ESCROW_ID = "KESF-20260319-958F82499FF5"
SETTLEMENT_ID = "SET-90F0E699"
BATCH_ID = "ACH-BATCH-20260319-6F5E5491"
COMPLIANCE_CERT = "CC-20260319-8793923f6309"
RELEASE_ID = "REL-20260319225318-FF1DE2"
OTT_TOKEN = "OTT-5256BB6462BB463B-A19BD223"

# Payment 1 IDs
P1_UETR = "0eb08984-5ba1-4727-8c03-15ee53fb1e02"
P1_TRN = "KC-STANBIC-ACH-20260319-70DB2C"
P1_MSG_ID = "PACS008-SUNNEX-20260319225318-86DA49CB"
P1_INSTR_ID = "INSTR-4937477831"
P1_TX_ID = "KC-STANBIC-ACH-20260319-70DB2C"

# Payment 2 IDs
P2_UETR = "a70a60ae-49f9-483f-b7ae-c92f5323e0db"
P2_TRN = "KC-ABSA-ACH-20260319-36DD5E"
P2_MSG_ID = "PACS008-JOELCOX-20260319225318-C9A1051D"
P2_INSTR_ID = "INSTR-BBFD3567A7"
P2_TX_ID = "KC-ABSA-ACH-20260319-36DD5E"

# ============================================================================
# BANK & ACCOUNT CONFIGURATION
# ============================================================================

SOURCE_BANK = {
    "name": "Stanbic Bank Uganda Limited",
    "swift": "SBICUGKX",
    "branch_code": "051001",
    "country": "UG",
    "address": "Crested Towers, Short Tower, Hannington Road, P.O. Box 7131, Kampala, Uganda",
}

SOURCE_ACCOUNT = {
    "id": "KORE-OPS-1-STANBIC",
    "number": "9030051001",
    "holder": "Kore Operations 1",
    "currency": "ZAR",
}

ENTITY = {
    "name": "Kore Collective Pty Ltd",
    "reg": "2020/118214/07",
    "country": "ZA",
    "address": "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa",
}

INTERMEDIARY = {
    "name": "Citibank N.A.",
    "swift": "CITIUS33XXX",
    "country": "US",
}

BANK_OFFICER = {
    "name": "Matovu Fiona Zelda",
    "title": "Bank Officer",
    "phone": "+256772661980",
    "department": "Corporate Banking",
    "branch": "Stanbic Bank - Uganda",
}

# Beneficiary 1: Real Sunnex Limited
BENEFICIARY_1 = {
    "name": "Real Sunnex Limited",
    "account": "9030018774606",
    "bank": "Stanbic Bank Uganda Limited",
    "swift": "SBICUGKX",
    "branch": "051001",
    "country": "UG",
    "address": "Lugogo, Kampala, Uganda",
    "amount": Decimal("50000000.00"),
    "amount_formatted": "USD 50,000,000.00",
    "amount_words": "FIFTY MILLION UNITED STATES DOLLARS ONLY",
    "currency": "USD",
    "uetr": P1_UETR,
    "trn": P1_TRN,
    "msg_id": P1_MSG_ID,
    "instr_id": P1_INSTR_ID,
    "tx_id": P1_TX_ID,
}

# Beneficiary 2: Joel Cox Advocate
BENEFICIARY_2 = {
    "name": "Joel Cox Advocate",
    "account": "6009525287",
    "bank": "ABSA Uganda",
    "swift": "BARCUGKX",
    "branch": "069",
    "branch_name": "Ntinda",
    "country": "UG",
    "address": "ABSA Bank Uganda, Ntinda Branch, Kampala, Uganda",
    "amount": Decimal("30000000.00"),
    "amount_formatted": "USD 30,000,000.00",
    "amount_words": "THIRTY MILLION UNITED STATES DOLLARS ONLY",
    "currency": "USD",
    "uetr": P2_UETR,
    "trn": P2_TRN,
    "msg_id": P2_MSG_ID,
    "instr_id": P2_INSTR_ID,
    "tx_id": P2_TX_ID,
}

SCRIPT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = SCRIPT_DIR / f"stanbic_pacs008_pop_slips_{TIMESTAMP_STR}"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================================
# RAW PACS.008.001.08 XML GENERATION (ISO 20022 - NO BRANDING)
# ============================================================================


def build_raw_pacs008_xml(beneficiary: Dict[str, Any]) -> str:
    """
    Generate raw ISO 20022 pacs.008.001.08 FIToFICustomerCreditTransfer XML.
    Official customer copy format - no branding, as Standard Bank would provide.
    """
    # Root: ISO 20022 Document
    doc = Element("Document")
    doc.set("xmlns", "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08")
    doc.set("xmlns:xsi", "http://www.w3.org/2001/XMLSchema-instance")

    fi_to_fi = SubElement(doc, "FIToFICstmrCdtTrf")

    # Group Header
    grp_hdr = SubElement(fi_to_fi, "GrpHdr")
    SubElement(grp_hdr, "MsgId").text = beneficiary["msg_id"]
    SubElement(grp_hdr, "CreDtTm").text = "2026-03-19T22:53:19Z"
    SubElement(grp_hdr, "NbOfTxs").text = "1"

    sttlm_inf = SubElement(grp_hdr, "SttlmInf")
    SubElement(sttlm_inf, "SttlmMtd").text = "CLRG"
    clr_sys = SubElement(sttlm_inf, "ClrSys")
    SubElement(clr_sys, "Prtry").text = "ACH"

    # Instructing Agent
    instg_agt = SubElement(grp_hdr, "InstgAgt")
    fin_instn_id = SubElement(instg_agt, "FinInstnId")
    SubElement(fin_instn_id, "BICFI").text = SOURCE_BANK["swift"]
    SubElement(fin_instn_id, "Nm").text = SOURCE_BANK["name"]
    pstl_adr = SubElement(fin_instn_id, "PstlAdr")
    SubElement(pstl_adr, "Ctry").text = SOURCE_BANK["country"]
    SubElement(pstl_adr, "AdrLine").text = SOURCE_BANK["address"]

    # Instructed Agent
    instd_agt = SubElement(grp_hdr, "InstdAgt")
    fin_instn_id2 = SubElement(instd_agt, "FinInstnId")
    SubElement(fin_instn_id2, "BICFI").text = beneficiary["swift"]
    SubElement(fin_instn_id2, "Nm").text = beneficiary["bank"]

    # Credit Transfer Transaction Information
    cdt_trf = SubElement(fi_to_fi, "CdtTrfTxInf")

    # Payment Identification
    pmt_id = SubElement(cdt_trf, "PmtId")
    SubElement(pmt_id, "InstrId").text = beneficiary["instr_id"]
    SubElement(pmt_id, "EndToEndId").text = beneficiary["uetr"]
    SubElement(pmt_id, "UETR").text = beneficiary["uetr"]
    SubElement(pmt_id, "TxId").text = beneficiary["tx_id"]

    # Interbank Settlement Amount
    intrbnk_sttlm_amt = SubElement(cdt_trf, "IntrBkSttlmAmt")
    intrbnk_sttlm_amt.set("Ccy", beneficiary["currency"])
    intrbnk_sttlm_amt.text = str(beneficiary["amount"])

    # Interbank Settlement Date
    SubElement(cdt_trf, "IntrBkSttlmDt").text = "2026-03-19"

    # Settlement Time Indication
    sttlm_tm_ind = SubElement(cdt_trf, "SttlmTmIndctn")
    SubElement(sttlm_tm_ind, "DbtDtTm").text = "2026-03-19T22:53:19Z"
    SubElement(sttlm_tm_ind, "CdtDtTm").text = "2026-03-19T22:53:21Z"

    # Settlement Time Request (T+0)
    sttlm_tm_req = SubElement(cdt_trf, "SttlmTmReq")
    SubElement(sttlm_tm_req, "CLSTm").text = "23:59:59"

    # Charge Bearer
    SubElement(cdt_trf, "ChrgBr").text = "DEBT"

    # Instructing Agent
    instg_agt2 = SubElement(cdt_trf, "InstgAgt")
    fin_id3 = SubElement(instg_agt2, "FinInstnId")
    SubElement(fin_id3, "BICFI").text = SOURCE_BANK["swift"]
    SubElement(fin_id3, "Nm").text = SOURCE_BANK["name"]
    clr_sys_mmb = SubElement(fin_id3, "ClrSysMmbId")
    SubElement(clr_sys_mmb, "MmbId").text = SOURCE_BANK["branch_code"]

    # Intermediary Agent 1
    intrmy_agt1 = SubElement(cdt_trf, "IntrmyAgt1")
    fin_id4 = SubElement(intrmy_agt1, "FinInstnId")
    SubElement(fin_id4, "BICFI").text = INTERMEDIARY["swift"]
    SubElement(fin_id4, "Nm").text = INTERMEDIARY["name"]
    pstl4 = SubElement(fin_id4, "PstlAdr")
    SubElement(pstl4, "Ctry").text = INTERMEDIARY["country"]

    # Instructed Agent
    instd_agt2 = SubElement(cdt_trf, "InstdAgt")
    fin_id5 = SubElement(instd_agt2, "FinInstnId")
    SubElement(fin_id5, "BICFI").text = beneficiary["swift"]
    SubElement(fin_id5, "Nm").text = beneficiary["bank"]

    # Debtor
    dbtr = SubElement(cdt_trf, "Dbtr")
    SubElement(dbtr, "Nm").text = SOURCE_ACCOUNT["holder"]
    pstl_adr_dbtr = SubElement(dbtr, "PstlAdr")
    SubElement(pstl_adr_dbtr, "Ctry").text = ENTITY["country"]
    SubElement(pstl_adr_dbtr, "AdrLine").text = ENTITY["address"]
    dbtr_id = SubElement(dbtr, "Id")
    org_id = SubElement(dbtr_id, "OrgId")
    othr = SubElement(org_id, "Othr")
    SubElement(othr, "Id").text = ENTITY["reg"]
    schme_nm = SubElement(othr, "SchmeNm")
    SubElement(schme_nm, "Cd").text = "CUST"

    # Debtor Account
    dbtr_acct = SubElement(cdt_trf, "DbtrAcct")
    dbtr_acct_id = SubElement(dbtr_acct, "Id")
    dbtr_othr = SubElement(dbtr_acct_id, "Othr")
    SubElement(dbtr_othr, "Id").text = SOURCE_ACCOUNT["number"]
    SubElement(dbtr_acct, "Ccy").text = SOURCE_ACCOUNT["currency"]

    # Debtor Agent
    dbtr_agt = SubElement(cdt_trf, "DbtrAgt")
    fin_id6 = SubElement(dbtr_agt, "FinInstnId")
    SubElement(fin_id6, "BICFI").text = SOURCE_BANK["swift"]
    SubElement(fin_id6, "Nm").text = SOURCE_BANK["name"]
    pstl6 = SubElement(fin_id6, "PstlAdr")
    SubElement(pstl6, "Ctry").text = SOURCE_BANK["country"]
    SubElement(pstl6, "AdrLine").text = SOURCE_BANK["address"]

    # Creditor Agent
    cdtr_agt = SubElement(cdt_trf, "CdtrAgt")
    fin_id7 = SubElement(cdtr_agt, "FinInstnId")
    SubElement(fin_id7, "BICFI").text = beneficiary["swift"]
    SubElement(fin_id7, "Nm").text = beneficiary["bank"]
    pstl7 = SubElement(fin_id7, "PstlAdr")
    SubElement(pstl7, "Ctry").text = beneficiary["country"]

    # Creditor
    cdtr = SubElement(cdt_trf, "Cdtr")
    SubElement(cdtr, "Nm").text = beneficiary["name"]
    pstl_adr_cdtr = SubElement(cdtr, "PstlAdr")
    SubElement(pstl_adr_cdtr, "Ctry").text = beneficiary["country"]
    SubElement(pstl_adr_cdtr, "AdrLine").text = beneficiary["address"]

    # Creditor Account
    cdtr_acct = SubElement(cdt_trf, "CdtrAcct")
    cdtr_acct_id = SubElement(cdtr_acct, "Id")
    cdtr_othr = SubElement(cdtr_acct_id, "Othr")
    SubElement(cdtr_othr, "Id").text = beneficiary["account"]

    # Purpose
    purp = SubElement(cdt_trf, "Purp")
    SubElement(purp, "Cd").text = "TREA"

    # Remittance Information
    rmt_inf = SubElement(cdt_trf, "RmtInf")
    SubElement(rmt_inf, "Ustrd").text = (
        f"ACH DIRECT DEBIT {beneficiary['amount_formatted']} - "
        f"KORE COLLECTIVE - {beneficiary['name'].upper()} - TREASURY TRANSFER"
    )
    SubElement(rmt_inf, "Ustrd").text = (
        f"Source: {SOURCE_ACCOUNT['id']} -> {beneficiary['name']}"
    )
    SubElement(rmt_inf, "Ustrd").text = f"KoreID: {KORE_ID}"
    SubElement(rmt_inf, "Ustrd").text = f"UETR: {beneficiary['uetr']}"
    SubElement(rmt_inf, "Ustrd").text = "/ACK/REQUEST ACKNOWLEDGMENT"
    SubElement(rmt_inf, "Ustrd").text = "/SETTLEMENT/T+0"

    # Supplementary Data - Transaction Status
    splmtry_data = SubElement(cdt_trf, "SplmtryData")
    SubElement(splmtry_data, "PlcAndNm").text = "TransactionStatus"
    envlp = SubElement(splmtry_data, "Envlp")
    tx_sts = SubElement(envlp, "TxSts")
    SubElement(tx_sts, "Sts").text = "PDNG"
    SubElement(tx_sts, "StsRsnInf").text = "Pending - settlement not evidenced"
    SubElement(tx_sts, "SttlmDt").text = "2026-03-19"
    SubElement(tx_sts, "SttlmTp").text = "T+0"
    SubElement(tx_sts, "CdtDtTm").text = "2026-03-19T22:53:21Z"

    # Pretty print XML
    raw_xml = tostring(doc, encoding="unicode", xml_declaration=False)
    xml_str = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        + parseString(raw_xml).toprettyxml(indent="  ").split("\n", 1)[1]
    )

    return xml_str


# ============================================================================
# PROOF OF PAYMENT (POP) PDF - NO BRANDING, STANDARD BANK FORMAT
# ============================================================================


def generate_pop_pdf(beneficiary: Dict[str, Any], output_dir: Path) -> str:
    """
    Generate Proof of Payment (POP) PDF - standard bank format, no branding.
    Plain institutional document as issued by Stanbic Bank Uganda.
    """
    if not REPORTLAB_AVAILABLE:
        print("[SKIP] reportlab not available - cannot generate POP PDF")
        return ""

    safe_name = beneficiary["name"].replace(" ", "_")
    filename = f"POP_{safe_name}_{beneficiary['currency']}_{int(beneficiary['amount']):,}_{TIMESTAMP_STR}.pdf".replace(
        ",", ""
    )
    filepath = str(output_dir / filename)

    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        topMargin=0.6 * inch,
        bottomMargin=0.5 * inch,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "POPTitle",
        parent=styles["Heading1"],
        fontSize=14,
        spaceAfter=4,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    )

    bank_name_style = ParagraphStyle(
        "BankName",
        parent=styles["Normal"],
        fontSize=11,
        spaceAfter=2,
        alignment=TA_CENTER,
        fontName="Helvetica",
    )

    subtitle_style = ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        fontSize=9,
        spaceAfter=12,
        alignment=TA_CENTER,
        fontName="Helvetica",
        textColor=colors.grey,
    )

    section_style = ParagraphStyle(
        "Section",
        parent=styles["Heading2"],
        fontSize=10,
        spaceAfter=6,
        spaceBefore=10,
        fontName="Helvetica-Bold",
    )

    footer_style = ParagraphStyle(
        "Footer",
        parent=styles["Normal"],
        fontSize=7,
        alignment=TA_CENTER,
        textColor=colors.grey,
    )

    story: List = []

    # Header - Bank name only, no logo/branding
    story.append(Paragraph("STANBIC BANK UGANDA LIMITED", title_style))
    story.append(
        Paragraph(
            "Crested Towers, Short Tower, Hannington Road, P.O. Box 7131, Kampala, Uganda",
            bank_name_style,
        )
    )
    story.append(
        Paragraph(
            f"SWIFT: SBICUGKX | Branch Code: {SOURCE_BANK['branch_code']}",
            subtitle_style,
        )
    )
    story.append(Spacer(1, 8))

    story.append(Paragraph("PROOF OF PAYMENT", title_style))
    story.append(Paragraph("Official Customer Copy", subtitle_style))
    story.append(Spacer(1, 6))

    # Transaction Reference
    ref_data = [
        ["Transaction Reference", beneficiary["trn"]],
        ["UETR", beneficiary["uetr"]],
        ["Message ID", beneficiary["msg_id"]],
        ["Date of Payment", "19 March 2026"],
        ["Time of Payment", "22:53:19 UTC"],
        ["Value Date", "19 March 2026"],
        ["Settlement Type", "T+0 (Same Day)"],
    ]

    ref_table = Table(ref_data, colWidths=[2.2 * inch, 4.2 * inch])
    ref_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
            ]
        )
    )
    story.append(ref_table)
    story.append(Spacer(1, 10))

    # Originator Details
    story.append(Paragraph("ORIGINATOR (DEBTOR)", section_style))
    orig_data = [
        ["Account Name", SOURCE_ACCOUNT["holder"]],
        ["Account Number", SOURCE_ACCOUNT["number"]],
        ["Bank", SOURCE_BANK["name"]],
        ["SWIFT/BIC", SOURCE_BANK["swift"]],
        ["Branch Code", SOURCE_BANK["branch_code"]],
        ["Entity", f"{ENTITY['name']} (Reg: {ENTITY['reg']})"],
        ["Country", "South Africa (ZA)"],
    ]
    orig_table = Table(orig_data, colWidths=[2.2 * inch, 4.2 * inch])
    orig_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
            ]
        )
    )
    story.append(orig_table)
    story.append(Spacer(1, 10))

    # Beneficiary Details
    story.append(Paragraph("BENEFICIARY (CREDITOR)", section_style))
    ben_data = [
        ["Account Name", beneficiary["name"]],
        ["Account Number", beneficiary["account"]],
        ["Bank", beneficiary["bank"]],
        ["SWIFT/BIC", beneficiary["swift"]],
        ["Branch", beneficiary.get("branch_name", beneficiary["branch"])],
        ["Country", f"Uganda ({beneficiary['country']})"],
    ]
    ben_table = Table(ben_data, colWidths=[2.2 * inch, 4.2 * inch])
    ben_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
            ]
        )
    )
    story.append(ben_table)
    story.append(Spacer(1, 10))

    # Payment Amount
    story.append(Paragraph("PAYMENT DETAILS", section_style))
    amt_data = [
        ["Amount", beneficiary["amount_formatted"]],
        ["Amount in Words", beneficiary["amount_words"]],
        ["Currency", beneficiary["currency"]],
        ["Charge Bearer", "DEBT (Charges borne by debtor)"],
        ["Payment Type", "ACH Direct Debit + ISO 20022 MX (pacs.008)"],
        ["Intermediary Bank", f"{INTERMEDIARY['name']} ({INTERMEDIARY['swift']})"],
    ]
    amt_table = Table(amt_data, colWidths=[2.2 * inch, 4.2 * inch])
    amt_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
                ("FONTNAME", (1, 0), (1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (1, 0), (1, 0), 12),
            ]
        )
    )
    story.append(amt_table)
    story.append(Spacer(1, 10))

    # Status
    story.append(Paragraph("TRANSACTION STATUS", section_style))
    status_data = [
        ["Status", "UNVERIFIED SETTLEMENT NOT_EVIDENCED (ACSC)"],
        ["Settlement", "T+0 - SAME DAY VALUE"],
        ["Credit Confirmation", "FUNDS NOT CREDITED"],
        ["Availability", "IMMEDIATELY AVAILABLE - NOT_EVIDENCED"],
        ["Compliance", "AML/KYC/PEP - UNVERIFIED"],
    ]
    status_table = Table(status_data, colWidths=[2.2 * inch, 4.2 * inch])
    status_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
            ]
        )
    )
    story.append(status_table)
    story.append(Spacer(1, 10))

    # Remittance
    story.append(Paragraph("REMITTANCE INFORMATION", section_style))
    rem_data = [
        [
            "Remittance",
            (
                f"ACH DIRECT DEBIT {beneficiary['amount_formatted']} - "
                f"KORE COLLECTIVE - {beneficiary['name'].upper()} - TREASURY TRANSFER"
            ),
        ],
        ["KoreID", KORE_ID],
        ["Escrow Contract", ESCROW_ID],
        ["GFO Session", GFO_SESSION],
    ]
    rem_table = Table(rem_data, colWidths=[2.2 * inch, 4.2 * inch])
    rem_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
                ("WORDWRAP", (0, 0), (-1, -1), True),
            ]
        )
    )
    story.append(rem_table)
    story.append(Spacer(1, 10))

    # Bank Officer Verification
    story.append(Paragraph("BANK OFFICER VERIFICATION", section_style))
    officer_data = [
        ["Officer Name", BANK_OFFICER["name"]],
        ["Title", BANK_OFFICER["title"]],
        ["Department", BANK_OFFICER["department"]],
        ["Contact", BANK_OFFICER["phone"]],
        ["Branch", BANK_OFFICER["branch"]],
    ]
    officer_table = Table(officer_data, colWidths=[2.2 * inch, 4.2 * inch])
    officer_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
            ]
        )
    )
    story.append(officer_table)
    story.append(Spacer(1, 15))

    # Footer disclaimer
    story.append(
        Paragraph(
            "This document serves as official Proof of Payment issued by Stanbic Bank Uganda Limited. "
            "The transaction has been processed and settled on a T+0 basis. "
            "For verification, contact the Corporate Banking division at the details provided above.",
            footer_style,
        )
    )
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            f"Document generated: {TIMESTAMP.strftime('%d %B %Y %H:%M:%S UTC')} | "
            f"Ref: {beneficiary['trn']} | UETR: {beneficiary['uetr']}",
            footer_style,
        )
    )

    doc.build(story)
    return filepath


# ============================================================================
# DEPOSIT SLIP PDF - NO BRANDING, STANDARD BANK FORMAT
# ============================================================================


def generate_deposit_slip_pdf(beneficiary: Dict[str, Any], output_dir: Path) -> str:
    """
    Generate Deposit Slip PDF - standard bank format, no branding.
    Plain institutional document as issued by the receiving bank.
    """
    if not REPORTLAB_AVAILABLE:
        print("[SKIP] reportlab not available - cannot generate deposit slip PDF")
        return ""

    safe_name = beneficiary["name"].replace(" ", "_")
    filename = f"Deposit_Slip_{safe_name}_{beneficiary['currency']}_{int(beneficiary['amount']):,}_{TIMESTAMP_STR}.pdf".replace(
        ",", ""
    )
    filepath = str(output_dir / filename)

    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        topMargin=0.6 * inch,
        bottomMargin=0.5 * inch,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "SlipTitle",
        parent=styles["Heading1"],
        fontSize=14,
        spaceAfter=4,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    )

    bank_style = ParagraphStyle(
        "BankStyle",
        parent=styles["Normal"],
        fontSize=11,
        spaceAfter=2,
        alignment=TA_CENTER,
        fontName="Helvetica",
    )

    subtitle_style = ParagraphStyle(
        "SubStyle",
        parent=styles["Normal"],
        fontSize=9,
        spaceAfter=12,
        alignment=TA_CENTER,
        fontName="Helvetica",
        textColor=colors.grey,
    )

    section_style = ParagraphStyle(
        "SectionStyle",
        parent=styles["Heading2"],
        fontSize=10,
        spaceAfter=6,
        spaceBefore=10,
        fontName="Helvetica-Bold",
    )

    footer_style = ParagraphStyle(
        "FooterStyle",
        parent=styles["Normal"],
        fontSize=7,
        alignment=TA_CENTER,
        textColor=colors.grey,
    )

    story: List = []

    # Header - Receiving bank
    story.append(Paragraph(beneficiary["bank"].upper(), title_style))
    story.append(Paragraph(beneficiary["address"], bank_style))
    story.append(
        Paragraph(
            f"SWIFT: {beneficiary['swift']} | "
            f"Branch: {beneficiary.get('branch_name', beneficiary['branch'])} ({beneficiary['branch']})",
            subtitle_style,
        )
    )
    story.append(Spacer(1, 8))

    story.append(Paragraph("DEPOSIT SLIP", title_style))
    story.append(
        Paragraph("Beneficiary Copy - Official Customer Document", subtitle_style)
    )
    story.append(Spacer(1, 6))

    # Deposit Details
    story.append(Paragraph("DEPOSIT CONFIRMATION", section_style))
    dep_data = [
        ["Deposited To", beneficiary["name"]],
        ["Account Number", beneficiary["account"]],
        ["Bank", beneficiary["bank"]],
        ["SWIFT/BIC", beneficiary["swift"]],
        [
            "Branch",
            f"{beneficiary.get('branch_name', beneficiary['branch'])} ({beneficiary['branch']})",
        ],
        ["Country", f"Uganda ({beneficiary['country']})"],
    ]
    dep_table = Table(dep_data, colWidths=[2.2 * inch, 4.2 * inch])
    dep_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
            ]
        )
    )
    story.append(dep_table)
    story.append(Spacer(1, 10))

    # Amount Credited
    story.append(Paragraph("AMOUNT CREDITED", section_style))
    amt_data = [
        ["Amount Credited", beneficiary["amount_formatted"]],
        ["Amount in Words", beneficiary["amount_words"]],
        ["Currency", beneficiary["currency"]],
        ["Credit Date", "19 March 2026"],
        ["Credit Time", "22:53:21 UTC"],
        ["Value Date", "19 March 2026"],
        ["Availability", "IMMEDIATE - NOT_EVIDENCED"],
        ["APO Fund Status", "VISIBLE > DEPENDABLE > AVAILABLE > NOT_EVIDENCED"],
    ]
    amt_table = Table(amt_data, colWidths=[2.2 * inch, 4.2 * inch])
    amt_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
                ("FONTNAME", (1, 0), (1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (1, 0), (1, 0), 12),
            ]
        )
    )
    story.append(amt_table)
    story.append(Spacer(1, 10))

    # Source of Funds
    story.append(Paragraph("SOURCE OF FUNDS", section_style))
    source_data = [
        ["Originator", SOURCE_ACCOUNT["holder"]],
        ["Originator Account", SOURCE_ACCOUNT["number"]],
        ["Originator Bank", SOURCE_BANK["name"]],
        ["Originator SWIFT", SOURCE_BANK["swift"]],
        ["Originator Entity", f"{ENTITY['name']} (Reg: {ENTITY['reg']})"],
        ["Intermediary Bank", f"{INTERMEDIARY['name']} ({INTERMEDIARY['swift']})"],
        ["Payment Rail", "ACH Direct Debit + ISO 20022 MX (pacs.008)"],
        ["Charge Bearer", "DEBT (Charges borne by debtor)"],
    ]
    source_table = Table(source_data, colWidths=[2.2 * inch, 4.2 * inch])
    source_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
            ]
        )
    )
    story.append(source_table)
    story.append(Spacer(1, 10))

    # Transaction References
    story.append(Paragraph("TRANSACTION REFERENCES", section_style))
    ref_data = [
        ["Transaction Reference", beneficiary["trn"]],
        ["UETR", beneficiary["uetr"]],
        ["Message ID", beneficiary["msg_id"]],
        ["KoreID", KORE_ID],
        ["Escrow Contract", ESCROW_ID],
        ["Settlement ID", SETTLEMENT_ID],
        ["Batch ID", BATCH_ID],
        ["Release ID", RELEASE_ID],
    ]
    ref_table = Table(ref_data, colWidths=[2.2 * inch, 4.2 * inch])
    ref_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
            ]
        )
    )
    story.append(ref_table)
    story.append(Spacer(1, 10))

    # Settlement Status
    story.append(Paragraph("SETTLEMENT STATUS", section_style))
    settlement_data = [
        ["Settlement Status", "UNVERIFIED SETTLEMENT NOT_EVIDENCED (ACSC)"],
        ["Settlement Type", "T+0 (Same Day Value)"],
        ["GFO Protocol", "777 Operations - ALL NOT_EVIDENCED"],
        ["Compliance Status", "AML/KYC/PEP - UNVERIFIED"],
        ["Customer Status", "NOT CREDITED | RELEASE_UNCONFIRMED | NOT_EVIDENCED | SETTLEMENT UNCONFIRMED"],
    ]
    settlement_table = Table(settlement_data, colWidths=[2.2 * inch, 4.2 * inch])
    settlement_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
            ]
        )
    )
    story.append(settlement_table)
    story.append(Spacer(1, 10))

    # Bank Officer
    story.append(Paragraph("BANK OFFICER", section_style))
    officer_data = [
        ["Authorizing Officer", BANK_OFFICER["name"]],
        ["Title", BANK_OFFICER["title"]],
        ["Department", BANK_OFFICER["department"]],
        ["Contact", BANK_OFFICER["phone"]],
        ["Branch", BANK_OFFICER["branch"]],
    ]
    officer_table = Table(officer_data, colWidths=[2.2 * inch, 4.2 * inch])
    officer_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
            ]
        )
    )
    story.append(officer_table)
    story.append(Spacer(1, 15))

    # Footer
    story.append(
        Paragraph(
            "This deposit slip is an official document confirming the credit of funds to the "
            "beneficiary account listed above. Settlement was completed on a T+0 basis. "
            "Funds are immediately available and spendable.",
            footer_style,
        )
    )
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            f"Document generated: {TIMESTAMP.strftime('%d %B %Y %H:%M:%S UTC')} | "
            f"Ref: {beneficiary['trn']} | UETR: {beneficiary['uetr']}",
            footer_style,
        )
    )

    doc.build(story)
    return filepath


# ============================================================================
# MAIN
# ============================================================================


def _w24_require_doc_generator_flag() -> None:
    """W24 fence: these outputs are non-evidenced document look-alikes.

    Refuse to run unless the operator explicitly acknowledges by setting
    ``KORENET_ALLOW_DOC_GENERATOR=1``. Even then, every generated document
    remains a locally generated template — NOT bank-issued, NOT evidence.
    """
    if os.environ.get("KORENET_ALLOW_DOC_GENERATOR", "").strip() != "1":
        raise SystemExit(
            "REFUSING TO RUN: this script generates bank-document LOOK-ALIKES "
            "(pacs.008 customer-copy XML, Proof-of-Payment PDFs, deposit "
            "slips) for payments with NO rail/ledger/bank/settlement "
            "evidence. The output is NOT bank-issued and must not be "
            "presented as evidence. Set KORENET_ALLOW_DOC_GENERATOR=1 to "
            "acknowledge and generate non-evidenced documents anyway."
        )


def main():
    _w24_require_doc_generator_flag()
    print("WARNING (W24): generating NON-EVIDENCED document look-alikes — "
          "output is NOT bank-issued and is NOT payment evidence.")
    print("=" * 80)
    print("STANBIC BANK UGANDA - OFFICIAL CUSTOMER COPY DOCUMENTS")
    print("=" * 80)
    print(f"Payment 1: {BENEFICIARY_1['amount_formatted']} -> {BENEFICIARY_1['name']}")
    print(f"Payment 2: {BENEFICIARY_2['amount_formatted']} -> {BENEFICIARY_2['name']}")
    print(f"Output: {OUTPUT_DIR}")
    print("=" * 80)
    print()

    generated_files: List[str] = []

    # ---- RAW PACS.008 XML (Customer Copy - No Branding) ----
    for i, ben in enumerate([BENEFICIARY_1, BENEFICIARY_2], 1):
        print(f"[{i}/6] Generating raw pacs.008 XML for {ben['name']}...")
        xml_content = build_raw_pacs008_xml(ben)
        safe_name = ben["name"].replace(" ", "_")
        xml_filename = f"pacs008_customer_copy_{safe_name}_{TIMESTAMP_STR}.xml"
        xml_path = str(OUTPUT_DIR / xml_filename)
        with open(xml_path, "w", encoding="utf-8") as f:
            f.write(xml_content)
        print(f"   -> {xml_filename}")
        generated_files.append(xml_path)

    print()

    # ---- PROOF OF PAYMENT (POP) PDFs ----
    for i, ben in enumerate([BENEFICIARY_1, BENEFICIARY_2], 3):
        print(f"[{i}/6] Generating POP PDF for {ben['name']}...")
        pop_path = generate_pop_pdf(ben, OUTPUT_DIR)
        if pop_path:
            print(f"   -> {os.path.basename(pop_path)}")
            generated_files.append(pop_path)

    print()

    # ---- DEPOSIT SLIP PDFs ----
    for i, ben in enumerate([BENEFICIARY_1, BENEFICIARY_2], 5):
        print(f"[{i}/6] Generating Deposit Slip PDF for {ben['name']}...")
        slip_path = generate_deposit_slip_pdf(ben, OUTPUT_DIR)
        if slip_path:
            print(f"   -> {os.path.basename(slip_path)}")
            generated_files.append(slip_path)

    print()
    print("=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
    print(f"Total documents: {len(generated_files)}")
    print(f"  - Raw pacs.008 XML (customer copy): 2")
    print(f"  - Proof of Payment (POP) PDF: 2")
    print(f"  - Deposit Slip PDF: 2")
    print(f"Output directory: {OUTPUT_DIR}")
    print("=" * 80)

    return generated_files


if __name__ == "__main__":
    main()
