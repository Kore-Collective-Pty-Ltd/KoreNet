# -*- coding: utf-8 -*-
#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""Standard Bank sovereign treasury originator KYC reference PDF."""

raise RuntimeError("RETIRED: Standard Bank treasury source account removed pending re-onboarding; this generator is disabled.")

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

REPO = Path(__file__).resolve().parent
STD_BLUE = colors.HexColor("#0033A0")
ISSUED = datetime.now(timezone.utc)

LEDGER = {
    "koreId": "KORE-LEDGER-SB-MARINEF-5BUSD-20260526-FEAF508C",
    "uetr": "beffb187-92e4-492a-abe5-05d88050681a",
    "mergeReference": "MERGE-SMBC-4108061-20260526-FEAF508C",
    "amountUsd": "5,000,000,000.00",
}

KYC = {
    "accountId": "SOV-SBZAZAJJ-REMOVED-PENDING-REONBOARDING",
    "accountNumber": "REMOVED-PENDING-REONBOARDING",
    "accountName": "Kore Collective (Pty) Ltd - Sovereign Global",
    "accountType": "VOSTRO",
    "accountTier": "SOVEREIGN_CORRIDOR",
    "vaultId": "STANDBANK_ZAR_CORRIDOR",
    "poolId": "POOL-SBZAZAJJ",
    "bankName": "Standard Bank of South Africa Limited",
    "bankReg": "1962/000738/06",
    "swift": "SBZAZAJJ",
    "branchCode": "051001",
    "branchName": "Standard Bank Corporate / Treasury",
    "legalName": "Kore Collective Pty Ltd",
    "registration": "2020/118214/07",
    "address": "Johannesburg, Gauteng, South Africa",
    "kyc": "UNVERIFIED",
    "aml": "UNVERIFIED",
    "sanctions": "UNVERIFIED",
    "risk": "LOW",
    "reviewDate": "2026-02-20",
    "intCert": "INTCERT-SBZAZAJJ-20260525-C71C4662",
    "ceo": "Bryan Maiden",
    "cfo": "Zaheer Sheikh",
    "sigAcct": "000411071 (KORE-OPS-1-STD)",
    "rm": "Pieter du Plessis",
    "banker": "Wow Nondabula",
    "bankerPhone": "074 555 8308",
    "dir1": "Bryan Wayne Maiden",
    "dir2": "Francis Hendrika van Heerden",
}


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "title",
            parent=base["Heading1"],
            fontSize=18,
            textColor=STD_BLUE,
            alignment=TA_CENTER,
            spaceAfter=8,
        ),
        "subtitle": ParagraphStyle(
            "subtitle",
            parent=base["Normal"],
            fontSize=10,
            alignment=TA_CENTER,
            spaceAfter=14,
        ),
        "h2": ParagraphStyle(
            "h2",
            parent=base["Heading2"],
            fontSize=12,
            textColor=STD_BLUE,
            spaceBefore=12,
            spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "body",
            parent=base["Normal"],
            fontSize=9,
            alignment=TA_JUSTIFY,
            spaceAfter=6,
        ),
        "small": ParagraphStyle(
            "small",
            parent=base["Normal"],
            fontSize=8,
            textColor=colors.grey,
            alignment=TA_JUSTIFY,
        ),
    }


def _table(rows, col_widths=None):
    if not col_widths:
        col_widths = [52 * mm, 118 * mm]
    t = Table(rows, colWidths=col_widths)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8EEF7")),
                ("TEXTCOLOR", (0, 0), (0, -1), STD_BLUE),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return t


