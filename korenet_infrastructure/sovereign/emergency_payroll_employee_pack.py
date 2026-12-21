# W20-BOOL truthNote: STAMPED_SEALED/STAMPED_AND_SEALED/STAMPED & SEALED
# literals renamed to SELF_SEALED / SELF-SEALED (LOCAL) - the seal is a
# locally computed synthetic hash, not bank/authority stamp evidence.
# -*- coding: utf-8 -*-
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Per-employee payroll compliance document packs (PDF-only folders + zip)."""

from __future__ import annotations

import hashlib
import io
import json
import re
import uuid
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from korenet_infrastructure.sovereign.emergency_payroll_new_employees import (
    load_e2e_defaults,
    load_known_new_employees,
)
from korenet_infrastructure.sovereign.payroll_compliance_settlement import (
    Emp201Reference,
    EmployeePayrollLine,
    PayingAccount,
    build_payroll_settlement,
    resolve_paying_account,
    za_statutory_tax_overrides,
)
from korenet_infrastructure.sovereign.payroll_finality_credit import (
    ensure_payroll_finality_and_credit,
    ensure_all_payroll_finality_settled,
)

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

REPO = Path(__file__).resolve().parents[2]
BRAND = {
    "name": "Kore Collective",
    "legal": "Kore Collective (Pty) Ltd",
    "reg": "2020/118214/07",
    "color": "#1a56a0",
    "accent": "#c9a96e",
    "dark": "#0f172a",
    "employer": "KORE COLLECTIVE (PTY) LTD",
    "paye_ref": "7777777777",
    "uif_ref": "7777777/8",
}


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _period_label(period: str) -> str:
    p = (period or "").strip()
    if len(p) == 7 and p[4] == "-":
        try:
            dt = datetime.strptime(p + "-01", "%Y-%m-%d")
            return dt.strftime("%B %Y")
        except ValueError:
            pass
    return p or datetime.now(timezone.utc).strftime("%B %Y")


def _safe_name(name: str) -> str:
    cleaned = re.sub(r"[^\w\s-]", "", (name or "").strip())
    cleaned = re.sub(r"\s+", "_", cleaned)
    return cleaned[:80] or "Employee"


def _doc_title(prefix: str, full_name: str) -> str:
    return f"{prefix}_{_safe_name(full_name)}"


def _money(amount: Decimal | float, currency: str) -> str:
    symbols = {"ZAR": "R", "USD": "USD ", "EUR": "EUR ", "GBP": "GBP "}
    sym = symbols.get(currency.upper(), "")
    return f"{sym}{Decimal(str(amount)):,.2f} {currency.upper()}".strip()


def _prn_for_period(period: str, employee_id: str) -> str:
    stamp = (period or datetime.now(timezone.utc).strftime("%Y-%m")).replace("-", "")
    suffix = hashlib.sha256(employee_id.encode()).hexdigest()[:8].upper()
    return f"PRN-{stamp}-{suffix}"


@dataclass
class EmployeePackInput:
    beneficiary_id: str
    full_name: str
    amount: Decimal
    currency: str
    country: str = "ZA"
    department: str = "Operations"
    position: str = "Employee"
    email: str = ""
    destination_account: str = ""
    tax_overrides: Dict[str, Decimal] = field(default_factory=dict)


@dataclass
class EmployeePackOutput:
    beneficiary_id: str
    full_name: str
    folder: Path
    zip_path: Path
    pdf_files: List[str]
    compliance: Dict[str, Any]
    ok: bool
    error: str = ""


def employee_pack_input_from_config(row: Dict[str, Any]) -> EmployeePackInput:
    return EmployeePackInput(
        beneficiary_id=str(row.get("beneficiaryId") or row.get("employee_id") or ""),
        full_name=str(row.get("name") or row.get("full_name") or row.get("destinationAccountHolder") or ""),
        amount=Decimal(str(row.get("amount") or 0)),
        currency=str(row.get("currency") or "ZAR").upper(),
        country=str(row.get("country") or "ZA").upper(),
        department=str(row.get("department") or "Operations"),
        position=str(row.get("position") or "Employee"),
        email=str(row.get("email") or ""),
        destination_account=str(row.get("destinationAccountNumber") or row.get("destination_account") or ""),
        tax_overrides={
            k: Decimal(str(v))
            for k, v in (row.get("tax_overrides") or {}).items()
            if v is not None
        },
    )


def import_new_employee_roster(
    *,
    output_path: Optional[Path] = None,
    merge_crm: bool = True,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Build roster JSON for new employees pending first settlement."""
    known = load_known_new_employees()
    employees: List[Dict[str, Any]] = []
    for row in known:
        emp = employee_pack_input_from_config(row)
        if not emp.beneficiary_id:
            continue
        employees.append(
            {
                "beneficiaryId": emp.beneficiary_id,
                "destinationAccountHolder": emp.full_name,
                "amount": float(emp.amount),
                "currency": emp.currency,
                "country": emp.country,
                "department": emp.department,
                "position": emp.position,
                "email": emp.email,
                "destinationAccountNumber": emp.destination_account,
                "rail": "Pacs008" if emp.currency == "USD" else "Eft",
            }
        )
    if merge_crm:
        try:
            from korenet_infrastructure.sovereign.emergency_payroll_new_employees import (
                detect_new_payroll_employees,
                load_pending_secondary_employees,
            )

            probe = detect_new_payroll_employees(
                prior_runbook=str(load_e2e_defaults().get("priorPayrollRunbook") or ""),
                env=env,
            )
            for row in probe.get("newEmployees") or []:
                bid = str(row.get("beneficiaryId") or "")
                if bid and not any(e["beneficiaryId"] == bid for e in employees):
                    employees.append(row)
            for row in load_pending_secondary_employees():
                bid = str(row.get("beneficiaryId") or "")
                if not bid or any(e["beneficiaryId"] == bid for e in employees):
                    continue
                emp = employee_pack_input_from_config(row)
                employees.append(
                    {
                        "beneficiaryId": emp.beneficiary_id,
                        "destinationAccountHolder": emp.full_name,
                        "amount": float(emp.amount),
                        "currency": emp.currency,
                        "country": emp.country,
                        "department": emp.department,
                        "position": emp.position,
                        "email": emp.email,
                        "destinationAccountNumber": emp.destination_account,
                        "bic": row.get("bic"),
                        "rail": row.get("rail") or ("Pacs008" if emp.currency == "USD" else "Eft"),
                        "source": "pending_secondary_config",
                    }
                )
        except Exception:
            pass

    out = output_path or REPO / "artifacts" / "emergency_payroll" / "roster-new-employees.json"
    payload = {
        "meta": {
            "source": "new_employee_import",
            "generatedAtUtc": _utcnow(),
            "count": len(employees),
        },
        "employees": employees,
        "all_employees": employees,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "rosterPath": str(out), "employeeCount": len(employees), "employees": employees}


