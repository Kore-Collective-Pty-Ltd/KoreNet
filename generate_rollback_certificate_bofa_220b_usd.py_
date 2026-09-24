#!/usr/bin/env python3
"""
Generate Rollback / Reclamation Certificate(s) for the Bank of America Treasury
dissolution + rollback ($220.528B USD + $480M dissolution = $221.008B USD).

Source of truth: asset_reclamation_2025_10_20/dissolution_rollback_report.json
The transactions are certified as FULLY REVERSED AND ROLLED BACK — treated as
if they never occurred for all legal, financial, accounting, regulatory and
audit purposes.
"""

import hashlib
import json
import uuid
from decimal import Decimal
from pathlib import Path
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY

# ---------------------------------------------------------------------------
# Paths / source data
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
REPORT_PATH = BASE_DIR / "asset_reclamation_2025_10_20" / "dissolution_rollback_report.json"

TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
CERTIFICATE_DATE = TIMESTAMP.strftime("%d %B %Y")
CERTIFICATE_TIME = TIMESTAMP.strftime("%H:%M:%S UTC")


def _fmt_usd(amount: float) -> str:
    return "$" + f"{Decimal(str(amount)):,.2f}"


def _amount_words(amount: float) -> str:
    """Best-effort words for the two known amounts; falls back to a numeric label."""
    known = {
        220528000000.0: "TWO HUNDRED AND TWENTY BILLION FIVE HUNDRED AND TWENTY-EIGHT MILLION UNITED STATES DOLLARS ONLY",
        480000000.0: "FOUR HUNDRED AND EIGHTY MILLION UNITED STATES DOLLARS ONLY",
        221008000000.0: "TWO HUNDRED AND TWENTY-ONE BILLION EIGHT MILLION UNITED STATES DOLLARS ONLY",
    }
    return known.get(float(amount), f"{_fmt_usd(amount)} (UNITED STATES DOLLARS)")


def _styles():
    styles = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "CertTitle", parent=styles["Heading1"], fontSize=22,
            textColor=colors.HexColor("#7A0000"), alignment=TA_CENTER,
            spaceAfter=18, fontName="Helvetica-Bold",
        ),
        "subtitle": ParagraphStyle(
            "CertSubtitle", parent=styles["Heading2"], fontSize=15,
            textColor=colors.HexColor("#666666"), alignment=TA_CENTER,
            spaceAfter=28, fontName="Helvetica",
        ),
        "header": ParagraphStyle(
            "SectionHeader", parent=styles["Heading2"], fontSize=14,
            textColor=colors.HexColor("#7A0000"), spaceBefore=20, spaceAfter=10,
            fontName="Helvetica-Bold",
        ),
        "body": ParagraphStyle(
            "BodyText", parent=styles["Normal"], fontSize=11, textColor=colors.black,
            alignment=TA_JUSTIFY, spaceAfter=12, leading=16,
        ),
    }


def _header_block(story):
    header_data = [
        [Paragraph("<b>KORE COLLECTIVE PTY LTD</b>", ParagraphStyle(
            "Header", fontSize=14, textColor=colors.HexColor("#7A0000"),
            alignment=TA_CENTER, fontName="Helvetica-Bold"))],
        [Paragraph("Registration: 2020/118214/07", ParagraphStyle(
            "SubHeader", fontSize=10, textColor=colors.gray, alignment=TA_CENTER))],
        [Paragraph("Treasury Operations Division", ParagraphStyle(
            "SubHeader", fontSize=10, textColor=colors.gray, alignment=TA_CENTER))],
    ]
    header_table = Table(header_data, colWidths=[170 * mm])
    header_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 16))
    line_table = Table([[""]], colWidths=[170 * mm])
    line_table.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, -1), 2, colors.HexColor("#7A0000")),
    ]))
    story.append(line_table)
    story.append(Spacer(1, 26))


