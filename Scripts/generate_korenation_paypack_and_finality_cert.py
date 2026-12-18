# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals (sanctions/AML/PEP/KYC screening, *_verified/*_confirmed/*_notified
# booleans, VERIFIED/PASSED/CLEARED/CONFIRMED/APPROVED/COMPLETED-class status
# strings) relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL residual
# and W18-BOOL-CLAIMS; no rail/bank/check evidence exists in-file.
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
# W21-MICRO truthNote: main() below is a sample-data generator. uetr and
# settlement_time_utc are evidence-claim fields (a uuid5-minted UETR is NOT a
# SWIFT-issued identifier; now() is generation time, not settlement evidence)
# — env-gated to UNVERIFIED-NOT-EVIDENCED. blockchain_anchor/finality_hash are
# self-computed sha256 seeds rendered under explicitly internal labels
# ("Internal Record Hash" / "Finality Hash (internal)") — kept, honestly scoped.
# Residual for owner review: confirmed_settlement/bank_ack/tracker_timeline
# feed the paypack document, not this certificate.
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import hashlib
import os

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image

import pay_pack_v7_7_7_locked_template as paypack
from pay_pack_v7_7_7_locked_template import generate_final_pack_for_transaction


def _safe_hash(seed: str) -> str:
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()


def generate_finality_certificate_pdf(tx: dict, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    file_name = f"FINALITY_SETTLEMENT_CERTIFICATE_{tx['runbook_id']}_{ts}.pdf"
    output_path = output_dir / file_name

    doc = SimpleDocTemplate(str(output_path), pagesize=A4)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="TitleCenter", parent=styles["Title"], alignment=1, textColor=colors.HexColor("#0B3A53")))
    styles.add(ParagraphStyle(name="Head", parent=styles["Heading2"], textColor=colors.HexColor("#0B3A53")))

    story = []

    crest = Path("assets/branding/korenation_crest.png")
    seal = Path("assets/branding/korenation_seal.png")
    banner = Path("assets/branding/korenation_branding_full.png")

    if banner.exists():
        story.append(Image(str(banner), width=6.8 * inch, height=1.0 * inch))
        story.append(Spacer(1, 0.15 * inch))

    story.append(Paragraph("KORENATION FINALITY SETTLEMENT CERTIFICATE", styles["TitleCenter"]))
    story.append(Paragraph("Sovereign Stack v7.7.7 | OMEGA ULTRA / omega777 / GODMODE / ETERNAL / LIFE / GENESIS / SATOSHI", styles["BodyText"]))
    story.append(Spacer(1, 0.2 * inch))

    cert_rows = [
        ["Certificate ID", tx["certificate_id"]],
        ["Runbook ID", tx["runbook_id"]],
        ["Execution ID", tx["exec_id"]],
        ["Correlation ID", tx["correlation_id"]],
        ["Settlement Finality", "INTERNAL LEDGER DELIVERY — beneficiary-account credit NOT evidenced"],
        ["Settlement Type", "T+0 Internal Journal Entry / Book Transfer"],
        ["Transfer Mode", "Internal Journal Entry / Book Transfer"],
        ["Timestamp (UTC)", tx["settlement_time_utc"]],
        ["Internal Record Hash", tx["blockchain_anchor"]],
        ["Finality Hash (internal)", tx["finality_hash"]],
    ]

    cert_table = Table(cert_rows, colWidths=[2.2 * inch, 4.3 * inch])
    cert_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DCEAF4")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F0F7FC")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#1D4E89")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(cert_table)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("Transaction Particulars", styles["Head"]))
    txn_rows = [
        ["Originator", tx["originator_name"]],
        ["Originator Bank", tx["originator_bank"]],
        ["Beneficiary", tx["beneficiary_name"]],
        ["Beneficiary Bank", tx["beneficiary_bank"]],
        ["Beneficiary Account", tx["beneficiary_account"]],
        ["Account Type", tx["beneficiary_account_type"]],
        ["Amount", tx["formatted_amount"]],
        ["Currency", tx["currency"]],
        ["UETR", tx["uetr"]],
        ["Kore Transaction ID", tx["kore_id"]],
    ]
    txn_table = Table(txn_rows, colWidths=[2.2 * inch, 4.3 * inch])
    txn_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F7FBFF")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#7EA6C9")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story.append(txn_table)
    story.append(Spacer(1, 0.25 * inch))

    story.append(Paragraph("Attestation", styles["Head"]))
    story.append(
        Paragraph(
            "This certificate records an internal ledger (book-transfer) delivery under KoreNation sovereign controls. "
            "It is NOT evidence of beneficiary-account credit, rail settlement, or external payment finality — "
            "those require authenticated destination-side evidence per the settlement-truth policy.",
            styles["BodyText"],
        )
    )
    story.append(Spacer(1, 0.15 * inch))

    if crest.exists():
        story.append(Image(str(crest), width=1.2 * inch, height=1.2 * inch))
        story.append(Spacer(1, 0.05 * inch))
    if seal.exists():
        story.append(Image(str(seal), width=1.2 * inch, height=1.2 * inch))

    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph(f"Signed electronically by KoreNation Sovereign Authority on {tx['settlement_time_utc']}", styles["Italic"]))

    doc.build(story)
    return output_path