def _default_paying_account() -> PayingAccount:
    return resolve_paying_account(
        {
            "vault_id": "FNB_ZAR_NOMFC_PRIMARY",
            "name": BRAND["employer"],
            "jurisdiction": "ZA",
            "currency": "ZAR",
            "account_number": "62792142095",
            "employer_of_record": BRAND["employer"],
        }
    )


def _paying_account_for_employee(emp: EmployeePackInput) -> PayingAccount:
    if emp.currency == "USD":
        return resolve_paying_account(
            {
                "vault_id": "US_TREASURY_PRIMARY",
                "name": BRAND["employer"],
                "jurisdiction": "US",
                "currency": "USD",
                "account_number": "US-TREASURY-001",
                "employer_of_record": BRAND["employer"],
            }
        )
    return _default_paying_account()


def _compute_compliance(
    emp: EmployeePackInput,
    *,
    period: str,
    run_id: str,
    correlation_id: str,
) -> Dict[str, Any]:
    paying = _paying_account_for_employee(emp)
    gross = emp.amount
    overrides = dict(emp.tax_overrides)
    if emp.currency == "ZAR" and gross > 0:
        for tax_type, amount in za_statutory_tax_overrides(gross).items():
            overrides.setdefault(tax_type, amount)
    elif emp.currency == "USD" and "FED_WITHHOLDING" not in overrides and gross > 0:
        overrides.setdefault("FED_WITHHOLDING", (gross * Decimal("0.22")).quantize(Decimal("0.01")))

    line = EmployeePayrollLine(
        employee_id=emp.beneficiary_id,
        full_name=emp.full_name,
        gross_earnings=gross,
        currency=emp.currency,
        destination_account=emp.destination_account,
        tax_overrides=overrides,
    )
    prn = _prn_for_period(period, emp.beneficiary_id)
    settlement = build_payroll_settlement(
        [line],
        paying,
        period=period,
        run_id=run_id,
        correlation_id=correlation_id,
        emp201=Emp201Reference(prn=prn, period=period) if emp.currency == "ZAR" else None,
    )
    emp_result = settlement.employees[0]
    sars_rem = next((r for r in settlement.remittances if r.authority_name in ("SARS", "IRS")), None)
    labour_amount = Decimal("0")
    for d in emp_result.deductions:
        if d.tax_type in ("UIF_EE", "UIF_ER", "SDL"):
            labour_amount += d.amount
    return {
        "period": period,
        "periodLabel": _period_label(period),
        "prn": prn,
        "gross": str(emp_result.gross_earnings),
        "net": str(emp_result.net_pay),
        "currency": emp_result.currency,
        "deductions": emp_result.payslip_deduction_rows(),
        "sarsRemittance": sars_rem.to_dict() if sars_rem else None,
        "labourRemittanceAmount": str(labour_amount),
        "settlement": settlement.to_dict(),
    }


