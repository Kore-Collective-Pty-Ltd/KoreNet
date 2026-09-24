#!/usr/bin/env python3
"""Render the two FNB unified views (account position + R25m transaction) as branded PDFs.

Branding reuses the locked Payslip_Template.docx letterhead so output matches the
existing Kore Collective document set. All figures come from source_data.json, which
records the live queries that produced them.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_CENTER  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from korenet_infrastructure.sovereign.payroll_letterhead_pdf import (  # noqa: E402
    extract_letterhead_images,
)

BRAND_BLUE = colors.HexColor("#1a56a0")
SLATE = colors.HexColor("#2d3748")
WARN_RED = colors.HexColor("#b03030")

_STYLES = getSampleStyleSheet()
TITLE = ParagraphStyle("KC_TITLE", parent=_STYLES["Heading1"], alignment=TA_CENTER,
                       fontSize=13, textColor=BRAND_BLUE, spaceAfter=2)
SUB = ParagraphStyle("KC_SUB", parent=_STYLES["Normal"], alignment=TA_CENTER,
                     fontSize=8, textColor=colors.grey)
H2 = ParagraphStyle("KC_H2", parent=_STYLES["Heading2"], fontSize=10,
                    textColor=BRAND_BLUE, spaceBefore=8, spaceAfter=4)
BODY = ParagraphStyle("KC_BODY", parent=_STYLES["Normal"], fontSize=8, leading=11)
CELL = ParagraphStyle("KC_CELL", parent=_STYLES["Normal"], fontSize=7.5, leading=9.5)
BANNER = ParagraphStyle("KC_BANNER", parent=_STYLES["Normal"], fontSize=10,
                        alignment=TA_CENTER, textColor=colors.white, leading=14)


def _money(value: str) -> str:
    """Group a decimal string with thin separators for readability."""
    whole, _, frac = str(value).partition(".")
    return f"{int(whole):,}.{(frac or '00')[:2]}"


def _table(header: List[str], rows: List[List[str]], widths: List[float],
           header_color: colors.Color = SLATE) -> Table:
    data = [[Paragraph(f"<b>{h}</b>", CELL) for h in header]]
    data += [[Paragraph(str(c), CELL) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), header_color),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b8c2cc")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f5f8")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def _status_banner(text: str, color: colors.Color) -> Table:
    t = Table([[Paragraph(f"<b>{text}</b>", BANNER)]], colWidths=[182 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), color),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def _header(title: str, report_id: str, generated: str) -> List[Any]:
    images = extract_letterhead_images()
    story: List[Any] = []
    if images:
        try:
            story.append(Image(str(images[0]), width=180 * mm, height=26 * mm))
        except Exception:
            story.append(Spacer(1, 2))
    story += [
        Paragraph("KORE COLLECTIVE (PTY) LTD", TITLE),
        Paragraph("Reg: 2020/118214/07 &nbsp;|&nbsp; Internal position and status view", SUB),
        Spacer(1, 6),
        Paragraph(title, TITLE),
        Paragraph(f"Report {report_id} &nbsp;|&nbsp; Generated {generated} &nbsp;|&nbsp; CONFIDENTIAL", SUB),
        Spacer(1, 8),
    ]
    return story


def _notes(items: List[str]) -> List[Any]:
    story: List[Any] = [Paragraph("Interpretation and limitations", H2)]
    story += [Paragraph(f"&bull;&nbsp; {n}", BODY) for n in items]
    return story


def build_account_view(data: Dict[str, Any], out: Path, report_id: str, generated: str) -> Path:
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm,
                            topMargin=12 * mm, bottomMargin=14 * mm,
                            title="Kore Collective FNB Unified Account View")
    story = _header("FNB Unified Account View", report_id, generated)

    kore = [a for a in data["fnbAccounts"] if a["koreCollective"]]
    other = [a for a in data["fnbAccounts"] if not a["koreCollective"]]

    story.append(_status_banner(
        "KORE COLLECTIVE FNB ACCOUNTS: NOT YET ONBOARDED — ZERO CLEARED BALANCE", WARN_RED))
    story.append(Spacer(1, 8))

    widths = [34 * mm, 38 * mm, 36 * mm, 10 * mm, 26 * mm, 38 * mm]
    story.append(Paragraph("A. Kore Collective accounts at FNB", H2))
    story.append(_table(
        ["Account", "Bank", "Type", "Ccy", "Balance", "Status"],
        [[a["accountNumber"], a["bankName"], a["accountType"], a["currency"],
          _money(a["balance"]), a["status"]] for a in kore], widths))

    story.append(Paragraph(
        "B. Other FNB accounts on file (different beneficiary — not Kore Collective)", H2))
    story.append(_table(
        ["Account", "Bank", "Type", "Ccy", "Balance", "Status"],
        [[a["accountNumber"], a["bankName"], a["accountType"], a["currency"],
          _money(a["balance"]), a["status"]] for a in other], widths))

    # Vault rows carry a 16-char truncated twin; group by name so nothing is double-counted.
    grouped: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
    for v in data["fnbVaults"]:
        g = grouped.setdefault(v["name"], {"balance": v["balance"], "currency": v["currency"],
                                           "status": v["status"], "ids": []})
        g["ids"].append(v["vaultId"])

    story.append(Paragraph("C. FNB vault registry (de-duplicated)", H2))
    story.append(_table(
        ["Vault", "Ccy", "Balance (internal ledger)", "Status", "Row IDs"],
        [[name, g["currency"], _money(g["balance"]), g["status"], "<br/>".join(g["ids"])]
         for name, g in grouped.items()],
        [40 * mm, 12 * mm, 34 * mm, 18 * mm, 78 * mm]))
    story.append(Spacer(1, 4))
    story.append(Paragraph(
        f"<b>{len(data['fnbVaults'])} vault rows resolve to {len(grouped)} logical vaults.</b> "
        "The balance column is an internal ledger figure and is NOT additive with bank balances.",
        BODY))

    story.append(Spacer(1, 6))
    story.extend(_notes(data["interpretationAccount"] + data["interpretationShared"]))
    doc.build(story)
    return out


def build_transaction_view(data: Dict[str, Any], out: Path, report_id: str, generated: str) -> Path:
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm,
                            topMargin=12 * mm, bottomMargin=14 * mm,
                            title="FNB R25m Unified Transaction View")
    t, g, rc = data["transfer"], data["governance"], data["rootCause"]
    story = _header("FNB R25 000 000 Transfer — Unified Transaction View", report_id, generated)

    story.append(_status_banner("OUTCOME: FAILED — NO FUNDS MOVED", WARN_RED))
    story.append(Spacer(1, 8))

    story.append(Paragraph("A. Instruction", H2))
    story.append(_table(["Field", "Value"], [
        ["Runbook", t["runbookId"]],
        ["Correlation ID", t["correlationId"]],
        ["Amount", f"{t['currency']} {_money(t['amount'])}"],
        ["Route", t["transferType"]],
        ["Source vault", t["fromVaultId"]],
        ["Treasury account (leg 1)", t["treasuryAccountId"]],
        ["Corporate account (leg 2)", t["toRecipientCode"]],
        ["Reference", t["reference"]],
    ], [52 * mm, 130 * mm]))

    story.append(Paragraph("B. Governance chain", H2))
    story.append(_table(["Control", "Result"], [
        ["Sovereign authority", f"{g['authorityId']} ({g['authorityRole']})"],
        ["Envelope algorithm", g["algorithm"]],
        ["Parameters SHA-256", g["parametersSha256"]],
        ["Nonce SHA-256", g["nonceSha256"]],
        ["PNR go-live state", g["pnrState"]],
        ["Kill switch armed", str(g["killSwitchArmed"])],
        ["Authorized at", g["authorizedAtUtc"]],
    ], [52 * mm, 130 * mm]))

    story.append(Paragraph("C. Ledger record", H2))
    story.append(_table(["Field", "Value"], [
        ["Transfer ID", t["transferId"]],
        ["Status", t["status"]],
        ["Movement status", t["movementStatus"]],
        ["Attempts", str(t["attemptCount"])],
        ["Completed at", "null — never completed"],
        ["Failed at", t["failedAtUtc"]],
        ["Last error", t["lastError"]],
    ], [52 * mm, 130 * mm]))

    story.append(Paragraph("D. Root cause", H2))
    story.append(_table(["Layer", "Finding"], [
        ["Primary", rc["primary"]],
        ["Secondary", rc["secondary"]],
        ["Observed HTTP status", str(rc["httpStatusObserved"])],
    ], [32 * mm, 150 * mm]))

    story.append(Paragraph("E. Transport provisioning (Key Vault)", H2))
    story.append(_table(["Secret", "State"],
                        [[s["name"], s["state"]] for s in rc["keyVaultSecrets"]],
                        [90 * mm, 92 * mm]))
    story.append(Spacer(1, 4))
    story.append(Paragraph(f"<b>Remediation shipped:</b> {rc['remediationShipped']}", BODY))
    story.append(Paragraph(
        "<b>Remaining blocker:</b> FNB must issue the client transport certificate, or allowlist "
        "the KoreNet AP number. Both are bank-side actions; the transfer cannot succeed until then.",
        BODY))

    story.append(Spacer(1, 6))
    story.extend(_notes(data["interpretationTransaction"] + data["interpretationShared"]))
    doc.build(story)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path,
                    default=REPO / "deliverables/fnb-unified-view/2026-09-03/source_data.json")
    ap.add_argument("--out", type=Path,
                    default=REPO / "deliverables/fnb-unified-view/2026-09-03")
    args = ap.parse_args()

    data = json.loads(args.data.read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    generated = now.strftime("%Y-%m-%d %H:%M:%SZ")
    report_id = f"FNB-UAV-{now.strftime('%Y%m%dT%H%M%SZ')}"

    produced = [
        build_account_view(data, args.out / "01_Kore_Collective_FNB_Unified_Account_View.pdf",
                           report_id, generated),
        build_transaction_view(data, args.out / "02_FNB_R25M_Unified_Transaction_View.pdf",
                               report_id, generated),
    ]

    files = []
    for p in produced:
        b = p.read_bytes()
        files.append({"name": p.name, "bytes": len(b),
                      "sha256": hashlib.sha256(b).hexdigest()})
        print(f"  {p.name}  {len(b):,} bytes")

    manifest = {
        "reportId": report_id,
        "generatedAtUtc": now.isoformat().replace("+00:00", "Z"),
        "classification": "CONFIDENTIAL",
        "branding": "Payslip_Template.docx (locked Kore Collective letterhead)",
        "provenance": data["provenance"],
        "fundsMoved": False,
        "interpretation": (data["interpretationShared"] + data["interpretationAccount"]
                           + data["interpretationTransaction"]),
        "files": files,
    }
    (args.out / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"\nWrote {len(files)} PDFs + manifest.json to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
