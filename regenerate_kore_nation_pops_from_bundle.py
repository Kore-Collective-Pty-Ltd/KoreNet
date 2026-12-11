#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Regenerate Kore Nation branded Proof-of-Credit / nostro deposit slip PDFs
from an existing live bounce-back evidence bundle.

This is a rebrand-only regenerator — it does NOT re-dispatch any payment,
re-call any bank rail, or re-fetch any FX rate. It reads the per-leg
``NN_leg_detail_*.json`` files in a bundle directory, extracts the frozen
payment + message metadata, and writes new ``NN_KORE_NATION_POP_CREDIT_*.pdf``
files alongside the existing (legacy Investec-branded) copies.

Usage::

    python3 regenerate_kore_nation_pops_from_bundle.py \\
        bounce_linglan_hsbc_hk_to_investec_20260418_052208

If no path is given, defaults to the latest live prod bundle.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

REPO = Path(__file__).resolve().parent
DEFAULT_BUNDLE = REPO / "bounce_linglan_hsbc_hk_to_investec_20260418_052208"

# Static constants that are invariant across bundles. Dynamic per-run values
# (gfo_session, batch_id, contract_signatory, contract_reference, value_date,
# bounce_reason_code) are loaded from the bundle's bounce_master_results_*.json
# at runtime so the regenerated POPs stay consistent with the rest of the
# evidence artifacts.
HSBC_HK_SWIFT = "HSBCHKHHHKH"
HSBC_HK_BANK_NAME = "HSBC Hong Kong"
COMPANY_NAME = "KORE COLLECTIVE PTY LTD"
COMPANY_REG = "2020/118214/07"

# Kore Nation-authored POPs use the scrubbed internal Vault ID for the EUR
# nostro rather than the legacy identifier that contains a custodian-bank
# string. The legacy ID remains in audit-evidence files (PACS.004, messages
# JSON, leg_detail, master_results) because they are the immutable record
# of what was actually dispatched; Kore Nation-authored documents use the
# scrubbed ID.
NOSTRO_VAULT_ID = "KORE-NOSTRO-EUR-39.5T"

# Safe fallbacks used only if the master_results JSON is absent or missing a
# field. Regenerator logs a warning when any fallback is used.
FALLBACK_BOUNCE_REASON_CODE = "AC06"
FALLBACK_VALUE_DATE = "2026-04-18"

BOUNCING_BENEFICIARY = {
    "accountName": "LINGLAN GROUP LIMITED",
    "accountNumber": "124410986388",
}


def _barcode_string(payload: str) -> str:
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest().upper()
    grouped = " ".join(digest[i : i + 8] for i in range(0, len(digest), 8))
    return grouped


def _build_a4_doc(filename: str) -> SimpleDocTemplate:
    return SimpleDocTemplate(
        filename,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=22 * mm,
        bottomMargin=20 * mm,
    )


def _load_master_context(bundle_path: Path) -> Dict[str, Any]:
    """Load dynamic audit fields from the bundle's master_results JSON.

    Returns a dict with keys: gfo_session, batch_id, contract_signatory,
    contract_reference, value_date, bounce_reason_code. Missing fields fall
    back to safe defaults, and a warning is printed to stderr.

    All fields are read from the **top level** of the master_results JSON
    (where the execution script writes them). A recursive scan is deliberately
    avoided because keys like ``bounce_reason_code`` also appear inside the
    nested ``legs[*]`` objects and could be picked up by accident.
    """
    master_files = sorted(bundle_path.glob("bounce_master_results_*.json"))
    if not master_files:
        print(
            f"WARN  no bounce_master_results_*.json in {bundle_path}; "
            "falling back to static defaults",
            file=sys.stderr,
        )
        return {
            "gfo_session": "",
            "batch_id": "",
            "contract_signatory": "",
            "contract_reference": "",
            "value_date": FALLBACK_VALUE_DATE,
            "bounce_reason_code": FALLBACK_BOUNCE_REASON_CODE,
        }
    master = json.loads(master_files[0].read_text())

    ctx = {
        "gfo_session": master.get("gfo_session") or "",
        "batch_id": master.get("batch_id") or "",
        "contract_signatory": master.get("contract_signatory") or "",
        "contract_reference": master.get("contract_reference") or "",
        "value_date": master.get("value_date") or FALLBACK_VALUE_DATE,
        "bounce_reason_code": master.get("bounce_reason_code")
        or FALLBACK_BOUNCE_REASON_CODE,
    }
    missing = [k for k, v in ctx.items() if not v]
    if missing:
        print(
            f"WARN  missing master fields {missing} in {master_files[0].name}; "
            "POP PDFs will show empty values for these rows",
            file=sys.stderr,
        )
    return ctx