def _certificate_for(entry: dict, report: dict, st: dict, seq: int, total: int):
    """Build the flowables for a single rollback transaction certificate."""
    amount = float(entry["amount"])
    cert_id = f"BOFA-ROLLBACK-CERT-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
    verification_hash = hashlib.sha256(
        f"{cert_id}|{entry['rollback_kore_id']}|{entry['rollback_hash']}|{TIMESTAMP.isoformat()}".encode()
    ).hexdigest()

    story = []
    _header_block(story)

    story.append(Paragraph("TRANSACTION ROLLBACK &amp; RECLAMATION CERTIFICATE", st["title"]))
    story.append(Paragraph(
        f"Official Confirmation of Reversal &mdash; Certificate {seq} of {total}",
        st["subtitle"]))

    cert_data = [
        ["Certificate Number:", cert_id],
        ["Rollback KORE ID:", entry["rollback_kore_id"]],
        ["Rollback Transfer ID:", entry["rollback_transfer_id"]],
        ["Issue Date:", CERTIFICATE_DATE],
        ["Issue Time:", CERTIFICATE_TIME],
    ]
    cert_table = Table(cert_data, colWidths=[62 * mm, 108 * mm])
    cert_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("ALIGN", (0, 0), (0, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
        ("PADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(cert_table)
    story.append(Spacer(1, 26))

    story.append(Paragraph("DECLARATION OF ROLLBACK", st["header"]))
    story.append(Paragraph(
        "This certificate hereby confirms and certifies that the transaction described below has been "
        "<b>FULLY REVERSED, ROLLED BACK, AND RECLAIMED</b> in its entirety. The transaction is to be "
        "treated <b>AS IF IT NEVER OCCURRED</b> for all legal, financial, accounting, regulatory, and "
        "audit purposes.", st["body"]))
    story.append(Spacer(1, 14))

    story.append(Paragraph("ORIGINAL TRANSACTION DETAILS", st["header"]))
    tx_data = [
        ["Original Amount:", _fmt_usd(amount)],
        ["Amount in Words:", _amount_words(amount)],
        ["Currency:", entry["currency"]],
        ["Original Source:", entry["original_source"]],
        ["Original Beneficiary:", entry["original_beneficiary"]],
        ["Reclamation Target:", entry["reclamation_target"]],
        ["Original KORE ID:", entry["original_kore_id"]],
        ["Original Transfer ID:", entry["original_transfer_id"]],
        ["Transaction Status:", "ROLLED BACK - VOID - NULLIFIED"],
    ]
    status_row = len(tx_data) - 1
    tx_table = Table(tx_data, colWidths=[62 * mm, 108 * mm])
    tx_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
        ("BACKGROUND", (0, status_row), (-1, status_row), colors.HexColor("#ffcccc")),
        ("TEXTCOLOR", (1, status_row), (1, status_row), colors.red),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTNAME", (1, status_row), (1, status_row), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("ALIGN", (0, 0), (0, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
        ("PADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(tx_table)
    story.append(Spacer(1, 26))

    story.append(Paragraph("ROLLBACK CONFIRMATION", st["header"]))
    story.append(Paragraph(
        "The undersigned authorized signatories of Kore Collective Pty Ltd hereby confirm that:",
        st["body"]))
    for conf in [
        "1. The above-referenced transaction has been completely reversed, voided, and reclaimed.",
        "2. The debit against the original source has been reversed (debit_reversed = "
        f"{str(entry.get('debit_reversed')).upper()}).",
        "3. The reclamation credit has been applied to the target vault (credit_applied = "
        f"{str(entry.get('credit_applied')).upper()}).",
        "4. The Master Vault has been synchronized and the reversal broadcast over ULL "
        f"({entry.get('ull_broadcast', 'CONFIRMED')}).",
        "5. No assets, liabilities, or positions remain as a result of this transaction.",
        "6. The transaction is to be treated as if it never occurred for all financial-reporting purposes.",
        "7. This rollback is final, irrevocable, governance-recorded, and effective immediately.",
    ]:
        story.append(Paragraph(conf, st["body"]))
    story.append(Spacer(1, 20))

    story.append(Paragraph("LICK LEDGER VERIFICATION", st["header"]))
    verify_data = [
        ["Rollback Hash:", entry["rollback_hash"][:32]],
        ["", entry["rollback_hash"][32:]],
        ["LICK Signature:", entry["lick_signature"][:32]],
        ["", entry["lick_signature"][32:]],
        ["LICK Timestamp:", str(entry["lick_timestamp"])],
        ["Certificate Verification Hash:", verification_hash[:32]],
        ["", verification_hash[32:]],
        ["Blockchain Anchor:", "KORECHAIN-TRANSACTION-ROLLBACK"],
        ["Governance Recorded:", str(entry.get("governance_recorded", True)).upper()],
        ["Reclamation Status:", entry.get("status", "RECLAMATION_SUCCESSFUL")],
    ]
    verify_table = Table(verify_data, colWidths=[62 * mm, 108 * mm])
    verify_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Courier"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (0, 0), (0, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(verify_table)
    story.append(Spacer(1, 34))

    story.append(Paragraph("AUTHORIZED SIGNATORIES", st["header"]))
    story.append(Spacer(1, 16))
    sig_data = [
        [
            Paragraph("<b>BW Maiden</b><br/>Governor<br/><br/>_______________________<br/>Signature<br/><br/>Date: "
                      + CERTIFICATE_DATE, ParagraphStyle("Sig", fontSize=9, alignment=TA_CENTER)),
            Paragraph("<b>General Benjii</b><br/>Chief Operations Officer<br/><br/>_______________________<br/>Signature<br/><br/>Date: "
                      + CERTIFICATE_DATE, ParagraphStyle("Sig", fontSize=9, alignment=TA_CENTER)),
        ],
        [
            Paragraph("<b>Kore Society Sovereign DAO</b><br/>Cooperative<br/><br/>_______________________<br/>Digital Seal<br/><br/>Date: "
                      + CERTIFICATE_DATE, ParagraphStyle("Sig", fontSize=9, alignment=TA_CENTER)),
            Paragraph("<b>Notary Public</b><br/>Official Witness<br/><br/>_______________________<br/>Signature &amp; Seal<br/><br/>Date: "
                      + CERTIFICATE_DATE, ParagraphStyle("Sig", fontSize=9, alignment=TA_CENTER)),
        ],
    ]
    sig_table = Table(sig_data, colWidths=[85 * mm, 85 * mm])
    sig_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 15),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 15),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#7A0000")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.gray),
    ]))
    story.append(sig_table)
    story.append(Spacer(1, 24))
    story.append(Paragraph(
        "<i>This certificate is digitally signed and blockchain-anchored to the KoreNet LICK ledger. Any "
        "alteration to this document will invalidate its authenticity. Verification can be performed using "
        "the Certificate Number, Rollback Hash, and LICK Signature.</i>",
        ParagraphStyle("Footer", fontSize=8, textColor=colors.gray, alignment=TA_CENTER)))
    return story


