#!/usr/bin/env python3
"""Generate per-employee KoreBank Employee Online Banking welcome packs.

One PDF per ACTIVE CRM payroll employee, plus a manifest.json with SHA-256
hashes. A pack carries only what an employee needs to start: name, employee
ID, masked account and issued KoreOne card reference, portal URL, KYC status
and next steps. It never contains a full account number, a full PAN, an
identity document, a password or any credential.

Card details come from the manifest produced by
Scripts/issue_koreone_employee_cards.py (optional --cards flag). KYC status is
shown as the gate evaluates it: employees whose KYC is not APPROVED are told
spending features activate after verification — honest onboarding, no
overpromise.

    python Scripts/generate_korebank_employee_welcome_packs.py \
        --output artifacts/korebank/welcome-packs/2026-09 \
        [--cards artifacts/korebank/koreone-cards/manifest.json] \
        --approved-by "<operator>"
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _sql_env import connect as sql_connect  # noqa: E402
from _sql_env import try_sql_connection_string  # noqa: E402

# Fallback secret when no KORENET_SQL_CONNECTION_STRING (or sibling) is set.
SQL_SECRET_NAMESPACE = "default"
SQL_SECRET_NAME = "korenet-secrets"
SQL_SECRET_KEY = "sql-connection-string"

# status is compared with a binary collation so 'ACTIVE' stays an exact,
# case-sensitive match as it was on Postgres (Azure SQL defaults to CI).
EMPLOYEE_QUERY = """
    SELECT employee_id, full_name, LOWER(TRIM(email)) AS email, status,
           COALESCE(NULLIF(TRIM(currency), N''), N'ZAR') AS currency,
           account_number, kyc_status, start_date
    FROM [crm].[crm_payroll_employees]
    WHERE status COLLATE Latin1_General_100_BIN2 = N'ACTIVE'
    ORDER BY employee_id
