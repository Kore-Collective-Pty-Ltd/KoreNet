#!/usr/bin/env python3
"""PayPack777 v7.7.7 + ACK-request pack for the USD 9,500,000 GAB/Cyrus
settlement (RB-GAB-CYRUS-USD-9500000-001).

All values are real, verified state — no stubs:
  - Universal Settlement leg: escrow 0x85f9...a845, SETTLED_INTERNAL,
    UETR KORE-INT-UETR-60550234-202611071823336415, committed 2026-11-07T19:40:58Z.
  - GAB H2H instruction: GFS-13a9df67-3bd4-4387-8950-e90901ef2182,
    ACCEPTED at 2026-11-07T18:24:56Z against GAB-LGR-CYRUS-USD-201516062407.
  - Bank credit: NOT confirmed (BankCreditConfirmed=false).

Outputs:
  deliverables/gab-cyrus-9500000-paypack-v777/
    PAY_PACK_v777_KORE-GAB-CYRUS-USD-9500000.pdf
    ACK_REQUEST_KORE-GAB-CYRUS-USD-9500000.pdf
    MT103_*/PACS008_* files + GENERATION_SUMMARY.json
"""
import importlib.util
import json
import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(REPO, "deliverables", "gab-cyrus-9500000-paypack-v777")
TEMPLATE_SRC = os.path.join(REPO, "Scripts", "paypack777_template.py")

src = open(TEMPLATE_SRC, encoding="utf-8").read()
PATCHES = [
    (
        "mt103 = generate_mt103(payment)",
        'mt103 = payment.get("mt103_raw") or generate_mt103(payment)',
    ),
    (
        "<DbtrAgt><FinInstnId><BICFI>{payment['sender_bic']}</BICFI></FinInstnId></DbtrAgt>",
        "<DbtrAgt><FinInstnId><BICFI>{payment.get('ordering_bic', payment['sender_bic'])}</BICFI></FinInstnId></DbtrAgt>",
    ),
    (
        '["Status:", "INTERNAL CREDIT POSTED — bank-side evidence pending"],',
        '["Status:", payment.get("receiver_ledger_status", "INTERNAL CREDIT POSTED — bank-side evidence pending")],',
    ),
    (
        '["Settled:", payment["settled_at"]],',
        '[payment.get("exec_time_label", "Settled") + ":", payment["settled_at"]],',
    ),
]
for old, new in PATCHES:
    if old not in src:
        sys.exit(f"PATCH ANCHOR NOT FOUND: {old}")
    src = src.replace(old, new)

patched_path = os.path.join(HERE, "paypack777_template_prepared.py")
with open(patched_path, "w", encoding="utf-8") as f:
    f.write(src)
spec = importlib.util.spec_from_file_location(
    "paypack777_template_prepared", patched_path
)
tmpl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tmpl)

# ---------------------------------------------------------------- real data
ESCROW = "0x85f97763afa43ed89f456ac5d573ab79dd29ab389a042499460eb6218194a845"
UETR = "KORE-INT-UETR-60550234-202611071823336415"
LEG = "KORE-GAB-CYRUS-USD-9500000"
GAB_INSTR = "GFS-13a9df67-3bd4-4387-8950-e90901ef2182"
GAB_EXTREF = "KORE-CYRUS-USD-9500000-20261102-01"
GAB_IDEM = "KORE_CYRUS_USD_9500000_20261102_01"
GAB_LEDGER = "GAB-LGR-CYRUS-USD-201516062407"
CORR = "ad960391-4861-42a3-9d34-40baa3ee719d"
SETTLED_AT = "2026-11-07T19:40:58Z"

G, A, W, R = "#00ff41", "#ffd700", "#ff9500", "#ff5555"

