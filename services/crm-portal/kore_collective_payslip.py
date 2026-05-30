# -*- coding: utf-8 -*-
"""Kore Collective payslip generation from Payslip_Template.docx (Urban Hub CI)."""

from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
<<<<<<< HEAD
from pathlib import Path
from decimal import Decimal
=======
from decimal import Decimal
from pathlib import Path
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
from typing import Any, Dict, List, Optional, Tuple

_PORTAL_DIR = Path(__file__).resolve().parent
PAYSLIP_TEMPLATE_FILENAME = "Payslip_Template.docx"
DEFAULT_TEMPLATE_PATH = _PORTAL_DIR / "assets" / "templates" / PAYSLIP_TEMPLATE_FILENAME
<<<<<<< HEAD
LEGACY_TEMPLATE_PATH = _PORTAL_DIR / "assets" / "templates" / "Kore_Collective_Template.docx"
=======
LEGACY_TEMPLATE_PATH = (
    _PORTAL_DIR / "assets" / "templates" / "Kore_Collective_Template.docx"
)
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295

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
        amount_to_payroll_currency,
        fmt_benefit_amount_display,
        fmt_local_amount,
        fx_disclosure_for_currency,
    )

    return (
        amount_to_payroll_currency,
        fmt_benefit_amount_display,
        fmt_local_amount,
        fx_disclosure_for_currency,
    )


def template_path() -> Path:
    for key in ("KORE_PAYSLIP_TEMPLATE_PATH", "KORE_COLLECTIVE_TEMPLATE_PATH"):
        override = os.environ.get(key, "").strip()
        if override:
            path = Path(override)
            if path.is_file():
                return path.resolve()
    if DEFAULT_TEMPLATE_PATH.is_file():
        return DEFAULT_TEMPLATE_PATH.resolve()
    if LEGACY_TEMPLATE_PATH.is_file():
        return LEGACY_TEMPLATE_PATH.resolve()
    return DEFAULT_TEMPLATE_PATH


def sync_bundled_payslip_template() -> Path:
    """Copy operator template into repo assets when KORE_PAYSLIP_TEMPLATE_PATH is set."""
    src = template_path()
    if src.name.lower() != PAYSLIP_TEMPLATE_FILENAME.lower():
        return src
    override = os.environ.get("KORE_PAYSLIP_TEMPLATE_PATH", "").strip()
    if not override:
        return src
    master = Path(override)
    if not master.is_file():
        return src
    master = master.resolve()
    if master == src.resolve():
        return src
    DEFAULT_TEMPLATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(master, DEFAULT_TEMPLATE_PATH)
    return DEFAULT_TEMPLATE_PATH.resolve()


_word_pdf_app: Any = None


def _word_pdf_application():
    global _word_pdf_app
    if _word_pdf_app is not None:
        return _word_pdf_app
    import win32com.client  # type: ignore

    _word_pdf_app = win32com.client.Dispatch("Word.Application")
    _word_pdf_app.Visible = False
    return _word_pdf_app


def close_word_pdf_application() -> None:
    global _word_pdf_app
    if _word_pdf_app is None:
        return
    try:
        _word_pdf_app.Quit()
    except Exception:
        pass
    _word_pdf_app = None


def convert_payslip_docx_to_pdf(docx_path: Path, pdf_path: Path) -> bool:
    """Render PDF from generated DOCX (preserves Urban Hub template branding)."""
    import subprocess

    docx_path = Path(docx_path)
    pdf_path = Path(pdf_path)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    soffice = _find_soffice_executable()
    if soffice:
<<<<<<< HEAD
        proc = subprocess.run(
            [
                soffice,
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                str(pdf_path.parent),
                str(docx_path.resolve()),
            ],
            capture_output=True,
            text=True,
            timeout=90,
        )
        produced = pdf_path.parent / f"{docx_path.stem}.pdf"
        if produced.is_file():
            if produced.resolve() != pdf_path.resolve():
                pdf_path.unlink(missing_ok=True)
                produced.replace(pdf_path)
            return pdf_path.is_file()
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "").strip()
            if err:
                print(f"  WARN LibreOffice: {docx_path.name}: {err[:160]}", file=sys.stderr)
=======
        # LibreOffice needs a writable HOME for its per-user profile (dconf,
        # registrymodifications, etc). The crm-portal container runtime user
        # (uid 1001) does not own /home/crm, so point UserInstallation at a
        # process-scoped temp dir to keep the conversion self-contained.
        lo_profile = Path(tempfile.mkdtemp(prefix="lo_profile_"))
        try:
            env = os.environ.copy()
            env["HOME"] = str(lo_profile)
            proc = subprocess.run(
                [
                    soffice,
                    f"-env:UserInstallation=file://{lo_profile}",
                    "--headless",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    str(pdf_path.parent),
                    str(docx_path.resolve()),
                ],
                capture_output=True,
                text=True,
                timeout=90,
                env=env,
            )
            produced = pdf_path.parent / f"{docx_path.stem}.pdf"
            if produced.is_file():
                if produced.resolve() != pdf_path.resolve():
                    pdf_path.unlink(missing_ok=True)
                    produced.replace(pdf_path)
                return pdf_path.is_file()
            if proc.returncode != 0:
                err = (proc.stderr or proc.stdout or "").strip()
                if err:
                    print(
                        f"  WARN LibreOffice: {docx_path.name}: {err[:160]}",
                        file=sys.stderr,
                    )
        finally:
            shutil.rmtree(lo_profile, ignore_errors=True)
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    use_word = os.environ.get("KORENET_PAYSLIP_PDF_USE_WORD", "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )
    if use_word:
        try:
            word = _word_pdf_application()
            doc = word.Documents.Open(str(docx_path.resolve()))
            doc.SaveAs(str(pdf_path.resolve()), FileFormat=17)
            doc.Close(False)
            return pdf_path.is_file()
        except Exception:
            pass
    return False


def _is_urbun_payslip_template(src: Path) -> bool:
    return src.name.lower() == PAYSLIP_TEMPLATE_FILENAME.lower()


def _format_pay_date_display(pay_date: str) -> str:
    raw = (pay_date or "").strip()
    if not raw:
        return datetime.now(timezone.utc).strftime("%d %B %Y")
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(raw[:10], fmt).strftime("%d %B %Y")
        except ValueError:
            continue
    return raw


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
    statutory_deductions: Optional[list[dict[str, Any]]] = None,
) -> Dict[str, str]:
    """Map CRM payroll profile (+ optional funding vault) to template placeholders."""
    emp = profile.get("employee") or {}
    benefits = profile.get("benefits") or []
    ccy = (emp.get("currency") or "USD").upper()
    salary_raw = float(emp.get("salary_usd") or 0)