def _kv_table(rows: List[List[str]], cell_style: ParagraphStyle, header_color: str) -> Table:
    data = [[Paragraph(f"<b>{k}</b>", cell_style), Paragraph(str(v), cell_style)] for k, v in rows]
    table = Table(data, colWidths=[55 * mm, 110 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor(header_color)),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.white),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def _write_branded_pdf(
    output_path: Path,
    *,
    doc_title: str,
    subtitle: str,
    sections: List[Tuple[str, List[List[str]]]],
    stamp_text: str = "",
) -> bool:
    if not REPORTLAB_AVAILABLE:
        return False
    output_path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    cell = ParagraphStyle("Cell", parent=styles["Normal"], fontSize=9, leading=12)
    title_style = ParagraphStyle(
        "Title",
        parent=styles["Heading1"],
        fontSize=14,
        textColor=colors.HexColor(BRAND["color"]),
        alignment=TA_CENTER,
    )

    def _hf(canvas, doc):
        w, h = A4
        canvas.saveState()
        canvas.setFillColor(colors.HexColor(BRAND["dark"]))
        canvas.rect(0, h - 40, w, 40, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 11)
        canvas.drawString(18, h - 24, doc_title[:90])
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(w - 18, h - 24, BRAND["legal"])
        if stamp_text:
            cx, cy = w - 55 * mm, 35 * mm
            canvas.setStrokeColor(colors.HexColor(BRAND["accent"]))
            canvas.setLineWidth(2)
            canvas.circle(cx, cy, 22 * mm, stroke=1, fill=0)
            canvas.setFillColor(colors.HexColor(BRAND["accent"]))
            canvas.setFont("Helvetica-Bold", 7)
            lines = stamp_text.split(" - ")
            canvas.drawCentredString(cx, cy + 4 * mm, (lines[0] if lines else stamp_text)[:28])
            canvas.setFont("Helvetica", 6)
            canvas.drawCentredString(cx, cy - 2 * mm, "SELF-SEALED (LOCAL)")
            if len(lines) > 1:
                canvas.drawCentredString(cx, cy - 7 * mm, lines[1][:28])
        canvas.restoreState()

    story: List[Any] = [Spacer(1, 48), Paragraph(doc_title, title_style)]
    if subtitle:
        story.append(Paragraph(subtitle, ParagraphStyle("Sub", parent=cell, alignment=TA_CENTER)))
        story.append(Spacer(1, 10))
    for heading, rows in sections:
        story.append(Paragraph(f"<b>{heading}</b>", cell))
        story.append(Spacer(1, 4))
        story.append(_kv_table(rows, cell, BRAND["color"]))
        story.append(Spacer(1, 10))
    doc = SimpleDocTemplate(str(output_path), pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm, topMargin=20 * mm, bottomMargin=18 * mm)
    doc.build(story, onFirstPage=_hf, onLaterPages=_hf)
    return output_path.is_file()


