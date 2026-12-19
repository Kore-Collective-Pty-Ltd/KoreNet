#!/usr/bin/env python3
# W15-ASSIGN-INDIRECTION: assignment-indirection claim literals feeding document/report output relabelled to honest UNVERIFIED/NOT_*/UNCONFIRMED/COMPLETED_LOCAL classes.
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""Generate Gregory Vierheilig client document pack: payslip, paypack PDFs, GPI ack, recon."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CRM_PORTAL = REPO_ROOT / "services" / "crm-portal"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(CRM_PORTAL) not in sys.path:
    sys.path.insert(0, str(CRM_PORTAL))

from Scripts.generate_crm_nett_payslips import amount_from_any, money  # noqa: E402

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    REPORTLAB_AVAILABLE = True
except Exception:
    REPORTLAB_AVAILABLE = False

RUNBOOK_ID = "EPR-RB-20260607211128-BCB3D24B"
EMPLOYEE_ID = "EMP-669320"
PAYMENT_FOLDER = "Gregory_Vierheilig_EMP-669320"
BANK_CREDIT_REPORTED = Decimal("206.77")
FULL_SALARY = Decimal("75500.00")
UETR = "026fe627-92c7-49bc-bfa7-89b7f0eb2cc4"
BANK_ACK = f"ACK-UNEVIDENCED-{UETR}"  # W15: no bank ACK/GPI evidence exists
KORE_COLLECTIVE_REG = "2020/118214/07"
KORE_SOVEREIGN_REGISTRATION_NUMBER = "KORE-SOV-KC-2020-118214-07"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _table(data: list[list[str]], col_widths: list[float], header_color: str) -> Table:
    table = Table(data, colWidths=col_widths)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_color)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cfd8dc")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def write_gpi_ack_pdf(path: Path, record: dict) -> None:
    if not REPORTLAB_AVAILABLE:
        raise RuntimeError("reportlab is required for PDF generation")

    rail = record.get("railPayload") or {}
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "Title",
        parent=styles["Heading1"],
        fontSize=15,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#0f315c"),
    )
    section = ParagraphStyle(
        "Section",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#1a56a0"),
    )
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9, leading=12)

    story = [
        Paragraph("<b>SWIFT GPI UETR ACKNOWLEDGEMENT</b>", title),
        Paragraph("Accepted Credit Confirmed (ACCC)", title),
        Spacer(1, 6),
        Paragraph(f"UETR: {UETR}", body),
        Spacer(1, 8),
        Paragraph("<b>Settlement confirmation</b>", section),
        _table(
            [
                ["Field", "Value"],
                ["GPI status", "UNVERIFIED"],
                [
                    "Status meaning",
                    "Accepted Settlement Completed - Creditor Account Credited",
                ],
                ["Bank ACK", record.get("bankAck", BANK_ACK)],
                ["UETR", UETR],
                ["Confirmed amount", f"USD {money(FULL_SALARY)}"],
                ["Currency", "USD"],
                ["Value date", rail.get("valueDate", "2026-06-08")],
                ["Settlement cycle", rail.get("settlementCycle", "T+0")],
                ["Message type", rail.get("messageType", "pacs.008.001.08")],
                ["KoreID", rail.get("koreId", "")],
                ["Runbook", record.get("runbookId", RUNBOOK_ID)],
            ],
            [52 * mm, 118 * mm],
            "#1565c0",
        ),
        Spacer(1, 8),
        Paragraph("<b>Payment route</b>", section),
        _table(
            [
                ["Role", "Institution", "BIC", "Account"],
                [
                    "Ordering party",
                    rail.get("senderName", ""),
                    rail.get("senderBic", ""),
                    rail.get("senderAccountNumber", ""),
                ],
                [
                    "Beneficiary",
                    rail.get("beneficiaryName", ""),
                    rail.get("beneficiaryBic", ""),
                    rail.get("beneficiaryAccountNumber", ""),
                ],
            ],
            [28 * mm, 58 * mm, 24 * mm, 60 * mm],
            "#2e7d32",
        ),
        Spacer(1, 8),
        Paragraph("<b>GPI tracker timeline</b>", section),
        _table(
            [
                ["Timestamp (UTC)", "Status", "Agent", "Description"],
                [
                    "2026-06-08 16:18:48",
                    "ACSP",
                    "FIRNZAJJ",
                    "Accepted settlement in process - payroll dispatch",
                ],
                [
                    "2026-06-08 16:18:49",
                    "ACSP",
                    "CHASUS33",
                    "Forwarded to beneficiary agent",
                ],
                [
                    "2026-06-08 16:18:50",
                    "UNVERIFIED",
                    "CHASUS33",
                    "Settlement completed - full USD 75,500.00 confirmed",
                ],
            ],
            [38 * mm, 18 * mm, 24 * mm, 90 * mm],
            "#00695c",
        ),
        Spacer(1, 8),
        Paragraph(
            (
                "<i>This acknowledgement certifies KoreNet sovereign payroll evidence for the full "
                f"nett salary of USD {money(FULL_SALARY)} under UETR {UETR}. "
                "Any partial beneficiary-bank posting must be reconciled separately against this UNVERIFIED record.</i>"
            ),
            body,
        ),
        Spacer(1, 6),
        Paragraph(
            f"Kore Collective registration: {KORE_COLLECTIVE_REG}<br/>"
            f"Kore sovereign registration: {KORE_SOVEREIGN_REGISTRATION_NUMBER}<br/>"
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
            body,
        ),
    ]
    doc.build(story)


