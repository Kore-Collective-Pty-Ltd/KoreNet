# -*- coding: utf-8 -*-
"""Kore Collective payslip generation from Kore_Collective_Template.docx."""

from __future__ import annotations

import os
import re
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_PORTAL_DIR = Path(__file__).resolve().parent
DEFAULT_TEMPLATE_PATH = _PORTAL_DIR / "assets" / "templates" / "Kore_Collective_Template.docx"

KORE_COLLECTIVE_REG = os.environ.get("KORE_COLLECTIVE_REG", "2020/118214/07")
KORE_SOVEREIGN_REGISTRATION_NUMBER = os.environ.get(
    "KORE_SOVEREIGN_REGISTRATION_NUMBER",
    os.environ.get("KORE_SOVEREIGN_REG_NUMBER", "KORE-SOV-KC-2020-118214-07"),
)
SOVEREIGN_SALARY_PURPOSE_CODE = os.environ.get(
    "KORENET_SOVEREIGN_SALARY_PURPOSE_CODE", "SOV-SALARY"
)
KORE_PAYROLL_USD_SOURCE_ACCOUNT = os.environ.get(
    "KORE_PAYROLL_USD_SOURCE_ACCOUNT", "62792142095"
)


def _import_letter_fx():
    import sys

    repo = Path(__file__).resolve().parents[2]
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    from korenet_infrastructure.sovereign.payroll_letter_fx import (
        convert_usd_to_local,
        fmt_benefit_amount_display,
        fmt_local_amount,
        fx_disclosure_for_currency,
    )

    return convert_usd_to_local, fmt_benefit_amount_display, fmt_local_amount, fx_disclosure_for_currency


def template_path() -> Path:
    override = os.environ.get("KORE_COLLECTIVE_TEMPLATE_PATH", "").strip()
    if override and Path(override).is_file():
        return Path(override)
    return DEFAULT_TEMPLATE_PATH


def _mask_account(account: str) -> str:
    acct = re.sub(r"\s+", "", str(account or ""))
    if len(acct) <= 8:
        return acct or "N/A"
    return f"{acct[:4]}****{acct[-4:]}"


def build_payslip_context(
    profile: Dict[str, Any],
    *,
    funding: Optional[Dict[str, Any]] = None,
    pay_run: Optional[Dict[str, Any]] = None,
    sovereign_registration_number: Optional[str] = None,
) -> Dict[str, str]:
    """Map CRM payroll profile (+ optional funding vault) to template placeholders."""
    emp = profile.get("employee") or {}
    benefits = profile.get("benefits") or []
    ccy = (emp.get("currency") or "USD").upper()
    salary_usd = float(emp.get("salary_usd") or 0)
    convert_usd_to_local, fmt_benefit_amount_display, fmt_local_amount, fx_disclosure_for_currency = (
        _import_letter_fx()
    )
    salary_local, _ = convert_usd_to_local(salary_usd, ccy)
    now = datetime.now(timezone.utc)
    period_label = (pay_run or {}).get("period_label") or now.strftime("%B %Y")
    pay_date = str((pay_run or {}).get("value_date") or now.strftime("%Y-%m-%d"))

    cash_benefits = [
        b for b in benefits if b.get("value_type") not in ("SERVICE", "TOKEN_GRANT")
    ]
    total_benefits_usd = sum(float(b.get("effective_value_usd") or 0) for b in cash_benefits)
    total_benefits_local, _ = convert_usd_to_local(total_benefits_usd, ccy)
    gross_local = salary_local + total_benefits_local
    fx_disclosure = fx_disclosure_for_currency(ccy)

    from payroll_sovereign_policy import (
        resolve_payroll_destination_account,
        select_payroll_currency_account,
    )

    to_account = select_payroll_currency_account(
        emp, emp.get("linked_accounts")
    ) or resolve_payroll_destination_account(emp) or (
        (pay_run or {}).get("beneficiary_account") or ""
    )
    from_account = ""
    from_bank = ""
    if funding and funding.get("exists"):
        from_account = (
            funding.get("account_number")
            or funding.get("vault_id")
            or funding.get("name")
            or ""
        )
        from_bank = funding.get("name") or "Kore Collective Payroll Vault"
    else:
        if ccy == "USD":
            from_account = KORE_PAYROLL_USD_SOURCE_ACCOUNT
        else:
            from_account = os.environ.get(
                "KORE_COLLECTIVE_PAYROLL_SOURCE_ACCOUNT", "Kore Collective Treasury"
            )
        from_bank = os.environ.get(
            "KORE_COLLECTIVE_PAYROLL_SOURCE_BANK", "FNB / KoreNet"
        )

    purpose_code = str(
        (pay_run or {}).get("purpose_code")
        or profile.get("payroll_context", {}).get("purpose_code")
        or SOVEREIGN_SALARY_PURPOSE_CODE
    )

    sov_reg = sovereign_registration_number or KORE_SOVEREIGN_REGISTRATION_NUMBER

    ben_lines: List[str] = []
    for b in cash_benefits:
        val_usd = float(b.get("effective_value_usd") or 0)
        vtype = b.get("value_type") or ""
        period = "year" if vtype == "ANNUAL_LUMP" else "month"
        ben_lines.append(
            f"{b.get('name', 'Benefit')}: {fmt_benefit_amount_display(val_usd, ccy, period=period)}"
        )
    for b in benefits:
        if b.get("value_type") == "SERVICE":
            ben_lines.append(f"{b.get('name', 'Service')}: Included (non-cash)")
        elif b.get("value_type") == "TOKEN_GRANT":
            amt = int(float(b.get("token_amount") or 0))
            ben_lines.append(f"{b.get('name', 'Token')}: {amt:,} KORE / yr")

    return {
        "employee_name": str(emp.get("full_name") or ""),
        "employee_id": str(emp.get("employee_id") or ""),
        "position": str(emp.get("position") or ""),
        "department": str(emp.get("department") or "KoreNet"),
        "payroll_currency": ccy,
        "period_label": period_label,
        "pay_date": pay_date,
        "base_salary": fmt_local_amount(ccy, salary_local),
        "gross_total": fmt_local_amount(ccy, gross_local),
        "net_pay": fmt_local_amount(ccy, salary_local),
        "benefits_summary": "\n".join(ben_lines) if ben_lines else "None",
        "fx_disclosure": fx_disclosure,
        "from_account": str(from_account),
        "from_account_masked": _mask_account(str(from_account)),
        "to_account": str(to_account),
        "to_account_masked": _mask_account(str(to_account)),
        "from_bank": from_bank,
        "to_bank": str(emp.get("bank_name") or ""),
        "to_bic": str(emp.get("swift_bic") or ""),
        "to_branch": str(emp.get("branch_code") or ""),
        "kore_sovereign_registration_number": sov_reg,
        "kore_collective_registration": KORE_COLLECTIVE_REG,
        "purpose_code": purpose_code,
        "payment_reference": str((pay_run or {}).get("payment_ref") or ""),
        "status": str(emp.get("status") or "ACTIVE"),
        "generated_at": now.strftime("%d %b %Y %H:%M UTC"),
    }