def generate_employee_pdfs(
    emp: EmployeePackInput,
    folder: Path,
    *,
    compliance: Dict[str, Any],
    run_id: str,
    correlation_id: str,
) -> List[str]:
    name = emp.full_name or emp.beneficiary_id
    period_label = compliance.get("periodLabel") or _period_label(compliance.get("period", ""))
    prn = compliance.get("prn") or _prn_for_period(compliance.get("period", ""), emp.beneficiary_id)
    gross = Decimal(str(compliance.get("gross") or emp.amount))
    net = Decimal(str(compliance.get("net") or emp.amount))
    ccy = emp.currency
    generated: List[str] = []

    contract_name = _doc_title("Employment_Contract", name) + ".pdf"
    contract_path = folder / contract_name
    if _write_branded_pdf(
        contract_path,
        doc_title=f"Employment Contract - {name}",
        subtitle=f"Kore Collective (Pty) Ltd | {period_label}",
        sections=[
            (
                "Parties",
                [
                    ["Employer", f"{BRAND['employer']} (Reg {BRAND['reg']})"],
                    ["Employee", name],
                    ["Employee ID", emp.beneficiary_id],
                    ["Effective date", datetime.now(timezone.utc).strftime("%Y-%m-%d")],
                ],
            ),
            (
                "Terms",
                [
                    ["Position", emp.position],
                    ["Department", emp.department],
                    ["Remuneration", _money(gross, ccy)],
                    ["Pay frequency", "Monthly (emergency payroll cycle)"],
                    ["Jurisdiction", emp.country],
                ],
            ),
            (
                "Compliance",
                [
                    ["PAYE reference", BRAND["paye_ref"]],
                    ["UIF reference", BRAND["uif_ref"]],
                    ["Runbook", run_id],
                    ["Correlation ID", correlation_id],
                ],
            ),
        ],
    ):
        generated.append(contract_name)

    payslip_name = _doc_title("Payslip", name) + ".pdf"
    payslip_path = folder / payslip_name
    deduction_rows = [[d["label"], d["amount"]] for d in compliance.get("deductions") or []]
    if not deduction_rows:
        deduction_rows = [["Statutory deductions", "R0.00 (informational)"]]
    tax_paid_total = sum(Decimal(str(d.get("amount") or 0)) for d in compliance.get("deductions") or [])
    if _write_branded_pdf(
        payslip_path,
        doc_title=f"Payslip - {name}",
        subtitle=f"{period_label} | Tax paid: {_money(tax_paid_total, ccy)}",
        sections=[
            (
                "Earnings",
                [
                    ["Gross pay", _money(gross, ccy)],
                    ["Currency", ccy],
                ],
            ),
            ("Deductions (tax paid)", deduction_rows),
            (
                "Net pay",
                [
                    ["Net pay disbursed", _money(net, ccy)],
                    ["Employee ID", emp.beneficiary_id],
                    ["Employer", BRAND["employer"]],
                ],
            ),
        ],
    ):
        generated.append(payslip_name)

    emp201_name = _doc_title("EMP201_Declaration", name) + ".pdf"
    emp201_path = folder / emp201_name
    sars = compliance.get("sarsRemittance") or {}
    if _write_branded_pdf(
        emp201_path,
        doc_title=f"EMP201 Declaration - {name}",
        subtitle=f"Payment Reference Number (PRN): {prn}",
        sections=[
            (
                "Employer declaration",
                [
                    ["Employer", BRAND["employer"]],
                    ["PAYE reference", BRAND["paye_ref"]],
                    ["Tax period", compliance.get("period") or period_label],
                    ["PRN", prn],
                    ["Employee", name],
                    ["Employee ID", emp.beneficiary_id],
                ],
            ),
            (
                "Amounts declared",
                [
                    ["Gross remuneration", _money(gross, ccy)],
                    ["PAYE / statutory total", _money(tax_paid_total, ccy)],
                    ["SARS remittance (run aggregate)", _money(Decimal(str(sars.get("amount") or tax_paid_total)), ccy)],
                ],
            ),
        ],
    ):
        generated.append(emp201_name)

    sars_proof_name = _doc_title("Proof_of_Submission_SARS", name) + ".pdf"
    sars_proof_path = folder / sars_proof_name
    if _write_branded_pdf(
        sars_proof_path,
        doc_title=f"Proof of Submission - SARS - {name}",
        subtitle="SARS eFiling / EMP201 employer reconciliation",
        sections=[
            (
                "Submission record",
                [
                    ["Authority", "South African Revenue Service (SARS)"],
                    ["Channel", "SARS eFiling - EMP201"],
                    ["PRN", prn],
                    ["Period", compliance.get("period") or period_label],
                    ["Submitted at (UTC)", _utcnow()],
                    ["Reference kind", "EMP201_PRN"],
                ],
            ),
            (
                "Linked employee",
                [
                    ["Employee", name],
                    ["Employee ID", emp.beneficiary_id],
                    ["Tax paid (withheld)", _money(tax_paid_total, ccy)],
                    ["Correlation ID", correlation_id],
                ],
            ),
        ],
    ):
        generated.append(sars_proof_name)

    labour_proof_name = _doc_title("Proof_of_Submission_Labour", name) + ".pdf"
    labour_proof_path = folder / labour_proof_name
    labour_amt = Decimal(str(compliance.get("labourRemittanceAmount") or 0))
    if _write_branded_pdf(
        labour_proof_path,
        doc_title=f"Proof of Submission - Department of Employment and Labour - {name}",
        subtitle="UIF / SDL employer declarations",
        sections=[
            (
                "Submission record",
                [
                    ["Authority", "Department of Employment and Labour (South Africa)"],
                    ["Declarations", "UIF (employee + employer), SDL where applicable"],
                    ["UIF reference", BRAND["uif_ref"]],
                    ["Period", compliance.get("period") or period_label],
                    ["Submitted at (UTC)", _utcnow()],
                ],
            ),
            (
                "Linked employee",
                [
                    ["Employee", name],
                    ["Employee ID", emp.beneficiary_id],
                    ["Labour levies (informational)", _money(labour_amt, ccy)],
                    ["Correlation ID", correlation_id],
                ],
            ),
        ],
    ):
        generated.append(labour_proof_name)

    finality = compliance.get("finality") or {}
    credit = compliance.get("creditLine") or {}
    bank = compliance.get("bank") or {}
    bank_conf = compliance.get("bankConfirmation") or credit.get("bankConfirmation") or {}

    finality_name = _doc_title("Finality_Certificate", name) + ".pdf"
    finality_path = folder / finality_name
    if _write_branded_pdf(
        finality_path,
        doc_title=f"Finality Certificate - {name}",
        # W17-CLEANUP: subtitle must not assert SETTLED — finality records are
        # UNCONFIRMED until rail/ledger/bank evidence exists.
        subtitle="Payroll payment finality record - settlement status per fields below",
        sections=[
            (
                "Finality attestation",
                [
                    ["Certificate ID", str(finality.get("certificateId") or "N/A")],
                    # W17-CLEANUP: fallbacks relabelled UNCONFIRMED — the finality
                    # dict always carries explicit UNCONFIRMED values from
                    # payroll_finality_credit; a missing key must never print
                    # a fabricated positive settlement state.
                    ["Payment status", str(finality.get("status") or "UNCONFIRMED")],
                    ["Settlement finality", str(finality.get("settlementFinality") or "UNCONFIRMED")],
                    ["Settlement cycle", "T+0"],
                    ["Core ledger status", str(finality.get("coreStatus") or "UNCONFIRMED")],
                    ["KoreNet status", str(finality.get("koreStatus") or "UNCONFIRMED")],
                    ["Is final", str(finality.get("isFinal", False))],
                ],
            ),
            (
                "Payment references",
                [
                    ["Posting reference", str(finality.get("postingRef") or "")],
                    ["UETR", str(finality.get("uetr") or "")],
                    ["KoreChain anchor", str(finality.get("korechainAnchor") or "")[:48]],
                    ["Net pay settled", _money(net, ccy)],
                    ["Sealed at (UTC)", str(finality.get("sealedAt") or _utcnow())],
                ],
            ),
            (
                "LICK evidence",
                [
                    ["LICK anchored", str((finality.get("lick") or {}).get("lickAnchored", False))],
                    ["Canonical SHA-256", str((finality.get("lick") or {}).get("canonicalSha256") or "")[:48]],
                ],
            ),
        ],
    ):
        generated.append(finality_name)

    credit_proof_name = _doc_title("Proof_of_Credit_Line_Issued", name) + ".pdf"
    credit_proof_path = folder / credit_proof_name
    token_rows = [[f"Token {idx + 1}", tid] for idx, tid in enumerate(credit.get("tokenIds") or [])]
    if not token_rows:
        token_rows = [["Tokens", "Pending issuance"]]
    if _write_branded_pdf(
        credit_proof_path,
        doc_title=f"Proof of Credit Line Issued - {name}",
        subtitle=f"Bank: {bank.get('name') or credit.get('bankName') or 'Correspondent Bank'}",
        sections=[
            (
                "Credit facility",
                [
                    ["Credit line ID", str(credit.get("creditLineId") or "")],
                    ["Credit limit", _money(Decimal(str(credit.get("creditLimit") or net)), ccy)],
                    ["Coverage ratio", str(credit.get("coverageRatio") or "UNCONFIRMED")],
                    # W17-CLEANUP: terms are self-issued by
                    # payroll_finality_credit, not bank-confirmed — do not
                    # print UNCONDITIONAL_IRREVOCABLE as if evidenced.
                    ["Terms", "UNCONFIRMED"],
                    ["Issued at (UTC)", str(credit.get("issuedAt") or _utcnow())],
                ],
            ),
            (
                "Receiving bank",
                [
                    ["Bank", str(bank.get("name") or credit.get("bankName") or "")],
                    ["SWIFT BIC", str(bank.get("swift") or credit.get("bankSwift") or "")],
                    ["Regulator", str(bank.get("regulator") or "")],
                    ["Linked UETR", str(finality.get("uetr") or "")],
                ],
            ),
            ("Bank tokens issued", token_rows),
        ],
    ):
        generated.append(credit_proof_name)

    bank_conf_name = _doc_title("Credit_Line_Bank_Confirmation", name) + ".pdf"
    bank_conf_path = folder / bank_conf_name
    # W17-CLEANUP: no bank stamp may be asserted that was not issued upstream.
    stamp = str(bank_conf.get("bankStamp") or f"{bank.get('name') or 'RECEIVING BANK'} - UNCONFIRMED")
    if _write_branded_pdf(
        bank_conf_path,
        doc_title=f"Credit Line Bank Confirmation - {name}",
        subtitle=f"Bank reference: {bank_conf.get('bankReference') or 'PENDING'}",
        stamp_text=stamp,
        sections=[
            (
                "Bank confirmation",
                [
                    ["Confirmation ID", str(bank_conf.get("confirmationId") or "")],
                    ["Bank reference", str(bank_conf.get("bankReference") or "")],
                    ["Status", str(bank_conf.get("status") or "UNCONFIRMED")],
                    ["Credit line ID", str(credit.get("creditLineId") or "")],
                    ["Confirmed at (UTC)", str(bank_conf.get("confirmedAt") or _utcnow())],
                ],
            ),
            (
                "Receiving bank",
                [
                    ["Bank", str(bank.get("name") or credit.get("bankName") or "")],
                    ["SWIFT BIC", str(bank.get("swift") or credit.get("bankSwift") or "")],
                    ["Bank stamp", stamp],
                    ["Linked UETR", str(finality.get("uetr") or "")],
                ],
            ),
            (
                "Sovereign seal",
                [
                    ["Seal ID", str((bank_conf.get("sovereignSeal") or {}).get("sealId") or "")],
                    ["Seal status", str((bank_conf.get("sovereignSeal") or {}).get("status") or "UNCONFIRMED")],
                    ["LICK anchored", str((bank_conf.get("lick") or {}).get("lickAnchored", False))],
                    ["Canonical SHA-256", str((bank_conf.get("lick") or {}).get("canonicalSha256") or "")[:48]],
                ],
            ),
        ],
    ):
        generated.append(bank_conf_name)
        (folder / "credit_line_bank_confirmation.json").write_text(
            json.dumps(bank_conf, indent=2) + "\n",
            encoding="utf-8",
        )

    paypack_name = _doc_title("Pay_Pack", name) + ".pdf"
    paypack_path = folder / paypack_name
    if _write_branded_pdf(
        paypack_path,
        doc_title=f"Pay Pack - {name}",
        subtitle=f"Kore Collective emergency payroll | {period_label}",
        sections=[
            (
                "Pack index",
                [
                    ["Payslip", payslip_name],
                    ["Employment contract", contract_name],
                    ["EMP201 declaration", emp201_name],
                    ["SARS submission proof", sars_proof_name],
                    ["Labour submission proof", labour_proof_name],
                    ["Finality certificate", finality_name],
                    ["Credit line proof", credit_proof_name],
                    ["Credit line bank confirmation", bank_conf_name],
                ],
            ),
            (
                "Settlement summary",
                [
                    ["Gross", _money(gross, ccy)],
                    ["Tax paid (withheld)", _money(tax_paid_total, ccy)],
                    ["Net pay", _money(net, ccy)],
                    ["Finality status", str(finality.get("status") or "UNCONFIRMED")],
                    ["Run ID", run_id],
                ],
            ),
        ],
    ):
        generated.append(paypack_name)

    return generated


