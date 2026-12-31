#!/usr/bin/env python3
"""Unified ledger extract for Standard Bank (SBZAZAJJ) treasury vaults.

Renders a KoreNet-issued PDF from a read-only evidence export of
posting_core (KoreNetProd). This is an internal ledger record: it carries no
bank letterhead, stamp or signature and is not a bank account confirmation.

Every balance is re-validated here with exact Decimal arithmetic before it is
reported; anything that fails validation is reported as "cannot be determined".

Usage:
    python Scripts/reports/generate_sbza_unified_ledger_extract.py \
        --evidence reports/sbza_unified_ledger_extract/evidence_20261223.json \
        --out reports/sbza_unified_ledger_extract
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
import uuid
from collections import OrderedDict, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

SOURCE = "generate-sbza-unified-ledger-extract"
MAGNITUDE_REVIEW_THRESHOLD = Decimal("1000000000000")  # 1 trillion currency units
DISCLAIMER = (
    "KoreNet internal ledger record. NOT issued, confirmed or endorsed by The Standard Bank "
    "of South Africa Limited. Balances are KoreNet posting-ledger values and have not been "
    "verified against Standard Bank statements."
)


def log(severity: str, message: str, correlation_id: str, source: str = SOURCE, **context) -> None:
    logging.getLogger(source).info(
        json.dumps(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "severity": severity,
                "source": source,
                "correlationId": correlation_id,
                "message": message,
                "context": context,
            }
        )
    )


@dataclass
class CurrencyLeg:
    currency: str
    postings: int
    credits: Decimal
    debits: Decimal
    last_after: Decimal
    last_posting: str
    last_posted: str


@dataclass
class VaultEpoch:
    vault_id: str
    epoch: str
    ccys: int
    chain_breaks: int
    opening_before: Decimal
    snap_ledger: Decimal | None
    snap_ccy: str | None
    snap_last: str | None
    snap_at: str | None
    balance_hash: str
    legs: list[CurrencyLeg] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)

    @property
    def validated(self) -> bool:
        return not self.reasons

    @property
    def postings(self) -> int:
        return sum(leg.postings for leg in self.legs)


def d(value: str | None) -> Decimal | None:
    return None if value is None else Decimal(value)


def fmt(value: Decimal | None) -> str:
    if value is None:
        return "-"
    return f"{value.quantize(Decimal('0.01')):,.2f}"


def short_vault(vault_id: str) -> str:
    return vault_id.replace("SBZAZAJJ-TENANT-ACC-", "ACC-")


def load_vault_epochs(rows: list[dict]) -> "OrderedDict[tuple[str, str], VaultEpoch]":
    groups: "OrderedDict[tuple[str, str], VaultEpoch]" = OrderedDict()
    for r in rows:
        key = (r["VaultId"], r["EpochId"])
        if key not in groups:
            groups[key] = VaultEpoch(
                vault_id=r["VaultId"],
                epoch=r["EpochId"],
                ccys=int(r["ccys"]),
                chain_breaks=int(r["chain_breaks"]),
                opening_before=Decimal(r["opening_before"]),
                snap_ledger=d(r.get("snap_ledger")),
                snap_ccy=r.get("snap_ccy"),
                snap_last=r.get("snap_last"),
                snap_at=r.get("snap_at"),
                balance_hash=r.get("BalanceHash") or "",
            )
        groups[key].legs.append(
            CurrencyLeg(
                currency=r["Currency"],
                postings=int(r["postings"]),
                credits=Decimal(r["credits"]),
                debits=Decimal(r["debits"]),
                last_after=Decimal(r["last_after"]),
                last_posting=r["last_posting"],
                last_posted=r["last_posted"],
            )
        )
    for ve in groups.values():
        validate(ve)
    return groups


def validate(ve: VaultEpoch) -> None:
    """A balance is validated only if every independent check agrees."""
    if len(ve.legs) != ve.ccys:
        ve.reasons.append("currency-leg count mismatch in evidence")
    if ve.ccys > 1:
        ve.reasons.append(
            f"{ve.ccys} currencies share one running balance and one snapshot "
            f"(snapshot currency {ve.snap_ccy})"
        )
    if ve.chain_breaks:
        ve.reasons.append(f"{ve.chain_breaks} running-balance chain break(s)")
    if ve.opening_before != 0:
        ve.reasons.append(
            f"opening BalanceBefore {fmt(ve.opening_before)} has no supporting posting"
        )
    if ve.snap_ledger is None:
        ve.reasons.append("no balance snapshot")
    if ve.ccys == 1 and ve.legs:
        leg = ve.legs[0]
        net = leg.credits - leg.debits
        if net != leg.last_after:
            ve.reasons.append(
                f"credits - debits ({fmt(net)}) != last BalanceAfter ({fmt(leg.last_after)})"
            )
        if ve.snap_ledger is not None and ve.snap_ledger != leg.last_after:
            ve.reasons.append(
                f"snapshot ({fmt(ve.snap_ledger)}) != last BalanceAfter ({fmt(leg.last_after)})"
            )
        if ve.snap_ccy and ve.snap_ccy != leg.currency:
            ve.reasons.append(f"snapshot currency {ve.snap_ccy} != posting currency {leg.currency}")
        if ve.snap_last and ve.snap_last != leg.last_posting:
            ve.reasons.append("snapshot LastPostingId does not match last posting")


def styles():
    s = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=s["Title"], fontSize=15, spaceAfter=4),
        "sub": ParagraphStyle("s", parent=s["Normal"], fontSize=9, textColor=colors.HexColor("#444444")),
        "h": ParagraphStyle("h", parent=s["Heading2"], fontSize=11, spaceBefore=8, spaceAfter=4,
                            textColor=colors.HexColor("#0B3D5C")),
        "body": ParagraphStyle("b", parent=s["Normal"], fontSize=8.5, leading=11),
        "cell": ParagraphStyle("c", parent=s["Normal"], fontSize=7, leading=8.5),
        "banner": ParagraphStyle("bn", parent=s["Normal"], fontSize=9, leading=12,
                                 textColor=colors.HexColor("#7A1F1F")),
    }


def grid(data, widths, header_bg="#0B3D5C", right_cols=()):
    t = LongTable(data, colWidths=widths, repeatRows=1)
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_bg)),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#B0B7BF")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F6F9")]),
    ]
    for c in right_cols:
        cmds.append(("ALIGN", (c, 1), (c, -1), "RIGHT"))
    t.setStyle(TableStyle(cmds))
    return t


def build(evidence_path: Path, out_dir: Path, correlation_id: str) -> Path:
    raw = evidence_path.read_bytes()
    evidence_sha = hashlib.sha256(raw).hexdigest()
    ev = json.loads(raw)
    meta = ev["extract"]
    current_epoch = meta["current_epoch"]
    groups = load_vault_epochs(ev["rows"])
    st = styles()
    P = lambda text, style="cell": Paragraph(text, st[style])  # noqa: E731

    vaults = list(OrderedDict.fromkeys(ve.vault_id for ve in groups.values()))
    current = {v: groups.get((v, current_epoch)) for v in vaults}
    validated_current = [ve for ve in current.values() if ve and ve.validated]
    failed = [ve for ve in groups.values() if not ve.validated]

    totals: dict[str, Decimal] = defaultdict(Decimal)
    for ve in validated_current:
        totals[ve.legs[0].currency] += ve.legs[0].last_after

    generated = datetime.now(timezone.utc)
    doc_ref = f"KN-LEDGER-SBZA-{generated:%Y%m%d}-{correlation_id[:8].upper()}"
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = out_dir / f"KoreNet_Unified_Ledger_Extract_SBZAZAJJ_{generated:%Y%m%d_%H%M%S}.pdf"

    def on_page(canvas, doc):
        canvas.saveState()
        w, h = landscape(A4)
        canvas.setFont("Helvetica-Bold", 7)
        canvas.setFillColor(colors.HexColor("#7A1F1F"))
        cut = DISCLAIMER.rfind(" ", 0, 150)
        canvas.drawString(12 * mm, 8 * mm, DISCLAIMER[:cut])
        canvas.drawString(12 * mm, 4.5 * mm, DISCLAIMER[cut + 1:])
        canvas.setFillColor(colors.HexColor("#555555"))
        canvas.setFont("Helvetica", 7)
        canvas.drawRightString(w - 12 * mm, 8 * mm, f"{doc_ref}  |  page {doc.page}")
        canvas.drawRightString(w - 12 * mm, 4.5 * mm, f"evidence sha256 {evidence_sha[:24]}...")
        canvas.restoreState()

    story = []
    story.append(P("KoreNet Unified Ledger Extract — Standard Bank (SBZAZAJJ) Treasury Vaults", "title"))
    story.append(P(
        f"Issued by KoreNet (Kore Collective Pty Ltd) from its own posting ledger  |  Ref {doc_ref}  |  "
        f"Generated {generated:%d %B %Y %H:%M} UTC  |  Data extracted {meta['extracted_at_utc']}  |  "
        f"correlationId {correlation_id}", "sub"))
    story.append(Spacer(1, 4))
    banner = Table([[P(f"<b>IMPORTANT:</b> {DISCLAIMER} For an account confirmation, request an "
                       "official bank confirmation letter directly from Standard Bank.", "banner")]],
                   colWidths=[265 * mm])
    banner.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#7A1F1F")),
                                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FBEDED")),
                                ("LEFTPADDING", (0, 0), (-1, -1), 6)]))
    story.append(banner)

    # 1. Scope
    story.append(P("1. Scope and Data Examined", "h"))
    total_postings = sum(ve.postings for ve in groups.values())
    story.append(P(
        f"Scope rule: {meta['scope_rule']}. Source: {meta['source_database']} via {meta['access_path']}. "
        f"Tables: {', '.join(meta['source_tables'])}. Examined {total_postings} postings across "
        f"{len(vaults)} vaults and {len(groups)} vault/epoch balances (epochs "
        f"{', '.join(sorted({ve.epoch for ve in groups.values()}))}). Current epoch: {current_epoch}. "
        "Balances are per epoch; the posting ledger does not carry balances forward between epochs.", "body"))

    # 2. Limitations
    story.append(P("2. Data Limitations and Quality Issues", "h"))
    lim = [
        "No Standard Bank statement, MT940/MT950 or camt.053 evidence was examined; ledger balances are unverified against the bank.",
        f"{len(failed)} vault/epoch balance(s) fail ledger validation and are reported as 'cannot be determined' (Section 5).",
        "Register table fabric.nostro_accounts contains duplicate rows for the same account number and register balances "
        "that conflict with the posting ledger (Appendix B). Register balances are therefore not used.",
        "Several snapshots have an empty BalanceHash, so their integrity hash cannot be checked.",
    ]
    for item in lim:
        story.append(P(f"• {item}", "body"))

    # 3. Verified findings: current-epoch positions
    story.append(P(f"3. Verified Findings — Ledger Positions, Current Epoch {current_epoch}", "h"))
    rows = [[P("<b>Vault</b>"), P("<b>Ccy</b>"), P("<b>Ledger balance</b>"), P("<b>Postings</b>"),
             P("<b>Last posting</b>"), P("<b>Status</b>"), P("<b>Source record</b>")]]
    for v in vaults:
        ve = current[v]
        if ve is None:
            prior = [g for (vid, _), g in groups.items() if vid == v]
            last = prior[-1]
            rows.append([P(short_vault(v)), P(last.legs[0].currency), P("-"), P("0"), P("-"),
                         P(f"No {current_epoch} postings. Last epoch {last.epoch} closed at "
                           f"{fmt(last.legs[0].last_after)} ({'validated' if last.validated else 'NOT validated'})"),
                         P(f"vault_balance_snapshots {last.epoch}")])
            continue
        if ve.validated:
            leg = ve.legs[0]
            rows.append([P(short_vault(v)), P(leg.currency), P(fmt(leg.last_after)), P(str(ve.postings)),
                         P(f"{leg.last_posting}<br/>{leg.last_posted[:19]}Z"), P("<b>VALIDATED</b>"),
                         P(f"snapshot {ve.snap_at[:19]}Z<br/>hash {ve.balance_hash[:16] or '(empty)'}")])
        else:
            rows.append([P(short_vault(v)), P("/".join(l.currency for l in ve.legs)),
                         P("<b>Cannot be determined</b>"), P(str(ve.postings)), P(ve.legs[-1].last_posting),
                         P("<font color='#7A1F1F'><b>FAILED VALIDATION</b></font><br/>" + "; ".join(ve.reasons)),
                         P(f"snapshot {(ve.snap_at or '-')[:19]}")])
    story.append(grid(rows, [62 * mm, 14 * mm, 36 * mm, 15 * mm, 46 * mm, 52 * mm, 40 * mm], right_cols=(2, 3)))

    # 4. Calculated results
    story.append(P("4. Calculated Results", "h"))
    trows = [[P("<b>Currency</b>"), P("<b>Validated vaults</b>"), P("<b>Total validated ledger balance</b>")]]
    for ccy in sorted(totals):
        n = sum(1 for ve in validated_current if ve.legs[0].currency == ccy)
        trows.append([P(ccy), P(str(n)), P(fmt(totals[ccy]))])
    story.append(grid(trows, [30 * mm, 35 * mm, 60 * mm], right_cols=(1, 2)))
    story.append(P(
        "Formula: total = Σ last BalanceAfter of each VALIDATED current-epoch vault, per currency. "
        "Vaults that failed validation are excluded, not estimated. Currencies are never summed together.", "body"))

    # 5. Anomalies
    story.append(P("5. Patterns and Anomalies", "h"))
    arows = [[P("<b>Vault</b>"), P("<b>Epoch</b>"), P("<b>Recorded snapshot</b>"), P("<b>Validation failure(s)</b>")]]
    for ve in failed:
        arows.append([P(short_vault(ve.vault_id)), P(ve.epoch),
                      P(f"{ve.snap_ccy} {fmt(ve.snap_ledger)}"), P("; ".join(ve.reasons))])
    story.append(grid(arows, [62 * mm, 20 * mm, 55 * mm, 128 * mm], header_bg="#7A1F1F", right_cols=(2,)))
    big = [ve for ve in groups.values() if any(abs(l.last_after) >= MAGNITUDE_REVIEW_THRESHOLD for l in ve.legs)
           or (ve.snap_ledger is not None and abs(ve.snap_ledger) >= MAGNITUDE_REVIEW_THRESHOLD)]
    story.append(P(
        f"Magnitude rule: any balance ≥ {fmt(MAGNITUDE_REVIEW_THRESHOLD)} currency units is flagged for human review. "
        f"Flagged: {', '.join(f'{short_vault(v.vault_id)} ({v.epoch})' for v in big) or 'none'}.", "body"))

    # 6-7. Inferences / unknowns
    story.append(P("6. Inferences (clearly labelled)", "h"))
    story.append(P(
        "• Inference (Low confidence): register-vs-ledger mismatches in Appendix B indicate the register is not "
        "kept in step with posting_core. The records do not establish the cause.", "body"))
    story.append(P("7. Unknowns and Additional Data Required", "h"))
    for item in [
        "Standard Bank statements (MT940/camt.053) for each account to verify ledger balances against the bank.",
        "Root cause and correcting postings for each vault in Section 5.",
        "Whether the account identifiers embedded in vault IDs correspond to accounts held at Standard Bank.",
    ]:
        story.append(P(f"• {item}", "body"))

    # 8. Methodology
    story.append(P("8. Methodology and Calculations", "h"))
    for item in [
        "A vault/epoch balance is VALIDATED only if: (a) single currency; (b) first posting opens from 0; "
        "(c) zero chain breaks (each BalanceBefore equals the prior BalanceAfter, ordered by PostedAtUtc, Id); "
        "(d) Σcredits − Σdebits = last BalanceAfter; (e) snapshot LedgerBalance, currency and LastPostingId "
        "equal the last posting.",
        "Checks (a)-(c) were computed in SQL; checks (d)-(e) were recomputed by this generator with exact Decimal "
        "arithmetic from the evidence file.",
        f"Evidence file: {evidence_path.name} (sha256 {evidence_sha}).",
    ]:
        story.append(P(f"• {item}", "body"))

    # 9. Conclusion
    story.append(P("9. Concise Conclusion", "h"))
    story.append(P(
        f"{len(validated_current)} of {len(vaults)} Standard Bank–tagged vaults have a validated {current_epoch} "
        f"ledger balance (Section 3). {len(failed)} vault/epoch balance(s) cannot be determined from the "
        "available data. No balance in this extract has been verified against Standard Bank. This document is "
        "not an account confirmation.", "body"))

    # Appendix A: all epochs
    story.append(PageBreak())
    story.append(P("Appendix A — All Vault/Epoch Balances (posting_core)", "h"))
    xrows = [[P("<b>Vault</b>"), P("<b>Epoch</b>"), P("<b>Ccy</b>"), P("<b>Postings</b>"), P("<b>Σ Credits</b>"),
              P("<b>Σ Debits</b>"), P("<b>Last BalanceAfter</b>"), P("<b>Snapshot</b>"), P("<b>Status</b>")]]
    for ve in groups.values():
        for leg in ve.legs:
            xrows.append([P(short_vault(ve.vault_id)), P(ve.epoch), P(leg.currency), P(str(leg.postings)),
                          P(fmt(leg.credits)), P(fmt(leg.debits)), P(fmt(leg.last_after)),
                          P(f"{ve.snap_ccy} {fmt(ve.snap_ledger)}"),
                          P("VALIDATED" if ve.validated else "<font color='#7A1F1F'>FAILED</font>")])
    story.append(grid(xrows, [56 * mm, 18 * mm, 11 * mm, 16 * mm, 36 * mm, 36 * mm, 34 * mm, 38 * mm, 20 * mm],
                      right_cols=(3, 4, 5, 6, 7)))

    # Appendix B: register
    story.append(P("Appendix B — Register Reconciliation (fabric.nostro_accounts)", "h"))
    story.append(P(f"Source: {ev['register']['source']}. {ev['register']['note']}", "body"))
    brows = [[P("<b>Account</b>"), P("<b>Register rows</b>"), P("<b>Register balance (per row)</b>"),
              P(f"<b>Ledger {current_epoch}</b>"), P("<b>Finding</b>")]]
    for acct in ev["register"]["accounts"]:
        reg_bal = Decimal(acct["current_balance_each"])
        ve = current.get(f"SBZAZAJJ-TENANT-ACC-{acct['account_number']}")
        findings = []
        if acct["rows"] > 1:
            findings.append(f"duplicate: {acct['rows']} register rows for one account")
        if ve is None:
            ledger = "no matching vault"
        elif not ve.validated:
            ledger = "cannot be determined"
        else:
            ledger = fmt(ve.legs[0].last_after)
            if ve.legs[0].last_after != reg_bal:
                findings.append("CONFLICT: register ≠ ledger")
        brows.append([P(acct["account_number"]), P(str(acct["rows"])), P(f"{acct['currency']} {fmt(reg_bal)}"),
                      P(ledger), P("; ".join(findings) or "no posting-ledger vault to compare")])
    story.append(grid(brows, [45 * mm, 22 * mm, 50 * mm, 45 * mm, 100 * mm], right_cols=(1, 2, 3)))
    story.append(P(
        "Matching rule: a register account is matched to vault 'SBZAZAJJ-TENANT-ACC-&lt;account&gt;' by exact "
        "account number. Unmatched accounts have no posting-ledger evidence.", "body"))

    doc = SimpleDocTemplate(str(pdf_path), pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=10 * mm, bottomMargin=14 * mm,
                            title="KoreNet Unified Ledger Extract - SBZAZAJJ",
                            author="KoreNet (Kore Collective Pty Ltd)",
                            subject="Internal ledger record - not a bank confirmation")
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    log("INFO", "ledger extract generated", correlation_id, pdf=str(pdf_path),
        validated=len(validated_current), vaults=len(vaults), failed=len(failed), evidenceSha256=evidence_sha)
    return pdf_path


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--evidence", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--correlation-id", default=str(uuid.uuid4()))
    args = ap.parse_args()
    try:
        path = build(args.evidence, args.out, args.correlation_id)
    except (OSError, ValueError, KeyError, ArithmeticError) as exc:
        log("HIGH", f"ledger extract generation failed: {exc}", args.correlation_id,
            topic="korenet-settlement-errors", errorType=type(exc).__name__)
        return 1
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