"""

BRAND = colors.HexColor("#0B1F3A")
ACCENT = colors.HexColor("#C9A227")


def connection_string() -> str:
    """Resolve the Azure SQL connection string without printing it."""
    explicit = try_sql_connection_string()
    if explicit:
        return explicit
    raw = subprocess.run(
        [
            "kubectl",
            "--context",
            os.getenv("KORENET_KUBE_CONTEXT", "akskoreneet"),
            "-n",
            SQL_SECRET_NAMESPACE,
            "get",
            "secret",
            SQL_SECRET_NAME,
            "-o",
            f"jsonpath={{.data.{SQL_SECRET_KEY}}}",
            "--request-timeout=60s",
        ],
        stdout=subprocess.PIPE,
        check=True,
    ).stdout.decode()
    source = base64.b64decode(raw).decode().strip()
    if not source:
        raise RuntimeError(
            f"FAIL-CLOSED: {SQL_SECRET_NAMESPACE}/{SQL_SECRET_NAME} has no "
            f"{SQL_SECRET_KEY}; set KORENET_SQL_CONNECTION_STRING"
        )
    return source


def fetch_employees(database: str | None = None) -> list[dict]:
    """Read ACTIVE payroll rows. The transaction is never committed."""
    conn = sql_connect(connection_string(), timeout=30, database=database)
    try:
        cur = conn.cursor()
        try:
            cur.execute(EMPLOYEE_QUERY)
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]
        finally:
            cur.close()
    finally:
        try:
            # READ ONLY: SQL Server has no session read-only mode, so the
            # guarantee is a SELECT-only query plus rollback.
            conn.rollback()
        finally:
            conn.close()


def _safe_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")
    return cleaned or "employee"


def _mask_account(account: str | None) -> str:
    digits = re.sub(r"\D", "", account or "")
    return f"****{digits[-4:]}" if len(digits) >= 4 else "not yet assigned"


def _kyc_next_step(kyc_status: str) -> str:
    if kyc_status == "VERIFIED":
        return (
            "Your workforce screening is complete. Final spending access "
            "activates once your KYC verification (one government-issued ID "
            "and your verified residential address) is confirmed in the portal."
        )
    return (
        "To enable spending features (cards, transfers, wallets), complete KYC "
        "verification in the portal: one government-issued identity document and "
        "your home or primary residential address."
    )


def render_pack(
    out_path: Path, emp: dict, card: dict | None, generated_at: str
) -> None:
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "title", parent=styles["Title"], textColor=BRAND, fontSize=22
    )
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=BRAND, fontSize=13)
    body = ParagraphStyle("body", parent=styles["Normal"], fontSize=10.5, leading=15)
    small = ParagraphStyle(
        "small",
        parent=styles["Normal"],
        fontSize=8.5,
        textColor=colors.HexColor("#555555"),
        leading=11,
    )

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=16 * mm,
        title=f"KoreBank Welcome Pack - {emp['full_name']}",
    )
    story = [
        Paragraph("KoreBank Employee Online Banking", title),
        Paragraph(
            "Welcome Pack",
            ParagraphStyle("sub", parent=body, fontSize=13, textColor=ACCENT),
        ),
        Spacer(1, 6 * mm),
        HRFlowable(width="100%", color=ACCENT, thickness=1.5),
        Spacer(1, 6 * mm),
        Paragraph(
            f"Welcome, {emp['full_name']}.",
            ParagraphStyle("greet", parent=body, fontSize=13, textColor=BRAND),
        ),
        Spacer(1, 3 * mm),
        Paragraph(
            "Your KoreBank employee banking profile is ready at "
            "<b>korebank.korenet.cloud</b>. Sign in with your Kore ID "
            "(single sign-on with MFA / passkey). This pack summarises what is "
            "provisioned for you and what to do next.",
            body,
        ),
        Spacer(1, 5 * mm),
        Paragraph("Your profile", h2),
    ]

    rows = [
        ["Employee", emp["full_name"]],
        ["Employee ID", emp["employee_id"]],
        ["Sign-in email", emp["email"]],
        ["Payroll account", _mask_account(emp.get("account_number"))],
        ["Pay currency", emp["currency"]],
    ]
    if card:
        rows.append(
            [
                "KoreOne virtual card",
                f"{card.get('scheme', 'visa').title()} ****{card.get('last4', '----')} "
                f"(expiry {card.get('expiry', '-')})",
            ]
        )
        rows.append(
            ["Card status", "Issued — activates in the portal after KYC approval"]
        )
    else:
        rows.append(["KoreOne virtual card", "Provisioning in progress"])
    rows.append(["KYC status", emp.get("kyc_status") or "NOT_STARTED"])

    table = Table(rows, colWidths=[45 * mm, 120 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F2F4F8")),
                ("TEXTCOLOR", (0, 0), (0, -1), BRAND),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D5DAE3")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story += [
        table,
        Spacer(1, 6 * mm),
        Paragraph("Getting started", h2),
        Paragraph(
            "1. Sign in at korebank.korenet.cloud with your Kore ID.<br/>"
            "2. Complete KYC verification (identity document + residential address).<br/>"
            "3. Your payroll deposits, balances, statements and transfers appear on the "
            "dashboard.<br/>"
            "4. Cards, wallets, FX and external payment rails unlock automatically once "
            "KYC is approved.",
            body,
        ),
        Spacer(1, 5 * mm),
        Paragraph("Next step for you", h2),
        Paragraph(_kyc_next_step(emp.get("kyc_status") or ""), body),
        Spacer(1, 5 * mm),
        Paragraph("Your privacy", h2),
        Paragraph(
            "Once payroll lands, your money is yours. Your employer cannot see your "
            "personal spending, and ordinary purchases are never reported to managers "
            "or payroll staff. Bank-required fraud, sanctions and security controls "
            "still apply, as the law requires.",
            body,
        ),
        Spacer(1, 5 * mm),
        Paragraph("Security", h2),
        Paragraph(
            "KoreBank will never ask for your password, PIN or full card number by "
            "email or phone. Report anything suspicious through the in-app support "
            "channel.",
            body,
        ),
        Spacer(1, 8 * mm),
        HRFlowable(width="100%", color=colors.HexColor("#D5DAE3"), thickness=0.7),
        Spacer(1, 3 * mm),
        Paragraph(
            f"KoreNet Employee Banking &bull; generated {generated_at} &bull; "
            "this document contains masked references only and no credentials.",
            small,
        ),
    ]
    doc.build(story)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--database",
        default=None,
        help="Override the connection string's database (default: as resolved).",
    )
    parser.add_argument("--output", required=True)
    parser.add_argument("--cards", default="")
    parser.add_argument("--approved-by", required=True)
    args = parser.parse_args()

    cards: dict[str, dict] = {}
    if args.cards and Path(args.cards).exists():
        manifest = json.loads(Path(args.cards).read_text(encoding="utf-8"))
        cards = (
            manifest.get("cards", {}) if isinstance(manifest.get("cards"), dict) else {}
        )

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    run_id = str(uuid.uuid4())

    entries = []
    errors = []
    for emp in fetch_employees(args.database):
        card = cards.get(emp["employee_id"])
        fname = f"{_safe_name(emp['full_name'])}_{emp['employee_id']}.pdf"
        fpath = out_dir / fname
        try:
            render_pack(fpath, emp, card, generated_at)
            entries.append(
                {
                    "employeeId": emp["employee_id"],
                    "file": fname,
                    "sha256": hashlib.sha256(fpath.read_bytes()).hexdigest(),
                    "cardLast4": card.get("last4") if card else None,
                    "kycStatus": emp.get("kyc_status"),
                }
            )
        except Exception as exc:  # noqa: BLE001 - per-employee isolation
            errors.append({"employeeId": emp["employee_id"], "error": str(exc)})

    manifest = {
        "runId": run_id,
        "generatedAtUtc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "generatedBy": args.approved_by,
        "handoffId": "KOREBANK-EMPLOYEE-ONLINE-BANKING-20260919-001",
        "count": len(entries),
        "errorCount": len(errors),
        "errors": errors,
        "packs": entries,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {"output": str(out_dir), "count": len(entries), "errors": len(errors)},
            indent=2,
        )
    )
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