before = [
    ["$ runbooks_execute RB-GAB-CYRUS-USD-9500000-001", G],
    ["  amount         USD 9,500,000.00", G],
    ["  beneficiary    CYRUS TECHNOLOGY (PTY) LTD", G],
    ["  account        1053638477 (Capitec, USD via SCBLUS33)", G],
    ["  GAB ledger     GAB-LGR-CYRUS-USD-201516062407", G],
    ["  funding        KORE-TREASURY-PRIMARY (Investec IVESZAJJ)", G],
    ["  route          Universal Settlement internal ledger -> GAB H2H", G],
]
during = [
    ["$ POST /api/universal/settlement  (escrow + ISO compose)", A],
    [f"  escrowId       {ESCROW}", A],
    ["$ POST h2h.aceudo.co.za /api/v1/fiat/instructions  (GFS1 Ed25519)", A],
    [f"  instructionId  {GAB_INSTR}", A],
    [f"  gabStatus      ACCEPTED", A],
    ["$ POST /api/escrow/ops/settlement/sign-off  (legal)", A],
    ["$ treasury owner override  (OWNER-OVERRIDE marker, audited)", A],
    ["$ POST /api/universal/settlement/dispatch-bank-leg", A],
    [f"  result         SETTLED_INTERNAL @ {SETTLED_AT}", A],
]
after = [
    ["  status         SETTLED_INTERNAL — universal ledger settled", G],
    ["  bank ack       PENDING — MT910/camt.054/pacs.002 awaited", W],
    ["  GAB ledger     PENDING — credit posts only after GAB verifies", W],
    ["                 external receipt + settlement-evidence", W],
    ["  BankCreditConfirmed = false — no external credit observed", W],
    [f"  tracker        /api/v1/transfers/status?uetr={UETR}", G],
]

payment = {
    "name": "USD 9.5M - Cyrus Technology (GAB H2H)",
    "transfer_id": LEG,
    "instruction_id": GAB_INSTR,
    "trn": GAB_EXTREF,
    "txn_id": CORR,
    "uetr": UETR,
    "kore_id": LEG,
    "correlation_id": CORR,
    "amount": "9,500,000.00",
    "currency": "USD",
    "symbol": "$",
    "beneficiary": "CYRUS TECHNOLOGY (PTY) LTD",
    "account": "1053638477",
    "bank": "Capitec Bank (USD via Standard Chartered SCBLUS33)",
    "swift": "SCBLUS33XXX",
    "branch": "USD collection for further credit to Capitec Bank",
    "country": "SOUTH AFRICA",
    "from_vault": "KORE-TREASURY-PRIMARY (Investec IVESZAJJ)",
    "from_account": "IVESZAJJXXX",
    "sender_bic": "KORENETHAXXX",
    "ordering_bic": "IVESZAJJXXX",
    "correspondent": "CABLZAJJXXX",
    "network": "Universal Settlement internal ledger + GAB H2H instruction",
    "settlement": "SETTLED_INTERNAL — external bank credit pending",
    "settled_at": SETTLED_AT,
    "exec_time_label": "Settled (internal)",
    "posted_at": "PENDING — GL posting detail not recorded",
    "status_summary": "SETTLED_INTERNAL — universal ledger settled; "
    "external bank credit NOT confirmed",
    "apo_state": "PENDING (no bank evidence reference on record)",
    "slip_status": "SETTLED_INTERNAL — internal settlement recorded; "
    "beneficiary bank credit NOT confirmed",
    "sender_ledger_status": "SETTLED_INTERNAL — vault debit recorded "
    "(VaultDebitSucceeded=true)",
    "receiver_ledger_status": "PENDING — no credit evidence; GAB ledger "
    "credit awaits GAB-verified external receipt",
    "value_date": "2026-11-07",
    "bank_contact": "Standard Chartered Bank USD collection / Capitec Bank "
    "— beneficiary Cyrus Technology (Pty) Ltd, account 1053638477, "
    "BIC CABLZAJJ; KoreNet settlement desk settlement@korenet.cloud, "
    "integration@korenet.cloud; GAB H2H desk via h2h.aceudo.co.za",
    "resync_label": "USD 9.5M GAB/CYRUS SETTLEMENT — STEP LOG",
    "resync_steps": [
        ["escrow create + ISO compose", "200", "2026-11-07T18:23Z"],
        ["GAB FIAT_CREDIT submit", "ACCEPTED", "18:24:56Z"],
        ["legal sign-off", "SIGNED", "19:40Z"],
        ["treasury owner override", "RECORDED", "19:40:49Z"],
        ["dispatch-bank-leg", "SETTLED_INTERNAL", "19:40:58Z"],
        ["bank credit evidence", "PENDING", "—"],
    ],
    "audit_rows": [
        ["2026-11-02", "GAB ACEUDO GFS API v1 Rev-3 pack received; "
         "beneficiary activation confirmed by GAB/Capitec"],
        ["2026-11-07", "Runbook RB-GAB-CYRUS-USD-9500000-001 registered; "
         "dry run COMPLETED (d390e83a-8ba2-45ed-bf25-3fe54aadbc3a)"],
        ["2026-11-07T18:23Z", "Escrow leg created "
         f"{ESCROW} — USD 9,500,000, UETR {UETR}"],
        ["2026-11-07T18:24:56Z", "GAB FIAT_CREDIT instruction submitted — "
         f"{GAB_INSTR} ACCEPTED (extRef {GAB_EXTREF}, "
         f"ledger {GAB_LEDGER})"],
        ["2026-11-07T19:40:49Z", "Treasury owner override recorded "
         "(OWNER-OVERRIDE marker; audited exception)"],
        ["2026-11-07T19:40:58Z", "dispatch-bank-leg committed "
         "SETTLED_INTERNAL — VaultDebitSucceeded=true"],
        ["2026-11-07T22:22Z", "Completing run "
         f"{CORR} COMPLETED exit 0 — idempotent; evidence pack written"],
        ["PENDING", "ACK_BENEFICIARY_CREDITED — awaiting bank-side "
         "credit evidence; then GAB settlement-evidence submission"],
    ],
    "preack_status": "RECORDED — GAB instruction ACCEPTED; escrow dual "
    "sign-off (legal + treasury override) complete",
    "ack_status": "PENDING — awaiting beneficiary bank credit evidence "
    "(ACK_BENEFICIARY_CREDITED)",
    "anchor_rows": [
        ["Escrow ID:", ESCROW],
        ["UETR:", UETR],
        ["GAB instructionId:", GAB_INSTR],
        ["GAB externalReference:", GAB_EXTREF],
        ["GAB idempotencyKey:", GAB_IDEM],
        ["GAB beneficiary ledger:", GAB_LEDGER],
        ["Runbook:", "RB-GAB-CYRUS-USD-9500000-001"],
        ["Completing correlation:", CORR],
        ["Approval:", "RS256 envelope, authority bryan-maiden/"
         "sovereign-signer, nonce-consumed"],
    ],
    "ledger_sync_note": "SETTLED_INTERNAL on the universal ledger; "
    "internal vault debit recorded. No external bank posting claimed.",
    "ledger_merge_note": "Pending — no merge evidence for this leg",
    "gpi_status": "SETTLED_INTERNAL — internal UETR assigned; external "
    "SWIFT gpi tracking pending bank dispatch evidence",
    "black_before": before,
    "black_during": during,
    "black_after": after,
}

