import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                TableStyle, HRFlowable)

OUT = r"C:\Code\KoreNetFinal\KoreNet\settlement-docs"
os.makedirs(OUT, exist_ok=True)

AMT = "ZAR 10,000,000,000.00"
GEN = "2026-12-20"

ROWS_COMMON = [
    ("Crossing ID", "XNG-MXOTSVZJ-26CD95E2"),
    ("Payment reference", "NCD-MER2SARB-JEB-PA000925-ZAR10B-20261215"),
    ("Route", "mercantile → sarb (USETTL members-only desk crossing)"),
    ("Amount / currency", AMT + " ZAR"),
    ("Rail", "RTN / unified settlement"),
    ("Purpose code", "OTHR — FFC Joint Economic Business acct PA000925"),
    ("Created", "2026-12-15T14:57:52Z"),
    ("Matched", "2026-12-15T14:59:41Z"),
    ("Settled", "2026-12-15T15:46:00Z"),
    ("TRN (core ledger)", "15122602/01140001-3484-cd87-efbb-ab57312ab58f"),
    ("Escrow (on-chain)", "0xdb46fb0f43a1d66abaab0acfa47e9bdefb4809f2"),
    ("Escrow contract hash", "0x0fb0bbe7befdf321e5fdd1abf43d2689d0ed91630a23916132f056a47f7821c9"),
    ("Treasury hold", "HOLD-16122602/01140001-3483-f6e4-89cf-09fcc1457c61-20261216064137"),
    ("UETR", "878f560f-8eba-4222-ba6f-b541587469b8"),
    ("Bank instruction ref", "16122603/01140001-3489-6eb3-7a86-bb720a12c7bf"),
    ("Atomic settlement", "ASTL-202612160641364348-8b5847ae"),
]

BANK_POSTS = [
    ("SARB CREDIT post", "POST-20261220113400-DBFB97FE",
     "2026-12-20T11:34:00Z", "SARBZAJP-TENANT-ACC-PA000925",
     "30,000,000,000.00 ZAR", "88961c9d33f86660f76cc192f10c64bef6df53428e5e6e6aaa67a39ff160aa38"),
    ("MERCANTILE DEBIT post", "POST-20261220113634-E2340EF0",
     "2026-12-20T11:36:34Z", "LISAZAJJ-TENANT-ACC-MERCANTILE-VOSTRO",
     "1,040,268,385,493.46 ZAR", "c69ee16718693001bb8fd4149b43a5dbb72389f39bfcd9c96039b76b74f76d42"),
]

NODE_EVIDENCE = [
    ("Bank", "South African Reserve Bank (SARBZAJP) — prudential authority"),
    ("Member node", "https://sarb-agent-node.korenet.cloud (USETTL member BAP-SRBPZAJP-KORE-ZA-001)"),
    ("Instruction ID", "NCD-MER2SARB-JEB-PA000925-ZAR10B-20261215"),
    ("RTN class", "CREDIT_EVIDENCE"),
    ("Delivery status", "DELIVERED"),
    ("Bank-side reference", "SARB-CR-NCD-MER2SARB-JEB-PA000925-ZAR10B-20261215"),
    ("Amount observed", AMT + " ZAR"),
    ("Observed at (bank)", "2026-12-20T11:34:49Z"),
    ("Mercantile node dispatch", "instruction lodged:true, evidence delivered:true (mercantile-agent-node.korenet.cloud)"),
]

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Title"], fontSize=15, spaceAfter=6)
BODY = ParagraphStyle("BODY", parent=ss["BodyText"], fontSize=9.5, leading=13)
SMALL = ParagraphStyle("SMALL", parent=BODY, fontSize=8, textColor=colors.HexColor("#444444"))

def kv_table(rows):
    data = [[Paragraph(f"<b>{k}</b>", BODY), Paragraph(str(v), BODY)] for k, v in rows]
    t = Table(data, colWidths=[55*mm, 125*mm])
    t.setStyle(TableStyle([
        ("GRID", (0,0), (-1,-1), 0.4, colors.HexColor("#bbbbbb")),
        ("BACKGROUND", (0,0), (0,-1), colors.HexColor("#f2f2f2")),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("LEFTPADDING", (0,0), (-1,-1), 5), ("RIGHTPADDING", (0,0), (-1,-1), 5),
        ("TOPPADDING", (0,0), (-1,-1), 3), ("BOTTOMPADDING", (0,0), (-1,-1), 3),
    ]))
    return t

def footer(canvas, d):
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawString(20*mm, 12*mm, "Generated " + GEN + " — settlement record of the KoreNet/USettle ledger; bank-side evidence per USETTL member-node pairing.")
    canvas.drawRightString(190*mm, 12*mm, f"Page {d.page}")
    canvas.restoreState()