<<<<<<< HEAD
    amount_to_payroll_currency, fmt_benefit_amount_display, fmt_local_amount, fx_disclosure_for_currency = (
        _import_letter_fx()
    )
=======
    (
        amount_to_payroll_currency,
        fmt_benefit_amount_display,
        fmt_local_amount,
        fx_disclosure_for_currency,
    ) = _import_letter_fx()
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    salary_local, _ = amount_to_payroll_currency(salary_raw, ccy)
    now = datetime.now(timezone.utc)
    period_label = (pay_run or {}).get("period_label") or now.strftime("%B %Y")
    pay_date = str((pay_run or {}).get("value_date") or now.strftime("%Y-%m-%d"))

    cash_benefits = [
        b for b in benefits if b.get("value_type") not in ("SERVICE", "TOKEN_GRANT")
    ]
    total_benefits = 0.0
    for b in cash_benefits:
        if b.get("value_type") == "PCT_SALARY":
            total_benefits += round(
                salary_raw * float(b.get("pct_salary") or 0) / 100, 2
            )
        else:
            total_benefits += float(b.get("effective_value_usd") or 0)
    total_benefits_local, _ = amount_to_payroll_currency(total_benefits, ccy)
<<<<<<< HEAD
    tax_jurisdiction = str((pay_run or {}).get("tax_jurisdiction") or "")
    stat_summary: Dict[str, Any] = dict((pay_run or {}).get("statutory_summary") or {})
    if statutory_deductions is None and (pay_run or {}).get("statutory_deductions") is None:
=======
    gross_local = salary_local + total_benefits_local
    tax_jurisdiction = str((pay_run or {}).get("tax_jurisdiction") or "")
    if (
        statutory_deductions is None
        and (pay_run or {}).get("statutory_deductions") is None
    ):
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
        try:
            from payroll_sovereign_policy import compute_payslip_statutory_deductions

            statutory_deductions, stat_summary = compute_payslip_statutory_deductions(
                profile, funding_vault=funding
            )
<<<<<<< HEAD
            tax_jurisdiction = str(stat_summary.get("tax_jurisdiction") or tax_jurisdiction)
        except Exception:
            statutory_deductions = []
            stat_summary = {}
=======
            tax_jurisdiction = str(
                stat_summary.get("tax_jurisdiction") or tax_jurisdiction
            )
        except Exception:
            statutory_deductions = []
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    elif not tax_jurisdiction:
        try:
            from korenet_infrastructure.sovereign.payroll_compliance_settlement import (
                resolve_paying_account,
                resolve_payslip_tax_jurisdiction,
            )
<<<<<<< HEAD
=======

>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
            paying = resolve_paying_account(funding or {})
            tax_jurisdiction = resolve_payslip_tax_jurisdiction(ccy, paying)
        except Exception:
            tax_jurisdiction = ""
<<<<<<< HEAD
    from payroll_sovereign_policy import (
        payslip_withhold_at_source,
        resolve_payslip_disbursement_local,
    )

    withhold = payslip_withhold_at_source()
    deduction_rows = statutory_deductions or (pay_run or {}).get("statutory_deductions") or []
    gross_additive = bool(stat_summary.get("gross_additive")) or any(
        str(r.get("additive") or "").lower() in ("1", "true", "yes")
        for r in deduction_rows
    )
    if not gross_additive and deduction_rows and not withhold:
        gross_additive = True

    total_deductions_local = Decimal("0")
    total_tax_added_local = Decimal("0")
    deduction_lines: List[str] = []
    deduction_display: List[Dict[str, str]] = []
    tax_addition_display: List[Dict[str, str]] = []
    for row in deduction_rows:
        amt = Decimal(str(row.get("amount") or 0))
        label = str(row.get("label") or row.get("tax_type") or "Deduction")
        amt_fmt = fmt_local_amount(ccy, float(amt))
        if gross_additive and not withhold:
            total_tax_added_local += amt
            tax_addition_display.append({"label": label, "amount": amt_fmt})
            deduction_lines.append(f"{label} (on net): {amt_fmt}")
        else:
            total_deductions_local += amt
            deduction_lines.append(f"{label}: {amt_fmt}")
            if amt > 0:
                deduction_display.append({"label": label, "amount": amt_fmt})

    disbursement_local = resolve_payslip_disbursement_local(
        emp,
        pay_run=pay_run,
        amount_to_payroll_currency=amount_to_payroll_currency,
    )
    if withhold:
        gross_local = salary_local + total_benefits_local
        net_local = gross_local - float(total_deductions_local)
        if net_local < 0:
            net_local = 0.0
    elif gross_additive:
        net_local = disbursement_local
        if stat_summary.get("gross_local") is not None:
            gross_local = float(stat_summary["gross_local"])
        else:
            gross_local = net_local + float(total_tax_added_local)
    else:
        gross_local = disbursement_local
        net_local = disbursement_local
