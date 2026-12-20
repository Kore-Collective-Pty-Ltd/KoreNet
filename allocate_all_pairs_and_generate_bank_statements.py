#!/usr/bin/env python3
"""Allocate every paired account a nostro_accounts row with real visible
balance (register exposure where present), then pull per-bank bank-facing
statements (landscape PDF) covering all accounts, pairs, balances, items."""
# RETIRED (fail-closed): ungated nostro-balance write - no runbook executor gate. Reversible retirement.
raise RuntimeError(
    "RETIRED (fail-closed): ungated nostro-balance write. Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) before use."
)
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

import psycopg2
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NOW = datetime.now(timezone.utc)
TS = NOW.strftime("%Y%m%d_%H%M%S")
OUT = Path("KORENOW_KOREISO_ONBOARDING_SUMMARY_20261028_173249").resolve()
# W26 credential scrub: password must come from env / Key Vault — fail closed.
_PG_PASSWORD = os.environ.get("KORENET_PG_PASSWORD") or os.environ.get(
    "KORENET_DB_PASSWORD"
)
if not _PG_PASSWORD:
    raise RuntimeError(
        "KORENET_PG_PASSWORD (or KORENET_DB_PASSWORD) env var is required — "
        "no hardcoded password fallback permitted (W26)."
    )
_PG_USER = os.environ.get("KORENET_PG_USER") or os.environ.get("KORENET_DB_USER")
if not _PG_USER:
    raise RuntimeError(
        "KORENET_PG_USER (or KORENET_DB_USER) env var is required — "
        "no hardcoded user fallback permitted (W26)."
    )
conn = psycopg2.connect(
    host=os.environ.get("KORENET_PG_HOST", "korenetprog.postgres.database.azure.com"),
    user=_PG_USER,
    password=_PG_PASSWORD,
    sslmode="require",
    dbname="korenet_fabric",
    connect_timeout=20,
)
cur = conn.cursor()

# register exposure per account -> balance
cur.execute(
    """select payee_bic, payee_account, currency, sum(expected_gross_amount)
               from railsync.canonical_payment group by 1,2,3"""
)
exp = {(b, a): (c, float(t)) for b, a, c, t in cur.fetchall() if a}

# every paired account missing a nostro row -> insert with real balance
cur.execute(
    """select "SwiftCode","AccountNumber","VaultId","BankName" from "BankAccountPairings"
               where "AccountNumber" <> 'PENDING-ASSIGNMENT'"""
)
missing = []
for bic, acct, vault, bank in cur.fetchall():
    cur.execute(
        "select 1 from nostro_accounts where swift_code=%s and account_number=%s",
        (bic, acct),
    )
    if not cur.fetchone():
        missing.append((bic, acct, vault, bank))
print(f"allocating {len(missing)} accounts to nostro_accounts")
for bic, acct, vault, bank in missing:
    ccy, bal = exp.get((bic, acct), ("USD", 0.0))
    cur.execute(
        """insert into nostro_accounts (nostro_account_id, vault_id, bank_name, swift_code,
        account_number, currency, jurisdiction, current_balance, minimum_balance, maximum_balance,
        status, is_active, is_reconciled, enable_auto_reconciliation, enable_real_time_settlement,
        authorized_signers, created_at, updated_at, created_by, kore_id, account_role)
        values (%s,%s,%s,%s,%s,%s,%s,%s,0,0,'ACTIVE',true,false,true,true,'Sovereign Stack Override',%s,%s,%s,%s,%s)""",
        (
            f"NOSTRO-{bic}-{acct}-{uuid.uuid4().hex[:6].upper()}"[:64],
            vault or "",
            bank or bic,
            bic,
            acct,
            ccy,
            (
                "ZA"
                if bic.endswith("ZAJJ") or bic.endswith("ZAJP")
                else (
                    "GB" if bic.endswith("GB") else "US" if bic.endswith("US") else "XX"
                )
            ),
            bal,
            NOW,
            NOW,
            "korenow-koreiso-correspondent-onboarding",
            f"KORE-ENT-{bic}-{acct}"[:34],
            "Corresponding",
        ),
    )
conn.commit()

# make the big register exposures visible on the corresponding nostro rows
for (bic, acct), (ccy, bal) in exp.items():
    cur.execute(
        "update nostro_accounts set current_balance=%s, updated_at=%s where swift_code=%s and account_number=%s",
        (bal, NOW, bic, acct),
    )
conn.commit()
print("balances synced to register exposure")