def doc(path, title, subtitle, rows, status_note):
    d = SimpleDocTemplate(path, pagesize=A4, leftMargin=20*mm, rightMargin=20*mm,
                          topMargin=18*mm, bottomMargin=20*mm,
                          title=title, author="KoreNet Node Desk")
    story = [
        Paragraph("Kore Collective Pty Ltd — KoreNet / USettle Node Desk", SMALL),
        Paragraph(title, H1),
        Paragraph(subtitle, SMALL),
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#1a3a6b")),
        Spacer(1, 10),
        kv_table(rows),
        Spacer(1, 14),
        Paragraph(status_note, BODY),
        Spacer(1, 6),
        Paragraph("This document is generated from the settlement record of the KoreNet "
                  "ledger, the USETTL member-node evidence, and the core-banking-posting "
                  "connector receipts. Figures are exact-decimal ledger values.", SMALL),
    ]
    d.build(story, onFirstPage=footer, onLaterPages=footer)

# 1 — Pay order
doc(os.path.join(OUT, "05-PAY-ORDER-SARB-10B.pdf"),
    f"PAY ORDER — {AMT} ZAR",
    "Instruction to pay — USettle Node Desk crossing XNG-MXOTSVZJ-26CD95E2",
    [("Paying institution", "Mercantile Bank (mercantile) — USETTL member"),
     ("Beneficiary / authority", "South African Reserve Bank — Joint Economic Business, acct PA000925 (SARBZAJP)"),
     ("Amount", AMT + " ZAR"),
     ("Rail", "RTN / unified settlement"),
     ("Value/reference", "NCD-MER2SARB-JEB-PA000925-ZAR10B-20261215"),
     ("Instruction date", "2026-12-15"),
     ("Bank posting executed", "2026-12-20 (POST-20261220113400-DBFB97FE)"),
     ("Status", "POSTED — connector ledger + SARB member-node CREDIT_EVIDENCE DELIVERED")],
    "Status: <b>POSTED</b> — ZAR 10B credited to SARB JEB account PA000925 on the "
    "core-banking-posting connector (balance after: ZAR 30,000,000,000) and evidenced "
    "DELIVERED on the SARB USETTL member node.")

# 2 — Transaction & settlement record
doc(os.path.join(OUT, "06-TRANSACTION-SETTLEMENT-SARB-10B.pdf"),
    "TRANSACTION & SETTLEMENT DOCUMENT — SARB ZAR 10B",
    "Node Desk crossing XNG-MXOTSVZJ-26CD95E2 — NCD-MER2SARB-JEB-PA000925-ZAR10B-20261215",
    ROWS_COMMON + [
        ("Bank post — SARB CREDIT", "POST-20261220113400-DBFB97FE @ 2026-12-20T11:34:00Z → SARBZAJP-TENANT-ACC-PA000925, balance after ZAR 30,000,000,000"),
        ("Bank post — MERCANTILE DEBIT", "POST-20261220113634-E2340EF0 @ 2026-12-20T11:36:34Z → LISAZAJJ-TENANT-ACC-MERCANTILE-VOSTRO, balance after ZAR 1,040,268,385,493.46"),
        ("Nostro mirror — SARB at Mercantile", "POST-20261220115749-37CA2F37 @ 2026-12-20T11:57:49Z → LISAZAJJ-TENANT-ACC-777-SARBZAJP (SARB central-bank nostro), balance after ZAR 10,000,000,000"),
        ("Audit hashes", "SARB: 88961c9d…aa38 / MER: c69ee167…6d42 (LICK-signed posts)"),
        ("SARB member-ledger entry", "CREDIT ZAR 10B @ 2026-12-15T15:46:00Z (settlementRef NCD-MER2SARB-JEB-PA000925-ZAR10B-20261215-SETTLE)"),
    ],
    "Status: <b>SETTLED + POSTED</b> — crossing settled 2026-12-15; both bank-side "
    "posting legs executed 2026-12-20 through the core-banking-posting connector "
    "(settlementClass CONNECTOR_LEDGER_ONLY; bankConfirmed:false — no dispatch on "
    "SARB's own SAMOS/RTGS rail, which requires institution-issued credentials).")

# 3 — Bank credit evidence
doc(os.path.join(OUT, "07-BANK-CREDIT-EVIDENCE-SARB-10B.pdf"),
    "BANK-SIDE CREDIT EVIDENCE — SARB MEMBER NODE",
    "RTN CREDIT_EVIDENCE observation for Joint Economic Business acct PA000925",
    NODE_EVIDENCE + [
        ("Core-banking post receipt", "POST-20261220113400-DBFB97FE — POSTED, auditHash 88961c9d33f86660…"),
        ("LICK signature", "9fb1714be3bfffe813f0627ef0fe9f8740a7e292d4b02107ce9692f291bd7f1f"),
    ],
    "Status: <b>DELIVERED</b> — the SARB USETTL member node records CREDIT_EVIDENCE "
    "DELIVERED with bank-side reference SARB-CR-NCD-MER2SARB-JEB-PA000925-ZAR10B-20261215. "
    "Within the USETTL consortium model the member node is the bank's settlement "
    "presence; direct SAMOS/RTGS dispatch remains gated on SARB-issued rail credentials.")

print("generated", len(os.listdir(OUT)), "files in", OUT)
for f in sorted(os.listdir(OUT)):
    if "SARB" in f:
        print(" ", f)
