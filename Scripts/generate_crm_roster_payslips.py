"""Generate draft nett-pay payslips from an authenticated CRM roster export.

No payroll execution occurs. Gross pay, PAYE and statutory deductions are not
inferred from the CRM net-pay field. EMP201 remains blocked until authoritative
tax calculations, period/value date and SARS PRN are supplied.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

try:
    from Scripts.generate_crm_nett_payslips import REPORTLAB_AVAILABLE, safe_filename
except ModuleNotFoundError:
    from generate_crm_nett_payslips import REPORTLAB_AVAILABLE, safe_filename

if REPORTLAB_AVAILABLE:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def money(value: Any) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def draft_text(employee: dict[str, Any], period: str, generated_at: str) -> str:
    amount = money(employee.get("salary_usd"))
    currency = str(employee.get("currency") or "").upper()
    return "\n".join([
        "KORE COLLECTIVE - DRAFT NETT PAY PAYSLIP",
        f"Generated at: {generated_at}",
        f"Payroll period: {period}",
        "Status: DRAFT - PAYROLL NOT EXECUTED",
        "",
        f"Employee: {employee.get('full_name', '')}",
        f"Employee ID: {employee.get('employee_id', '')}",
        f"Currency: {currency}",
        f"Nett pay captured in CRM: {currency} {amount:,.2f}",
        "Gross earnings: NOT AVAILABLE FROM CRM NETT-PAY FIELD",
        "PAYE/UIF/SDL deductions: NOT CALCULATED BY THIS GENERATOR",
        "Bank ACK: NOT AVAILABLE",
        "Settlement status: NOT EXECUTED",
        "",
        "This draft is not proof of payment, tax filing, bank acceptance or beneficiary credit.",
    ]) + "\n"


def write_pdf(path: Path, employee: dict[str, Any], period: str, generated_at: str) -> bool:
    if not REPORTLAB_AVAILABLE:
        return False
    styles = getSampleStyleSheet()
    title = ParagraphStyle("Title", parent=styles["Heading1"], fontSize=15, textColor=colors.HexColor("#173f35"))
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9, leading=12)
    currency = str(employee.get("currency") or "").upper()
    amount = money(employee.get("salary_usd"))
    rows = [
        ("Employee", str(employee.get("full_name") or "")),
        ("Employee ID", str(employee.get("employee_id") or "")),
        ("Payroll period", period),
        ("Currency", currency),
        ("Nett pay captured in CRM", f"{currency} {amount:,.2f}"),
        ("Gross earnings", "Not available from CRM nett-pay field"),
        ("PAYE/UIF/SDL", "Not calculated by this generator"),
        ("Payment status", "NOT EXECUTED"),
        ("Bank ACK", "NOT AVAILABLE"),
    ]
    table = Table([[Paragraph(f"<b>{k}</b>", body), Paragraph(v, body)] for k, v in rows], colWidths=[55*mm, 110*mm])
    table.setStyle([("GRID", (0,0), (-1,-1), 0.25, colors.HexColor("#c8d3cf")), ("BACKGROUND", (0,0), (0,-1), colors.HexColor("#eef4f1")), ("VALIGN", (0,0), (-1,-1), "TOP")])
    doc = SimpleDocTemplate(str(path), pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=20*mm, bottomMargin=18*mm)
    doc.build([
        Paragraph("KORE COLLECTIVE", title),
        Paragraph("DRAFT NETT PAY PAYSLIP", title),
        Paragraph(f"Generated: {generated_at}", body), Spacer(1, 8), table, Spacer(1, 10),
        Paragraph("This draft is not proof of payment, tax filing, bank acceptance or beneficiary credit.", body),
    ])
    return True


def generate(roster_path: Path, output_dir: Path, period: str) -> dict[str, Any]:
    payload = json.loads(roster_path.read_text(encoding="utf-8"))
    employees = payload.get("employees")
    if not isinstance(employees, list) or int(payload.get("total", -1)) != len(employees):
        raise ValueError("roster export is incomplete")
    ids = [str(row.get("employee_id") or "") for row in employees]
    if len(set(ids)) != len(ids):
        raise ValueError("roster contains duplicate employee IDs")
    output_dir.mkdir(parents=True, exist_ok=True)
    statutory_dir = output_dir / "00_STATUTORY"
    payslips = output_dir / "01_PAYSLIPS"
    controls_dir = output_dir / "02_CONTROLS"
    statutory_dir.mkdir(exist_ok=True)
    payslips.mkdir(exist_ok=True)
    controls_dir.mkdir(exist_ok=True)
    generated_at = datetime.now(timezone.utc).isoformat()
    entries = []
    for employee in employees:
        stem = f"{safe_filename(str(employee.get('full_name') or 'employee'))}_{safe_filename(str(employee.get('employee_id') or 'unknown'))}"
        txt = payslips / f"{stem}.txt"
        pdf = payslips / f"{stem}.pdf"
        txt.write_text(draft_text(employee, period, generated_at), encoding="utf-8")
        pdf_written = write_pdf(pdf, employee, period, generated_at)
        entries.append({"employeeId": employee.get("employee_id"), "text": txt.name, "textSha256": sha256(txt), "pdf": pdf.name if pdf_written else "", "pdfSha256": sha256(pdf) if pdf_written else ""})
    index = {"schema":"korenet.crm-draft-payslips/v1","generatedAtUtc":generated_at,"period":period,"status":"DRAFT_NOT_EXECUTED","employeeCount":len(entries),"pdfCount":sum(bool(e["pdf"]) for e in entries),"employees":entries}
    (controls_dir / "PAYSLIP_INDEX.json").write_text(json.dumps(index, indent=2)+"\n", encoding="utf-8")
    (statutory_dir / "EMP201_NOT_READY.json").write_text(json.dumps({"status":"BLOCKED","reasons":["PAYROLL_PERIOD_NOT_CONFIRMED" if period == "NOT_CONFIRMED" else "EMP201_PERIOD_CONFIRMATION_REQUIRED","TAXABLE_GROSS_VALUES_NOT_SUPPLIED","PAYE_VALUES_NOT_SUPPLIED","SARS_EMP201_PRN_NOT_SUPPLIED","VALUE_DATE_NOT_SUPPLIED"],"filingCreated":False,"sourceFact":"CRM salary_usd stores net pay and cannot be used as taxable gross."}, indent=2)+"\n", encoding="utf-8")
    archive = output_dir / "CRM_DRAFT_PAYSLIPS_AND_EMP201_READINESS.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(output_dir.rglob("*")):
            if path.is_file() and path != archive:
                bundle.write(path, path.relative_to(output_dir))
    return {**index, "archive":str(archive), "archiveSha256":sha256(archive)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roster-json", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--period", default="NOT_CONFIRMED")
    args = parser.parse_args()
    print(json.dumps(generate(args.roster_json, args.output_dir, args.period), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())