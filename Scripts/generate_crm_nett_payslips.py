#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate CRM payslips with the captured CRM amount used as nett pay."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

try:  # pragma: no cover - exercised in integration environments with reportlab
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table

    REPORTLAB_AVAILABLE = True
except Exception:  # pragma: no cover - text payslips remain available
    REPORTLAB_AVAILABLE = False

PAYSLIP_VERSION = "crm-nett-pay-v1"
KORE_COLLECTIVE_REG = "2020/118214/07"
KORE_SOVEREIGN_REGISTRATION_NUMBER = "KORE-SOV-KC-2020-118214-07"


@dataclass(frozen=True)
class CrmNettPayslipRow:
    employee_id: str
    employee_name: str
    currency: str
    captured_amount: Decimal
    status: str
    rail: str
    source_record: str
    payment_reference: str = ""
    bank_ack: str = ""
    runbook_id: str = ""
    korechain_anchor: str = ""
    email: str = ""

    @property
    def nett_pay(self) -> Decimal:
        return self.captured_amount


def money(value: Decimal) -> str:
    return f"{value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,.2f}"


def amount_from_any(raw: Any) -> Decimal:
    try:
        return Decimal(str(raw or "0")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid CRM captured amount: {raw!r}") from exc


def employee_id_from_folder(folder_name: str) -> str:
    match = re.search(r"(EMP-[A-Za-z0-9-]+)$", folder_name)
    return match.group(1) if match else ""


def safe_filename(value: str) -> str:
    cleaned = re.sub(r"[^\w\s().-]", "", value).strip()
    cleaned = re.sub(r"\s+", "_", cleaned)
    cleaned = re.sub(r"_+", "_", cleaned)
    return cleaned[:120] or "employee"


def load_payment_record(path: Path) -> CrmNettPayslipRow:
    record = json.loads(path.read_text(encoding="utf-8"))
    snapshot = record.get("crmSnapshot") or {}
    employee_id = str(
        record.get("beneficiaryId")
        or snapshot.get("beneficiaryId")
        or employee_id_from_folder(path.parent.name)
    )
    employee_name = str(
        record.get("beneficiaryName")
        or snapshot.get("holder")
        or path.parent.name.replace("_", " ")
    ).strip()
    currency = str(record.get("currency") or snapshot.get("currency") or "ZAR").upper()
    captured_amount = amount_from_any(record.get("amount", snapshot.get("amount", 0)))
    return CrmNettPayslipRow(
        employee_id=employee_id,
        employee_name=employee_name,
        currency=currency,
        captured_amount=captured_amount,
        status=str(record.get("status") or "UNKNOWN"),
        rail=str(record.get("rail") or ""),
        source_record=str(path),
        payment_reference=str(record.get("eftReference") or ""),
        bank_ack=str(record.get("bankAck") or ""),
        runbook_id=str(record.get("runbookId") or ""),
        korechain_anchor=str(record.get("korechainAnchor") or ""),
        email=str(snapshot.get("email") or ""),
    )


def load_crm_payment_rows(payments_dir: Path) -> list[CrmNettPayslipRow]:
    if not payments_dir.is_dir():
        raise FileNotFoundError(f"Payments directory not found: {payments_dir}")
    rows = [
        load_payment_record(path)
        for path in sorted(payments_dir.glob("*/payment_record.json"))
    ]
    rows = [row for row in rows if row.employee_id]
    if not rows:
        raise ValueError(f"No CRM payment records found under {payments_dir}")
    duplicates = sorted(
        employee_id
        for employee_id in {row.employee_id for row in rows}
        if sum(1 for row in rows if row.employee_id == employee_id) > 1
    )
    if duplicates:
        raise ValueError(
            f"Duplicate employee payment records: {', '.join(duplicates[:10])}"
        )
    return rows


def payslip_text(
    row: CrmNettPayslipRow, *, generated_at: str, period_label: str
) -> str:
    amount = money(row.captured_amount)
    return (
        "\n".join(
            [
                "KORE COLLECTIVE - CRM NETT PAY PAYSLIP",
                f"Version: {PAYSLIP_VERSION}",
                f"Generated at: {generated_at}",
                f"Payroll period: {period_label}",
                "",
                f"Employee: {row.employee_name}",
                f"Employee ID: {row.employee_id}",
                f"Email: {row.email or 'N/A'}",
                "",
                f"Currency: {row.currency}",
                f"Gross earnings (CRM captured): {row.currency} {amount}",
                f"Total deductions applied in this payslip: {row.currency} 0.00",
                f"Nett pay (CRM captured): {row.currency} {amount}",
                "Nett pay source: payment_record.amount from the CRM payroll evidence snapshot.",
                "",
                f"Payment status: {row.status}",
                f"Rail: {row.rail or 'N/A'}",
                f"Payment reference: {row.payment_reference or 'N/A'}",
                f"Bank ACK: {row.bank_ack or 'N/A'}",
                f"Runbook source: {row.runbook_id or 'N/A'}",
                f"KoreChain anchor: {row.korechain_anchor or 'N/A'}",
                "",
                f"Kore Collective registration: {KORE_COLLECTIVE_REG}",
                f"Kore sovereign registration: {KORE_SOVEREIGN_REGISTRATION_NUMBER}",
            ]
        )
        + "\n"
    )


def _kv_table(rows: Iterable[tuple[str, str]], cell_style: Any, accent: str) -> Any:
    data = [
        [Paragraph(f"<b>{key}</b>", cell_style), Paragraph(value, cell_style)]
        for key, value in rows
    ]
    table = Table(data, colWidths=[58 * mm, 108 * mm])
    table.setStyle(
        [
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d6dee8")),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef5fb")),
            ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor(accent)),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]
    )
    return table