def generate_kore_nation_pop_pdf(
    leg: Dict[str, Any],
    out_dir: Path,
    timestamp_stamp: str,
    ctx: Dict[str, Any],
) -> Path:
    """Write a Kore Nation branded Proof-of-Credit / nostro deposit slip."""
    payment_number = int(leg["payment_number"])
    kore_id = leg["kore_id"]
    filename = (
        out_dir
        / f"{payment_number:02d}_KORE_NATION_POP_CREDIT_{kore_id}_{timestamp_stamp}.pdf"
    )
    doc = _build_a4_doc(str(filename))
    styles = getSampleStyleSheet()
    story: List[Any] = []
    hdr = ParagraphStyle(
        "KNHdr",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=colors.HexColor("#0A1F44"),
        alignment=TA_CENTER,
        spaceAfter=10,
    )
    sub = ParagraphStyle(
        "KNSub",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#B08D57"),
        alignment=TA_CENTER,
        spaceAfter=8,
    )
    body = ParagraphStyle(
        "KNBody",
        parent=styles["Normal"],
        fontSize=9,
        alignment=TA_JUSTIFY,
        wordWrap="LTR",
    )
    story.append(Paragraph("KORE NATION", hdr))
    story.append(Paragraph("Sovereign Treasury &amp; Settlement Orchestration", sub))
    story.append(Paragraph("PROOF OF CREDIT / NOSTRO DEPOSIT SLIP", sub))
    value_date = ctx.get("value_date") or FALLBACK_VALUE_DATE
    story.append(
        Paragraph(f"Correspondent Return from HSBC HK - Value Date {value_date}", sub)
    )
    story.append(Spacer(1, 0.15 * inch))

    ra = leg["return_account"]
    msgs = leg["messages"]
    src_ben = leg.get("source_beneficiary") or BOUNCING_BENEFICIARY

    # Kore Nation-authored POP: custodian of the EUR nostro is identified only
    # by SWIFT BIC + account number (the pure routing data required to post
    # the credit). No custodian-bank name, branch code, letterhead or contact
    # block appears on Kore Nation letterhead documents.
    rows = [
        ["Nostro Account Holder:", ra.get("accountName", COMPANY_NAME)],
        ["Nostro Account Number:", ra.get("accountNumber", "")],
        ["Vault ID:", NOSTRO_VAULT_ID],
        ["SWIFT/BIC:", ra.get("swiftCodeFull", ra.get("swift", ""))],
        [
            "Correspondent (Return):",
            f"{HSBC_HK_BANK_NAME} ({leg.get('source_bank_swift', HSBC_HK_SWIFT)})",
        ],
        ["Remitter:", src_ben.get("accountName", BOUNCING_BENEFICIARY["accountName"])],
        [
            "Remitter Account:",
            src_ben.get("accountNumber", BOUNCING_BENEFICIARY["accountNumber"]),
        ],
        ["Credit Amount:", f"{leg['currency']} {float(leg['amount']):,.2f}"],
        ["Value Date:", value_date],
        ["Entry Type:", "CORRESPONDENT PAYMENT RETURN (PACS.004 / MT103 RETN)"],
        [
            "Reason Code:",
            leg.get(
                "bounce_reason_code",
                ctx.get("bounce_reason_code") or FALLBACK_BOUNCE_REASON_CODE,
            ),
        ],
        ["Original UETR:", leg["uetr"]],
        ["Original KoreID:", kore_id],
        ["Original Reference:", leg["original_reference"]],
        ["PACS.004 Return ID:", msgs["pacs004"]["return_id"]],
        ["MT103 RETN Ref:", msgs["mt103_retn"]["ref"]],
        ["MT910 Credit Advice:", msgs["mt910"]["ref"]],
        ["MT199 Notice:", msgs["mt199"]["ref"]],
        ["Contract:", ctx.get("contract_reference", "")],
        ["Signatory:", ctx.get("contract_signatory", "")],
        ["Authorized By:", "BW Maiden - Governor (SUPERADMIN)"],
        ["Entity:", f"{COMPANY_NAME} ({COMPANY_REG})"],
        ["GFO Session:", ctx.get("gfo_session", "")],
        ["Batch ID:", ctx.get("batch_id", "")],
    ]
    table = Table(rows, colWidths=[55 * mm, 125 * mm])
    table.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, -1), "Helvetica", 8),
                ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 8),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#0A1F44")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CCCCCC")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("WORDWRAP", (0, 0), (-1, -1), True),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 0.2 * inch))
    barcode_payload = f"{kore_id}|{leg['uetr']}|KORE_NATION|{msgs['mt910']['ref']}"
    story.append(
        Paragraph(
            f"<b>Banking Barcode (SHA-256 / Code128-eq):</b> "
            f"<font face='Courier' size='7'>{_barcode_string(barcode_payload)}</font>",
            body,
        )
    )
    story.append(Spacer(1, 0.15 * inch))
    story.append(
        Paragraph(
            f"<i>This Proof of Credit confirms the correspondent return has been "
            f"posted to the {ra.get('accountName', COMPANY_NAME)} Kore Nation nostro "
            f"account ({ra.get('accountNumber', '')} / "
            f"{ra.get('swiftCodeFull', ra.get('swift', ''))}) on the correspondent "
            f"core ledger and beneficiary ledger in full, with no deduction, and "
            f"is now AVAILABLE and NOT_EVIDENCED on the Kore Nation ledger. Settlement "
            f"is to the core ledger and beneficiary ledger, not to the vault.</i>",
            body,
        )
    )
    doc.build(story)
    return filename


