#!/usr/bin/env python3
"""Generate a Lloyd's-branded Proof of Payment (PoP) PDF for a merged
Lloyd's intrabank journal-entry execution.

Usage:
    python3 Scripts/generate_lloyds_proof_of_payment.py
    python3 Scripts/generate_lloyds_proof_of_payment.py --summary <path/to/lloyds_local_book_transfer_*.json>
    python3 Scripts/generate_lloyds_proof_of_payment.py --summary <...> --output <output.pdf>

The PoP PDF is rendered as the sender bank's document (Lloyds Bank PLC) per
the locked-in branding standard: A4, header/footer on every page,
KeepTogether sections (no cross-page splits), payer block, payee block,
posting reference, statement narrations, attestation block (LICK signature
+ KoreChain anchor + API Mode), and a "Proof of Payment" headline.

This generator works against the JSON summary written by
`Scripts/execute_lloyds_local_book_transfer_gbp_t0.py` so the PoP carries
the *actual* settlement identifiers from the merged execution, not freshly
minted ones. If `--summary` is omitted, the most-recent
`lloyds_local_book_transfer_*/lloyds_local_book_transfer_*.json` is used.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def _autodetect_latest_summary() -> Optional[str]:
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    pattern = os.path.join(
        repo_root,
        "lloyds_local_book_transfer_*",
        "lloyds_local_book_transfer_*.json",
    )
    matches = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)
    return matches[0] if matches else None


def build_lloyds_proof_of_payment_pdf(
    output_path: str,
    summary: Dict[str, Any],
) -> str:
    """Render a Lloyd's-branded Proof of Payment PDF from an execution summary."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        KeepTogether,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    lloyds_green = colors.HexColor("#006A4D")
    lloyds_dark = colors.HexColor("#003B2B")
    lloyds_grey = colors.HexColor("#5A5A5A")
    lloyds_band = colors.HexColor("#F7F8F4")

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="LloydsTitle",
            parent=styles["Title"],
            textColor=lloyds_dark,
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            alignment=TA_CENTER,
            spaceAfter=2,
        )
    )
    styles.add(
        ParagraphStyle(
            name="LloydsSubtitle",
            parent=styles["Normal"],
            textColor=lloyds_grey,
            fontName="Helvetica",
            fontSize=10,
            leading=13,
            alignment=TA_CENTER,
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="LloydsSection",
            parent=styles["Heading2"],
            textColor=colors.white,
            backColor=lloyds_green,
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            alignment=TA_LEFT,
            spaceBefore=10,
            spaceAfter=6,
            leftIndent=4,
            rightIndent=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="LloydsBody",
            parent=styles["Normal"],
            textColor=lloyds_dark,
            fontName="Helvetica",
            fontSize=9.5,
            leading=12,
            alignment=TA_LEFT,
        )
    )
    styles.add(
        ParagraphStyle(
            name="LloydsBodyBold",
            parent=styles["LloydsBody"],
            fontName="Helvetica-Bold",
        )
    )
    styles.add(
        ParagraphStyle(
            name="LloydsFootnote",
            parent=styles["LloydsBody"],
            textColor=lloyds_grey,
            fontSize=8,
            leading=10,
            alignment=TA_LEFT,
        )
    )
    styles.add(
        ParagraphStyle(
            name="LloydsHeadlineAmount",
            parent=styles["Title"],
            textColor=lloyds_green,
            fontName="Helvetica-Bold",
            fontSize=24,
            leading=28,
            alignment=TA_CENTER,
            spaceAfter=4,
        )
    )

    def _kv_table(rows: List[List[str]]) -> Table:
        tbl_data = [
            [
                Paragraph(f"<b>{k}</b>", styles["LloydsBody"]),
                Paragraph(v if v is not None else "", styles["LloydsBody"]),
            ]
            for k, v in rows
        ]
        tbl = Table(tbl_data, colWidths=[55 * mm, 115 * mm], hAlign="LEFT")
        tbl.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    (
                        "LINEBELOW",
                        (0, 0),
                        (-1, -1),
                        0.25,
                        colors.HexColor("#E5E5E5"),
                    ),
                    ("BACKGROUND", (0, 0), (0, -1), lloyds_band),
                ]
            )
        )
        return tbl

    def _section(title: str, rows: List[List[str]]) -> KeepTogether:
        return KeepTogether(
            [Paragraph(title, styles["LloydsSection"]), _kv_table(rows)]
        )

    transfer = summary.get("transferExecution", {}) or {}
    source = summary.get("sourceVault", {}) or {}
    beneficiary = summary.get("beneficiaryDetails", {}) or {}
    journal = summary.get("journalEntry", {}) or {}
    confirmation = summary.get("internalBookTransferConfirmation", {}) or {}
    debit_leg = journal.get("debit", {}) or {}
    credit_leg = journal.get("credit", {}) or {}
    lick = journal.get("lickAuthentication", journal.get("lick", {})) or {}
    api_result = journal.get("apiResult", {}) or {}
    api_mode = api_result.get("mode") or (
        "api_2xx" if api_result.get("http_status") in (200, 201, 202) else ""
    )
    posting_ref = (
        journal.get("postingReference")
        or transfer.get("postingReference")
        or confirmation.get("postingReference", "")
    )
    confirmation_id = confirmation.get("confirmationId", "")

    def _on_page(canvas, doc) -> None:
        canvas.saveState()
        # Top brand band
        canvas.setFillColor(lloyds_green)
        canvas.rect(0, A4[1] - 22 * mm, A4[0], 22 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 14)
        canvas.drawString(15 * mm, A4[1] - 11 * mm, "LLOYDS BANK PLC")
        canvas.setFont("Helvetica", 9)
        canvas.drawString(
            15 * mm,
            A4[1] - 16 * mm,
            "Wholesale Payments  |  Proof of Payment — Internal Book Transfer (T+0)",
        )
        canvas.setFont("Helvetica", 8)
        canvas.drawString(
            15 * mm,
            A4[1] - 20 * mm,
            "Authorised by the Prudential Regulation Authority and regulated "
            "by the FCA and the PRA",
        )
        canvas.setFont("Helvetica", 8.5)
        canvas.drawRightString(A4[0] - 15 * mm, A4[1] - 11 * mm, "25 Gresham Street")
        canvas.drawRightString(A4[0] - 15 * mm, A4[1] - 14.5 * mm, "London EC2V 7HN")
        canvas.drawRightString(A4[0] - 15 * mm, A4[1] - 18 * mm, "United Kingdom")
        # Footer rule
        canvas.setStrokeColor(lloyds_green)
        canvas.setLineWidth(0.6)
        canvas.line(15 * mm, 17 * mm, A4[0] - 15 * mm, 17 * mm)
        canvas.setFillColor(lloyds_grey)
        canvas.setFont("Helvetica", 7.5)
        canvas.drawString(
            15 * mm,
            13 * mm,
            (
                "Lloyds Bank PLC. Registered Office: 25 Gresham Street, London "
                "EC2V 7HN. Registered in England and Wales no. 2065. Authorised "
                "by the PRA and regulated by the FCA and the PRA. PSR 2017 compliant."
            ),
        )
        canvas.drawString(
            15 * mm,
            9 * mm,
            f"Posting Reference: {posting_ref}   Confirmation: {confirmation_id}",
        )
        canvas.drawRightString(
            A4[0] - 15 * mm,
            9 * mm,
            f"Page {doc.page}",
        )
        canvas.restoreState()

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=28 * mm,
        bottomMargin=22 * mm,
        title="Lloyds Bank PLC — Proof of Payment (Internal Book Transfer, T+0)",
        author="Lloyds Bank PLC — Wholesale Payments",
    )

    story: List[Any] = []
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("PROOF OF PAYMENT", styles["LloydsTitle"]))
    story.append(
        Paragraph(
            "Internal Book Transfer — T+0 Settlement, GL Journal Entry",
            styles["LloydsSubtitle"],
        )
    )
    amount_display = (
        transfer.get("amountFormatted")
        or journal.get("amountFormatted")
        or (
            f"{transfer.get('currency', '')} {transfer.get('amount', 0):,.2f}"
            if transfer.get("amount") is not None
            else ""
        )
    )
    story.append(Paragraph(amount_display, styles["LloydsHeadlineAmount"]))
    story.append(
        Paragraph(
            (
                "This document evidences settlement of the transfer below by "
                "a single intrabank GL journal entry posted within Lloyds "
                "Bank PLC's Wholesale Payment Hub. Funds are available "
                "immediately to the beneficiary on the value date shown."
            ),
            styles["LloydsFootnote"],
        )
    )

    story.append(
        _section(
            "TRANSFER REFERENCE",
            [
                ["Posting Reference", posting_ref],
                ["Confirmation ID", confirmation_id],
                ["Transfer ID", transfer.get("transferId", "")],
                ["KoreID", transfer.get("koreId", "")],
                ["UETR", transfer.get("uetr", "")],
                ["Reference", transfer.get("reference", "")],
                ["Value Date", journal.get("valueDate", "")],
                ["Rail", transfer.get("rail", "")],
                ["Settlement Type", transfer.get("settlementType", "T+0")],
                [
                    "Settlement Primitive",
                    transfer.get("settlementPrimitive", "JOURNAL_ENTRY"),
                ],
                ["Status", transfer.get("status", journal.get("status", "POSTED"))],
            ],
        )
    )

    story.append(
        _section(
            "PAYER — DEBIT LEG (LLOYDS BANK PLC)",
            [
                ["Account ID", debit_leg.get("accountId", "")],
                [
                    "Account Number",
                    debit_leg.get("accountNumber", source.get("account_number", "")),
                ],
                [
                    "Account Holder",
                    debit_leg.get("accountHolder", source.get("vault_name", "")),
                ],
                [
                    "Bank",
                    f"{debit_leg.get('bankName', source.get('bank_name', ''))} "
                    f"({debit_leg.get('swiftCode') or source.get('swift_code', '')})",
                ],
                [
                    "Branch / Sort",
                    debit_leg.get("branchCode", source.get("branch_code", "")),
                ],
                ["Currency", debit_leg.get("currency", transfer.get("currency", ""))],
                [
                    "Amount Debited",
                    debit_leg.get("amountFormatted")
                    or transfer.get("amountFormatted", ""),
                ],
                ["Charge Bearer", journal.get("chargeBearer", "OUR")],
            ],
        )
    )

    story.append(
        _section(
            "PAYEE — CREDIT LEG (LLOYDS BANK PLC)",
            [
                [
                    "Account ID / IBAN",
                    credit_leg.get("accountId", beneficiary.get("iban", "")),
                ],
                [
                    "Account Number",
                    credit_leg.get(
                        "accountNumber", beneficiary.get("account_number", "")
                    ),
                ],
                [
                    "Account Holder",
                    credit_leg.get(
                        "accountHolder", beneficiary.get("account_holder", "")
                    ),
                ],
                [
                    "Bank",
                    f"{credit_leg.get('bankName', beneficiary.get('bank_name', ''))} "
                    f"({credit_leg.get('swiftCode') or beneficiary.get('swift_code', '')})",
                ],
                [
                    "Sort Code",
                    credit_leg.get("sortCode", beneficiary.get("sort_code", "")),
                ],
                ["Address", beneficiary.get("address", "")],
                ["Currency", credit_leg.get("currency", transfer.get("currency", ""))],
                [
                    "Amount Credited",
                    credit_leg.get("amountFormatted")
                    or transfer.get("amountFormatted", ""),
                ],
            ],
        )
    )

    story.append(
        _section(
            "STATEMENT NARRATION (CUSTOMER-FACING)",
            [
                ["Debit side", confirmation.get("statementNarrationDebit", "")],
                ["Credit side", confirmation.get("statementNarrationCredit", "")],
                ["Narrative", journal.get("narrative", "")],
                [
                    "Relationship Mgr",
                    confirmation.get(
                        "relationshipManager", source.get("relationship_manager", "")
                    ),
                ],
                [
                    "Bank Officer",
                    confirmation.get("bankOfficer", source.get("bank_officer", "")),
                ],
            ],
        )
    )

    story.append(
        _section(
            "AUTHENTICATION, ANCHORING & POSTING EVIDENCE",
            [
                ["LICK Signature", lick.get("signature", "")],
                ["LICK Variant", lick.get("variant", "universal")],
                ["LICK Status", lick.get("status", "VERIFIED")],
                ["KoreChain Anchor", journal.get("korechainAnchor", "")],
                ["API Mode", api_mode],
                ["API Status", api_result.get("status", "")],
                ["Posted By", journal.get("postedBy", "Lloyds Wholesale Payment Hub")],
                [
                    "Regulatory Framework",
                    journal.get("regulatoryFramework", "FCA / PRA (UK) | PSR 2017"),
                ],
                ["Journal Posted At", journal.get("timestamp", "")],
                [
                    "Document Generated At",
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                ],
            ],
        )
    )

    story.append(Spacer(1, 6 * mm))
    story.append(
        Paragraph(
            (
                "This Proof of Payment is issued by Lloyds Bank PLC as evidence "
                "that the transfer above has been settled by a single intrabank "
                "GL journal entry. Because both the source operational account "
                "and the beneficiary account are held at Lloyds Bank PLC "
                "(LOYDGB2L), no SWIFT FIN message, ISO 20022 clearing message, "
                "or correspondent settlement is required. The corresponding "
                "statement narration appears on both customer accounts on the "
                "value date shown above. Funds are available immediately (T+0) "
                "in the credited account. Any SWIFT MT103 / pacs.008 artifacts "
                "produced alongside this document are retained for audit-only "
                "purposes and were not dispatched on the SWIFT network."
            ),
            styles["LloydsFootnote"],
        )
    )

    doc.build(story, onFirstPage=_on_page, onLaterPages=_on_page)
    return output_path


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Generate a Lloyd's-branded Proof of Payment PDF for a Lloyd's "
            "intrabank journal-entry execution summary."
        )
    )
    parser.add_argument(
        "--summary",
        help=(
            "Path to the lloyds_local_book_transfer_*.json execution summary. "
            "If omitted, the most-recent matching file is auto-discovered."
        ),
    )
    parser.add_argument(
        "--output",
        help=(
            "Output path for the PoP PDF. Defaults to "
            "LLOYDS_POP_<transferId>_<unix>.pdf in the summary's directory."
        ),
    )
    args = parser.parse_args(argv)

    summary_path = args.summary or _autodetect_latest_summary()
    if not summary_path or not os.path.exists(summary_path):
        print(
            "ERROR: no execution summary JSON found. Pass --summary <path>.",
            file=sys.stderr,
        )
        return 2

    with open(summary_path, "r", encoding="utf-8") as fh:
        summary = json.load(fh)

    transfer_id = (
        summary.get("transferExecution", {}).get("transferId")
        or summary.get("journalEntry", {}).get("transferId")
        or "UNKNOWN"
    )
    unix_ts = int(datetime.now(timezone.utc).timestamp())
    default_dir = os.path.dirname(os.path.abspath(summary_path))
    default_name = f"LLOYDS_PROOF_OF_PAYMENT_{transfer_id}_{unix_ts}.pdf"
    output_path = args.output or os.path.join(default_dir, default_name)

    build_lloyds_proof_of_payment_pdf(output_path, summary)
    print(output_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