def write_payslip_pdf(
    path: Path, row: CrmNettPayslipRow, *, generated_at: str, period_label: str
) -> bool:
    if not REPORTLAB_AVAILABLE:
        return False

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=20 * mm,
        bottomMargin=18 * mm,
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "PayslipTitle",
        parent=styles["Heading1"],
        fontSize=15,
        leading=18,
        textColor=colors.HexColor("#0f315c"),
    )
    section = ParagraphStyle(
        "PayslipSection",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#1a56a0"),
    )
    cell = ParagraphStyle(
        "PayslipCell", parent=styles["Normal"], fontSize=9, leading=12
    )

    amount = money(row.captured_amount)
    story: list[Any] = [
        Paragraph("<b>KORE COLLECTIVE</b>", title),
        Paragraph("CRM NETT PAY PAYSLIP", title),
        Paragraph(f"Payroll period: {period_label} | Generated: {generated_at}", cell),
        Spacer(1, 8),
        Paragraph("<b>Employee</b>", section),
        _kv_table(
            [
                ("Full name", row.employee_name),
                ("Employee ID", row.employee_id),
                ("Email", row.email or "N/A"),
            ],
            cell,
            "#1a56a0",
        ),
        Spacer(1, 8),
        Paragraph("<b>Earnings and nett pay</b>", section),
        _kv_table(
            [
                ("Currency", row.currency),
                ("Gross earnings (CRM captured)", f"{row.currency} {amount}"),
                ("Total deductions applied in this payslip", f"{row.currency} 0.00"),
                ("Nett pay (CRM captured)", f"{row.currency} {amount}"),
                (
                    "Nett pay source",
                    "payment_record.amount from the CRM payroll evidence snapshot",
                ),
            ],
            cell,
            "#1a56a0",
        ),
        Spacer(1, 8),
        Paragraph("<b>Payroll evidence</b>", section),
        _kv_table(
            [
                ("Payment status", row.status),
                ("Rail", row.rail or "N/A"),
                ("Payment reference", row.payment_reference or "N/A"),
                ("Bank ACK", row.bank_ack or "N/A"),
                ("Runbook source", row.runbook_id or "N/A"),
                ("KoreChain anchor", row.korechain_anchor or "N/A"),
            ],
            cell,
            "#1a56a0",
        ),
        Spacer(1, 8),
        Paragraph(
            (
                "<i>This payslip uses the value captured in CRM as nett pay. "
                "No additional deductions are applied by this generation step.</i>"
            ),
            cell,
        ),
        Spacer(1, 4),
        Paragraph(
            f"Kore Collective registration: {KORE_COLLECTIVE_REG}<br/>"
            f"Kore sovereign registration: {KORE_SOVEREIGN_REGISTRATION_NUMBER}",
            cell,
        ),
    ]
    doc.build(story)
    return True


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate_payslip_pack(
    *,
    payments_dir: Path,
    output_dir: Path,
    period_label: str,
    generated_at: str | None = None,
) -> dict[str, Any]:
    generated = generated_at or datetime.now(timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    rows = load_crm_payment_rows(payments_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    payslips_dir = output_dir / "payslips"
    payslips_dir.mkdir(parents=True, exist_ok=True)

    entries: list[dict[str, Any]] = []
    pdf_count = 0
    total_by_currency: dict[str, Decimal] = {}
    name_counts: dict[str, int] = {}
    for row in rows:
        base_name = safe_filename(row.employee_name)
        seen = name_counts.get(base_name, 0)
        name_counts[base_name] = seen + 1
        stem = base_name if seen == 0 else f"{base_name}_{safe_filename(row.employee_id)}"
        txt_path = payslips_dir / f"{stem}.txt"
        pdf_path = payslips_dir / f"{stem}.pdf"
        txt_path.write_text(
            payslip_text(row, generated_at=generated, period_label=period_label),
            encoding="utf-8",
        )
        pdf_written = write_payslip_pdf(
            pdf_path,
            row,
            generated_at=generated,
            period_label=period_label,
        )
        if pdf_written:
            pdf_count += 1
        else:
            pdf_path = Path("")
        total_by_currency[row.currency] = (
            total_by_currency.get(row.currency, Decimal("0")) + row.nett_pay
        )
        entries.append(
            {
                "employeeId": row.employee_id,
                "employeeName": row.employee_name,
                "currency": row.currency,
                "capturedAmount": str(row.captured_amount),
                "nettPay": str(row.nett_pay),
                "nettPaySource": "CRM payment_record.amount",
                "status": row.status,
                "textPayslip": str(txt_path.relative_to(output_dir)),
                "pdfPayslip": (
                    str(pdf_path.relative_to(output_dir)) if pdf_written else ""
                ),
                "textSha256": sha256_file(txt_path),
                "pdfSha256": sha256_file(pdf_path) if pdf_written else "",
            }
        )

    zip_path = output_dir / "crm_nett_payslips.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(payslips_dir.iterdir()):
            if path.is_file():
                zf.write(path, path.relative_to(output_dir))

    index = {
        "version": PAYSLIP_VERSION,
        "generatedAt": generated,
        "periodLabel": period_label,
        "paymentsDir": str(payments_dir),
        "outputDir": str(output_dir),
        "employeeCount": len(entries),
        "textPayslipsWritten": len(entries),
        "pdfPayslipsWritten": pdf_count,
        "zipPath": str(zip_path.relative_to(output_dir)),
        "totalsByCurrency": {
            ccy: str(amount.quantize(Decimal("0.01")))
            for ccy, amount in sorted(total_by_currency.items())
        },
        "employees": entries,
    }
    (output_dir / "CRM_NETT_PAYSLIPS_INDEX.json").write_text(
        json.dumps(index, indent=2), encoding="utf-8"
    )
    summary_lines = [
        "KORE COLLECTIVE - CRM NETT PAYSLIPS SUMMARY",
        f"Generated at: {generated}",
        f"Period: {period_label}",
        f"Employees: {len(entries)}",
        f"Text payslips: {len(entries)}",
        f"PDF payslips: {pdf_count}",
        "Totals by currency:",
        *[
            f"  - {ccy}: {money(amount)}"
            for ccy, amount in sorted(total_by_currency.items())
        ],
        "",
        "Invariant: every entry has nettPay == capturedAmount from CRM payment_record.amount.",
    ]
    (output_dir / "CRM_NETT_PAYSLIPS_SUMMARY.txt").write_text(
        "\n".join(summary_lines) + "\n", encoding="utf-8"
    )
    return index


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate CRM nett pay payslips from payroll payment records"
    )
    parser.add_argument(
        "--runbook-id", required=True, help="Emergency payroll evidence folder to read"
    )
    parser.add_argument(
        "--evidence-root",
        default="deployments/sovereign_evidence",
        help="Sovereign evidence root directory",
    )
    parser.add_argument(
        "--output-subdir",
        default="crm_nett_payslips",
        help="Subdirectory under the runbook folder for generated payslips",
    )
    parser.add_argument(
        "--period-label",
        default=datetime.now(timezone.utc).strftime("%B %Y"),
        help="Payroll period label shown on payslips",
    )
    args = parser.parse_args()

    runbook_dir = Path(args.evidence_root) / "emergency_payroll" / args.runbook_id
    payments_dir = runbook_dir / "payments"
    output_dir = runbook_dir / args.output_subdir
    index = generate_payslip_pack(
        payments_dir=payments_dir,
        output_dir=output_dir,
        period_label=args.period_label,
    )
    print(
        json.dumps(
            {
                "outputDir": index["outputDir"],
                "employeeCount": index["employeeCount"],
                "textPayslipsWritten": index["textPayslipsWritten"],
                "pdfPayslipsWritten": index["pdfPayslipsWritten"],
                "zipPath": str(Path(index["outputDir"]) / index["zipPath"]),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