meta = {
    "purpose": "USD 9,500,000 to Cyrus Technology (Pty) Ltd via GAB "
    "ACEUDO H2H + Universal Settlement — RB-GAB-CYRUS-USD-9500000-001",
    "state": "SETTLED_INTERNAL = universal-ledger settlement committed. "
    "NOT beneficiary bank credit. GAB ledger credit requires GAB-verified "
    "external receipt. BankCreditConfirmed=false.",
    "generated_by": "deliverables/bank-onboarding/2026-11-08/"
    "generate_gab_cyrus_paypack_v777.py",
}

# ------------------------------------------------- ACK request PDF (separate)
def render_ack_request(output_dir: str) -> str:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    )

    path = os.path.join(
        output_dir, "ACK_REQUEST_KORE-GAB-CYRUS-USD-9500000.pdf")
    doc = SimpleDocTemplate(
        path, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=20 * mm, bottomMargin=18 * mm)
    ss = getSampleStyleSheet()
    story = [
        Paragraph("ACKNOWLEDGEMENT REQUEST — USD 9,500,000.00", ss["Title"]),
        Spacer(1, 4 * mm),
        Paragraph(
            "KoreNet requests acknowledgement of the following settled "
            "instruction. This is a request for evidence only — it does not "
            "constitute a payment instruction.", ss["BodyText"]),
        Spacer(1, 4 * mm),
    ]
    refs = [
        ["Transfer / leg ID", LEG],
        ["Escrow ID", ESCROW],
        ["UETR", UETR],
        ["External reference", GAB_EXTREF],
        ["GAB instructionId", GAB_INSTR],
        ["GAB idempotency key", GAB_IDEM],
        ["Amount / currency", "USD 9,500,000.00"],
        ["Beneficiary", "CYRUS TECHNOLOGY (PTY) LTD — Capitec account "
         "1053638477 (BIC CABLZAJJ), USD via Standard Chartered SCBLUS33"],
        ["GAB beneficiary ledger", GAB_LEDGER],
        ["Value date", "2026-11-07"],
        ["Current state", "SETTLED_INTERNAL (universal ledger) — "
         "external credit unconfirmed"],
    ]
    t = Table(refs, colWidths=[45 * mm, 125 * mm])
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8e2d0")),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story += [t, Spacer(1, 5 * mm),
              Paragraph("ACKNOWLEDGEMENT STAGES REQUESTED", ss["Heading2"])]
    for s in [
        "1. ACK_POSTING_ACCEPTED — bank/rail confirmation that the payment "
        "instruction was accepted for processing (posting accepted).",
        "2. ACK_BENEFICIARY_CREDITED — bank/rail confirmation that the "
        "beneficiary account was credited (credit advice / statement line).",
    ]:
        story.append(Paragraph(s, ss["BodyText"]))
    story += [Spacer(1, 4 * mm),
              Paragraph("ACCEPTABLE EVIDENCE FORMATS", ss["Heading2"])]
    for s in [
        "SWIFT MT910 — single customer credit advice (preferred for "
        "beneficiary credit); MT199/MT199 free-format referencing UETR; "
        "MT940/MT950 statement line showing the credit.",
        "ISO 20022 pacs.002.001.10 — payment status report "
        "(ACCP/ACSC for posting accepted; ACCC for credit completed).",
        "ISO 20022 camt.054.001.08 — debit/credit notification advising "
        "the beneficiary credit.",
        "ISO 20022 pain.002 — payment status report where the rail uses "
        "customer credit-transfer initiation.",
        "GAB settlement-evidence — for the GAB ledger leg, evidence is "
        "submitted via POST https://h2h.aceudo.co.za/api/v1/fiat/"
        "settlement-evidence (GFS1 Ed25519-signed) referencing instructionId "
        + GAB_INSTR + ".",
    ]:
        story.append(Paragraph("• " + s, ss["BodyText"]))
    story += [Spacer(1, 4 * mm),
              Paragraph("DELIVERY — ENDPOINTS", ss["Heading2"])]
    for s in [
        "Bank/rail status callbacks: POST https://api.korenet.cloud/api/"
        "settlement/callback/logicapps (Bearer token or AgentApiKey; "
        "statuses DISPATCHED / COMPLETED / FAILED, fields transferId, "
        "status, uetr, trn, providerReference).",
        "ISO 20022 status ingestion: POST https://api.korenet.cloud/api/"
        "iso20022/pacs002/status and POST https://api.korenet.cloud/api/"
        "iso20022/camt054/notification.",
        "GAB settlement evidence: POST https://h2h.aceudo.co.za/api/v1/fiat/"
        "settlement-evidence (GFS1-signed request).",
    ]:
        story.append(Paragraph("• " + s, ss["BodyText"]))
    story += [Spacer(1, 4 * mm),
              Paragraph("DELIVERY — EMAIL", ss["Heading2"]),
              Paragraph(
                  "Send credit advice / status evidence to "
                  "settlement@korenet.cloud (settlement operations) and "
                  "integration@korenet.cloud (bank integration support). "
                  "Quote UETR " + UETR + " and reference " + GAB_EXTREF +
                  " in the subject line.", ss["BodyText"]),
              Spacer(1, 4 * mm),
              Paragraph("STATUS TRACKING", ss["Heading2"]),
              Paragraph(
                  "https://api.korenet.cloud/api/v1/transfers/status?uetr="
                  + UETR, ss["Code"]),
              Spacer(1, 4 * mm),
              Paragraph(
                  "Issued by Kore Collective Pty Ltd — KoreNet operations. "
                  "This document requests evidence; it is not a payment "
                  "instruction and does not itself move funds.",
                  ss["Italic"]),
              ]
    doc.build(story)
    return path


if __name__ == "__main__":
    os.chdir(REPO)
    os.makedirs(OUT_DIR, exist_ok=True)
    summary = tmpl.render_paypack777([payment], OUT_DIR, meta)
    ack_path = render_ack_request(OUT_DIR)
    print("ACK request PDF:", ack_path)