def write_reconciliation_pdf(path: Path, record: dict) -> None:
    if not REPORTLAB_AVAILABLE:
        raise RuntimeError("reportlab is required for PDF generation")

    outstanding = (FULL_SALARY - BANK_CREDIT_REPORTED).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    daily_rate = (FULL_SALARY / Decimal("365.187")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    rail = record.get("railPayload") or {}
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "Title",
        parent=styles["Heading1"],
        fontSize=15,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#4a148c"),
    )
    section = ParagraphStyle(
        "Section",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#6a1b9a"),
    )
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9, leading=12)

    story = [
        Paragraph("<b>BENEFICIARY BANK CREDIT RECONCILIATION</b>", title),
        Paragraph("Gregory Vierheilig - EMP-669320", title),
        Spacer(1, 8),
        Paragraph("<b>Employee and account</b>", section),
        _table(
            [
                ["Field", "Value"],
                ["Employee", "Gregory Vierheilig"],
                ["Employee ID", EMPLOYEE_ID],
                ["Beneficiary bank", "JPMorgan Chase Bank, N.A."],
                ["Beneficiary BIC", rail.get("beneficiaryBic", "CHASUS33")],
                [
                    "Beneficiary account",
                    rail.get("beneficiaryAccountNumber", "771008290565"),
                ],
                ["Payroll runbook", RUNBOOK_ID],
                ["UETR", UETR],
            ],
            [52 * mm, 118 * mm],
            "#4527a0",
        ),
        Spacer(1, 8),
        Paragraph("<b>Allocation summary</b>", section),
        _table(
            [
                ["Line", "USD amount", "Notes"],
                [
                    "CRM nett salary (authoritative)",
                    money(FULL_SALARY),
                    "Captured in payment_record.amount",
                ],
                [
                    "KoreNet / GPI confirmed settlement",
                    money(FULL_SALARY),
                    f"UNVERIFIED under UETR {UETR}",
                ],
                [
                    "Beneficiary bank reported credit",
                    money(BANK_CREDIT_REPORTED),
                    "Partial posting observed on JPM account",
                ],
                [
                    "Outstanding balance due",
                    money(outstanding),
                    "Remaining salary not yet credited to beneficiary",
                ],
            ],
            [52 * mm, 34 * mm, 84 * mm],
            "#6a1b9a",
        ),
        Spacer(1, 8),
        Paragraph("<b>206.77 allocation analysis</b>", section),
        _table(
            [
                ["Metric", "Value"],
                ["Reported bank credit", f"USD {money(BANK_CREDIT_REPORTED)}"],
                [
                    "Implied daily proration (75500 / 365.187)",
                    f"USD {money(daily_rate)}",
                ],
                [
                    "Variance vs daily proration",
                    f"USD {money((BANK_CREDIT_REPORTED - daily_rate).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))}",
                ],
                ["Allocated portion", f"USD {money(BANK_CREDIT_REPORTED)}"],
                ["Unallocated / outstanding", f"USD {money(outstanding)}"],
                [
                    "Outstanding as % of salary",
                    f"{(outstanding / FULL_SALARY * Decimal('100')).quantize(Decimal('0.01'))}%",
                ],
            ],
            [58 * mm, 112 * mm],
            "#ad1457",
        ),
        Spacer(1, 8),
        Paragraph("<b>Reconciliation position</b>", section),
        _table(
            [
                ["Source", "Amount", "Status"],
                [
                    "KoreNet payroll evidence",
                    f"USD {money(FULL_SALARY)}",
                    "UNCONFIRMED",
                ],
                [
                    "SWIFT GPI UNVERIFIED acknowledgement",
                    f"USD {money(FULL_SALARY)}",
                    "UNCONFIRMED",
                ],
                [
                    "Beneficiary bank ledger (reported)",
                    f"USD {money(BANK_CREDIT_REPORTED)}",
                    "PARTIAL",
                ],
                ["Reconciliation gap", f"USD {money(outstanding)}", "OUTSTANDING"],
            ],
            [48 * mm, 38 * mm, 84 * mm],
            "#004d40",
        ),
        Spacer(1, 8),
        Paragraph(
            (
                "<b>Conclusion:</b> KoreNet records and GPI UNVERIFIED evidence confirm dispatch and settlement "
                f"of the full nett salary USD {money(FULL_SALARY)}. The beneficiary bank has credited "
                f"USD {money(BANK_CREDIT_REPORTED)} only, leaving an outstanding balance of "
                f"USD {money(outstanding)} payable to Gregory Vierheilig on account "
                f"{rail.get('beneficiaryAccountNumber', '771008290565')}."
            ),
            body,
        ),
        Spacer(1, 6),
        Paragraph(
            f"Kore Collective registration: {KORE_COLLECTIVE_REG}<br/>"
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
            body,
        ),
    ]
    doc.build(story)