def _replace_in_paragraph(paragraph, mapping: Dict[str, str]) -> None:
    text = paragraph.text
    if not text:
        return
    updated = text
    for key, val in mapping.items():
        updated = updated.replace(f"{{{{{key}}}}}", val)
    if updated != text:
        paragraph.text = updated


def _replace_in_document(doc, mapping: Dict[str, str]) -> None:
    for paragraph in doc.paragraphs:
        _replace_in_paragraph(paragraph, mapping)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    _replace_in_paragraph(paragraph, mapping)


def _apply_mandate_template_body(doc, ctx: Dict[str, str]) -> None:
    """
    Reuse Kore Collective letterhead (images + signature block) from mandate template.
    Replaces the mandate letter body with payslip fields.
    """
    title_idx = 0
    for i, para in enumerate(doc.paragraphs):
        if "MANDATE" in para.text.upper() or "AUTHORIZATION" in para.text.upper():
            title_idx = i
            break
    doc.paragraphs[title_idx].text = "KORE COLLECTIVE - PAYSLIP"
    sig_start = len(doc.paragraphs)
    for i, para in enumerate(doc.paragraphs):
        if para.text.strip().lower().startswith("yours sincerely"):
            sig_start = i
            break

    body_lines = [
        f"Pay period: {ctx['period_label']}",
        f"Pay date: {ctx['pay_date']}",
        f"Kore sovereign registration number: {ctx['kore_sovereign_registration_number']}",
        f"Kore Collective registration: {ctx['kore_collective_registration']}",
        f"Sovereign salary purpose code: {ctx['purpose_code']}",
        "",
        f"Employee: {ctx['employee_name']}",
        f"Employee ID: {ctx['employee_id']}",
        f"Position: {ctx['position']}",
        f"Department: {ctx['department']}",
        f"Status: {ctx['status']}",
        "",
        "Payment routing",
        f"Purpose code: {ctx['purpose_code']}",
        f"From account: {ctx['from_account']}",
        f"From bank / vault: {ctx['from_bank']}",
        f"To account: {ctx['to_account']}",
        f"To bank: {ctx['to_bank']}",
        f"BIC / SWIFT: {ctx['to_bic']}",
        f"Branch code: {ctx['to_branch']}",
        f"Pay currency: {ctx['payroll_currency']}",
        "",
        "Earnings",
        f"Base salary: {ctx['base_salary']}",
        f"Benefits: {ctx['benefits_summary']}",
        f"Gross total: {ctx['gross_total']}",
        f"Net pay (this period): {ctx['net_pay']}",
        "",
        "Benefits are paid per benefit schedule. Net pay reflects base salary only.",
        *( [ctx["fx_disclosure"]] if ctx.get("fx_disclosure") else [] ),
        f"Generated {ctx['generated_at']} via KoreNet CRM.",
    ]

    body_start = title_idx + 1
    body_end = sig_start
    slot_count = max(0, body_end - body_start)
    for offset in range(slot_count):
        idx = body_start + offset
        doc.paragraphs[idx].text = body_lines[offset] if offset < len(body_lines) else ""
    if len(body_lines) > slot_count and slot_count > 0:
        doc.paragraphs[body_end - 1].text = (
            doc.paragraphs[body_end - 1].text
            + "\n"
            + "\n".join(body_lines[slot_count:])
        )


