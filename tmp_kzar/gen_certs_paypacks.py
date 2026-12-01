#!/usr/bin/env python3
"""Finality certificates + PayPack 7.7.7 for the Cyrus dual settlement:
  USD 9,500,000 KUSDv2 (DLT-PMT-GAB-CYRUS-USD9500000-01) and
  ZAR 4,000,000 KZAR    (DLT-PMT-CYRUS-ZAR4000000-01).
Labels internal/DLT finality accurately — external Capitec fiat credit is
marked unconfirmed (USD leg) / not initiated (ZAR leg).
"""
from __future__ import annotations

import hashlib
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = r"C:\Code\KoreNetFinal\KoreNet"
sys.path.insert(0, os.path.join(REPO, "Scripts"))
os.chdir(REPO)  # so paypack777_template finds assets/letterhead/...

from paypack777_template import render_paypack777
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path(r"C:\Users\BryanMaiden\KoreNet-main\deliverables\cyrus-dual-settlement")
OUT.mkdir(parents=True, exist_ok=True)


def _cert_pdf(tx: dict, out: Path, kind: str) -> Path:
    title = {
        "settlement": "KORENATION SETTLEMENT FINALITY CERTIFICATE",
        "ledger": "KORENATION LEDGER FINALITY CERTIFICATE",
    }[kind]
    path = out / f"{tx['certificate_id']}.pdf"
    doc = SimpleDocTemplate(str(path), pagesize=A4)
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="TitleCenter",
            parent=styles["Title"],
            alignment=1,
            textColor=colors.HexColor("#0B3A53"),
            fontSize=15,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Head", parent=styles["Heading2"], textColor=colors.HexColor("#0B3A53")
        )
    )
    story = [
        Paragraph(title, styles["TitleCenter"]),
        Paragraph(
            "KoreNet Sovereign Settlement Pipeline — Unified Settlement Engine",
            styles["BodyText"],
        ),
        Spacer(1, 0.2 * inch),
    ]

    rows = [
        ["Certificate ID", tx["certificate_id"]],
        ["Payment ID", tx["payment_id"]],
        ["Kore ID", tx["kore_id"]],
        ["UETR / Reference", tx["uetr"]],
        [
            "Finality Kind",
            (
                "SETTLEMENT FINALITY — DLT LEG"
                if kind == "settlement"
                else "LEDGER FINALITY — INTERNAL LEDGER"
            ),
        ],
        ["Status", tx["finality_status"]],
        ["Settlement Type", "T+0 Immediate"],
        ["Timestamp (UTC)", tx["settlement_time_utc"]],
        ["Network", tx["network"]],
        ["On-chain Evidence", tx["onchain_evidence"]],
        ["Ledger Evidence", tx["ledger_evidence"]],
        ["Finality Hash (sha256)", tx["finality_hash"]],
        ["Scope", tx["scope"]],
    ]
    t = Table(rows, colWidths=[2.0 * inch, 4.6 * inch])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F0F7FC")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#1D4E89")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("Transaction Particulars", styles["Head"]))
    tx_rows = [
        ["Originator", "Kore Collective (Pty) Ltd — Treasury"],
        ["Beneficiary", tx["beneficiary_name"]],
        ["Beneficiary Bank", tx["beneficiary_bank"]],
        ["Beneficiary Account", tx["beneficiary_account"]],
        ["Amount", tx["formatted_amount"]],
        ["Currency", tx["currency"]],
        ["Pipeline Trail", tx["pipeline_trail"]],
    ]
    t2 = Table(tx_rows, colWidths=[2.0 * inch, 4.6 * inch])
    t2.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F7FBFF")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#7EA6C9")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(t2)
    story.append(Spacer(1, 0.25 * inch))
    story.append(Paragraph("Attestation", styles["Head"]))
    story.append(Paragraph(tx["attestation"], styles["BodyText"]))
    story.append(Spacer(1, 0.15 * inch))
    story.append(
        Paragraph(
            f"Signed electronically by KoreNet Sovereign Authority — "
            f"{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
            styles["Italic"],
        )
    )
    doc.build(story)
    return path