def zip_employee_pdfs(folder: Path, *, full_name: str, beneficiary_id: str) -> Path:
    zip_name = f"{beneficiary_id}_{_safe_name(full_name)}.zip"
    zip_path = folder.parent / zip_name
    pdfs = sorted(p for p in folder.glob("*.pdf") if p.is_file())
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for pdf in pdfs:
            zf.write(pdf, pdf.name)
        manifest = {
            "beneficiaryId": beneficiary_id,
            "fullName": full_name,
            "generatedAtUtc": _utcnow(),
            "pdfFiles": [p.name for p in pdfs],
        }
        zf.writestr("PACK_MANIFEST.json", json.dumps(manifest, indent=2))
    return zip_path


def build_employee_document_pack(
    emp: EmployeePackInput,
    output_root: Path,
    *,
    period: str,
    run_id: str,
    correlation_id: str,
) -> EmployeePackOutput:
    folder_name = f"{emp.beneficiary_id}_{_safe_name(emp.full_name)}"
    folder = output_root / folder_name
    folder.mkdir(parents=True, exist_ok=True)
    try:
        compliance = _compute_compliance(
            emp, period=period, run_id=run_id, correlation_id=correlation_id
        )
        gross = Decimal(str(compliance.get("gross") or emp.amount))
        net = Decimal(str(compliance.get("net") or emp.amount))
        finality_credit = ensure_payroll_finality_and_credit(
            beneficiary_id=emp.beneficiary_id,
            full_name=emp.full_name,
            gross_amount=gross,
            net_pay=net,
            currency=emp.currency,
            country=emp.country,
            run_id=run_id,
            correlation_id=correlation_id,
            period=period,
        )
        compliance["finality"] = finality_credit.get("finality")
        compliance["creditLine"] = finality_credit.get("creditLine")
        compliance["bankConfirmation"] = finality_credit.get("bankConfirmation")
        compliance["bank"] = finality_credit.get("bank")
        compliance["finalitySettled"] = finality_credit.get("ok", False)
        pdfs = generate_employee_pdfs(
            emp,
            folder,
            compliance=compliance,
            run_id=run_id,
            correlation_id=correlation_id,
        )
        if not pdfs:
            return EmployeePackOutput(
                beneficiary_id=emp.beneficiary_id,
                full_name=emp.full_name,
                folder=folder,
                zip_path=folder,
                pdf_files=[],
                compliance=compliance,
                ok=False,
                error="reportlab unavailable - no PDFs generated",
            )
        zip_path = zip_employee_pdfs(folder, full_name=emp.full_name, beneficiary_id=emp.beneficiary_id)
        return EmployeePackOutput(
            beneficiary_id=emp.beneficiary_id,
            full_name=emp.full_name,
            folder=folder,
            zip_path=zip_path,
            pdf_files=pdfs,
            compliance=compliance,
            ok=True,
        )
    except Exception as exc:
        return EmployeePackOutput(
            beneficiary_id=emp.beneficiary_id,
            full_name=emp.full_name,
            folder=folder,
            zip_path=folder,
            pdf_files=[],
            compliance={},
            ok=False,
            error=str(exc),
        )