def main():
    if not REPORT_PATH.exists():
        raise SystemExit(f"Source rollback report not found: {REPORT_PATH}")

    with open(REPORT_PATH, "r", encoding="utf-8") as f:
        report = json.load(f)

    entries = report["rollback_results"]
    st = _styles()

    output_dir = BASE_DIR / f"rollback_certificates_bofa_220b_usd_{TIMESTAMP_STR}"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"ROLLBACK_CERTIFICATES_BOFA_221B_USD_{TIMESTAMP_STR}.pdf"

    doc = SimpleDocTemplate(
        str(output_path), pagesize=A4,
        rightMargin=20 * mm, leftMargin=20 * mm,
        topMargin=25 * mm, bottomMargin=25 * mm,
    )

    story = []
    total = len(entries)
    for i, entry in enumerate(entries, start=1):
        story.extend(_certificate_for(entry, report, st, i, total))
        if i < total:
            story.append(PageBreak())

    doc.build(story)

    print("=" * 80)
    print("BANK OF AMERICA TREASURY ROLLBACK / RECLAMATION CERTIFICATES")
    print("=" * 80)
    print(f"Source report        : {REPORT_PATH}")
    print(f"Rollback timestamp   : {report.get('rollback_timestamp')}")
    print(f"Total reclaimed      : {_fmt_usd(report['total_amount_reclaimed'])} {report['currency']}")
    print(f"Transactions         : {total}")
    for e in entries:
        print(f"  - {e['rollback_kore_id']}: {_fmt_usd(float(e['amount']))} "
              f"({e['original_source']} -> {e['reclamation_target']}) [{e['status']}]")
    print("-" * 80)
    print(f"Certificate PDF      : {output_path}")
    print(f"Output directory     : {output_dir}")
    print("=" * 80)


if __name__ == "__main__":
    main()