=======
    deduction_rows = (
        statutory_deductions or (pay_run or {}).get("statutory_deductions") or []
    )
    total_deductions_local = Decimal("0")
    deduction_lines: List[str] = []
    deduction_display: List[Dict[str, str]] = []
    for row in deduction_rows:
        amt = Decimal(str(row.get("amount") or 0))
        total_deductions_local += amt
        label = str(row.get("label") or row.get("tax_type") or "Deduction")
        amt_fmt = fmt_local_amount(ccy, float(amt))
        deduction_lines.append(f"{label}: {amt_fmt}")
        if amt > 0:
            deduction_display.append({"label": label, "amount": amt_fmt})
    net_local = gross_local - float(total_deductions_local)
    if net_local < 0:
        net_local = 0.0
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    fx_disclosure = fx_disclosure_for_currency(ccy)

    from payroll_sovereign_policy import (
        resolve_payroll_destination_account,
        select_payroll_currency_account,
    )

<<<<<<< HEAD
    to_account = select_payroll_currency_account(
        emp, emp.get("linked_accounts")
    ) or resolve_payroll_destination_account(emp) or (
        (pay_run or {}).get("beneficiary_account") or ""
=======
    to_account = (
        select_payroll_currency_account(emp, emp.get("linked_accounts"))
        or resolve_payroll_destination_account(emp)
        or ((pay_run or {}).get("beneficiary_account") or "")
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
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

<<<<<<< HEAD
    salary_label = "Net salary (as paid)" if not withhold else "Basic salary"
    primary_earnings = disbursement_local if not withhold else salary_local
    earnings_rows: List[Dict[str, str]] = [
        {"label": salary_label, "amount": fmt_local_amount(ccy, primary_earnings)},
    ]
    if gross_additive and not withhold:
        earnings_rows.extend(tax_addition_display)
=======
    earnings_rows: List[Dict[str, str]] = [
        {"label": "Basic salary", "amount": fmt_local_amount(ccy, salary_local)},
    ]
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    ben_lines: List[str] = []
    for b in cash_benefits:
        vtype = b.get("value_type") or ""
        if vtype == "PCT_SALARY":
            val = round(salary_raw * float(b.get("pct_salary") or 0) / 100, 2)
        else:
            val = float(b.get("effective_value_usd") or 0)
        val_local, _ = amount_to_payroll_currency(val, ccy)
        period = "year" if vtype == "ANNUAL_LUMP" else "month"
        amt_str = fmt_local_amount(ccy, val_local)
<<<<<<< HEAD
        if withhold:
            earnings_rows.append({"label": str(b.get("name") or "Benefit"), "amount": amt_str})
=======
        earnings_rows.append(
            {"label": str(b.get("name") or "Benefit"), "amount": amt_str}
        )
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
        ben_lines.append(
            f"{b.get('name', 'Benefit')}: {fmt_benefit_amount_display(val, ccy, period=period)}"
        )
    for b in benefits:
        if b.get("value_type") == "SERVICE":
            ben_lines.append(f"{b.get('name', 'Service')}: Included (non-cash)")
        elif b.get("value_type") == "TOKEN_GRANT":
            amt = int(float(b.get("token_amount") or 0))
            ben_lines.append(f"{b.get('name', 'Token')}: {amt:,} KORE / yr")

    pay_date_display = _format_pay_date_display(pay_date)

    employer = os.environ.get(
        "KORENET_PAYROLL_EMPLOYER_OF_RECORD", "KORE COLLECTIVE (PTY) LTD"
    )
    if funding and funding.get("employer_of_record"):
        employer = str(funding["employer_of_record"])

    return {
        "employee_name": str(emp.get("full_name") or ""),
        "employee_id": str(emp.get("employee_id") or ""),
        "position": str(emp.get("position") or ""),
        "department": str(emp.get("department") or "KoreNet"),
        "employer_of_record": employer,
<<<<<<< HEAD
        "tax_jurisdiction": tax_jurisdiction or str((funding or {}).get("jurisdiction") or "ZA"),
=======
        "tax_jurisdiction": tax_jurisdiction
        or str((funding or {}).get("jurisdiction") or "ZA"),
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
        "start_date": str(emp.get("start_date") or "—"),
        "earnings_rows": earnings_rows,
        "payroll_currency": ccy,
        "period_label": period_label,
        "pay_date": pay_date,
        "pay_date_display": pay_date_display,
        "base_salary": fmt_local_amount(ccy, salary_local),
        "gross_total": fmt_local_amount(ccy, gross_local),
<<<<<<< HEAD
        "gross_total_label": (
            "Gross (net + tax)" if gross_additive and not withhold else "Gross earnings"
        ),
        "net_pay": fmt_local_amount(ccy, net_local),
        "total_deductions": fmt_local_amount(ccy, float(total_deductions_local)),
        "total_tax_added": fmt_local_amount(ccy, float(total_tax_added_local)),
        "gross_additive": gross_additive and not withhold,
        "deductions_summary": "\n".join(deduction_lines) if deduction_lines else "None",
        "deduction_rows": deduction_display,
        "tax_addition_rows": tax_addition_display,
=======
        "net_pay": fmt_local_amount(ccy, net_local),
        "total_deductions": fmt_local_amount(ccy, float(total_deductions_local)),
        "deductions_summary": "\n".join(deduction_lines) if deduction_lines else "None",
        "deduction_rows": deduction_display,
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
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


def _find_soffice_executable() -> Optional[str]:
    found = shutil.which("soffice") or shutil.which("libreoffice")
    if found:
        return found
    for candidate in (
        Path(r"C:\Program Files\LibreOffice\program\soffice.exe"),
        Path(r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"),
    ):
        if candidate.is_file():
            return str(candidate)
    return None


<<<<<<< HEAD
def render_payslip_html(ctx: Dict[str, Any], funding: Optional[Dict[str, Any]] = None) -> str:
=======
def render_payslip_html(
    ctx: Dict[str, Any], funding: Optional[Dict[str, Any]] = None
) -> str:
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    """Branded HTML payslip (earnings, deductions, net pay sections)."""
    funding = funding or {}
    earnings = ctx.get("earnings_rows") or []
    earn_html = "".join(
        f"<tr><td>{r['label']}</td><td style='text-align:right'>{r['amount']}</td></tr>"
        for r in earnings
    )
    ded_html = "".join(
        f"<tr><td>{r.get('label','')}</td>"
        f"<td style='text-align:right'>{r.get('amount','')}</td></tr>"
        for r in ctx.get("deduction_rows") or []
    )
<<<<<<< HEAD
    if ctx.get("gross_additive"):
        for r in ctx.get("tax_addition_rows") or []:
            ded_html += (
                f"<tr><td>{r.get('label','')}</td>"
                f"<td style='text-align:right'>{r.get('amount','')}</td></tr>"
            )
=======
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    if not ded_html:
        ded_html = (
            "<tr><td colspan='2' style='color:#94a3b8'>"
            "No statutory withholdings this period</td></tr>"
        )
<<<<<<< HEAD
    fx_note = (
        f"<br/><i>{ctx['fx_disclosure']}</i>" if ctx.get("fx_disclosure") else ""
    )
=======
    fx_note = f"<br/><i>{ctx['fx_disclosure']}</i>" if ctx.get("fx_disclosure") else ""
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    jurisdiction = ctx.get("tax_jurisdiction") or funding.get("jurisdiction") or "ZA"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Payslip — {ctx['employee_name']} — {ctx['period_label']}</title>
<style>
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  body {{ font-family:'Segoe UI',Arial,sans-serif; background:#fff; color:#1e293b; font-size:11px; }}
  .page {{ max-width:820px; margin:0 auto; }}
  .body {{ padding:6px 10px 10px; }}
  .info-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:6px 14px; margin-bottom:8px; }}
  .info-block h4 {{ font-size:8px; text-transform:uppercase; color:#64748b; margin-bottom:2px; }}
  .info-block p {{ font-size:11px; font-weight:600; }}
  .info-block .sub {{ font-size:10px; font-weight:400; color:#64748b; }}
  .section-title {{ font-size:8px; font-weight:700; text-transform:uppercase; color:#1a56a0;
    margin:6px 0 3px; border-bottom:1px solid #1a56a0; }}
  table {{ width:100%; border-collapse:collapse; margin-bottom:3px; }}
  th {{ background:#f1f5f9; font-size:8px; text-transform:uppercase; color:#475569;
    padding:3px 6px; text-align:left; }}
  th.amt {{ text-align:right; }}
  td {{ padding:3px 6px; font-size:10px; border-bottom:1px solid #e2e8f0; }}
  td.amt {{ text-align:right; font-variant-numeric:tabular-nums; }}
  tr.subtotal td {{ font-weight:600; background:#f8fafc; }}
  tr.gross td {{ font-weight:700; background:#eff6ff; color:#1a56a0; }}
  tr.net td {{ font-weight:800; background:#0f172a; color:#fff; }}
  tr.net td.amt {{ color:#c9a96e; }}
  .payment {{ font-size:12px; color:#475569; }}
  .footer {{ border-top:1px solid #e2e8f0; padding:4px 10px; font-size:8px; color:#94a3b8; }}
  @media print {{ @page {{ margin:0.3in 0.4in; }} }}
</style>
</head>
<body>
<div class="page">
  <div class="body">
    <div class="info-grid">
      <div class="info-block">
        <h4>Employee</h4>
        <p>{ctx['employee_name']}</p>
        <div class="sub">{ctx['employee_id']}</div>
      </div>
      <div class="info-block">
        <h4>Position</h4>
        <p>{ctx['position']}</p>
        <div class="sub">{ctx['department']}</div>
      </div>
      <div class="info-block">
        <h4>Pay period</h4>
        <p>{ctx['period_label']}</p>
        <div class="sub">Pay date: {ctx['pay_date_display']}</div>
      </div>
      <div class="info-block">
        <h4>Tax jurisdiction</h4>
        <p>{jurisdiction}</p>
        <div class="sub">{ctx['payroll_currency']} · {ctx['employer_of_record']}</div>
      </div>
    </div>

    <div class="section-title">Earnings</div>
    <table>
      <thead><tr><th>Description</th><th class="amt">Amount</th></tr></thead>
      <tbody>{earn_html}
<<<<<<< HEAD
        <tr class="gross"><td>{ctx.get('gross_total_label', 'Gross earnings')}</td><td class="amt">{ctx['gross_total']}</td></tr>
=======
        <tr class="gross"><td>Gross earnings</td><td class="amt">{ctx['gross_total']}</td></tr>
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
      </tbody>
    </table>

    <div class="section-title">Deductions</div>
    <table>
      <thead><tr><th>Description</th><th class="amt">Amount</th></tr></thead>
      <tbody>{ded_html}
        <tr class="subtotal"><td>Total deductions</td><td class="amt">{ctx['total_deductions']}</td></tr>
      </tbody>
    </table>

    <div class="section-title">Net pay</div>
    <table>
      <tbody>
        <tr class="net"><td>Net pay (amount paid to employee)</td><td class="amt">{ctx['net_pay']}</td></tr>
      </tbody>
    </table>

    <div class="section-title">Payment</div>
    <table>
      <tbody>
        <tr><td>Purpose</td><td class="amt">{ctx['purpose_code']}</td></tr>
        <tr><td>From</td><td class="amt">{ctx['from_bank']} · {ctx['from_account_masked']}</td></tr>
        <tr><td>To</td><td class="amt">{ctx['to_bank'] or '—'} · {ctx['to_account_masked']}</td></tr>
      </tbody>
    </table>
    <p style="font-size:8px;color:#94a3b8;margin-top:6px">
<<<<<<< HEAD
      <i>{"Net pay is the amount paid. Gross = net + statutory tax (tax on top of net). "
      if ctx.get("gross_additive") else
      "Net pay = gross earnings minus statutory withholdings. "}
      Jurisdiction: {jurisdiction}. Employee disbursement is net pay only.</i>{fx_note}
=======
      <i>Net pay = gross earnings minus statutory withholdings. Jurisdiction: {jurisdiction}.
      Employee disbursement is net pay only; authority remittances are separate.</i>{fx_note}
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    </p>
  </div>
  <div class="footer">
    <span>Kore Collective · KoreNet Sovereign Payroll</span>
    <span>Generated {ctx['generated_at']}</span>
  </div>
</div>
</body>
</html>"""


def _patch_template_header_dates(docx_path: Path, pay_date_display: str) -> None:
    """Update header dates, compact page margins, and collapse empty header whitespace."""
    from lxml import etree

    compact_pgmar = (
        '<w:pgMar w:top="0" w:right="720" w:bottom="144" w:left="720" '
        'w:header="1000" w:footer="288" w:gutter="0"/>'
    )
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    ns = {"w": w_ns}
    tmp = docx_path.with_suffix(".patched.docx")

    def _para_has_content(para: etree._Element) -> bool:
        for node in para.iter():
            if node.tag == f"{{{w_ns}}}t" and (node.text or "").strip():
                return True
            if node.tag in {
                f"{{{w_ns}}}drawing",
                f"{{{w_ns}}}pict",
                f"{{{w_ns}}}txbxContent",
            }:
                return True
        return False

    def _collapse_empty_top_level_paragraphs(header_xml: str) -> str:
        root = etree.fromstring(header_xml.encode("utf-8"))
        for para in root.findall("w:p", ns):
            if _para_has_content(para):
                continue
            p_pr = para.find("w:pPr", ns)
            if p_pr is None:
                p_pr = etree.SubElement(para, f"{{{w_ns}}}pPr")
                para.insert(0, p_pr)
            spacing = p_pr.find("w:spacing", ns)
            if spacing is None:
                spacing = etree.SubElement(p_pr, f"{{{w_ns}}}spacing")
            spacing.set(f"{{{w_ns}}}before", "0")
            spacing.set(f"{{{w_ns}}}after", "0")
            spacing.set(f"{{{w_ns}}}line", "20")
            spacing.set(f"{{{w_ns}}}lineRule", "exact")
        body = etree.tostring(root, encoding="utf-8", xml_declaration=True)
        return body.decode("utf-8")

    with zipfile.ZipFile(docx_path, "r") as zin:
        with zipfile.ZipFile(tmp, "w") as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "word/document.xml":
                    xml = data.decode("utf-8", errors="replace")
                    xml = re.sub(r"<w:pgMar[^/]+/>", compact_pgmar, xml)
                    data = xml.encode("utf-8")
                elif item.filename.startswith("word/header") and item.filename.endswith(
                    ".xml"
                ):
                    xml = data.decode("utf-8", errors="replace")
                    xml = re.sub(
                        r"(<w:t[^>]*>)\d{1,2}\s+\w+\s+\d{4}(</w:t>)",
                        rf"\g<1>{pay_date_display}\g<2>",
                        xml,
                    )
<<<<<<< HEAD
=======
                    # Convert any live DATE field into a static QUOTE so the
                    # renderer (LibreOffice / Word) does NOT replace the cached
                    # text with today's date when opening the document.
                    xml = re.sub(
                        r"(<w:instrText[^>]*>)\s*DATE\s+[^<]*?(</w:instrText>)",
                        rf'\g<1> QUOTE "{pay_date_display}" \g<2>',
                        xml,
                    )
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
                    data = _collapse_empty_top_level_paragraphs(xml).encode("utf-8")
                zout.writestr(item, data)
    try:
        tmp.replace(docx_path)
    except OSError:
        if tmp.is_file():
            docx_path.unlink(missing_ok=True)
            tmp.replace(docx_path)


def _docx_body_anchor(doc) -> Any:
    return doc.element.body[-1]


def _docx_insert_before_footer(doc, element: Any) -> None:
    body = doc.element.body
    sect_pr = body[-1]
    body.insert(list(body).index(sect_pr), element)


def _docx_shade_cell(cell: Any, fill: str) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(shd)


def _docx_set_cell_text(
    cell: Any,
    text: str,
    *,
    bold: bool = False,
    align_right: bool = False,
    size_pt: int = 10,
) -> None:
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt

    cell.text = ""
    para = cell.paragraphs[0]
    if align_right:
        para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = para.add_run(text)
    run.bold = bold
    run.font.size = Pt(size_pt)


def _docx_prepare_template_body(doc: Any) -> None:
    """Remove empty body content and tighten margins so content fits one page."""
    from docx.shared import Inches

    body = doc.element.body
    sect_pr = body[-1]
    for child in list(body):
        if child is sect_pr:
            continue
        body.remove(child)
    for section in doc.sections:
        section.top_margin = Inches(0)
        section.bottom_margin = Inches(0.15)
        section.left_margin = Inches(0.5)
        section.right_margin = Inches(0.5)
        section.header_distance = Inches(0)
        section.footer_distance = Inches(0.15)


def _docx_add_section_heading(doc: Any, title: str) -> None:
    from docx.shared import Pt, RGBColor

    para = doc.add_paragraph()
    para.paragraph_format.space_before = Pt(1)
    para.paragraph_format.space_after = Pt(0)
    run = para.add_run(title.upper())
    run.bold = True
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(0x1A, 0x56, 0xA0)
    _docx_insert_before_footer(doc, para._p)


def _docx_add_amounts_table(
    doc: Any,
    headers: Tuple[str, str],
    rows: List[Tuple[str, str]],
    *,
    emphasis: Optional[set[str]] = None,
) -> None:
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt

    emphasis = emphasis or set()
    table = doc.add_table(rows=1 + len(rows), cols=2)
    table.style = "Table Grid"
    table.autofit = False
    table.columns[0].width = Inches(3.35)
    table.columns[1].width = Inches(2.15)
    _docx_set_cell_text(table.rows[0].cells[0], headers[0], bold=True, size_pt=9)
    _docx_set_cell_text(
        table.rows[0].cells[1], headers[1], bold=True, align_right=True, size_pt=9
    )
    _docx_shade_cell(table.rows[0].cells[0], "E8EEF4")
    _docx_shade_cell(table.rows[0].cells[1], "E8EEF4")
    for idx, (label, amount) in enumerate(rows, start=1):
        row = table.rows[idx]
        is_em = label in emphasis
        _docx_set_cell_text(row.cells[0], label, bold=is_em, size_pt=10 if is_em else 9)
        _docx_set_cell_text(
<<<<<<< HEAD
            row.cells[1], amount, bold=is_em, align_right=True, size_pt=10 if is_em else 9
=======
            row.cells[1],
            amount,
            bold=is_em,
            align_right=True,
            size_pt=10 if is_em else 9,
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
        )
        if is_em:
            _docx_shade_cell(row.cells[0], "EFF6FF")
            _docx_shade_cell(row.cells[1], "EFF6FF")
    _docx_insert_before_footer(doc, table._tbl)


def _docx_add_info_grid(doc: Any, ctx: Dict[str, Any]) -> None:
    from docx.shared import Pt

    table = doc.add_table(rows=3, cols=2)
    table.style = "Table Grid"
    tax_jur = ctx.get("tax_jurisdiction") or ""
    grid = [
        [
            ("Employee", f"{ctx['employee_name']} · {ctx['employee_id']}"),
            ("Position", f"{ctx['position']} · {ctx['department']}"),
        ],
        [
<<<<<<< HEAD
            ("Employer", str(ctx.get("employer_of_record") or "KORE COLLECTIVE (PTY) LTD")),
=======
            (
                "Employer",
                str(ctx.get("employer_of_record") or "KORE COLLECTIVE (PTY) LTD"),
            ),
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
            (
                "Pay period",
                f"{ctx['period_label']} · {ctx['pay_date_display']}",
            ),
        ],
        [
            ("Pay currency", f"{ctx['payroll_currency']}"),
            (
                "Tax jurisdiction",
                tax_jur or "—",
            ),
        ],
    ]
    for r_idx, row_data in enumerate(grid):
        for c_idx, (label, value) in enumerate(row_data):
            cell = table.rows[r_idx].cells[c_idx]
            cell.text = ""
            r0 = cell.paragraphs[0].add_run(f"{label}\n")
            r0.bold = True
            r0.font.size = Pt(7)
            r1 = cell.add_paragraph().add_run(value)
            r1.font.size = Pt(8)
            _docx_shade_cell(cell, "F8FAFC")
    _docx_insert_before_footer(doc, table._tbl)


def _populate_payslip_template_body(doc: Any, ctx: Dict[str, Any]) -> None:
    """Fill Urban Hub Payslip_Template.docx with structured payslip sections."""
    from docx.shared import Pt

    _docx_prepare_template_body(doc)
    _docx_add_info_grid(doc, ctx)

    earn_rows = [
        (str(r.get("label") or ""), str(r.get("amount") or ""))
        for r in ctx.get("earnings_rows") or []
    ]
    if not earn_rows:
        earn_rows = [("Basic salary", ctx["base_salary"])]
<<<<<<< HEAD
    gross_label = str(ctx.get("gross_total_label") or "Gross earnings")
    earn_rows.append((gross_label, ctx["gross_total"]))
=======
    earn_rows.append(("Gross earnings", ctx["gross_total"]))
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    _docx_add_section_heading(doc, "Earnings")
    _docx_add_amounts_table(
        doc,
        ("Description", "Amount"),
        earn_rows,
<<<<<<< HEAD
        emphasis={gross_label},
    )

    if ctx.get("gross_additive"):
        ded_rows = [
            (str(r.get("label") or "Tax"), str(r.get("amount") or ""))
            for r in ctx.get("tax_addition_rows") or []
        ]
        if not ded_rows:
            ded_rows = [("Statutory tax (on net)", "—")]
        ded_rows.append(("Total tax (added to net)", ctx["total_tax_added"]))
        ded_heading = "Statutory tax (on net)"
        ded_emphasis = {"Total tax (added to net)"}
    else:
        ded_rows = [
            (str(r.get("label") or "Deduction"), str(r.get("amount") or ""))
            for r in ctx.get("deduction_rows") or []
        ]
        if not ded_rows:
            ded_rows = [("No statutory withholdings", "—")]
        ded_rows.append(("Total deductions", ctx["total_deductions"]))
        ded_heading = "Deductions"
        ded_emphasis = {"Total deductions"}
    _docx_add_section_heading(doc, ded_heading)
=======
        emphasis={"Gross earnings"},
    )

    ded_rows = [
        (str(r.get("label") or "Deduction"), str(r.get("amount") or ""))
        for r in ctx.get("deduction_rows") or []
    ]
    if not ded_rows:
        ded_rows = [("No statutory withholdings", "—")]
    ded_rows.append(("Total deductions", ctx["total_deductions"]))
    _docx_add_section_heading(doc, "Deductions")
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    _docx_add_amounts_table(
        doc,
        ("Description", "Amount"),
        ded_rows,
<<<<<<< HEAD
        emphasis=ded_emphasis,
=======
        emphasis={"Total deductions"},
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    )

    _docx_add_section_heading(doc, "Net pay")
    _docx_add_amounts_table(
        doc,
        ("Description", "Amount"),
        [("Net pay (paid to employee)", ctx["net_pay"])],
        emphasis={"Net pay (paid to employee)"},
    )

    pay_rows = [
        ("Purpose", ctx["purpose_code"]),
        ("From", f"{ctx['from_bank']} · {ctx['from_account_masked']}"),
        ("To", f"{ctx['to_bank'] or '—'} · {ctx['to_account_masked']}"),
    ]
    _docx_add_section_heading(doc, "Payment")
    _docx_add_amounts_table(doc, ("Field", "Value"), pay_rows)

    note = doc.add_paragraph()
    note.paragraph_format.space_before = Pt(2)
<<<<<<< HEAD
    if ctx.get("gross_additive"):
        note_text = (
            "Net pay is amount paid. Gross = net + statutory tax (tax on top of net). "
            f"Jurisdiction: {ctx.get('tax_jurisdiction') or '—'}."
        )
    else:
        note_text = (
            "Net pay = gross minus statutory withholdings (jurisdiction: "
            f"{ctx.get('tax_jurisdiction') or '—'}). Employee paid net only."
        )
    nrun = note.add_run(note_text)
=======
    nrun = note.add_run(
        "Net pay = gross minus statutory withholdings (jurisdiction: "
        f"{ctx.get('tax_jurisdiction') or '—'}). Employee paid net only."
    )
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    nrun.font.size = Pt(7)
    _docx_insert_before_footer(doc, note._p)


def _apply_mandate_template_body(doc, ctx: Dict[str, str]) -> None:
    """Legacy Kore_Collective_Template.docx body replacement."""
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
        f"Employee: {ctx['employee_name']}",
        f"Employee ID: {ctx['employee_id']}",
        f"Gross total: {ctx['gross_total']}",
        f"Total deductions: {ctx['total_deductions']}",
        f"Net pay: {ctx['net_pay']}",
    ]

    body_start = title_idx + 1
    body_end = sig_start
    slot_count = max(0, body_end - body_start)
    for offset in range(slot_count):
        idx = body_start + offset
<<<<<<< HEAD
        doc.paragraphs[idx].text = body_lines[offset] if offset < len(body_lines) else ""
=======
        doc.paragraphs[idx].text = (
            body_lines[offset] if offset < len(body_lines) else ""
        )
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295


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
        raise FileNotFoundError(f"Payslip template not found: {src}")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, output_path)

    ctx = build_payslip_context(
        profile,
        funding=funding,
        pay_run=pay_run,
        sovereign_registration_number=sovereign_registration_number,
    )

    doc = Document(str(output_path))
    if _is_urbun_payslip_template(src):
        _populate_payslip_template_body(doc, ctx)
        doc.save(str(output_path))
        _patch_template_header_dates(output_path, ctx["pay_date_display"])
    else:
        mapping = {k: v for k, v in ctx.items() if isinstance(v, str)}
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
    """PDF fallback when LibreOffice is unavailable."""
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
        Paragraph("<b>KORE COLLECTIVE</b>", title),
        Paragraph(f"<b>PAYSLIP</b> — {ctx['period_label']}", title),
        Spacer(1, 6),
        Paragraph(
            f"{ctx['employee_name']} ({ctx['employee_id']}) · {ctx['pay_date_display']}",
            cell,
        ),
        Spacer(1, 10),
    ]

<<<<<<< HEAD
    def _amt_table(section: str, rows: List[List[str]], *, bold_last: bool = False) -> None:
=======
    def _amt_table(
        section: str, rows: List[List[str]], *, bold_last: bool = False
    ) -> None:
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
        story.append(Paragraph(f"<b>{section}</b>", title))
        data = [
            [
                Paragraph(f"<b>{r[0]}</b>", cell),
<<<<<<< HEAD
                Paragraph(f"<b>{r[1]}</b>" if bold_last and i == len(rows) - 1 else r[1], cell),
=======
                Paragraph(
                    f"<b>{r[1]}</b>" if bold_last and i == len(rows) - 1 else r[1], cell
                ),
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
            ]
            for i, r in enumerate(rows)
        ]
        t = Table(data, colWidths=[58 * mm, 112 * mm])
        t.setStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
            ]
        )
        story.append(t)
        story.append(Spacer(1, 6))

    earn = [
        [r["label"], r["amount"]]
<<<<<<< HEAD
        for r in ctx.get("earnings_rows") or [{"label": "Basic salary", "amount": ctx["base_salary"]}]
    ]
    earn.append([ctx.get("gross_total_label", "Gross earnings"), ctx["gross_total"]])
    _amt_table("Earnings", earn, bold_last=True)

    if ctx.get("gross_additive"):
        ded = [[r.get("label", ""), r.get("amount", "")] for r in ctx.get("tax_addition_rows") or []]
        if not ded:
            ded = [["Statutory tax (on net)", "—"]]
        ded.append(["Total tax (added to net)", ctx["total_tax_added"]])
        _amt_table("Statutory tax (on net)", ded, bold_last=True)
    else:
        if ctx.get("deduction_rows"):
            ded = [[r.get("label", ""), r.get("amount", "")] for r in ctx["deduction_rows"]]
        else:
            ded = [["No statutory withholdings", "—"]]
        ded.append(["Total deductions", ctx["total_deductions"]])
        _amt_table("Deductions", ded, bold_last=True)
    _amt_table("Net pay", [["Net pay (paid to employee)", ctx["net_pay"]]], bold_last=True)
=======
        for r in ctx.get("earnings_rows")
        or [{"label": "Basic salary", "amount": ctx["base_salary"]}]
    ]
    earn.append(["Gross earnings", ctx["gross_total"]])
    _amt_table("Earnings", earn, bold_last=True)

    if ctx.get("deduction_rows"):
        ded = [[r.get("label", ""), r.get("amount", "")] for r in ctx["deduction_rows"]]
    else:
        ded = [["No statutory withholdings", "—"]]
    ded.append(["Total deductions", ctx["total_deductions"]])
    _amt_table("Deductions", ded, bold_last=True)
    _amt_table(
        "Net pay", [["Net pay (paid to employee)", ctx["net_pay"]]], bold_last=True
    )
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    doc.build(story)
    return output_path


<<<<<<< HEAD
=======
def generate_net_pay_payslip_artifacts(
    *,
    output_dir: Path,
    employee_id: str,
    full_name: str,
    position: str = "",
    department: str = "",
    email: str = "",
    currency: str,
    net_pay: float,
    tax_rate: float = 0.50,
    period_label: str,
    pay_date: str,
    employer_of_record: str = "KORE COLLECTIVE (PTY) LTD",
    tax_jurisdiction: str = "ZA",
    from_account: str = "",
    from_bank: str = "",
    to_account: str = "",
    to_bank: str = "",
    purpose_code: Optional[str] = None,
    sovereign_registration_number: Optional[str] = None,
    template: Optional[Path] = None,
) -> Dict[str, Any]:
    """Render a Kore Collective letterhead payslip where CRM net pay drives the math.

    Layout matches the operator-issued ``Adv_R_Thulare.pdf`` reference:

      - EARNINGS:   Net salary (CRM captured / paid) -> PAYE tax added to gross -> Gross earnings
      - DEDUCTIONS: PAYE (employees tax added on nett) (PCT%) -> Total deductions
      - NET PAY:    Net pay (paid to employee)
      - PAYMENT:    Purpose | From (bank + masked account) | To (bank + masked account)

    Currency formatting is driven by the employee's ``currency`` column (e.g. a
    ZAR row renders as ``R 825,725.00 ZAR``, a USD row as ``$ 4,000.00 USD``).
    """
    from docx import Document

    if not 0 < tax_rate < 1:
        raise ValueError(f"tax_rate must be between 0 and 1, got {tax_rate}")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    src = template or template_path()
    if not src.is_file():
        raise FileNotFoundError(f"Payslip template not found: {src}")
    if not _is_urbun_payslip_template(src):
        # Net-pay layout assumes the Urban Hub letterhead with the empty body
        # slot. Fall back to the bundled template if KORE_PAYSLIP_TEMPLATE_PATH
        # was set to the legacy mandate doc.
        src = DEFAULT_TEMPLATE_PATH

    # Filenames key off the employee's full name so the PDFs HR receives
    # are human-readable (e.g. ``Antonio_M_F_Dos_Santos.pdf``) rather than
    # opaque IDs.
    safe_id = re.sub(r"[^\w\-]", "_", str(employee_id) or "employee")
    name_for_file = (full_name or "").strip()
    if name_for_file:
        base = re.sub(r"[\s.]+", "_", name_for_file)
        base = re.sub(r"[^A-Za-z0-9_\-]", "", base)
        base = re.sub(r"_+", "_", base).strip("_-")
    else:
        base = ""
    if not base:
        base = safe_id or "employee"
    # Collision-proof on disk: when the new-hire backfill loop runs multiple
    # employees through the same ``output_dir``, two people sharing a full
    # name would otherwise produce the same path and the second invocation
    # would silently overwrite the first. Suffix with ``safe_id`` on collision.
    docx_path = output_dir / f"{base}.docx"
    pdf_path = output_dir / f"{base}.pdf"
    if (docx_path.exists() or pdf_path.exists()) and safe_id and safe_id not in base:
        suffixed = f"{base}_{safe_id}"
        docx_path = output_dir / f"{suffixed}.docx"
        pdf_path = output_dir / f"{suffixed}.pdf"

    ccy = str(currency or "USD").upper()
    net = round(float(net_pay or 0), 2)
    gross = round(net / (1.0 - tax_rate), 2)
    tax_amount = round(gross - net, 2)
    nett_pct = int(round(tax_amount * 100 / net)) if net else 0

    _, _, fmt_local_amount_fn, _ = _import_letter_fx()

    earnings_rows = [
        {
            "label": "Net salary (CRM captured / paid)",
            "amount": fmt_local_amount_fn(ccy, net),
        },
        {
            "label": "PAYE tax added to gross",
            "amount": fmt_local_amount_fn(ccy, tax_amount),
        },
    ]
    deduction_rows = [
        {
            "label": f"PAYE (employees tax added on nett) ({nett_pct}%)",
            "amount": fmt_local_amount_fn(ccy, tax_amount),
        },
    ]

    ctx: Dict[str, Any] = {
        "employee_name": str(full_name or ""),
        "employee_id": str(employee_id or ""),
        "position": str(position or ""),
        "department": str(department or "KoreNet"),
        "employer_of_record": str(employer_of_record or "KORE COLLECTIVE (PTY) LTD"),
        "tax_jurisdiction": str(tax_jurisdiction or "ZA"),
        "payroll_currency": ccy,
        "period_label": str(period_label or ""),
        "pay_date": str(pay_date or ""),
        "pay_date_display": _format_pay_date_display(str(pay_date or "")),
        "base_salary": fmt_local_amount_fn(ccy, net),
        "gross_total": fmt_local_amount_fn(ccy, gross),
        "net_pay": fmt_local_amount_fn(ccy, net),
        "total_deductions": fmt_local_amount_fn(ccy, tax_amount),
        "earnings_rows": earnings_rows,
        "deduction_rows": deduction_rows,
        "purpose_code": str(purpose_code or SOVEREIGN_SALARY_PURPOSE_CODE),
        "from_account": str(from_account or ""),
        "from_account_masked": _mask_account(str(from_account or "")),
        "from_bank": str(from_bank or "KORE COLLECTIVE (PTY) LTD"),
        "to_account": str(to_account or ""),
        "to_account_masked": _mask_account(str(to_account or "")),
        "to_bank": str(to_bank or ""),
        "kore_sovereign_registration_number": (
            sovereign_registration_number or KORE_SOVEREIGN_REGISTRATION_NUMBER
        ),
        "kore_collective_registration": KORE_COLLECTIVE_REG,
    }

    shutil.copy2(src, docx_path)
    doc = Document(str(docx_path))
    _populate_payslip_template_body(doc, ctx)
    doc.save(str(docx_path))
    _patch_template_header_dates(docx_path, ctx["pay_date_display"])

    pdf_ok = convert_payslip_docx_to_pdf(docx_path, pdf_path)

    return {
        "employee_id": str(employee_id or ""),
        "full_name": str(full_name or ""),
        "currency": ccy,
        "net_pay": f"{net:.2f}",
        "gross_pay": f"{gross:.2f}",
        "tax_amount": f"{tax_amount:.2f}",
        "tax_rate": f"{tax_rate:.2f}",
        "tax_label_pct": f"{nett_pct}",
        "docx": str(docx_path) if docx_path.is_file() else "",
        "pdf": str(pdf_path) if (pdf_ok and pdf_path.is_file()) else "",
    }


>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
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