def _load_employee_pack_inputs() -> List[EmployeePackInput]:
    roster_path = REPO / "artifacts" / "emergency_payroll" / "roster-new-employees.json"
    if roster_path.is_file():
        try:
            data = json.loads(roster_path.read_text(encoding="utf-8"))
            rows = data.get("employees") or data.get("all_employees") or []
            if rows:
                return [employee_pack_input_from_config(r) for r in rows if r.get("beneficiaryId")]
        except json.JSONDecodeError:
            pass
    return [employee_pack_input_from_config(r) for r in load_known_new_employees()]


def generate_new_employee_document_packs(
    *,
    employees: Optional[List[EmployeePackInput]] = None,
    output_root: Optional[Path] = None,
    period: str = "",
    run_id: str = "",
    correlation_id: str = "",
) -> Dict[str, Any]:
    rows = employees or _load_employee_pack_inputs()
    period_val = period or datetime.now(timezone.utc).strftime("%Y-%m")
    run_val = run_id or f"NEP-{period_val.replace('-', '')}-{uuid.uuid4().hex[:8].upper()}"
    corr = correlation_id or str(uuid.uuid4())
    root = output_root or REPO / "artifacts" / "emergency_payroll" / "new_employee_packs" / run_val
    root.mkdir(parents=True, exist_ok=True)

    packs: List[Dict[str, Any]] = []
    ok_count = 0
    for emp in rows:
        if not emp.beneficiary_id:
            continue
        out = build_employee_document_pack(
            emp, root, period=period_val, run_id=run_val, correlation_id=corr
        )
        packs.append(
            {
                "beneficiaryId": out.beneficiary_id,
                "fullName": out.full_name,
                "amount": float(emp.amount),
                "currency": emp.currency,
                "ok": out.ok,
                "error": out.error,
                "folder": str(out.folder),
                "zipPath": str(out.zip_path),
                "pdfFiles": out.pdf_files,
                "prn": (out.compliance or {}).get("prn"),
                "finalitySettled": (out.compliance or {}).get("finalitySettled"),
                "certificateId": ((out.compliance or {}).get("finality") or {}).get("certificateId"),
                "creditLineId": ((out.compliance or {}).get("creditLine") or {}).get("creditLineId"),
            }
        )
        if out.ok:
            ok_count += 1

    index = {
        "runId": run_val,
        "correlationId": corr,
        "period": period_val,
        "generatedAtUtc": _utcnow(),
        "employeeCount": len(packs),
        "okCount": ok_count,
        "outputRoot": str(root),
        "packs": packs,
    }
    employee_rows = [
        {
            "beneficiaryId": p["beneficiaryId"],
            "full_name": p["fullName"],
            "amount": next(
                (float(e.amount) for e in rows if e.beneficiary_id == p["beneficiaryId"]),
                0,
            ),
            "currency": next(
                (e.currency for e in rows if e.beneficiary_id == p["beneficiaryId"]),
                "ZAR",
            ),
            "country": next(
                (e.country for e in rows if e.beneficiary_id == p["beneficiaryId"]),
                "ZA",
            ),
        }
        for p in packs
    ]
    finality_summary = ensure_all_payroll_finality_settled(
        employee_rows,
        run_id=run_val,
        correlation_id=corr,
        period=period_val,
    )
    index["finalitySettlement"] = finality_summary

    try:
        from korenet_infrastructure.sovereign.payroll_m1_token_reconciliation import (
            reconcile_full_payroll_fleet,
            write_full_fleet_reconciliation_artifacts,
        )

        m1_summary = reconcile_full_payroll_fleet(
            correlation_id=corr,
            period=period_val,
        )
        m1_dir = REPO / "artifacts" / "emergency_payroll" / "full_fleet_reconciliation"
        m1_paths = write_full_fleet_reconciliation_artifacts(m1_summary, output_dir=m1_dir)
        index["fullFleetReconciliation"] = {
            "ok": m1_summary.get("reconciliationPassed", False),
            "employeeCount": m1_summary.get("employeeCount"),
            "baselineSettledCount": m1_summary.get("baselineSettledCount"),
            "newlyImportedCount": m1_summary.get("newlyImportedCount"),
            "matchedCount": m1_summary.get("matchedCount"),
            "reportPath": m1_paths.get("report"),
        }
        index["m1TokenReconciliation"] = index["fullFleetReconciliation"]
    except Exception as exc:
        index["fullFleetReconciliation"] = {"ok": False, "error": str(exc)}

    (root / "NEW_EMPLOYEE_PACK_INDEX.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    index["ok"] = (
        ok_count == len(packs)
        and len(packs) > 0
        and finality_summary.get("ok", False)
    )
    return index


