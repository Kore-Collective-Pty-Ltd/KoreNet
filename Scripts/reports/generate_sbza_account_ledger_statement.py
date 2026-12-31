#!/usr/bin/env python3
"""Per-account ledger statement for Standard Bank (SBZAZAJJ) vaults.

Two steps:
  fetch   read-only, parameterized SELECTs against KoreNetProd using the
          operator's own Entra token (az CLI) -> evidence JSON
  render  evidence JSON -> KoreNet-issued PDF statement

This is an internal ledger record, not a bank statement: it carries no bank
letterhead, stamp or signature. Every running balance is re-validated with
exact Decimal arithmetic before it is reported.

Usage:
    python Scripts/reports/generate_sbza_account_ledger_statement.py fetch \
        --tenant <entra-tenant-id> --vault SBZAZAJJ-TENANT-ACC-TREASURY-STB-ZAR-001 \
        --vault SBZAZAJJ-TENANT-ACC-421058796 --evidence-out <file.json>
    python Scripts/reports/generate_sbza_account_ledger_statement.py render \
        --evidence <file.json> --out <dir>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import subprocess
import sys
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_sbza_unified_ledger_extract import DISCLAIMER, fmt, grid, styles  # noqa: E402
from generate_sbza_unified_ledger_extract import log as _log  # noqa: E402

SOURCE = "generate-sbza-account-ledger-statement"


def log(severity: str, message: str, correlation_id: str, **context) -> None:
    _log(severity, message, correlation_id, source=SOURCE, **context)


SQL_SERVER = "korenet-sql-san-prod.database.windows.net"
SQL_DATABASE = "KoreNetProd"
VAULT_PREFIX = "SBZAZAJJ-TENANT-ACC-"
POSTING_ID = re.compile(r"POST-\d{14}-[0-9A-F]{8}")

POSTINGS_SQL = """
SELECT Id, PostingId, EpochId, TransactionId, Type, Amount, Currency, BalanceBefore, BalanceAfter,
       Admissibility, PostedAtUtc, PostedBy, Narrative, CounterpartyVaultId, ExternalReference, Hash,
       PreviousPostingHash
FROM posting_core.vault_postings WHERE VaultId = ? ORDER BY EpochId, PostedAtUtc, Id"""
SNAPSHOTS_SQL = """
SELECT EpochId, LedgerBalance, AvailableBalance, HeldAmount, Currency, SnapshotAtUtc, LastPostingId, BalanceHash
FROM posting_core.vault_balance_snapshots WHERE VaultId = ? ORDER BY EpochId"""
CRM_SQL = """
SELECT account_number, account_type, currency, bic, iban, status, created_at
FROM crm.crm_accounts WHERE account_number = ? AND bic LIKE 'SBZA%'"""
REGISTER_SQL = """
SELECT nostro_account_id, account_number, bank_name, currency, current_balance, status, vault_id,
       account_role, authorized_signers, created_at, updated_at