def fhash(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


USD_TRAIL = (
    "ingest -> PARTIES_RESOLVED -> BENEFICIARY_VERIFIED -> COMPLIANCE_APPROVED "
    "-> ROUTE_SELECTED -> AUTHORIZED -> SUBMITTED -> SETTLEMENT_PENDING -> SETTLED"
)
usd_common = {
    "payment_id": "DLT-PMT-GAB-CYRUS-USD9500000-01",
    "kore_id": "KORE-GAB-CYRUS-USD-9500000",
    "uetr": "KORE-INT-UETR-60550234-202611071823336415",
    "finality_status": "FINAL AND IRREVOCABLE (internal/DLT)",
    "settlement_time_utc": "2026-11-18T14:48:52Z",
    "network": "KoreChain mainnet (chainId 7777, Clique PoA)",
    "onchain_evidence": (
        "KUSDv2 mint tx 0xe6109712...53c5a (block 269); "
        "escrow funding tx 0x7c406778...d1a6 (block 270); "
        "escrow contract 0x1184De2FC325813e2DeeE1Cf0FEb5B403Ea467aa "
        "balance 9,500,000 KUSDv2"
    ),
    "ledger_evidence": (
        "escrow.EscrowSettlements SETTLED_INTERNAL (vault debit "
        "2026-11-07T19:40:58Z, OWNER-OVERRIDE treasury + legal signatures); "
        "public.unified_settlement_state state=SETTLED"
    ),
    "scope": (
        "INTERNAL + DLT legs final. External Capitec fiat credit NOT CONFIRMED — "
        "GAB instruction GFS-13a9df67 status AWAITING_BANK_APPROVAL_OR_FUNDING / "
        "PENDING_VERIFICATION (H2H tunnel intermittently unavailable, HTTP 530)"
    ),
    "beneficiary_name": "Cyrus Technology (Pty) Ltd (reg 2015/160624/07)",
    "beneficiary_bank": "Capitec Bank Limited (BIC CABLZAJJ, branch 450105)",
    "beneficiary_account": "1053638477",
    "formatted_amount": "$9,500,000.00 USD",
    "currency": "USD",
    "pipeline_trail": USD_TRAIL,
    "attestation": (
        "This certificate confirms that the above transaction reached settlement "
        "finality on the internal ledger and the KoreChain DLT leg under KoreNet "
        "sovereign controls. The external beneficiary-bank credit leg remains "
        "pending at GAB/ACEUDO and is NOT attested by this certificate."
    ),
}
usd_common["finality_hash"] = fhash(
    usd_common["payment_id"], "0x7c406778", usd_common["settlement_time_utc"]
)

zar_common = {
    "payment_id": "DLT-PMT-CYRUS-ZAR4000000-01",
    "kore_id": "KORE-CYRUS-ZAR-4000000",
    "uetr": "c5a2c8b4-3f1e-4a9b-8c2d-9e7f5a1b2c3d",
    "finality_status": "FINAL AND IRREVOCABLE (internal/DLT)",
    "settlement_time_utc": "2026-11-19T09:47:37Z",
    "network": "KoreChain mainnet (chainId 7777, Clique PoA)",
    "onchain_evidence": (
        "KZAR (KoreRand) deployed 0xcff1122da45c88a5442e45713d8280e5fccf16a5 "
        "via tx 0x85e78cd571a0fe29a4df410015ff9451130576acee2a7310eb017e04b9b3fd9b "
        "(block 272); escrow funding tx "
        "0xdd86da9c1feca493eecec5c0ad9326f17d05728ea642c611e8b7b91dc9fed44f "
        "(block 273); escrow contract "
        "0x1184De2FC325813e2DeeE1Cf0FEb5B403Ea467aa balance 4,000,000 KZAR"
    ),
    "ledger_evidence": "public.unified_settlement_state state=SETTLED (persisted, verified 2026-11-19)",
    "scope": (
        "INTERNAL + DLT legs final. External Capitec fiat leg NOT INITIATED — "
        "Capitec H2H runbook RB-CAPITEC-H2H-PAIN001-TEST-001 is non-executable "
        "(placeholder credentials, no published endpoint)"
    ),
    "beneficiary_name": "Cyrus Technology (Pty) Ltd (reg 2015/160624/07)",
    "beneficiary_bank": "Capitec Bank Limited (BIC CABLZAJJ, branch 450105)",
    "beneficiary_account": "1053638477",
    "formatted_amount": "R4,000,000.00 ZAR",
    "currency": "ZAR",
    "pipeline_trail": USD_TRAIL,
    "attestation": (
        "This certificate confirms that the above transaction reached settlement "
        "finality on the internal ledger and the KoreChain DLT leg under KoreNet "
        "sovereign controls. No external Capitec fiat transfer was dispatched — "
        "the bank rail is not executable; this certificate does not attest "
        "any bank credit."
    ),
}
zar_common["finality_hash"] = fhash(
    zar_common["payment_id"], "0xdd86da9c", zar_common["settlement_time_utc"]
)

certs = []
for tag, common in (("USD9500000", usd_common), ("ZAR4000000", zar_common)):
    for kind, suffix in (
        ("settlement", "SETTLEMENT-FINALITY"),
        ("ledger", "LEDGER-FINALITY"),
    ):
        tx = dict(common)
        tx["certificate_id"] = f"FSC-{tag}-{suffix}"
        certs.append(_cert_pdf(tx, OUT, kind))
        print("CERT:", certs[-1].name)

# ---------------- PayPack 7.7.7 ----------------
G, A, W = "#00ff41", "#ffb000", "#e8e8e8"
bank_contact = (
    "Capitec Bank Limited — Business Banking (BIC CABLZAJJ, "
    "branch 450105) — beneficiary Cyrus Technology (Pty) Ltd, "
    "account 1053638477"
)

usd_pay = {
    "name": "USD Settlement - Cyrus Technology (Pty) Ltd (Capitec)",
    "transfer_id": "GAB-CYRUS-USD9500000",
    "instruction_id": "GFS-13a9df67-3bd4-4387-8950-e90901ef2182",
    "trn": "KORE-CYRUS-USD-9500000-20261102-01",
    "txn_id": "DLT-PMT-GAB-CYRUS-USD9500000-01",
    "uetr": "KORE-INT-UETR-60550234-202611071823336415",
    "kore_id": "KORE-GAB-CYRUS-USD-9500000",
    "correlation_id": "KORE-CYRUS-USD-9500000-20261102-01",
    "amount": "9,500,000.00",
    "currency": "USD",
    "symbol": "$",
    "beneficiary": "CYRUS TECHNOLOGY (PTY) LTD",
    "account": "1053638477",
    "bank": "CAPITEC BANK LIMITED",
    "swift": "CABLZAJJ",
    "branch": "450105",
    "country": "South Africa",
    "from_vault": "KORE-TREASURY-PRIMARY",
    "from_account": "KORE-TREASURY-PRIMARY",
    "sender_bic": "IVESZAJJ",
    "network": "KoreChain DLT (chainId 7777) + GAB H2H (external fiat leg)",
    "settlement": "T+0",
    "correspondent": "SCBLUS33",
    "settled_at": "2026-11-18T14:48:52Z",
    "posted_at": "N/A - external leg pending",
    "value_date": "2026-11-07",
    "bank_contact": bank_contact,
    "resync_label": "2026-11-18 UNIFIED PIPELINE EXECUTION LOG",
    "resync_steps": [
        ["ingest", "200", "0.2s"],
        ["verify_beneficiary", "200", "0.1s"],
        ["approve_compliance", "200", "0.3s"],
        ["select_route", "200", "0.1s"],
        ["authorize", "200", "0.2s"],
        ["submit", "200", "4.1s"],
        ["finality", "200", "6.0s"],
        ["reconcile", "200", "0.4s"],
    ],
    "audit_rows": [
        ["2026-11-07T18:23Z", "GAB instruction GFS-13a9df67 ACCEPTED via H2H (ACEUDO)"],
        [
            "2026-11-07T19:40Z",
            "escrow.EscrowSettlements SETTLED_INTERNAL - vault debit succeeded",
        ],
        [
            "2026-11-18T14:48Z",
            "9,500,000 KUSDv2 minted (block 269) + transferred to escrow contract (block 270)",
        ],
        [
            "2026-11-18T~15:0Z",
            "Unified pipeline ingest->SETTLED for DLT-PMT-GAB-CYRUS-USD9500000-01",
        ],
        [
            "2026-11-19",
            "GAB status AWAITING_BANK_APPROVAL_OR_FUNDING / PENDING_VERIFICATION - bank credit unconfirmed",
        ],
    ],
    "preack_status": "RECORDED - GAB instruction ACCEPTED 2026-11-07",
    "ack_status": "PENDING - bank credit evidence not received",
    "anchor_rows": [
        ["Anchor 1:", "KUSDv2 mint 0xe6109712...53c5a (block 269)"],
        ["Anchor 2:", "Escrow funding 0x7c406778...d1a6 (block 270)"],
        ["Anchor 3:", "Escrow record 0x34b122ae... (block 179)"],
    ],
    "ledger_sync_note": "unified_settlement_state persisted SETTLED",
    "ledger_merge_note": "escrow.EscrowSettlements SETTLED_INTERNAL",
    "gpi_status": (
        "in_progress - internal/DLT legs SETTLED; external Capitec "
        "credit PENDING (GAB H2H intermittent, HTTP 530)"
    ),
    "black_before": [["Pipeline: pre-execution KYC/AML + treasury checks", W]],
    "black_during": [["DLT leg submitted under BENJII_PRIME live-fire", W]],
    "black_after": [["SETTLED (internal/DLT) - external leg pending", A]],
}

zar_pay = {
    "name": "ZAR Settlement - Cyrus Technology (Pty) Ltd (Capitec)",
    "transfer_id": "CYRUS-ZAR4000000",
    "instruction_id": "KORE-CYRUS-ZAR-4000000-20261119-01",
    "trn": "KORE-CYRUS-ZAR-4000000-20261119-01",
    "txn_id": "DLT-PMT-CYRUS-ZAR4000000-01",
    "uetr": "c5a2c8b4-3f1e-4a9b-8c2d-9e7f5a1b2c3d",
    "kore_id": "KORE-CYRUS-ZAR-4000000",
    "correlation_id": "KORE-CYRUS-ZAR-4000000-20261119-01",
    "amount": "4,000,000.00",
    "currency": "ZAR",
    "symbol": "R",
    "beneficiary": "CYRUS TECHNOLOGY (PTY) LTD",
    "account": "1053638477",
    "bank": "CAPITEC BANK LIMITED",
    "swift": "CABLZAJJ",
    "branch": "450105",
    "country": "South Africa",
    "from_vault": "KORE-TREASURY-PRIMARY",
    "from_account": "KORE-TREASURY-PRIMARY",
    "sender_bic": "IVESZAJJ",
    "network": "KoreChain DLT (chainId 7777, KZAR/KoreRand ERC-20)",
    "settlement": "T+0",
    "correspondent": None,
    "settled_at": "2026-11-19T09:47:37Z",
    "posted_at": "N/A - external leg not initiated",
    "value_date": "2026-11-19",
    "bank_contact": bank_contact,
    "resync_label": "2026-11-19 UNIFIED PIPELINE EXECUTION LOG",
    "resync_steps": [
        ["ingest", "200", "0.2s"],
        ["verify_beneficiary", "200", "0.1s"],
        ["approve_compliance", "200", "0.3s"],
        ["select_route", "200", "0.1s"],
        ["authorize", "200", "0.2s"],
        ["submit", "200", "3.8s"],
        ["settle", "200", "0.5s"],
    ],
    "audit_rows": [
        ["2026-11-19T09:47Z", "KZAR (KoreRand) deployed 0xcff1122d... (block 272)"],
        [
            "2026-11-19T09:47Z",
            "4,000,000 KZAR transferred to escrow contract 0x1184De... (block 273)",
        ],
        [
            "2026-11-19",
            "Unified pipeline ingest->SETTLED for DLT-PMT-CYRUS-ZAR4000000-01",
        ],
        ["2026-11-19", "Capitec H2H external leg NOT INITIATED - rail non-executable"],
    ],
    "preack_status": "N/A - no external instruction dispatched",
    "ack_status": "PENDING - bank credit evidence not received",
    "anchor_rows": [
        ["Anchor 1:", "KZAR deploy 0x85e78cd5...fd9b (block 272)"],
        ["Anchor 2:", "Escrow funding 0xdd86da9c...d44f (block 273)"],
    ],
    "ledger_sync_note": "unified_settlement_state persisted SETTLED",
    "ledger_merge_note": "KZAR escrow balance 4,000,000 on-chain",
    "gpi_status": (
        "internal/DLT leg SETTLED - external Capitec H2H leg NOT "
        "INITIATED (runbook non-executable: placeholder credentials)"
    ),
    "black_before": [["Pipeline: pre-execution KYC/AML + treasury checks", W]],
    "black_during": [["DLT leg submitted under BENJII_PRIME live-fire", W]],
    "black_after": [["SETTLED (internal/DLT) - external leg not initiated", A]],
}

summary = render_paypack777(
    [usd_pay, zar_pay],
    str(OUT),
    meta={
        "subject": "Cyrus Technology (Pty) Ltd dual settlement",
        "legs": "USD 9.5M (GAB-CYRUS-USD9500000) + ZAR 4M (CYRUS-ZAR4000000)",
        "external_status": "USD: GAB pending | ZAR: not initiated",
    },
)
print("DONE", summary["output_directory"])