def generate_payslip_docx(
    output_path: Path,
    profile: Dict[str, Any],
    *,
    funding: Optional[Dict[str, Any]] = None,
    pay_run: Optional[Dict[str, Any]] = None,
    sovereign_registration_number: Optional[str] = None,
    template: Optional[Path] = None,
) -> Path:
    from docx import Document

    src = template or template_path()
    if not src.is_file():
        raise FileNotFoundError(f"Kore Collective template not found: {src}")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, output_path)

    ctx = build_payslip_context(
        profile,
        funding=funding,
        pay_run=pay_run,
        sovereign_registration_number=sovereign_registration_number,
    )
    mapping = {k: v for k, v in ctx.items()}
    doc = Document(str(output_path))
    _replace_in_document(doc, mapping)
    _apply_mandate_template_body(doc, ctx)
    doc.save(str(output_path))
    return output_path


def generate_payslip_pdf_reportlab(
    output_path: Path,
    profile: Dict[str, Any],
    *,
    funding: Optional[Dict[str, Any]] = None,
    pay_run: Optional[Dict[str, Any]] = None,
    sovereign_registration_number: Optional[str] = None,
) -> Optional[Path]:
    """PDF fallback when LibreOffice is unavailable (matches Kore Collective branding)."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table
    except ImportError:
        return None

    ctx = build_payslip_context(
        profile,
        funding=funding,
        pay_run=pay_run,
        sovereign_registration_number=sovereign_registration_number,
    )
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "KCTitle",
        parent=styles["Heading1"],
        fontSize=14,
        textColor=colors.HexColor("#1a56a0"),
    )
    cell = ParagraphStyle("KCCell", parent=styles["Normal"], fontSize=9, leading=12)
    story: List[Any] = [
        Paragraph("<b>KORE COLLECTIVE - PAYSLIP</b>", title),
        Spacer(1, 8),
        Paragraph(f"<b>Period:</b> {ctx['period_label']}", cell),
        Paragraph(
            f"<b>Kore sovereign registration number:</b> "
            f"{ctx['kore_sovereign_registration_number']}",
            cell,
        ),
        Spacer(1, 10),
    ]
    rows = [
        ["Employee", ctx["employee_name"]],
        ["Employee ID", ctx["employee_id"]],
        ["Position", ctx["position"]],
        ["Pay currency", ctx["payroll_currency"]],
        ["Purpose code", ctx["purpose_code"]],
        ["From account", ctx["from_account"]],
        ["To account", ctx["to_account"]],
        ["To bank", ctx["to_bank"]],
        ["Base salary", ctx["base_salary"]],
        ["Gross total", ctx["gross_total"]],
        ["Net pay", ctx["net_pay"]],
    ]
    data = [
        [Paragraph(f"<b>{r[0]}</b>", cell), Paragraph(str(r[1]), cell)] for r in rows
    ]
    table = Table(data, colWidths=[52 * mm, 118 * mm])
    table.setStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f8fafc")),
            ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ]
    )
    story.append(table)
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "<i>Issued by Kore Collective (Pty) Ltd on behalf of KoreNet.</i>",
            cell,
        )
    )
    doc.build(story)
    return output_path


def payslip_docx_bytes(
    profile: Dict[str, Any],
    **kwargs: Any,
) -> Tuple[bytes, str]:
    tmp_dir = Path(tempfile.mkdtemp(prefix="kc_payslip_"))
    tmp = tmp_dir / f"payslip_{ctx_employee_id(profile)}.docx"
    try:
        generate_payslip_docx(tmp, profile, **kwargs)
        data = tmp.read_bytes()
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    filename = (
        f"Payslip_{ctx_employee_id(profile)}_{datetime.now(timezone.utc):%Y%m%d}.docx"
    )
    return data, filename


def ctx_employee_id(profile: Dict[str, Any]) -> str:
    emp = profile.get("employee") or {}
    return re.sub(r"[^\w\-]", "_", str(emp.get("employee_id") or "employee"))