FROM fabric.nostro_accounts WHERE account_number = ? AND swift_code LIKE 'SBZA%'"""


def _jsonable(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def _rows(cur, sql: str, param: str) -> list[dict]:
    cur.execute(sql, param)
    cols = [c[0] for c in cur.description]
    return [{c: _jsonable(v) for c, v in zip(cols, r)} for r in cur.fetchall()]


def fetch(tenant: str, vaults: list[str], evidence_out: Path, correlation_id: str) -> Path:
    import pyodbc  # imported lazily so rendering does not need an ODBC driver

    token = json.loads(subprocess.check_output(
        ["az", "account", "get-access-token", "--resource", "https://database.windows.net/",
         "--tenant", tenant, "-o", "json"], stderr=subprocess.DEVNULL, shell=sys.platform == "win32",
    ))["accessToken"]
    raw = token.encode("utf-16-le")
    conn = pyodbc.connect(
        f"Driver={{ODBC Driver 17 for SQL Server}};Server=tcp:{SQL_SERVER},1433;Database={SQL_DATABASE};"
        "Encrypt=yes;TrustServerCertificate=no;ApplicationIntent=ReadOnly;Connection Timeout=20",
        attrs_before={1256: struct.pack("=i", len(raw)) + raw}, readonly=True,
    )
    cur = conn.cursor()
    cur.execute("SELECT SUSER_SNAME()")
    principal = cur.fetchone()[0]
    accounts = []
    for vault in vaults:
        account_number = vault.removeprefix(VAULT_PREFIX)
        accounts.append({
            "vault_id": vault,
            "account_number": account_number,
            "postings": _rows(cur, POSTINGS_SQL, vault),
            "snapshots": _rows(cur, SNAPSHOTS_SQL, vault),
            "crm_accounts": _rows(cur, CRM_SQL, account_number),
            "register": _rows(cur, REGISTER_SQL, account_number),
        })
    conn.close()
    evidence = {
        "extract": {
            "source_database": f"{SQL_SERVER} / {SQL_DATABASE}",
            "access_path": f"direct read-only ODBC (ApplicationIntent=ReadOnly), Entra token for {principal}",
            "queries": {"postings": POSTINGS_SQL.strip(), "snapshots": SNAPSHOTS_SQL.strip(),
                        "crm_accounts": CRM_SQL.strip(), "register": REGISTER_SQL.strip()},
            "correlation_id": correlation_id,
            "extracted_at_utc": datetime.now(timezone.utc).isoformat(),
        },
        "accounts": accounts,
    }
    evidence_out.parent.mkdir(parents=True, exist_ok=True)
    evidence_out.write_text(json.dumps(evidence, indent=1), encoding="utf-8")
    log("INFO", "statement evidence fetched", correlation_id, evidence=str(evidence_out),
        vaults=vaults, postings=sum(len(a["postings"]) for a in accounts))
    return evidence_out


@dataclass
class Epoch:
    epoch: str
    postings: list[dict]
    snapshot: dict | None
    reasons: list[str] = field(default_factory=list)
    credits: Decimal = Decimal(0)
    debits: Decimal = Decimal(0)
    closing: Decimal = Decimal(0)


def analyse(account: dict) -> tuple["OrderedDict[str, Epoch]", list[dict]]:
    snaps = {s["EpochId"]: s for s in account["snapshots"]}
    epochs: "OrderedDict[str, Epoch]" = OrderedDict()
    for p in account["postings"]:
        epochs.setdefault(p["EpochId"], Epoch(p["EpochId"], [], snaps.get(p["EpochId"])))
        epochs[p["EpochId"]].postings.append(p)

    for ep in epochs.values():
        running = Decimal(0)
        currencies = {p["Currency"] for p in ep.postings}
        if len(currencies) > 1:
            ep.reasons.append(f"multiple currencies in one running balance: {sorted(currencies)}")
        for i, p in enumerate(ep.postings):
            amount, before, after = (Decimal(p[k]) for k in ("Amount", "BalanceBefore", "BalanceAfter"))
            if before != running:
                ep.reasons.append(f"chain break at {p['PostingId']}: BalanceBefore {fmt(before)} "
                                  f"!= prior balance {fmt(running)}")
            expected = before + amount if p["Type"] == "CREDIT" else before - amount
            if p["Type"] not in ("CREDIT", "DEBIT"):
                ep.reasons.append(f"unknown posting type {p['Type']} at {p['PostingId']}")
            elif after != expected:
                ep.reasons.append(f"arithmetic break at {p['PostingId']}")
            if p["Type"] == "CREDIT":
                ep.credits += amount
            else:
                ep.debits += amount
            running = after
        ep.closing = running
        if ep.credits - ep.debits != ep.closing:
            ep.reasons.append("credits - debits does not equal closing balance")
        snap = ep.snapshot
        if snap is None:
            ep.reasons.append("no balance snapshot")
        else:
            if Decimal(snap["LedgerBalance"]) != ep.closing:
                ep.reasons.append(f"snapshot {fmt(Decimal(snap['LedgerBalance']))} != closing {fmt(ep.closing)}")
            if snap["LastPostingId"] != ep.postings[-1]["PostingId"]:
                ep.reasons.append("snapshot LastPostingId does not match last posting")

    # A posting is reversed when another posting names its PostingId alongside a reversal keyword.
    all_postings = account["postings"]
    reversed_ids = {
        ref
        for p in all_postings
        if re.search(r"revers", p["Narrative"] or "", re.I)
        for ref in POSTING_ID.findall(p["Narrative"] or "")
    }
    flags = []
    for p in all_postings:
        ext = p["ExternalReference"] or ""
        if p["Type"] == "CREDIT" and ext.upper().endswith("-REPOST") and p["PostingId"] not in reversed_ids:
            base = ext[: -len("-REPOST")]
            originals = [o for o in all_postings if o["ExternalReference"] == base and o["Amount"] == p["Amount"]]
            flags.append({
                "posting": p,
                "finding": (f"Repost credit of {fmt(Decimal(p['Amount']))} with reference {ext}; original "
                            f"{base} also credited ({len(originals)} posting(s)); no reversal found in this vault."),
            })
    return epochs, flags


def _clean(text: str | None) -> str:
    return escape((text or "").replace("\ufffd", "|"))


def render(evidence_path: Path, out_dir: Path, correlation_id: str) -> Path:
    raw = evidence_path.read_bytes()
    evidence_sha = hashlib.sha256(raw).hexdigest()
    ev = json.loads(raw)
    meta = ev["extract"]
    has_fffd = any("\ufffd" in (p["Narrative"] or "") for a in ev["accounts"] for p in a["postings"])
    st = styles()

    def P(text, style="cell"):
        return Paragraph(text, st[style])

    generated = datetime.now(timezone.utc)
    doc_ref = f"KN-STMT-SBZA-{generated:%Y%m%d}-{correlation_id[:8].upper()}"
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = out_dir / f"KoreNet_Ledger_Statement_SBZAZAJJ_{generated:%Y%m%d_%H%M%S}.pdf"

    def on_page(canvas, doc):
        canvas.saveState()
        w, _ = landscape(A4)
        cut = DISCLAIMER.rfind(" ", 0, 150)
        canvas.setFont("Helvetica-Bold", 7)
        canvas.setFillColor(colors.HexColor("#7A1F1F"))
        canvas.drawString(12 * mm, 8 * mm, DISCLAIMER[:cut])
        canvas.drawString(12 * mm, 4.5 * mm, DISCLAIMER[cut + 1:])
        canvas.setFillColor(colors.HexColor("#555555"))
        canvas.setFont("Helvetica", 7)
        canvas.drawRightString(w - 12 * mm, 8 * mm, f"{doc_ref}  |  page {doc.page}")
        canvas.drawRightString(w - 12 * mm, 4.5 * mm, f"evidence sha256 {evidence_sha[:24]}...")
        canvas.restoreState()

    story = [
        P("KoreNet Ledger Statement — Standard Bank (SBZAZAJJ) Accounts", "title"),
        P(f"Issued by KoreNet (Kore Collective Pty Ltd) from its own posting ledger  |  Ref {doc_ref}  |  "
          f"Generated {generated:%d %B %Y %H:%M} UTC  |  Data extracted {meta['extracted_at_utc'][:19]}Z  |  "
          f"correlationId {correlation_id}", "sub"),
        Spacer(1, 4),
    ]
    banner = Table([[P(f"<b>IMPORTANT:</b> {DISCLAIMER} This is not a bank statement.", "banner")]],
                   colWidths=[265 * mm])
    banner.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#7A1F1F")),
                                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FBEDED")),
                                ("LEFTPADDING", (0, 0), (-1, -1), 6)]))
    story.append(banner)
    story.append(P("Scope and Method", "h"))
    story.append(P(
        f"Source: {meta['source_database']} via {meta['access_path']}. Tables: posting_core.vault_postings, "
        "posting_core.vault_balance_snapshots, crm.crm_accounts, fabric.nostro_accounts. Balances are per epoch; "
        "the posting ledger does not carry balances forward between epochs. Each epoch is VALIDATED only if every "
        "BalanceBefore equals the prior balance (starting from 0), every BalanceAfter equals BalanceBefore ± Amount, "
        "Σcredits − Σdebits equals the closing balance, and the stored snapshot matches the closing balance and last "
        "posting — recomputed here with exact Decimal arithmetic. Narrative text is shown as recorded"
        + (", except the unreadable character U+FFFD, shown as '|'" if has_fffd else "")
        + ". Posting amounts are not verified against any Standard Bank "
        f"statement. Evidence: {evidence_path.name} (sha256 {evidence_sha}).", "body"))

    for idx, account in enumerate(ev["accounts"]):
        epochs, flags = analyse(account)
        if idx:
            story.append(PageBreak())
        story.append(P(f"Account {escape(account['account_number'])}", "h"))

        info = [[P("<b>Field</b>"), P("<b>Value</b>"), P("<b>Source</b>")],
                [P("Ledger vault"), P(escape(account["vault_id"])), P("posting_core.vault_postings")]]
        for c in account["crm_accounts"]:
            info.append([P("CRM account"), P(escape(f"{c['account_type']} {c['currency']} · BIC {c['bic']} · "
                                                    f"{c['status']} · created {str(c['created_at'])[:10]}")),
                         P("crm.crm_accounts")])
        for r in account["register"]:
            info.append([P("Register entry"), P(escape(
                f"{r['nostro_account_id']} · {r['bank_name']} · role {r['account_role']} · vault {r['vault_id']} · "
                f"listed balance {r['currency']} {fmt(Decimal(r['current_balance']))} · signers "
                f"'{r['authorized_signers']}' · updated {str(r['updated_at'])[:10]}")),
                P("fabric.nostro_accounts")])
        if not account["crm_accounts"] and not account["register"]:
            info.append([P("Account records"), P("No matching CRM or register entry"), P("-")])
        story.append(grid(info, [35 * mm, 190 * mm, 40 * mm]))
        story.append(Spacer(1, 4))

        summ = [[P("<b>Epoch</b>"), P("<b>Postings</b>"), P("<b>Opening</b>"), P("<b>Σ Credits</b>"),
                 P("<b>Σ Debits</b>"), P("<b>Closing</b>"), P("<b>Status</b>")]]
        for ep in epochs.values():
            ccy = ep.postings[0]["Currency"]
            status = ("<b>VALIDATED</b>" if not ep.reasons else
                      "<font color='#7A1F1F'><b>FAILED</b></font>: " + escape("; ".join(ep.reasons)))
            closing = f"{ccy} {fmt(ep.closing)}" if not ep.reasons else "Cannot be determined"
            summ.append([P(ep.epoch), P(str(len(ep.postings))), P(f"{ccy} 0.00"), P(fmt(ep.credits)),
                         P(fmt(ep.debits)), P(closing), P(status)])
        story.append(grid(summ, [22 * mm, 18 * mm, 28 * mm, 40 * mm, 40 * mm, 45 * mm, 72 * mm],
                          right_cols=(1, 2, 3, 4, 5)))

        for ep in epochs.values():
            story.append(P(f"Transactions — {ep.epoch}", "h"))
            rows = [[P("<b>Posted (UTC)</b>"), P("<b>Posting / external ref</b>"), P("<b>Debit</b>"),
                     P("<b>Credit</b>"), P("<b>Balance</b>"), P("<b>Narrative</b>"), P("<b>Posted by</b>")]]
            for p in ep.postings:
                amount = fmt(Decimal(p["Amount"]))
                cpty = f"<br/>cpty {escape(p['CounterpartyVaultId'])}" if p["CounterpartyVaultId"] else ""
                rows.append([
                    P(p["PostedAtUtc"][:19].replace("T", " ")),
                    P(f"{p['PostingId']}<br/>{_clean(p['ExternalReference'])}{cpty}"),
                    P(amount if p["Type"] == "DEBIT" else ""),
                    P(amount if p["Type"] == "CREDIT" else ""),
                    P(fmt(Decimal(p["BalanceAfter"]))),
                    P(_clean(p["Narrative"])),
                    P(escape(p["PostedBy"])),
                ])
            story.append(grid(rows, [22 * mm, 52 * mm, 27 * mm, 27 * mm, 29 * mm, 80 * mm, 28 * mm],
                              right_cols=(2, 3, 4)))

        story.append(P("Items for Review", "h"))
        if flags:
            frows = [[P("<b>Posting</b>"), P("<b>Posted (UTC)</b>"), P("<b>Finding</b>")]]
            for f in flags:
                frows.append([P(f["posting"]["PostingId"]), P(f["posting"]["PostedAtUtc"][:19]),
                              P(escape(f["finding"]))])
            story.append(grid(frows, [50 * mm, 32 * mm, 183 * mm], header_bg="#7A1F1F"))
            story.append(P(
                "Rule: a CREDIT whose external reference ends in '-REPOST' and which no reversal posting names "
                "is flagged. This is a pattern, not proof of duplication (confidence: Moderate) — confirm against "
                "the originating payment record before relying on the balance.", "body"))
        else:
            story.append(P("No unreversed repost credits found.", "body"))

    doc = SimpleDocTemplate(str(pdf_path), pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=10 * mm, bottomMargin=14 * mm,
                            title="KoreNet Ledger Statement - SBZAZAJJ",
                            author="KoreNet (Kore Collective Pty Ltd)",
                            subject="Internal ledger record - not a bank statement")
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    log("INFO", "ledger statement generated", correlation_id, pdf=str(pdf_path), evidenceSha256=evidence_sha)
    return pdf_path


def main() -> int:
    import logging
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--tenant", required=True)
    f.add_argument("--vault", action="append", required=True)
    f.add_argument("--evidence-out", required=True, type=Path)
    r = sub.add_parser("render")
    r.add_argument("--evidence", required=True, type=Path)
    r.add_argument("--out", required=True, type=Path)
    ap.add_argument("--correlation-id", default=str(uuid.uuid4()))
    args = ap.parse_args()
    try:
        if args.cmd == "fetch":
            print(fetch(args.tenant, args.vault, args.evidence_out, args.correlation_id))
        else:
            print(render(args.evidence, args.out, args.correlation_id))
    except Exception as exc:  # noqa: BLE001 - top-level boundary: log, route, fail closed
        log("HIGH", f"ledger statement {args.cmd} failed: {exc}", args.correlation_id,
            topic="korenet-settlement-errors", errorType=type(exc).__name__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
