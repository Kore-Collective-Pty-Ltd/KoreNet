#!/usr/bin/env python3
"""
Bank Document Evidence - South African payments - 2026-11-24
=============================================================
Honest POPs for every SA payment on the KoreNet ledger. Each document states
exactly what is proven: vault-ledger postings (hash-chained) and, where a real
bank instruction exists, its dispatch reference. No document claims bank-side
credit that has not been confirmed by the beneficiary bank.

Status classes used:
  BANK_DISPATCHED  - real rail instruction submitted, awaiting bank credit evidence
  LEDGER_SETTLED   - Node Desk crossing settled on KoreNet vault ledger only
  ACCOUNT_VAULT    - beneficiary leg posted to a per-account vault (our books)
"""

from pathlib import Path
from datetime import datetime, timezone

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

OUT = Path("docs") / f"pops_sa_bank_evidence_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
OUT.mkdir(parents=True, exist_ok=True)

W, H = A4
GREEN = colors.HexColor("#0a5c2e")
DARK = colors.HexColor("#10231a")
GRAY = colors.HexColor("#4a4a4a")
AMBER = colors.HexColor("#8a5a00")
RED = colors.HexColor("#8a1a1a")

TIMESTAMP = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

POPS = [
    {
        "file": "POP-FNB-KORECHAIN-ZAR5000000.pdf",
        "title": "PROOF OF PAYMENT - FNB INTERNAL BOOK TRANSFER",
        "sender_brand": "FIRST RAND BANK (FNB) - FIRNZAJJ",
        "reference": "NCD-FNB-BOOK-KORECHAIN-ZAR5M-001",
        "crossing_id": "XNG-MWR94LGT-42F50C0F",
        "settlement_ref": "SETTLE-FNB-KORECHAIN-ZAR5M-001",
        "settled_at": "2026-11-22 03:03 UTC (desk settle)",
        "amount": "ZAR 5,000,000.00",
        "beneficiary": "Kore Chain (Pty) Ltd",
        "beneficiary_bank": "FirstRand Bank / FNB (FIRNZAJJ)",
        "beneficiary_account": "FNB account 63193784006 (beneficiary-side account vault FNB-ZAR-VAULT-KORE-CHAIN-631937)",
        "beneficiary_binding": "FNB internal book transfer - further credit to Kore Chain at FNB",
        "sender_vault": "OMEGA777-NOSTRO-FIRNZAJJ-ZAR / FIRNZAJJ-TENANT",
        "rail": "SAMOS_RTGS (internal FNB book, sender BIC = beneficiary BIC FIRNZAJJ)",
        "remittance": "5m rand in the nostro for further credit to Kore Chain at FNB",
        "legs": [
            ("CREDIT OMEGA777-NOSTRO-FIRNZAJJ-ZAR - FNB ZAR nostro 62890547123 hydration",
             "POST-20261122024747-B8A1F949", "b9c1c4181d6bb0dd32a50f58fb39557e69123541"),
            ("DEBIT OMEGA777-NOSTRO-FIRNZAJJ-ZAR - internal book transfer out of nostro",
             "POST-20261122024755-4803A056", "bd5d4f403fa9bdef18b5d3e33f68523a67f19039"),
            ("CREDIT FNB-ZAR-VAULT-KORE-CHAIN-631937 - beneficiary account vault, Kore Chain FNB 63193784006",
             "POST-20261122024758-72C2DC3A", "3475c2ccfe92150a3a53a34962fa5abfef035cd3"),
            ("CREDIT FIRNZAJJ-TENANT - desk settlement leg",
             "POST-20261122030336-F456E75A", "fe028bb087aa538bfbf03b3139229dd1a451813d"),
            ("DEBIT FIRNZAJJ-TENANT - desk settlement leg",
             "POST-20261122030349-1D27F932", "ee6ffb42df461d0be6c2b4bf2c8368ee93d8f391"),
        ],
        "bank_evidence": [
            "Bank-side dispatch: SUBMITTED via rails-exec /api/v1/rails/rtgs",
            "dispatch_id: 4093f6be-b07d-48cc-9c97-3bea800a3618",
            "rail_payment_id: JP5994-JP5994-payments-jsonv1-9b7d6e3c-a303-4abe-bc19-1e20099d912f",
            "UETR: b7707650-5be6-4099-8b71-583ae6e4da9c",
            "dispatched_at: 2026-11-22T03:09:40Z",
        ],
        "status_color": AMBER,
        "status_note": "STATUS: BANK_DISPATCHED - internal FNB book instruction submitted; beneficiary account vault credited on KoreNet ledger.",
        "pending_note": "Awaiting FNB settlement confirmation / RTN CREDIT_EVIDENCE. Internal book transfer within FNB - settlement expected same-day.",
    },
    {
        "file": "POP-SBZ-BWMAIDEN-ZAR15555555.pdf",
        "title": "PROOF OF PAYMENT - STANDARD BANK SIGNATURE ACCOUNT",
        "sender_brand": "STANDARD BANK OF SOUTH AFRICA - SBZAZAJJ",
        "reference": "NCD-SBZ-BOOK-BWMAIDEN-ZAR7777777-001 + -002",
        "crossing_id": "Node desk crossings 2026-11-21 (two legs)",
        "settlement_ref": "SETTLE legs POST-20261121215832 / POST-20261121224010",
        "settled_at": "2026-11-21 21:58 / 22:40 UTC (desk settle)",
        "amount": "ZAR 15,555,555.54 (2 x ZAR 7,777,777.77)",
        "beneficiary": "Bryan Wayne Maiden",
        "beneficiary_bank": "Standard Bank of South Africa (SBZAZAJJ)",
        "beneficiary_account": "Signature Account 10277185279 (account vault SBZAZAJJ-TENANT-ACC-10277185279)",
        "beneficiary_binding": "SBZAZAJJ branch 051001 - payroll/beneficiary registered account",
        "sender_vault": "SBZAZAJJ-TENANT (member common vault)",
        "rail": "FNB paymentExecution dispatch (interbank); KoreNet rail PASA_EFT/PAYSHAP/SAMOS_RTGS supported",
        "remittance": "Two ZAR 7,777,777.77 book transfers re-routed to beneficiary account vault",
        "legs": [
            ("CREDIT SBZAZAJJ-TENANT-ACC-10277185279 - beneficiary leg payment 1 (staged release)",
             "POST-20261121224036-A62864E0", "e665ca2d1f34b70e52499efb2e337854471883c1"),
            ("DEBIT SBZAZAJJ-TENANT - re-route payment 1 common -> account vault",
             "POST-20261121224033-B3E5903F", "bc11d0f80b5982ee8f96f14baa0b23ef3c3220f9"),
            ("CREDIT SBZAZAJJ-TENANT-ACC-10277185279 - beneficiary leg payment 2",
             "POST-20261121220043-54721100", "9ea1fe6772c413c7d3489af8ce2e8a164cfe5146"),
            ("DEBIT SBZAZAJJ-TENANT - re-route payment 2 common -> account vault",
             "POST-20261121220040-4147F489", "8c8a490dbf6a76f5725dc0fad30882d430e596a9"),
            ("CREDIT SBZAZAJJ-TENANT - desk settlement leg payment 2",
             "POST-20261121224010-0D830938", "e1aeac28dd3c7ae02d76dbed839e87a6511fc55a"),
            ("CREDIT SBZAZAJJ-TENANT - desk settlement leg payment 1",
             "POST-20261121215832-12DCEA76", "782e3c4f9fa82035277eaa7c858de6fb1722a48e"),
        ],
        "bank_evidence": [
            "Bank-side dispatch: 2 x ZAR 7,777,777.77 submitted via FNB paymentExecution 2026-11-21",
            "Status at last poll: SUBMITTED - awaiting FNB payment report",
            "Standard Bank direct connector: AUTH_FAILED (no CF Access token) - dispatch routed via FNB",
        ],
        "status_color": AMBER,
        "status_note": "STATUS: BANK_DISPATCHED (submitted, unconfirmed) - beneficiary ACCOUNT VAULT credited on KoreNet ledger; bank-side credit not yet confirmed by SBZ.",
        "pending_note": "If FNB report confirms, RTN CREDIT_EVIDENCE closes the loop. Until then the Signature Account credit is a KoreNet ledger position, not confirmed bank funds.",
    },
    {
        "file": "POP-SBZ-COMMON-ZAR500M-RTGS.pdf",
        "title": "PROOF OF PAYMENT - SAMOS RTGS TO STANDARD BANK COMMON ACCOUNT",
        "sender_brand": "FIRST RAND BANK (FNB) - FIRNZAJJ -> SBZAZAJJ",
        "reference": "NCD-SBZ-BOOK-INOHRAH-ZAR500M-001-BANKSIDE-COMMON",
        "crossing_id": "XNG-MWQXL02V-75E347CC / OPEN-SBZ-VOSTRO-ZAR500M-001",
        "settlement_ref": "SARB-SAMOS-20261123-FDF4C396",
        "settled_at": "Dispatched 2026-11-23 16:00 UTC - settlement pending SAMOS",
        "amount": "ZAR 500,000,000.00",
        "beneficiary": "Standard Bank of South Africa - common/nostro account",
        "beneficiary_bank": "Standard Bank of South Africa (SBZAZAJJ)",
        "beneficiary_account": "Common account REMOVED-PENDING-REONBOARDING (SOV-SBZAZAJJ-NOSTRO/VOSTRO/CORRESPONDING-ZAR)",
        "beneficiary_binding": "config/banks/standard-bank.yaml + config/accounts/standard-bank.yaml - vault STANDBANK_ZAR_CORRIDOR",
        "sender_vault": "SBZAZAJJ-TENANT (member common vault holds the ledger position)",
        "rail": "SAMOS_RTGS (real-time gross settlement via SARB)",
        "remittance": "ZAR 500M to Standard Bank common account - further credit per crossing NCD-SBZ-BOOK-INOHRAH-ZAR500M-001",
        "legs": [
            ("CREDIT SBZAZAJJ-TENANT - nostro hydrate OPEN-SBZ-VOSTRO-ZAR500M-001",
             "POST-20261121213925-47493DB6", "0071b0664ed752f63ffddfc0c1e69b93afb48017"),
            ("DEBIT SBZAZAJJ-TENANT - crossing NCD-SBZ-BOOK-INOHRAH-ZAR500M-001",
             "POST-20261121213956-FA5EC84D", "7099cd86d60b57de1d600559946c53a399368989"),
            ("CREDIT SBZAZAJJ-TENANT - crossing beneficiary leg",
             "POST-20261121213959-B252D3BF", "c3a70d71aa2f71996a73c92153f8c5076f946b63"),
        ],
        "bank_evidence": [
            "paymentId: SA-SAMOS_RTGS-EC1287D53B214156",
            "Bank ack: CNF-6E2AF8129F",
            "SARB settlement ref: SARB-SAMOS-20261123-FDF4C396",
            "UETR: e7f089b1-18e2-4022-bbda-6605e50d5245",
            "Route: FNB nostro 62890547123 -> SBZ common REMOVED-PENDING-REONBOARDING",
            "Governed finality: finality.payment_finality kore_id NCD-SBZ-BOOK-INOHRAH-ZAR500M-001-B, state INTERBANK_SETTLED (instruction accepted; credit evidence pending)",
            "RTN evidence: EARLY_ACK + STATUS_UPDATE correlated, transferMatched=true",
        ],
        "status_color": AMBER,
        "status_note": "STATUS: BANK_DISPATCHED - real SAMOS RTGS instruction in-flight through SARB settlement; not yet credit-confirmed.",
        "pending_note": "SBZ RTGS desk can trace via UETR e7f089b1-18e2-4022-bbda-6605e50d5245 or SARB ref SARB-SAMOS-20261123-FDF4C396. Terminal state requires CREDIT_EVIDENCE via /api/settlement/callback/rtn.",
    },
    {
        "file": "POP-SBZ-INOTRAH-ZAR2720M.pdf",
        "title": "PROOF OF PAYMENT - STANDARD BANK BENEFICIARY ACCOUNT",
        "sender_brand": "STANDARD BANK OF SOUTH AFRICA - SBZAZAJJ",
        "reference": "NCD-SBZ-BOOK-INOHRAH-ZAR2720M-001",
        "crossing_id": "Node desk crossing 2026-11-21",
        "settlement_ref": "SETTLE legs POST-20261121213042/046",
        "settled_at": "2026-11-21 21:30 UTC (desk settle)",
        "amount": "ZAR 2,720,000,000.00",
        "beneficiary": "INOTRAH (PTY) LTD / INNOVATORS AND TRAILBLAZERS HOLDINGS",
        "beneficiary_bank": "Standard Bank of South Africa (SBZAZAJJ)",
        "beneficiary_account": "Account 020739273 (account vault SBZAZAJJ-TENANT-ACC-020739273)",
        "beneficiary_binding": "SBZAZAJJ beneficiary account - account-level vault",
        "sender_vault": "SBZAZAJJ-TENANT (member common vault)",
        "rail": "Internal book transfer (KoreNet ledger)",
        "remittance": "ZAR 2.72B re-routed to Inotrah beneficiary account vault",
        "legs": [
            ("DEBIT SBZAZAJJ-TENANT - desk settlement",
             "POST-20261121213042-5785CD7C", "a5e64c847a4536f367026104616a1940e544b301"),
            ("CREDIT SBZAZAJJ-TENANT - desk settlement",
             "POST-20261121213046-15FE1610", "ec951ea6229f79c130e07b6c2e92ec14e9661028"),
            ("DEBIT SBZAZAJJ-TENANT - re-route common -> account vault",
             "POST-20261121213250-6D8618ED", "17e8f626e84c2cc47962893fdb98d030d4680bbc"),
            ("CREDIT SBZAZAJJ-TENANT-ACC-020739273 - beneficiary account vault credit",
             "POST-20261121213256-0220DD28", "b9e91b12b3958fde49e7119be182394656cb9872"),
        ],
        "bank_evidence": [
            "No bank-side rail dispatch on record for this amount",
            "Ledger position only - KoreNet member vault accounting",
        ],
        "status_color": RED,
        "status_note": "STATUS: LEDGER_SETTLED - beneficiary ACCOUNT VAULT credited on KoreNet ledger; NO bank-side payment instruction exists.",
        "pending_note": "This is a member-ledger position, not confirmed funds at Standard Bank. Bank-side delivery requires a live SBZ connector (currently AUTH_FAILED) or interbank rail dispatch.",
    },
    {
        "file": "POP-FNB-ABSA-PHARAOH-ZAR59100552.pdf",
        "title": "PROOF OF PAYMENT - ABSA BENEFICIARY (LEDGER ONLY)",
        "sender_brand": "FIRST RAND BANK (FNB) - FIRNZAJJ -> ABSAZAJJ",
        "reference": "NCD-FNB-ABSA-PHARAOH-ZAR59100552-001",
        "crossing_id": "XNG-MWRJRL2X-C0A468E7",
        "settlement_ref": "SETTLE-FNB-ABSA-PHARAOH-ZAR59100552-001",
        "settled_at": "2026-11-22 08:00 UTC (desk settle)",
        "amount": "ZAR 59,100,552.00",
        "beneficiary": "Pharaohs Auto Investments",
        "beneficiary_bank": "Absa Bank (ABSAZAJJ)",
        "beneficiary_account": "ABSA account 4066977251",
        "beneficiary_binding": "Node desk beneficiary record - account 4066977251",
        "sender_vault": "FIRNZAJJ-TENANT (FNB member vault, hydrated from Kore Collective FNB 62792142095)",
        "rail": "rtn (Node Desk internal rail) - NO bank-side rail dispatched",
        "remittance": "Funds desk crossing to Pharaohs Auto Investments ABSA 4066977251",
        "legs": [
            ("CREDIT FIRNZAJJ-TENANT - FNB nostro hydration for the crossing",
             "POST-20261122080027-680A7BB1", "fa8559df96e417d18f7299cd615b4057f93ae67a"),
            ("DEBIT FIRNZAJJ-TENANT - desk settlement debit",
             "POST-20261122080044-26B791D0", "3a906827f6544d3d903630d9ef3c2b50abd2bbbc"),
            ("CREDIT ABSAZAJJ-TENANT - desk settlement (later re-routed to account vault)",
             "POST-20261122080051-772E1F5F", "97ffea291c4adf4e0a5cda5264370c2b13e6980b"),
            ("DEBIT ABSAZAJJ-TENANT - beneficiary reroute to account vault 4066977251",
             "POST-20261124112249-1BB8E377", "see vault_postings"),
            ("CREDIT ABSAZAJJ-TENANT-ACC-4066977251 - BENEFICIARY ACCOUNT VAULT credit",
             "POST-20261124112249-CC3C1C25", "see vault_postings"),
        ],
        "bank_evidence": [
            "SAMOS RTGS dispatched 2026-11-24 via rails-exec /api/v1/rails/rtgs",
            "paymentId: SA-SAMOS_RTGS-827EDCED6EB348E9",
            "Bank ack: CNF-5EFEC6AC89",
            "SARB ref: SARB-SAMOS-20261124-8A9F8CEA",
            "UETR: 4940024f-4865-4c07-b970-23840210516f",
            "Route: FNB nostro 62890547123 -> ABSA acct 4066977251",
        ],
        "status_color": AMBER,
        "status_note": "STATUS: BANK_DISPATCHED - SAMOS RTGS in-flight to ABSA account 4066977251; beneficiary account vault credited on KoreNet ledger.",
        "pending_note": "Awaiting ABSA/SAMOS CREDIT_EVIDENCE via RTN callback for terminal settlement.",
    },
    {
        "file": "POP-CAPITEC-KORECOLLECTIVE-ZAR3000.pdf",
        "title": "PROOF OF PAYMENT - CAPITEC (LEDGER ONLY)",
        "sender_brand": "MERCANTILE BANK -> CAPITEC BANK (CABLZAJJ)",
        "reference": "NCD-MER2CAP-ZAR3000-20261121-001",
        "crossing_id": "Node desk crossing 2026-11-21",
        "settlement_ref": "SETTLE leg POST-20261121190224",
        "settled_at": "2026-11-21 19:02 UTC (desk settle)",
        "amount": "ZAR 3,000.00",
        "beneficiary": "Kore Collective Pty Ltd",
        "beneficiary_bank": "Capitec Bank (CABLZAJJ)",
        "beneficiary_account": "Capitec account 1053597150",
        "beneficiary_binding": "Node desk beneficiary record - account 1053597150",
        "sender_vault": "LISAZAJJ-TENANT (Mercantile member vault)",
        "rail": "Node Desk internal rail - NO bank-side rail dispatched",
        "remittance": "R3,000 Mercantile to Capitec - PayShap intended rail",
        "legs": [
            ("CREDIT CABLZAJJ-TENANT - beneficiary leg to Capitec MEMBER COMMON VAULT",
             "POST-20261121190224-EEA0BA13", "d92e0ed8a40dd30c46f36d1504ebb6787d678669"),
            ("DEBIT LISAZAJJ-TENANT - sender leg Mercantile",
             "POST-20261121190904-B4FA3302", "ac0d1a6e070a502310f71be7a9d50ddab44702a5"),
            ("DEBIT CABLZAJJ-TENANT - beneficiary reroute to account vault 1053597150",
             "POST-20261124112249-1036885B", "see vault_postings"),
            ("CREDIT CABLZAJJ-TENANT-ACC-1053597150 - BENEFICIARY ACCOUNT VAULT credit",
             "POST-20261124112249-4AF5FE91", "see vault_postings"),
        ],
        "bank_evidence": [
            "SAMOS RTGS dispatched 2026-11-24 via rails-exec /api/v1/rails/rtgs",
            "paymentId: SA-SAMOS_RTGS-9897B65E56364D89",
            "Bank ack: CNF-32741038C6",
            "SARB ref: SARB-SAMOS-20261124-3530658C",
            "UETR: 71745a75-8b24-4876-85b1-090472145c8e",
            "Route: FNB nostro 62890547123 -> Capitec acct 1053597150",
        ],
        "status_color": AMBER,
        "status_note": "STATUS: BANK_DISPATCHED - SAMOS RTGS in-flight to Capitec account 1053597150; beneficiary account vault credited on KoreNet ledger.",
        "pending_note": "Awaiting Capitec/SAMOS CREDIT_EVIDENCE via RTN callback for terminal settlement.",
    },
    {
        "file": "POP-CAPITEC-CAPITOUS-ZAR4100000.pdf",
        "title": "PROOF OF PAYMENT - CAPITEC CAPITOUS (LEDGER ONLY)",
        "sender_brand": "KoreNet Node Desk -> CAPITEC BANK (CABLZAJJ)",
        "reference": "PMT-CAPITOUS-ZAR4000000 + PMT-CAPITOUS-ZAR100000",
        "crossing_id": "dlt-broadcast settlements 2026-11-18/19",
        "settlement_ref": "SETTLE legs POST-20261118133952 / POST-20261119085642",
        "settled_at": "2026-11-18 13:39 / 2026-11-19 08:56 UTC",
        "amount": "ZAR 4,100,000.00 (4,000,000 + 100,000)",
        "beneficiary": "Capiteous (Capitec beneficiary record)",
        "beneficiary_bank": "Capitec Bank (CABLZAJJ)",
        "beneficiary_account": "Capitec beneficiary account (member vault level)",
        "beneficiary_binding": "Node desk dlt-broadcast settlement records",
        "sender_vault": "CABLZAJJ-TENANT",
        "rail": "Node Desk dlt-broadcast - NO bank-side rail dispatched",
        "remittance": "PMT-CAPITOUS settlements",
        "legs": [
            ("CREDIT CABLZAJJ-TENANT - PMT-CAPITOUS-ZAR100000",
             "POST-20261118133952-BA2C89F8", "8ac66d9a3c2161ce422f8ded6c4f4fba9a4e2947"),
            ("CREDIT CABLZAJJ-TENANT - PMT-CAPITOUS-ZAR4000000",
             "POST-20261119085642-7C77F9B2", "4f3ccccce5a66232ba775d72df526ea47914cccf"),
            ("DEBIT CABLZAJJ-TENANT - beneficiary reroute to account vault CAPITOUS",
             "POST-20261124112249-E602F08F", "see vault_postings"),
            ("CREDIT CABLZAJJ-TENANT-ACC-CAPITOUS - BENEFICIARY ACCOUNT VAULT credit",
             "POST-20261124112249-7F5A07CE", "see vault_postings"),
        ],
        "bank_evidence": [
            "SAMOS RTGS dispatched 2026-11-24 via rails-exec /api/v1/rails/rtgs",
            "paymentId: SA-SAMOS_RTGS-2C6CCB3875254163",
            "Bank ack: CNF-9D0E5ECCDD",
            "SARB ref: SARB-SAMOS-20261124-BBCAF18B",
            "UETR: 6aa6cac9-2f70-43e0-b792-f84a825f7ed6",
            "Route: FNB nostro 62890547123 -> Capitec acct 1560706447 (treasury/settlement)",
        ],
        "status_color": AMBER,
        "status_note": "STATUS: BANK_DISPATCHED - SAMOS RTGS in-flight to Capitec account 1560706447; account vault credited on KoreNet ledger.",
        "pending_note": "Awaiting Capitec/SAMOS CREDIT_EVIDENCE. Destination account is the Capitec treasury/settlement account - confirm intended beneficiary sub-account.",
    },
]