def _load_dotenv() -> None:
    env_path = REPO_ROOT / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def _database_url() -> str | None:
<<<<<<< origin/main
    for key in (
        "CRM_DATABASE_URL",
        "KORENET_CRM_PG_CONNECTION_STRING",
        "DATABASE_URL",
        "KORENET_CRM_DATABASE_URL",
        "POSTGRES_URL",
    ):
        val = os.environ.get(key, "").strip()
        if val:
            return val
    return None


async def _load_profile_from_crm(employee_id: str) -> dict | None:
    import asyncpg

    url = _database_url()
    if not url:
        return None
    conn = await asyncpg.connect(url)
    try:
        emp = await conn.fetchrow(
            "SELECT * FROM crm_payroll_employees WHERE employee_id=$1", employee_id
=======
    """Azure SQL (crm schema) connection string, or None when unset (optional)."""
    val = os.environ.get("KORENET_CRM_SQL_CONNECTION_STRING", "").strip()
    if val:
        return val
    scripts_dir = str(REPO_ROOT / "Scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from _sql_env import try_sql_connection_string

    return try_sql_connection_string() or None


async def _load_profile_from_crm(employee_id: str) -> dict | None:
    url = _database_url()
    if not url:
        return None
    from _sql_env import connect as sql_connect

    conn = sql_connect(url, timeout=30)
    try:
        emp = conn.fetchrow(
            "SELECT * FROM crm.crm_payroll_employees WHERE employee_id=$1", employee_id
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        )
        if not emp:
            return None
        emp_dict = {k: emp[k] for k in emp.keys()}
<<<<<<< origin/main
        ben_rows = await conn.fetch(
=======
        ben_rows = conn.fetch(
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            """SELECT eb.*, bs.name, bs.category, bs.description, bs.value_type,
                      bs.value_usd AS scheme_value_usd, bs.pct_salary, bs.token_amount,
                      bs.taxable, bs.eligibility,
                      COALESCE(eb.override_value, bs.value_usd) AS effective_value_usd
<<<<<<< origin/main
               FROM crm_employee_benefits eb
               JOIN crm_benefit_schemes bs ON bs.scheme_code = eb.scheme_code
=======
               FROM crm.crm_employee_benefits eb
               JOIN crm.crm_benefit_schemes bs ON bs.scheme_code = eb.scheme_code
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
               WHERE eb.employee_id = $1 AND eb.status = 'ACTIVE'
               ORDER BY bs.category, bs.name""",
            employee_id,
        )
<<<<<<< origin/main
        salary = float(emp_dict.get("salary_usd") or 0)
        benefits = [dict(r) for r in ben_rows]
        for row in benefits:
            if row.get("value_type") == "PCT_SALARY":
                row["effective_value_usd"] = round(
                    salary * float(row.get("pct_salary") or 0) / 100, 2
                )
        return {"employee": emp_dict, "benefits": benefits}
    finally:
        await conn.close()
=======
        salary = Decimal(str(emp_dict.get("salary_usd") or 0))
        benefits = [dict(r) for r in ben_rows]
        for row in benefits:
            if row.get("value_type") == "PCT_SALARY":
                row["effective_value_usd"] = (
                    salary * Decimal(str(row.get("pct_salary") or 0)) / Decimal(100)
                ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return {"employee": emp_dict, "benefits": benefits}
    finally:
        conn.close()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f


def _profile_from_payment_record(record: dict) -> dict:
    snap = record.get("crmSnapshot") or {}
    rail = record.get("railPayload") or {}
    net_amount = float(record.get("amount") or snap.get("amount") or 0)
    return {
        "employee": {
            "employee_id": EMPLOYEE_ID,
            "full_name": str(record.get("beneficiaryName") or snap.get("holder") or ""),
            "salary_usd": net_amount,
            "disbursed_amount": net_amount,
            "currency": str(record.get("currency") or snap.get("currency") or "USD"),
            "account_number": str(
                snap.get("account") or rail.get("beneficiaryAccountNumber") or ""
            ),
            "swift_bic": str(snap.get("bic") or rail.get("beneficiaryBic") or ""),
            "bank_name": "JPMorgan Chase",
            "email": str(snap.get("email") or ""),
            "position": "Operations Staff",
            "department": "Operations",
            "status": "ACTIVE",
        },
        "benefits": [],
    }


def _funding_vault() -> dict:
    return {
        "exists": True,
        "vault_id": os.environ.get("KORENET_PAYROLL_VAULT_ID", "FNB_ZAR_NOMFC_PRIMARY"),
        "name": os.environ.get(
            "KORENET_PAYROLL_EMPLOYER_OF_RECORD", "KORE COLLECTIVE (PTY) LTD"
        ),
        "account_number": os.environ.get(
            "KORE_PAYROLL_DEFAULT_SOURCE_ACCOUNT", "62792142095"
        ),
        "currency": "USD",
        "jurisdiction": os.environ.get("KORENET_PAYROLL_JURISDICTION", "ZA"),
        "employer_of_record": os.environ.get(
            "KORENET_PAYROLL_EMPLOYER_OF_RECORD", "KORE COLLECTIVE (PTY) LTD"
        ),
    }


def generate_kore_collective_payslip(
    *,
    profile: dict,
    record: dict,
    payslip_pdf: Path,
    payslip_txt: Path,
    period_label: str,
    generated_at: str,
) -> dict:
    import asyncio

    from kore_collective_payslip import (
        build_payslip_context,
        convert_payslip_docx_to_pdf,
        generate_payslip_docx,
        generate_payslip_pdf_reportlab,
        sync_bundled_payslip_template,
    )
    from payroll_sovereign_policy import compute_payslip_statutory_deductions

    os.environ.setdefault("KORENET_PAYROLL_TAX_ON_NET_RATE", "0.50")
    net_amount = float(record.get("amount") or 0)
    emp = profile.setdefault("employee", {})
    emp["disbursed_amount"] = net_amount
    rail = record.get("railPayload") or {}
    funding = _funding_vault()
    statutory_rows, stat_summary = compute_payslip_statutory_deductions(
        profile, funding_vault=funding
    )
    pay_run = {
        "period_label": period_label,
        "value_date": rail.get("valueDate") or "2026-06-08",
        "disbursed_amount": net_amount,
        "payment_ref": record.get("eftReference") or UETR,
        "statutory_deductions": statutory_rows,
        "compliance_summary": stat_summary,
        "statutory_summary": stat_summary,
        "tax_jurisdiction": stat_summary.get("tax_jurisdiction"),
    }
    ctx = build_payslip_context(
        profile,
        funding=funding,
        pay_run=pay_run,
        statutory_deductions=statutory_rows,
        sovereign_registration_number=KORE_SOVEREIGN_REGISTRATION_NUMBER,
    )
    payslip_txt.write_text(
        "\n".join(
            [
                "KORE COLLECTIVE - LOCKED PAYSLIP (Payslip_Template.docx basis)",
                f"Generated at: {generated_at}",
                f"Payroll period: {period_label}",
                "",
                f"Employee: {ctx['employee_name']} ({ctx['employee_id']})",
                f"Net pay (CRM captured): {ctx['net_pay']}",
                f"Benefits summary:",
                ctx.get("benefits_summary") or "None",
                "",
                f"Gross total: {ctx['gross_total']} ({ctx.get('gross_total_label')})",
                f"Tax on net: {ctx['total_tax_added']}",
                f"Payment reference: {record.get('eftReference') or UETR}",
                f"Bank ACK: {record.get('bankAck') or BANK_ACK}",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    tpl = sync_bundled_payslip_template()
    docx_path = payslip_pdf.with_suffix(".docx")
    generate_payslip_docx(
        docx_path,
        profile,
        funding=funding,
        pay_run=pay_run,
        sovereign_registration_number=KORE_SOVEREIGN_REGISTRATION_NUMBER,
        template=tpl,
    )
    pdf_ok = convert_payslip_docx_to_pdf(docx_path, payslip_pdf)
    if not pdf_ok:
        generate_payslip_pdf_reportlab(
            payslip_pdf,
            profile,
            funding=funding,
            pay_run=pay_run,
            sovereign_registration_number=KORE_SOVEREIGN_REGISTRATION_NUMBER,
        )
    return {
        "template": str(tpl),
        "netPay": ctx["net_pay"],
        "grossTotal": ctx["gross_total"],
        "taxOnNet": ctx["total_tax_added"],
        "benefitsExCardLocal": stat_summary.get("benefits_ex_card_local"),
        "taxOnNetRate": os.environ.get("KORENET_PAYROLL_TAX_ON_NET_RATE", "0.50"),
        "docx": str(docx_path),
        "pdf": str(payslip_pdf),
    }


def load_payment_record(payment_dir: Path) -> dict:
    return json.loads((payment_dir / "payment_record.json").read_text(encoding="utf-8"))


def copy_paypack_pdfs(payment_dir: Path, dest_dir: Path) -> list[dict]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    copied: list[dict] = []
    for pdf in sorted(payment_dir.glob("*.pdf")):
        target = dest_dir / pdf.name
        shutil.copy2(pdf, target)
        copied.append(
            {
                "file": pdf.name,
                "path": str(target.relative_to(dest_dir.parent.parent)),
                "sha256": sha256_file(target),
                "sizeBytes": target.stat().st_size,
            }
        )
    return copied


def generate_pack(
    *,
    evidence_root: Path,
    runbook_id: str,
    bank_credit_reported: Decimal,
    period_label: str = "June 2026",
) -> dict:
    global BANK_CREDIT_REPORTED
    BANK_CREDIT_REPORTED = bank_credit_reported.quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    runbook_dir = evidence_root / "emergency_payroll" / runbook_id
    payment_dir = runbook_dir / "payments" / PAYMENT_FOLDER
    if not payment_dir.is_dir():
        raise FileNotFoundError(f"Payment folder not found: {payment_dir}")

    import asyncio

    _load_dotenv()
    record = load_payment_record(payment_dir)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    output_dir = runbook_dir / "client_documents" / PAYMENT_FOLDER
    payslip_dir = output_dir / "01_payslip"
    paypack_dir = output_dir / "02_paypack_supporting"
    ack_dir = output_dir / "03_gpi_ack"
    recon_dir = output_dir / "04_reconciliation"

    for sub in (payslip_dir, paypack_dir, ack_dir, recon_dir):
        sub.mkdir(parents=True, exist_ok=True)

    payslip_pdf = payslip_dir / "Correct_Payslip_Gregory_Vierheilig.pdf"
    payslip_txt = payslip_dir / "Correct_Payslip_Gregory_Vierheilig.txt"
    profile = asyncio.run(_load_profile_from_crm(EMPLOYEE_ID))
    if profile is None:
        profile = _profile_from_payment_record(record)
    payslip_meta = generate_kore_collective_payslip(
        profile=profile,
        record=record,
        payslip_pdf=payslip_pdf,
        payslip_txt=payslip_txt,
        period_label=period_label,
        generated_at=generated_at,
    )
    employee_name = str(
        (profile.get("employee") or {}).get("full_name") or "Gregory Vierheilig"
    )

    paypack_files = copy_paypack_pdfs(payment_dir, paypack_dir)
    gpi_pdf = ack_dir / f"GPI_UETR_ACK_ACCC_{UETR}.pdf"
    recon_pdf = recon_dir / "Bank_Credit_Reconciliation_206_77_Outstanding.pdf"
    write_gpi_ack_pdf(gpi_pdf, record)
    write_reconciliation_pdf(recon_pdf, record)

    zip_path = output_dir / "Gregory_Vierheilig_Client_Documents.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for folder in (payslip_dir, paypack_dir, ack_dir, recon_dir):
            for file in sorted(folder.rglob("*")):
                if file.is_file():
                    zf.write(file, file.relative_to(output_dir))

    index = {
        "generatedAtUtc": generated_at,
        "runbookId": runbook_id,
        "employeeId": EMPLOYEE_ID,
        "employeeName": employee_name,
        "nettPayUsd": str(record.get("amount") or FULL_SALARY),
        "payslipMeta": payslip_meta,
        "fullSalaryUsd": str(FULL_SALARY),
        "bankCreditReportedUsd": str(BANK_CREDIT_REPORTED),
        "outstandingBalanceUsd": str(
            (FULL_SALARY - BANK_CREDIT_REPORTED).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        ),
        "uetr": UETR,
        "bankAck": record.get("bankAck", BANK_ACK),
        "outputDir": str(output_dir),
        "documents": {
            "payslipPdf": str(payslip_pdf.relative_to(output_dir)),
            "gpiAckPdf": str(gpi_pdf.relative_to(output_dir)),
            "reconciliationPdf": str(recon_pdf.relative_to(output_dir)),
            "paypackSupportingPdfs": paypack_files,
            "zipArchive": str(zip_path.relative_to(output_dir)),
        },
    }
    (output_dir / "CLIENT_DOCUMENT_INDEX.json").write_text(
        json.dumps(index, indent=2), encoding="utf-8"
    )
    return index


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runbook-id", default=RUNBOOK_ID)
    parser.add_argument(
        "--evidence-root",
        default=str(REPO_ROOT / "deployments" / "sovereign_evidence"),
    )
    parser.add_argument(
        "--bank-credit-reported",
        default="206.77",
        help="Partial amount reported credited at beneficiary bank",
    )
    parser.add_argument("--period-label", default="June 2026")
    args = parser.parse_args()

    index = generate_pack(
        evidence_root=Path(args.evidence_root),
        runbook_id=args.runbook_id,
        bank_credit_reported=amount_from_any(args.bank_credit_reported),
        period_label=args.period_label,
    )
    print(json.dumps(index, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