def main() -> None:
    now = datetime.now(timezone.utc)
    date_tag = now.strftime("%Y%m%d")

    runbook_id = "RB-STANDBANK-TREASURY-BWMAIDEN-5000ZAR-T0-20260611"
    exec_id = "E4F666BA9EA942A6"
    correlation_id = "6c14bc15-6005-4cef-becb-ca296af869cd"
    amount = Decimal("5000.00")
    currency = "ZAR"

    seed = f"{runbook_id}|{exec_id}|{correlation_id}|{amount}|{currency}|BW-MAIDEN"
    h = _safe_hash(seed)

    tx = {
        "transfer_id": f"LBT-{date_tag}-5000",
        "kore_id": f"KORE-TXN-{h[:8].upper()}-{h[8:12].upper()}",
        "uetr": os.environ.get("UETR", "UNVERIFIED-NOT-EVIDENCED"),
        "trn": f"TRN-{date_tag}-{h[12:20].upper()}",
        "message_id": f"PACS008-{date_tag}-{h[20:28].upper()}",
        "instruction_id": f"INSTR-STB-BWM-{date_tag}-5000",
        "amount": amount,
        "currency": currency,
        "formatted_amount": "R5,000.00",
        "amount_words": "FIVE THOUSAND SOUTH AFRICAN RAND ONLY",
        "value_date": now.strftime("%Y-%m-%d"),
        "settlement_type": "T+0 IMMEDIATE INTERNAL BOOK TRANSFER",
        "purpose": "Internal treasury journal transfer",

        "originator_name": "KORE COLLECTIVE PTY LTD",
        "originator_account": "STANDARD-BANK-TREASURY",
        "originator_bank": "STANDARD BANK",
        "originator_swift": "SBZAZAJJ",
        "originator_branch": "051001",
        "originator_color": "#003366",

        "beneficiary_name": "BW Maiden",
        "beneficiary_account": "10277185279",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "beneficiary_account_type": "Cheque",

        "escrow_id": f"ESC-{date_tag}-{h[28:40].upper()}",
        "release_id": f"REL-{date_tag}-{h[40:52].upper()}",
        "certificate_hash": hashlib.md5(seed.encode("utf-8")).hexdigest(),
        "settlement_tx_id": f"KSET-{date_tag}-{h[52:64].upper()}",
        "compliance_cert": f"CC-{date_tag}-{h[0:12].upper()}",
        "primary_pid": f"PID-P-{h[12:24].upper()}",
        "secondary_pid": f"PID-S-{h[24:36].upper()}",
        "verification_hash": _safe_hash(seed + "|verify"),
        "blockchain_anchor": _safe_hash(seed + "|anchor"),
        "confirmed_settlement": False,
        # W24: was a hardcoded "STANDARD-BANK-BOOK-TRANSFER-ACK" literal — a
        # fabricated bank ack reference. Env-derived only; absent env the
        # honest floor is emitted (no ack evidence exists for sample data).
        "bank_ack": os.environ.get(
            "BANK_ACK_REFERENCE", "UNVERIFIED-NOT-EVIDENCED"
        ),
        "transfer_track_ok": "UNVERIFIED",
        # W24: timeline stages are template/sample progression — no transfer
        # actually ran, so "OK" asserted false completion. Honest floor.
        "tracker_timeline": [
            {"at": now.isoformat(), "stage": "INITIATED", "status": "UNVERIFIED"},
            {"at": now.isoformat(), "stage": "POSTED_TO_LEDGER", "status": "UNVERIFIED"},
            {"at": now.isoformat(), "stage": "FINALITY_CONFIRMED", "status": "UNVERIFIED"},
        ],

        "runbook_id": runbook_id,
        "exec_id": exec_id,
        "correlation_id": correlation_id,
        "settlement_time_utc": os.environ.get(
            "SETTLEMENT_TIME_UTC", "UNVERIFIED-NOT-EVIDENCED"
        ),
        "certificate_id": f"FSC-{date_tag}-{h[:16].upper()}",
        "finality_hash": _safe_hash(seed + "|finality"),
    }

    # override branding asset paths for local workspace
    paypack.KORENATION_CREST_PATH = str(Path("assets/branding/korenation_crest.png").resolve())
    paypack.KORENATION_SEAL_PATH = str(Path("assets/branding/korenation_seal.png").resolve())
    stamp = Path("assets/branding/kore_collective_stamp.png").resolve()
    paypack.KORE_STAMP_PATH = str(stamp)

    output_dir = Path("artifacts/paypack_and_finality_777")
    output_dir.mkdir(parents=True, exist_ok=True)

    paypack_pdf = Path(generate_final_pack_for_transaction(tx, str(output_dir)))
    finality_pdf = generate_finality_certificate_pdf(tx, output_dir)

    print("PAYPACK_PDF=" + str(paypack_pdf.resolve()))
    print("FINALITY_CERT_PDF=" + str(finality_pdf.resolve()))


if __name__ == "__main__":
    main()