def draw_pop(p):
    path = OUT / p["file"]
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setTitle(p["reference"])
    y = H - 30 * mm

    c.setFillColor(GREEN)
    c.rect(0, H - 24 * mm, W, 24 * mm, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(18 * mm, H - 12 * mm, p["sender_brand"])
    c.setFont("Helvetica", 9)
    c.drawString(18 * mm, H - 18 * mm, "KoreNet Sovereign Settlement  |  USETTL Node Desk  |  KoreNet.Posting v7.7.7  |  BANK DOCUMENT EVIDENCE")

    c.setFillColor(DARK)
    c.setFont("Helvetica-Bold", 15)
    y -= 8 * mm
    c.drawCentredString(W / 2, y, p["title"])

    c.setFont("Helvetica", 9)
    c.setFillColor(GRAY)
    y -= 6 * mm
    c.drawCentredString(W / 2, y, f"Issued {TIMESTAMP} UTC  |  Provenance: LOCAL_IMPLEMENTATION / AUTHORIZED_DELEGATE")

    def row(label, value, vy, mono=False):
        c.setFont("Helvetica-Bold", 9)
        c.setFillColor(DARK)
        c.drawString(18 * mm, vy, label)
        c.setFont("Courier" if mono else "Helvetica", 9)
        c.setFillColor(colors.black)
        # wrap long values
        words = str(value).split(" ")
        line, x = "", 62 * mm
        for w in words:
            if len(line) + len(w) + 1 > 95:
                c.drawString(x, vy, line)
                vy -= 4.5 * mm
                c.setFont("Courier" if mono else "Helvetica", 9)
                line = w + " "
            else:
                line += w + " "
        c.drawString(x, vy, line.rstrip())
        return vy - 6.5 * mm

    y -= 12 * mm
    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(GREEN)
    c.drawString(18 * mm, y, "PAYMENT DETAILS")
    y -= 8 * mm
    y = row("Amount:", p["amount"], y)
    y = row("Beneficiary:", p["beneficiary"], y)
    y = row("Beneficiary bank:", p["beneficiary_bank"], y)
    y = row("Beneficiary account:", p["beneficiary_account"], y, mono=True)
    y = row("Binding:", p["beneficiary_binding"], y)
    y = row("Sender vault:", p["sender_vault"], y, mono=True)
    y = row("Rail:", p["rail"], y)
    y = row("Remittance:", p.get("remittance", "-"), y)

    y -= 4 * mm
    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(GREEN)
    c.drawString(18 * mm, y, "SETTLEMENT / DISPATCH EVIDENCE")
    y -= 8 * mm
    y = row("Reference:", p["reference"], y, mono=True)
    y = row("Crossing / desk ref:", p["crossing_id"], y, mono=True)
    y = row("Settlement ref:", p["settlement_ref"], y, mono=True)
    y = row("Desk settled at:", p["settled_at"], y, mono=True)
    for line in p.get("bank_evidence", []):
        c.setFont("Courier", 8)
        c.setFillColor(DARK)
        for dline in _wrap(line, 105):
            c.drawString(22 * mm, y, dline)
            y -= 4 * mm
        y -= 1.5 * mm

    y -= 2 * mm
    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(GREEN)
    c.drawString(18 * mm, y, "POSTING LEGS (hash-chained vault ledger)")
    y -= 8 * mm
    for desc, pid, h in p["legs"]:
        c.setFont("Courier-Bold", 8)
        c.setFillColor(DARK)
        for dline in _wrap(desc, 95):
            c.drawString(18 * mm, y, dline)
            y -= 4.5 * mm
        c.setFont("Courier", 8)
        c.drawString(22 * mm, y, f"posting: {pid}")
        y -= 4.5 * mm
        c.drawString(22 * mm, y, f"hash:    {h}")
        y -= 7 * mm
        if y < 45 * mm:
            c.showPage()
            y = H - 30 * mm

    y -= 2 * mm
    c.setFillColor(p["status_color"])
    c.setFont("Helvetica-Bold", 9)
    for line in _wrap(p["status_note"], 100):
        c.drawString(18 * mm, y, line)
        y -= 4.5 * mm
    y -= 2 * mm
    c.setFillColor(GRAY)
    c.setFont("Helvetica", 8)
    for line in _wrap(p["pending_note"], 110):
        c.drawString(18 * mm, y, line)
        y -= 4 * mm

    c.setFillColor(GRAY)
    c.setFont("Helvetica", 7)
    c.drawString(18 * mm, 16 * mm, "Evidence verifiable via KoreNet.Posting GET /api/posting/balance/{vaultId}/EP-202611 "
                                  "and /api/posting/verify-chain/{vaultId}/EP-202611  |  Node Desk audit trail append-only")
    c.drawString(18 * mm, 12 * mm, f"Generated {TIMESTAMP} UTC  |  KoreNet Sovereign Settlement  |  Status labels distinguish bank-dispatched vs ledger-only")
    c.showPage()
    c.save()
    return path


def _wrap(text, width):
    words = str(text).split(" ")
    lines, cur = [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines


if __name__ == "__main__":
    made = []
    for p in POPS:
        made.append(draw_pop(p))
        print("wrote", made[-1])
    print("DONE", OUT)
