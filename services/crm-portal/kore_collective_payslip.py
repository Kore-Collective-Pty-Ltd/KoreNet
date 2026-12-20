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
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_PORTAL_DIR = Path(__file__).resolve().parent
PAYSLIP_TEMPLATE_FILENAME = "Payslip_Template.docx"
DEFAULT_KORE_COLLECTIVE_TEMPLATE = Path(
    r"c:\Users\BryanMaiden\OneDrive - Urban Hub\CI\Payslip_Template.docx"
)
DEFAULT_TEMPLATE_PATH = _PORTAL_DIR / "assets" / "templates" / PAYSLIP_TEMPLATE_FILENAME
LEGACY_TEMPLATE_PATH = (
    _PORTAL_DIR / "assets" / "templates" / "Kore_Collective_Template.docx"
)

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

    # Locate the directory from which ``korenet_infrastructure`` is importable.
    # The source tree nests this file 3 levels under the repo root, but the
    # container image flattens it to /app, so a fixed ``parents[2]`` index is
    # not portable. Walk the ancestry and pick the first base that contains the
    # package (falling back to whatever is already on sys.path).
    here = Path(__file__).resolve()
    for base in here.parents:
        if (base / "korenet_infrastructure").is_dir():
            if str(base) not in sys.path:
                sys.path.insert(0, str(base))
            break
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
    if DEFAULT_KORE_COLLECTIVE_TEMPLATE.is_file():
        return DEFAULT_KORE_COLLECTIVE_TEMPLATE.resolve()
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
                print(
                    f"  WARN LibreOffice: {docx_path.name}: {err[:160]}",
                    file=sys.stderr,
                )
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
    from payroll_sovereign_policy import (
        payroll_money,
        pct_salary_benefit_amount,
        to_payroll_currency,
    )

    emp = profile.get("employee") or {}
    benefits = profile.get("benefits") or []
    ccy = (emp.get("currency") or "USD").upper()
    # exact Decimal money throughout (no IEEE float arithmetic)
    salary_raw = payroll_money(emp.get("salary_usd") or 0)
    (
        amount_to_payroll_currency,
        fmt_benefit_amount_display,
        fmt_local_amount,
        fx_disclosure_for_currency,
    ) = _import_letter_fx()
    salary_local = to_payroll_currency(amount_to_payroll_currency, salary_raw, ccy)
    now = datetime.now(timezone.utc)
    period_label = (pay_run or {}).get("period_label") or now.strftime("%B %Y")
    pay_date = str((pay_run or {}).get("value_date") or now.strftime("%Y-%m-%d"))

    cash_benefits = [
        b for b in benefits if b.get("value_type") not in ("SERVICE", "TOKEN_GRANT")
    ]
    total_benefits = Decimal("0")
    for b in cash_benefits:
        if b.get("value_type") == "PCT_SALARY":
            total_benefits += pct_salary_benefit_amount(
                salary_raw, b.get("pct_salary") or 0
            )
        else:
            total_benefits += payroll_money(b.get("effective_value_usd") or 0)
    total_benefits_local = to_payroll_currency(
        amount_to_payroll_currency, total_benefits, ccy
    )
    tax_jurisdiction = str((pay_run or {}).get("tax_jurisdiction") or "")
    stat_summary: Dict[str, Any] = dict(
        (pay_run or {}).get("statutory_summary")
        or (pay_run or {}).get("compliance_summary")
        or {}
    )
    if (
        statutory_deductions is None
        and (pay_run or {}).get("statutory_deductions") is None
    ):
        try:
            from payroll_sovereign_policy import compute_payslip_statutory_deductions

            statutory_deductions, stat_summary = compute_payslip_statutory_deductions(
                profile, funding_vault=funding
            )
            tax_jurisdiction = str(
                stat_summary.get("tax_jurisdiction") or tax_jurisdiction
            )
        except Exception:
            statutory_deductions = []
            stat_summary = {}
    elif not tax_jurisdiction:
        try:
            from korenet_infrastructure.sovereign.payroll_compliance_settlement import (
                resolve_paying_account,
                resolve_payslip_tax_jurisdiction,
            )

            paying = resolve_paying_account(funding or {})
            tax_jurisdiction = resolve_payslip_tax_jurisdiction(ccy, paying)
        except Exception:
            tax_jurisdiction = ""
    from payroll_sovereign_policy import (
        payslip_withhold_at_source,
        resolve_payslip_disbursement_local,
    )

    withhold = payslip_withhold_at_source()
    deduction_rows = (
        statutory_deductions or (pay_run or {}).get("statutory_deductions") or []
    )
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
        amt = payroll_money(row.get("amount") or 0)
        label = str(row.get("label") or row.get("tax_type") or "Deduction")
        amt_fmt = fmt_local_amount(ccy, amt)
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
        net_local = gross_local - total_deductions_local
        if net_local < 0:
            net_local = Decimal("0")
    elif gross_additive:
        net_local = disbursement_local
        if stat_summary.get("gross_local") is not None:
            gross_local = payroll_money(stat_summary["gross_local"])
        else:
            gross_local = net_local + total_tax_added_local
    elif stat_summary.get("gross_local") is not None:
        net_local = disbursement_local
        gross_local = max(payroll_money(stat_summary["gross_local"]), net_local)
    else:
        gross_local = disbursement_local
        net_local = disbursement_local
    fx_disclosure = fx_disclosure_for_currency(ccy)

    from payroll_sovereign_policy import (
        resolve_payroll_destination_account,
        select_payroll_currency_account,
    )

    to_account = (
        select_payroll_currency_account(emp, emp.get("linked_accounts"))
        or resolve_payroll_destination_account(emp)
        or ((pay_run or {}).get("beneficiary_account") or "")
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

    salary_label = "Net salary (as paid)" if not withhold else "Basic salary"
    primary_earnings = disbursement_local if not withhold else salary_local
    earnings_rows: List[Dict[str, str]] = [
        {"label": salary_label, "amount": fmt_local_amount(ccy, primary_earnings)},
    ]
    if gross_additive and not withhold:
        earnings_rows.extend(tax_addition_display)
    ben_lines: List[str] = []
    for b in cash_benefits:
        vtype = b.get("value_type") or ""
        if vtype == "PCT_SALARY":
            val = pct_salary_benefit_amount(salary_raw, b.get("pct_salary") or 0)
        else:
            val = payroll_money(b.get("effective_value_usd") or 0)
        val_local = to_payroll_currency(amount_to_payroll_currency, val, ccy)
        period = "year" if vtype == "ANNUAL_LUMP" else "month"
        amt_str = fmt_local_amount(ccy, val_local)
        if withhold:
            earnings_rows.append(
                {"label": str(b.get("name") or "Benefit"), "amount": amt_str}
            )
        ben_lines.append(
            f"{b.get('name', 'Benefit')}: {fmt_benefit_amount_display(val, ccy, period=period)}"
        )
    for b in benefits:
        if b.get("value_type") == "SERVICE":
            ben_lines.append(f"{b.get('name', 'Service')}: Included (non-cash)")
        elif b.get("value_type") == "TOKEN_GRANT":
            # exact token count (legacy int(float(...)) silently truncated
            # fractional grants)
            tokens = payroll_money(b.get("token_amount") or 0)
            amt_display = (
                f"{int(tokens):,}"
                if tokens == tokens.to_integral_value()
                else f"{tokens:,f}"
            )
            ben_lines.append(f"{b.get('name', 'Token')}: {amt_display} KORE / yr")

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
        "tax_jurisdiction": tax_jurisdiction
        or str((funding or {}).get("jurisdiction") or "ZA"),
        "start_date": str(emp.get("start_date") or "—"),
        "earnings_rows": earnings_rows,
        "payroll_currency": ccy,
        "period_label": period_label,
        "pay_date": pay_date,
        "pay_date_display": pay_date_display,
        "base_salary": fmt_local_amount(ccy, salary_local),
        "gross_total": fmt_local_amount(ccy, gross_local),
        "gross_total_label": (
            "Gross (net + tax)" if gross_additive and not withhold else "Gross earnings"
        ),
        "net_pay": fmt_local_amount(ccy, net_local),
        "total_deductions": fmt_local_amount(ccy, total_deductions_local),
        "total_tax_added": fmt_local_amount(ccy, total_tax_added_local),
        "gross_additive": gross_additive and not withhold,
        "deductions_summary": "\n".join(deduction_lines) if deduction_lines else "None",
        "deduction_rows": deduction_display,
        "tax_addition_rows": tax_addition_display,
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


def render_payslip_html(
    ctx: Dict[str, Any], funding: Optional[Dict[str, Any]] = None
) -> str:
    """Branded HTML payslip (earnings, deductions, net pay sections)."""
    from html import escape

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
    if ctx.get("gross_additive"):
        for r in ctx.get("tax_addition_rows") or []:
            ded_html += (
                f"<tr><td>{r.get('label','')}</td>"
                f"<td style='text-align:right'>{r.get('amount','')}</td></tr>"
            )
    if not ded_html:
        ded_html = (
            "<tr><td colspan='2' style='color:#94a3b8'>"
            "No statutory withholdings this period</td></tr>"
        )
    fx_note = f"<br/><i>{ctx['fx_disclosure']}</i>" if ctx.get("fx_disclosure") else ""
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
        <tr class="gross"><td>{ctx.get('gross_total_label', 'Gross earnings')}</td><td class="amt">{ctx['gross_total']}</td></tr>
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
    <div class="section-title">Enrolled benefits</div>
    <p>Current CRM enrolment values; not additional payment or proof of insurer cover.</p>
    <div style="white-space:pre-wrap;overflow-wrap:anywhere">{escape(str(ctx.get('benefits_summary') or 'None'))}</div>
    <p style="font-size:8px;color:#94a3b8;margin-top:6px">
      <i>{"Net pay is the amount paid. Gross = net + statutory tax (tax on top of net). "
      if ctx.get("gross_additive") else
      "Net pay = gross earnings minus statutory withholdings. "}
      Jurisdiction: {jurisdiction}. Employee disbursement is net pay only.</i>{fx_note}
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
            row.cells[1],
            amount,
            bold=is_em,
            align_right=True,
            size_pt=10 if is_em else 9,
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
            (
                "Employer",
                str(ctx.get("employer_of_record") or "KORE COLLECTIVE (PTY) LTD"),
            ),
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
    gross_label = str(ctx.get("gross_total_label") or "Gross earnings")
    earn_rows.append((gross_label, ctx["gross_total"]))
    _docx_add_section_heading(doc, "Earnings")
    _docx_add_amounts_table(
        doc,
        ("Description", "Amount"),
        earn_rows,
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
    _docx_add_amounts_table(
        doc,
        ("Description", "Amount"),
        ded_rows,
        emphasis=ded_emphasis,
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

    _docx_add_section_heading(doc, "Enrolled benefits")
    benefits_note = doc.add_paragraph(
        "Current CRM enrolment values; not additional payment or proof of insurer cover."
    )
    _docx_insert_before_footer(doc, benefits_note._p)
    benefits_detail = doc.add_paragraph(str(ctx.get("benefits_summary") or "None"))
    _docx_insert_before_footer(doc, benefits_detail._p)

    note = doc.add_paragraph()
    note.paragraph_format.space_before = Pt(2)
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
        doc.paragraphs[idx].text = (
            body_lines[offset] if offset < len(body_lines) else ""
        )

    doc.add_paragraph("Enrolled benefits")
    doc.add_paragraph(
        "Current CRM enrolment values; not additional payment or proof of insurer cover."
    )
    doc.add_paragraph(str(ctx.get("benefits_summary") or "None"))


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
    from html import escape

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

    def _amt_table(
        section: str, rows: List[List[str]], *, bold_last: bool = False
    ) -> None:
        story.append(Paragraph(f"<b>{section}</b>", title))
        data = [
            [
                Paragraph(f"<b>{r[0]}</b>", cell),
                Paragraph(
                    f"<b>{r[1]}</b>" if bold_last and i == len(rows) - 1 else r[1], cell
                ),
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
        for r in ctx.get("earnings_rows")
        or [{"label": "Basic salary", "amount": ctx["base_salary"]}]
    ]
    earn.append([ctx.get("gross_total_label", "Gross earnings"), ctx["gross_total"]])
    _amt_table("Earnings", earn, bold_last=True)

    if ctx.get("gross_additive"):
        ded = [
            [r.get("label", ""), r.get("amount", "")]
            for r in ctx.get("tax_addition_rows") or []
        ]
        if not ded:
            ded = [["Statutory tax (on net)", "—"]]
        ded.append(["Total tax (added to net)", ctx["total_tax_added"]])
        _amt_table("Statutory tax (on net)", ded, bold_last=True)
    else:
        if ctx.get("deduction_rows"):
            ded = [
                [r.get("label", ""), r.get("amount", "")] for r in ctx["deduction_rows"]
            ]
        else:
            ded = [["No statutory withholdings", "—"]]
        ded.append(["Total deductions", ctx["total_deductions"]])
        _amt_table("Deductions", ded, bold_last=True)
    _amt_table(
        "Net pay", [["Net pay (paid to employee)", ctx["net_pay"]]], bold_last=True
    )
    story.append(Paragraph("<b>Enrolled benefits</b>", title))
    story.append(
        Paragraph(
            "Current CRM enrolment values; not additional payment or proof of insurer cover.",
            cell,
        )
    )
    for benefit_line in str(ctx.get("benefits_summary") or "None").splitlines():
        story.append(Paragraph(escape(benefit_line), cell))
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