def build_pdf(out_path: Path) -> str:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc_id = f"KYC-SB-ORIGIN-{ISSUED.strftime('%Y%m%d')}-{hashlib.sha256(str(out_path).encode()).hexdigest()[:8].upper()}"
    s = _styles()
    story = []

    story.append(Paragraph("KORE COLLECTIVE PTY LTD", s["title"]))
    story.append(Paragraph(f"Reg. No. {KYC['registration']} | KoreNet Sovereign Stack", s["subtitle"]))
    story.append(Paragraph("ORIGINATOR KYC REFERENCE", s["title"]))
    story.append(Paragraph("Standard Bank Treasury Account - System Ledger Source", s["subtitle"]))
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            f"<b>Document ID:</b> {doc_id}<br/>"
            f"<b>Issued (UTC):</b> {ISSUED.strftime('%Y-%m-%d %H:%M:%S')}<br/>"
            f"<b>Ledger Kore ID:</b> {LEDGER['koreId']}<br/>"
            f"<b>UETR:</b> {LEDGER['uetr']}<br/>"
            f"<b>Related deposit:</b> USD {LEDGER['amountUsd']} (Marine Foundation / SMBC)",
            s["body"],
        )
    )
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "<b>Notice:</b> This document is a Kore Collective-authored KYC reference pack for "
            "the Standard Bank originating account used on KoreNet system ledger instructions. "
            "It is <b>not</b> a bank-issued FICA certificate. Receiving institutions must verify "
            "independently with Standard Bank.",
            s["small"],
        )
    )

    story.append(Paragraph("1. Standard Bank Account (Originator)", s["h2"]))
    story.append(
        _table(
            [
                ["Account ID", KYC["accountId"]],
                ["Account number", KYC["accountNumber"]],
                ["Account name", KYC["accountName"]],
                ["Account type", f"{KYC['accountType']} / {KYC['accountTier']}"],
                ["Currency (base)", "ZAR"],
                ["Vault / pool", f"{KYC['vaultId']} / {KYC['poolId']}"],
                ["Bank", KYC["bankName"]],
                ["Bank registration", KYC["bankReg"]],
                ["SWIFT BIC", f"{KYC['swift']} / {KYC['swift']}XXX"],
                ["Branch", f"{KYC['branchCode']} - {KYC['branchName']}"],
                ["Treasury desk", "Standard Bank Treasury"],
                ["Regulator", "SARB (South Africa)"],
            ]
        )
    )

    story.append(Paragraph("2. Legal Entity (Account Holder)", s["h2"]))
    story.append(
        _table(
            [
                ["Legal name", KYC["legalName"]],
                ["Registration", KYC["registration"]],
                ["Entity type", "Private Company (Pty Ltd)"],
                ["Jurisdiction", "South Africa"],
                ["Registered address", KYC["address"]],
                ["Business activity", "Sovereign financial infrastructure and global treasury"],
                ["Industry", "Financial services / Fintech"],
                ["Tax authority", "South African Revenue Service"],
                ["Contact", "bryan@korenet.cloud"],
                ["Compliance", "compliance@korenet.cloud"],
            ]
        )
    )

    story.append(PageBreak())
    story.append(Paragraph("3. Compliance & Screening", s["h2"]))
    story.append(
        _table(
            [
                ["KYC status", KYC["kyc"]],
                ["AML status", KYC["aml"]],
                ["Sanctions screening", KYC["sanctions"]],
                ["Risk rating", KYC["risk"]],
                ["Last review date", KYC["reviewDate"]],
                ["Frameworks", "FATF, FICA, POPIA, Basel III, OFAC, UN, EU, SARB lists"],
                ["Integration certificate", KYC["intCert"]],
                ["Global KYC ref", "KYC-AML-GLOBAL-F70E39AD2598"],
            ]
        )
    )

    story.append(Paragraph("4. Mandate, Signatories & Bank Relationship", s["h2"]))
    story.append(
        _table(
            [
                ["Treasury pairing", "BRYAN-MAIDEN-STD-TREASURY-001"],
                ["CEO signatory", KYC["ceo"]],
                ["CFO (quorum)", KYC["cfo"]],
                ["Signature account", KYC["sigAcct"]],
                ["Director (primary)", f"{KYC['dir1']} - full authority, PEP: No, sanctions: CLEAR"],
                ["Director (secondary)", f"{KYC['dir2']} - full authority, PEP: No, sanctions: CLEAR"],
                ["Relationship manager", KYC["rm"]],
                ["Corporate banker", f"{KYC['banker']} ({KYC['bankerPhone']})"],
                ["Linked ops accounts", "KORE-OPS-1-STD through KORE-OPS-4-STD"],
            ]
        )
    )

    story.append(Paragraph("5. Verification & Source Registry", s["h2"]))
    story.append(
        Paragraph(
            "Independent verification: contact Standard Bank Corporate Banking with account "
            f"<b>{KYC['accountNumber']}</b> and SWIFT <b>{KYC['swift']}</b>. KoreNet integration "
            "evidence: deployments/sovereign_evidence/integration_certificates/SBZAZAJJ/",
            s["body"],
        )
    )
    story.append(Spacer(1, 8))
    story.append(
        _table(
            [
                ["Config", "config/coreledger/bryan-maiden-standard-treasury-pairing.yaml"],
                ["Accounts", "config/accounts/_bank_accounts_standard-bank.yaml"],
                ["API registry", "KoreNet.API/appsettings.json (SOV-SBZAZAJJ-REMOVED-PENDING-REONBOARDING)"],
                ["Sovereign activation", "SOV-STANDARDBANK-FULL-20260521"],
            ]
        )
    )

    story.append(Spacer(1, 16))
    story.append(
        Paragraph(
            f"<b>Digital reference hash (SHA-256):</b> "
            f"{hashlib.sha256((KYC['accountNumber'] + KYC['swift'] + doc_id).encode()).hexdigest()}",
            s["small"],
        )
    )
    story.append(
        Paragraph(
            "END OF ORIGINATOR KYC REFERENCE - STANDARD BANK TREASURY",
            ParagraphStyle("end", parent=s["subtitle"], textColor=STD_BLUE),
        )
    )

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=20 * mm,
        bottomMargin=18 * mm,
        title="Standard Bank Originator KYC",
        author="Kore Collective Pty Ltd",
    )
    doc.build(story)
    return doc_id


def main():
    default_out = (
        REPO
        / "docs"
        / "ledger_deposits"
        / "standard_bank_marine_foundation_5b_usd_20260526_191130"
        / "02_ON_FILE_MANUAL_DEPOSIT"
        / f"SB_Originator_KYC_Standard_Bank_Treasury_{ISSUED.strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    out = default_out
    doc_id = build_pdf(out)
    meta = {
        "documentId": doc_id,
        "pdfPath": str(out),
        "issuedAt": ISSUED.isoformat(),
        "ledgerCorrelation": LEDGER,
        "accountNumber": KYC["accountNumber"],
    }
    meta_path = out.with_suffix(".json")
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("PDF:", out)
    print("Meta:", meta_path)
    print("Document ID:", doc_id)


if __name__ == "__main__":
    main()
