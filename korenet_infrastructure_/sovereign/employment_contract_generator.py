# -*- coding: utf-8 -*-
"""BCEA-oriented employment contract PDF generator with dual LICK attestation."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from korenet_infrastructure.sovereign._evidence import canonical_sha256, lick_sign

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm, mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

EMPLOYER = {
    "legalName": "Kore Collective (Pty) Ltd",
    "registrationNumber": "2020/118214/07",
    "physicalAddress": "KoreNet Sovereign Operations Centre, Johannesburg, Gauteng, South Africa",
    "representative": "Bryan Maiden",
    "representativeTitle": "Chief Executive Officer",
}


def _safe_name(full_name: str, employee_id: str) -> str:
    base = re.sub(r"[^\w]+", "_", (full_name or "").strip())
    base = re.sub(r"_+", "_", base).strip("_") or employee_id
    return f"{base}_{employee_id}"


def _escape(text: str) -> str:
    return (
        str(text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def build_contract_evidence(
    employee: Dict[str, Any],
    *,
    correlation_id: str,
    runbook_id: str,
    contract_date: str,
    lick_key: bytes,
) -> Tuple[Dict[str, Any], Dict[str, str]]:
    ccy = str(employee.get("currency") or "ZAR").upper()
    amount = float(employee.get("salary_usd") or employee.get("amount") or 0)
    eid = str(employee.get("employee_id") or employee.get("employeeId") or "")
    evidence = {
        "contractDateUtc": contract_date,
        "contractId": f"EMP-CONTRACT-{eid}-{contract_date[:10].replace('-', '')}",
        "correlationId": correlation_id,
        "employee": {
            "employeeId": eid,
            "fullName": str(employee.get("full_name") or employee.get("fullName") or eid),
            "position": str(employee.get("position") or "Employee"),
            "department": str(employee.get("department") or "KoreNet Operations"),
            "email": employee.get("email"),
            "physicalAddress": employee.get("physical_address") or "As per employee records",
            "startDate": employee.get("start_date") or "01/01/2024",
            "status": employee.get("status") or "ACTIVE",
        },
        "employer": EMPLOYER,
        "jurisdiction": "ZA" if ccy == "ZAR" else "INTL",
        "runbookId": runbook_id,
        "scribeAgent": "the-scribe",
        "submissionTarget": "Department of Employment and Labour (South Africa)",
        "terms": {
            "employmentType": "Permanent full-time",
            "workingHours": "45 hours per week per Basic Conditions of Employment Act 75 of 1997",
            "placeOfWork": "Remote / KoreNet sovereign operations - South Africa primary",
            "probation": "3 months unless otherwise specified in writing",
            "noticePeriod": "1 month written notice unless otherwise agreed in writing",
            "annualLeave": "21 consecutive days per annual leave cycle (BCEA minimum)",
            "sickLeave": "30 days over 36-month cycle (BCEA minimum for 5-day week)",
            "remuneration": {
                "amount": amount,
                "currency": ccy,
                "frequency": "Monthly",
                "note": "Net remuneration per CRM payroll register; benefits per enrolled schemes.",
            },
        },
    }
    canonical = canonical_sha256(evidence)
    document_sig = lick_sign(lick_key, canonical, evidence)
    employer_sig = hmac.new(
        lick_key,
        f"EMPLOYER|{canonical}|{EMPLOYER['representative']}".encode(),
        hashlib.sha256,
    ).hexdigest()
    employee_sig = hmac.new(
        lick_key,
        f"EMPLOYEE|{canonical}|{evidence['employee']['fullName']}|{eid}".encode(),
        hashlib.sha256,
    ).hexdigest()
    signatures = {
        "canonical_sha256": canonical,
        "document_lick_hex": document_sig,
        "employer_lick_hex": employer_sig,
        "employee_lick_hex": employee_sig,
    }
    evidence["signatures"] = signatures
    return evidence, signatures


def generate_contract_pdf(output_path: Path, evidence: Dict[str, Any]) -> Path:
    if not REPORTLAB_AVAILABLE:
        raise RuntimeError("reportlab required for employment contract PDFs")

    emp = evidence["employee"]
    terms = evidence["terms"]
    rem = terms["remuneration"]
    sigs = evidence["signatures"]
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TITLE", parent=styles["Heading1"], fontSize=14, spaceAfter=10)
    body_style = ParagraphStyle("BODY", parent=styles["Normal"], fontSize=9, leading=12, spaceAfter=6)
    small_style = ParagraphStyle("SMALL", parent=styles["Normal"], fontSize=7, leading=9, textColor=colors.grey)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(output_path), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm)
    story: List[Any] = []

    story.append(Paragraph("EMPLOYMENT CONTRACT", title_style))
    story.append(Paragraph(f"<b>{_escape(EMPLOYER['legalName'])}</b> (Reg: {EMPLOYER['registrationNumber']})", body_style))
    story.append(Spacer(1, 0.3 * cm))

    rows = [
        ["Contract ID", evidence["contractId"]],
        ["Employee", emp["fullName"]],
        ["Employee ID", emp["employeeId"]],
        ["Position", emp["position"]],
        ["Department", emp["department"]],
        ["Start Date", emp["startDate"]],
        ["Employment Type", terms["employmentType"]],
        ["Place of Work", terms["placeOfWork"]],
        ["Working Hours", terms["workingHours"]],
        ["Remuneration", f"{rem['currency']} {float(rem['amount']):,.2f} ({rem['frequency']})"],
        ["Probation", terms["probation"]],
        ["Notice Period", terms["noticePeriod"]],
        ["Annual Leave", terms["annualLeave"]],
        ["Sick Leave", terms["sickLeave"]],
        ["Jurisdiction", evidence["jurisdiction"]],
    ]
    table = Table([[Paragraph(f"<b>{_escape(a)}</b>", body_style), Paragraph(_escape(b), body_style)] for a, b in rows], colWidths=[5.5 * cm, 11 * cm])
    table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(table)
    story.append(Spacer(1, 0.4 * cm))

    story.append(Paragraph(
        "This contract is issued under the Basic Conditions of Employment Act 75 of 1997 (BCEA) "
        "and is prepared for submission to the Department of Employment and Labour.",
        body_style,
    ))
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph("<b>JOINT LICK ATTESTATION</b>", body_style))
    story.append(Paragraph(f"Employer: {EMPLOYER['representative']} ({EMPLOYER['representativeTitle']})", body_style))
    story.append(Paragraph(f"Employee: {emp['fullName']}", body_style))
    story.append(Spacer(1, 0.2 * cm))
    story.append(Paragraph(f"Document LICK: {sigs['document_lick_hex'][:48]}...", small_style))
    story.append(Paragraph(f"Employer LICK: {sigs['employer_lick_hex'][:48]}...", small_style))
    story.append(Paragraph(f"Employee LICK: {sigs['employee_lick_hex'][:48]}...", small_style))
    story.append(Paragraph(f"Canonical SHA256: {sigs['canonical_sha256']}", small_style))

    doc.build(story)
    return output_path


def contract_pdf_filename(full_name: str, employee_id: str) -> str:
    return f"{_safe_name(full_name, employee_id)}_employment_contract.pdf"