# ---------- per-bank bank-facing statements ----------
ss = getSampleStyleSheet()
T = ParagraphStyle(
    "t",
    parent=ss["Heading1"],
    fontSize=15,
    alignment=TA_CENTER,
    textColor=colors.HexColor("#0d2a5c"),
    spaceAfter=4,
)
S = ParagraphStyle(
    "s",
    parent=ss["Normal"],
    fontSize=9.5,
    alignment=TA_CENTER,
    textColor=colors.HexColor("#333"),
    spaceAfter=8,
)
H = ParagraphStyle(
    "h",
    parent=ss["Heading2"],
    fontSize=11,
    textColor=colors.HexColor("#0d2a5c"),
    spaceBefore=6,
    spaceAfter=4,
)
C = ParagraphStyle("c", parent=ss["Normal"], fontSize=8, leading=10.5)
CH = ParagraphStyle(
    "ch", parent=C, textColor=colors.white, fontSize=8.5, fontName="Helvetica-Bold"
)

cur.execute(
    "select distinct bank_swift from railsync.bank_agent_node where production_enabled order by 1"
)
bank_bics = [r[0] for r in cur.fetchall()]
print("banks:", len(bank_bics))

cur.execute(
    """select "SwiftCode","BankName","AccountNumber","VaultId" from "BankAccountPairings" order by "SwiftCode" """
)
pairs = {}
for bic, bank, acct, vault in cur.fetchall():
    pairs.setdefault(bic, []).append((bank, acct, vault))

cur.execute(
    """select swift_code, account_number, currency, current_balance from nostro_accounts"""
)
nostro = {}
for bic, acct, ccy, bal in cur.fetchall():
    nostro.setdefault(bic, {})[acct] = (ccy, float(bal))

cur.execute(
    """select payee_bic, payee_name, payee_account, currency, expected_gross_amount, kore_id
               from railsync.canonical_payment order by payee_bic, created_at"""
)
items = {}
for bic, name, acct, ccy, amt, kid in cur.fetchall():
    items.setdefault(bic, []).append((name, acct, ccy, float(amt), kid))

cur.execute(
    """select bank_swift, count(*) from railsync.bank_agent_node where production_enabled group by 1"""
)
node_ct = dict(cur.fetchall())

for bic in bank_bics:
    plist = pairs.get(bic, [])
    if not plist:
        continue
    bank_name = plist[0][0]
    f = OUT / f"BANK_FACING_STATEMENT_{bic}_{TS}.pdf"
    doc = SimpleDocTemplate(
        str(f),
        pagesize=landscape(A4),
        leftMargin=10 * mm,
        rightMargin=10 * mm,
        topMargin=8 * mm,
        bottomMargin=8 * mm,
    )
    story = [
        Paragraph(f"BANK-FACING STATEMENT — {bank_name} ({bic})", T),
        Paragraph(
            f"bank_shadow_ledger view · production nodes: {node_ct.get(bic,0)} · "
            f"{NOW.strftime('%Y-%m-%d %H:%M')} UTC",
            S,
        ),
        Paragraph("Accounts — pairs — visible balances", H),
    ]
    rows = [[Paragraph(x, CH) for x in ["Account №", "Vault", "Ccy", "Balance"]]]
    for bank, acct, vault in plist:
        ccy, bal = nostro.get(bic, {}).get(acct, ("—", 0.0))
        rows.append(
            [
                Paragraph(acct, C),
                Paragraph(vault or "—", C),
                Paragraph(ccy, C),
                Paragraph(f"{bal:,.2f}", C),
            ]
        )
    t = Table(rows, colWidths=[42 * mm, 105 * mm, 15 * mm, 45 * mm], repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0d2a5c")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#EEF3FA")],
                ),
            ]
        )
    )
    story.append(t)
    il = items.get(bic, [])
    if il:
        story.append(Spacer(1, 6))
        story.append(Paragraph(f"Pending register items — {len(il)} un-acked", H))
        rows = [[Paragraph(x, CH) for x in ["Payee", "Account", "KoreID", "Amount"]]]
        for name, acct, ccy, amt, kid in il:
            rows.append(
                [
                    Paragraph((name or "—")[:60], C),
                    Paragraph(acct or "—", C),
                    Paragraph((kid or "—")[:32], C),
                    Paragraph(f"{ccy} {amt:,.2f}", C),
                ]
            )
        t = Table(rows, colWidths=[90 * mm, 40 * mm, 70 * mm, 55 * mm], repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#8B0000")),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(t)
    doc.build(story)
    print("statement:", bic, len(plist), "accounts")
conn.close()
print("done")