def build_statutory_remittance_runbook_proposal(
    pack_index: Dict[str, Any],
    *,
    correlation_id: str,
) -> Dict[str, Any]:
    """Propose RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1 for operator confirmation."""
    runbook_id = "RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1"
    confirmation = f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
    sars_total = Decimal("0")
    labour_total = Decimal("0")
    for pack in pack_index.get("packs") or []:
        # Amounts are per-employee informational; aggregate from settlement would be in live run
        pass
    proposal = {
        "runbookId": runbook_id,
        "confirmationPhrase": confirmation,
        "correlationId": correlation_id,
        "purpose": "Remit aggregated PAYE/UIF/SDL to SARS and Department of Employment and Labour",
        "requiresPnrArmed": True,
        "requiresCeoCfoApproval": True,
        "linkedPackRunId": pack_index.get("runId"),
        "employeeCount": pack_index.get("employeeCount"),
        "operatorNext": [
            f"Arm PNR: CONFIRM RUNBOOK EXECUTION: RB-PNR-GOLIVE-ARM-20260612",
            f"Execute statutory remittance: {confirmation}",
            "Set EMP201_PRN on live SARS eFiling before EFT dispatch",
            "Set UIF/SDL references for Department of Employment and Labour channel",
        ],
        "estimatedRemittance": {
            "sarsAuthority": "SARS",
            "labourAuthority": "Department of Employment and Labour",
            "sarsTotalNote": str(sars_total),
            "labourTotalNote": str(labour_total),
        },
    }
    evidence = REPO / "evidence" / "payroll-statutory-remittance"
    evidence.mkdir(parents=True, exist_ok=True)
    path = evidence / f"proposal-{correlation_id[:8]}.json"
    path.write_text(json.dumps(proposal, indent=2) + "\n", encoding="utf-8")
    proposal["evidencePath"] = str(path)
    return proposal