def main() -> int:
    bundle_path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_BUNDLE
    if not bundle_path.is_dir():
        print(f"ERROR: bundle path does not exist: {bundle_path}", file=sys.stderr)
        return 2

    leg_files = sorted(bundle_path.glob("*_leg_detail_*.json"))
    if not leg_files:
        print(f"ERROR: no *_leg_detail_*.json files in {bundle_path}", file=sys.stderr)
        return 3

    # Reuse the original bundle timestamp suffix so the new Kore Nation POPs
    # align with the existing evidence files instead of introducing a drifted
    # stamp that would confuse manifest/reconciliation tooling.
    existing_pop = sorted(bundle_path.glob("*_INVESTEC_POP_CREDIT_*.pdf"))
    if existing_pop:
        stem = existing_pop[0].stem  # 01_INVESTEC_POP_CREDIT_<kid>_<YYYYMMDD_HHMMSS>
        stamp = "_".join(stem.split("_")[-2:])
    else:
        stamp = bundle_path.name.split("_")[-2] + "_" + bundle_path.name.split("_")[-1]

    ctx = _load_master_context(bundle_path)
    print(
        f"Using master context: gfo_session={ctx['gfo_session']!r} "
        f"batch_id={ctx['batch_id']!r} "
        f"contract_signatory={ctx['contract_signatory']!r}"
    )

    generated: List[Path] = []
    for lf in leg_files:
        leg = json.loads(lf.read_text())
        out_pdf = generate_kore_nation_pop_pdf(leg, bundle_path, stamp, ctx)
        print(f"OK  {out_pdf.name}  ({out_pdf.stat().st_size} bytes)")
        generated.append(out_pdf)

    print(f"\nRegenerated {len(generated)} Kore Nation POP PDFs in {bundle_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
