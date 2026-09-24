#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Split global employment contract pack into SA Labour and TAC (tax authority) submissions.

Reads the Scribe global manifest + contract PDFs, classifies employees by CRM
jurisdiction, and emits:
  - sa-labour-za-{date}.zip       -> Department of Employment and Labour (ZA only)
  - sa-tax-tac-{date}.zip         -> SARS / tax authority compliance (ZA tax nexus)
      includes tac-statutory-summary.json + tac-emp201-statutory-summary.pdf
  - global-intl-{date}.zip        -> non-ZA international roster (reference copy)

Usage:
    python Scripts/split_employment_contracts_sa_tac.py
    python Scripts/split_employment_contracts_sa_tac.py --manifest path/to/submission-manifest.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import zipfile
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

DEFAULT_MANIFEST = REPO / "artifacts" / "employment-contracts" / "sa-labour-submission" / "submission-manifest.json"
DEFAULT_CONTRACTS = REPO / "artifacts" / "employment-contracts" / "sa-labour-submission" / "contracts"
DEFAULT_OUT = REPO / "artifacts" / "employment-contracts" / "sa-labour-submission"

UIF_MONTHLY_CAP_ZAR = Decimal("177.12")
SDL_RATE = Decimal("0.01")
UIF_RATE = Decimal("0.01")
TAC_PAYE_RATE = Decimal("0.50")


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _quantize(value: Decimal | float | int | str) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def _load_roster_index() -> Dict[str, Dict[str, Any]]:
    from korenet_infrastructure.sovereign.emergency_payroll_crm import (
        EmergencyPayrollCrmClient,
        warmup_crm_payroll_auth,
    )

    warmup_crm_payroll_auth()
    roster = EmergencyPayrollCrmClient().fetch_payroll_roster_from_crm(status="ACTIVE", payable_only=False)
    rows = roster.get("all_employees") or roster.get("employees") or []
    index: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        eid = str(row.get("beneficiaryId") or row.get("employee_id") or "").strip()
        if not eid:
            continue
        ccy = str(row.get("currency") or "ZAR").upper()
        country = str(row.get("country") or ("ZA" if ccy == "ZAR" else "INTL")).upper()
        gross = _quantize(row.get("amount") or row.get("gross_earnings") or row.get("salary_usd") or 0)
        index[eid] = {
            "country": country,
            "currency": ccy,
            "taxJurisdiction": "ZA" if ccy == "ZAR" or country in ("ZA", "ZAF") else ccy,
            "grossEarnings": str(gross),
            "fullName": str(row.get("destinationAccountHolder") or row.get("full_name") or eid),
            "destinationAccount": str(row.get("destinationAccountNumber") or row.get("account_number") or ""),
        }
    return index


def _is_za(meta: Mapping[str, Any]) -> bool:
    country = str(meta.get("country") or "").upper()
    return country in ("ZA", "ZAF") or str(meta.get("currency") or "").upper() == "ZAR"


def _resolve_emp201_prn(period: str, correlation_id: str) -> str:
    """SARS EMP201 payment reference (PRN) for the payroll tax period."""
    explicit = (os.environ.get("KORENET_EMP201_PRN") or os.environ.get("EMP201_PRN") or "").strip()
    if explicit:
        return explicit
    period_tag = period.replace("-", "")
    corr_tail = correlation_id.split("-")[-1].upper()
    return f"PRN-{period_tag}-{corr_tail}"


def _summary_tax_overrides(gross: Decimal, meta: Mapping[str, Any]) -> Dict[str, Decimal]:
    """Build TAC summary overrides: 50% PAYE default; UIF/SDL caps."""
    overrides: Dict[str, Decimal] = {}
    if gross > 0:
        uif = min(_quantize(gross * UIF_RATE), UIF_MONTHLY_CAP_ZAR)
        overrides["UIF_EE"] = uif
        overrides["UIF_ER"] = uif
        overrides["SDL"] = _quantize(gross * SDL_RATE)
        paye_rate_raw = (os.environ.get("KORENET_PAYROLL_ZA_PAYE_RATE") or "").strip()
        paye_rate = Decimal(paye_rate_raw) if paye_rate_raw else TAC_PAYE_RATE
        overrides["PAYE"] = _quantize(gross * paye_rate)
    for key in ("PAYE", "UIF_EE", "UIF_ER", "SDL"):
        raw = meta.get(key) or meta.get(key.lower())
        if raw is not None and str(raw).strip():
            overrides[key] = _quantize(raw)
    return overrides


def _build_tac_statutory_summary(
    sa_tac: List[Dict[str, Any]],
    roster_index: Dict[str, Dict[str, Any]],
    *,
    correlation_id: str,
    generated_at: str,
    output_dir: Path,
) -> Tuple[Dict[str, Any], Path, Path]:
    from korenet_infrastructure.sovereign.payroll_compliance_settlement import (
        Emp201Reference,
        EmployeePayrollLine,
        build_payroll_settlement,
        resolve_paying_account,
    )

    period = generated_at[:7]
    emp201_prn = _resolve_emp201_prn(period, correlation_id)

    paying = resolve_paying_account(
        {
            "vault_id": "FNB_ZAR_NOMFC_PRIMARY",
            "name": "KORE COLLECTIVE (PTY) LTD",
            "jurisdiction": "ZA",
            "currency": "ZAR",
            "account_number": "62792142095",
            "employer_of_record": "KORE COLLECTIVE (PTY) LTD",
        }
    )

    employee_lines: List[EmployeePayrollLine] = []
    contract_links: List[Dict[str, str]] = []
    for contract in sa_tac:
        eid = str(contract.get("employeeId") or "")
        meta = roster_index.get(eid, {})
        gross = _quantize(meta.get("grossEarnings") or 0)
        employee_lines.append(
            EmployeePayrollLine(
                employee_id=eid,
                full_name=str(contract.get("fullName") or meta.get("fullName") or eid),
                gross_earnings=gross,
                currency="ZAR",
                destination_account=str(meta.get("destinationAccount") or ""),
                tax_overrides=_summary_tax_overrides(gross, meta),
            )
        )
        contract_links.append(
            {
                "employeeId": eid,
                "fullName": str(contract.get("fullName") or meta.get("fullName") or eid),
                "contractId": str(contract.get("contractId") or ""),
                "contractPdf": str(contract.get("pdf") or ""),
                "grossEarningsZar": str(gross),
            }
        )

    settlement = build_payroll_settlement(
        employee_lines,
        paying,
        period=period,
        run_id=f"EMP-CONTRACTS-TAC-{period.replace('-', '')}",
        correlation_id=correlation_id,
        emp201=Emp201Reference(prn=emp201_prn, period=period),
        validate_references=True,
        build_instructions=False,
    )

    totals_by_type: Dict[str, Decimal] = {}
    for emp in settlement.employees:
        for d in emp.deductions:
            totals_by_type[d.tax_type] = totals_by_type.get(d.tax_type, Decimal("0")) + d.amount

    summary: Dict[str, Any] = {
        "packTitle": "SARS TAC statutory summary (EMP201)",
        "submissionTarget": "SARS (South African Revenue Service)",
        "correlationId": correlation_id,
        "generatedAtUtc": generated_at,
        "period": period,
        "emp201": {"prn": emp201_prn, "period": period},
        "authority": "SARS",
        "employeeCount": len(sa_tac),
        "contractLinks": contract_links,
        "statutoryTotals": {
            "PAYE": str(totals_by_type.get("PAYE", Decimal("0"))),
            "UIF_EE": str(totals_by_type.get("UIF_EE", Decimal("0"))),
            "UIF_ER": str(totals_by_type.get("UIF_ER", Decimal("0"))),
            "SDL": str(totals_by_type.get("SDL", Decimal("0"))),
        },
        "runTotals": settlement.run_totals.to_dict(),
        "remittances": [r.to_dict() for r in settlement.remittances],
        "employees": [
            {
                "employee_id": e.employee_id,
                "full_name": e.full_name,
                "gross_earnings": str(e.gross_earnings),
                "net_pay": str(e.net_pay),
                "deductions": [
                    {"tax_type": d.tax_type, "amount": str(d.amount), "reduces_net_pay": d.reduces_net_pay}
                    for d in e.deductions
                ],
            }
            for e in settlement.employees
        ],
        "notes": [
            f"PAYE computed at {TAC_PAYE_RATE * 100:.0f}% of gross (override via KORENET_PAYROLL_ZA_PAYE_RATE).",
            "UIF capped at ZAR 177.12 per month; SDL at 1% employer levy.",
            "Attach employment contracts in this zip for SARS payroll tax compliance (TAC).",
        ],
    }

    json_path = output_dir / f"tac-statutory-summary-{period}.json"
    json_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    pdf_path = output_dir / f"tac-emp201-statutory-summary-{period}.pdf"
    _write_tac_summary_pdf(pdf_path, summary)
    return summary, json_path, pdf_path


def _write_tac_summary_pdf(path: Path, summary: Dict[str, Any]) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    y = height - 50
    lines = [
        "SARS Tax Authority Compliance (TAC) - EMP201 Statutory Summary",
        f"Period: {summary.get('period')}",
        f"EMP201 PRN: {summary.get('emp201', {}).get('prn')}",
        f"Correlation: {summary.get('correlationId')}",
        f"Generated (UTC): {summary.get('generatedAtUtc')}",
        f"ZA employees: {summary.get('employeeCount')}",
        "",
        "Statutory totals (ZAR):",
        f"  PAYE (employee withholding): {summary.get('statutoryTotals', {}).get('PAYE')}",
        f"  UIF (employee): {summary.get('statutoryTotals', {}).get('UIF_EE')}",
        f"  UIF (employer): {summary.get('statutoryTotals', {}).get('UIF_ER')}",
        f"  SDL (employer levy): {summary.get('statutoryTotals', {}).get('SDL')}",
        "",
        f"Gross payroll total: {summary.get('runTotals', {}).get('gross_total')}",
        f"Employee net total: {summary.get('runTotals', {}).get('employee_net_total')}",
        f"Statutory remittance total: {summary.get('runTotals', {}).get('statutory_remittance_total')}",
        "",
        "This pack includes LICK-signed employment contracts and tac-statutory-summary.json.",
    ]
    for line in lines:
        c.drawString(50, y, line[:110])
        y -= 18
        if y < 60:
            c.showPage()
            y = height - 50
    c.save()


def _write_zip(
    path: Path,
    *,
    title: str,
    submission_target: str,
    contracts: List[Dict[str, Any]],
    contracts_dir: Path,
    correlation_id: str,
    generated_at: str,
    counts: Dict[str, int],
    extra_files: Optional[Dict[str, Path]] = None,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        manifest = {
            "packTitle": title,
            "submissionTarget": submission_target,
            "correlationId": correlation_id,
            "generatedAtUtc": generated_at,
            "employeeCount": len(contracts),
            "classificationCounts": counts,
            "contracts": contracts,
        }
        if extra_files:
            manifest["attachments"] = list(extra_files.keys())
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))
        for entry in contracts:
            pdf = contracts_dir / entry["pdf"]
            if pdf.is_file():
                zf.write(pdf, entry["pdf"])
        for arc_name, file_path in (extra_files or {}).items():
            if file_path.is_file():
                zf.write(file_path, arc_name)
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description="Split global employment contracts for SA + TAC")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--contracts-dir", type=Path, default=DEFAULT_CONTRACTS)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    if not args.manifest.is_file():
        print(f"Manifest not found: {args.manifest}", file=sys.stderr)
        return 1

    data = json.loads(args.manifest.read_text(encoding="utf-8"))
    contracts: List[Dict[str, Any]] = list(data.get("contracts") or [])
    if not contracts:
        print("No contracts in manifest.", file=sys.stderr)
        return 1

    roster_index = _load_roster_index()
    sa_labour: List[Dict[str, Any]] = []
    sa_tac: List[Dict[str, Any]] = []
    global_intl: List[Dict[str, Any]] = []

    for c in contracts:
        eid = str(c.get("employeeId") or "")
        meta = roster_index.get(eid, {})
        enriched = {
            **c,
            "country": meta.get("country"),
            "currency": meta.get("currency"),
            "taxJurisdiction": meta.get("taxJurisdiction"),
            "grossEarnings": meta.get("grossEarnings"),
        }
        if _is_za(meta):
            sa_labour.append(enriched)
            sa_tac.append(enriched)
        else:
            global_intl.append(enriched)

    generated_at = _utcnow()
    date_tag = generated_at[:10]
    correlation_id = str(data.get("correlationId") or f"SCRIBE-SPLIT-{date_tag}")

    tac_summary, tac_json_path, tac_pdf_path = _build_tac_statutory_summary(
        sa_tac,
        roster_index,
        correlation_id=correlation_id,
        generated_at=generated_at,
        output_dir=args.output_dir,
    )

    counts = Counter(
        {
            "sa_labour": len(sa_labour),
            "sa_tac": len(sa_tac),
            "global_intl": len(global_intl),
            "global_total": len(contracts),
        }
    )

    tac_extra = {
        tac_json_path.name: tac_json_path,
        tac_pdf_path.name: tac_pdf_path,
    }

    sa_labour_zip = _write_zip(
        args.output_dir / f"sa-labour-za-{date_tag}.zip",
        title="SA Department of Employment and Labour - ZA employment contracts",
        submission_target="Department of Employment and Labour (South Africa)",
        contracts=sa_labour,
        contracts_dir=args.contracts_dir,
        correlation_id=correlation_id,
        generated_at=generated_at,
        counts=dict(counts),
    )
    tac_zip = _write_zip(
        args.output_dir / f"sa-tax-tac-{date_tag}.zip",
        title="SARS Tax Authority Compliance (TAC) - ZA payroll employment contracts",
        submission_target="SARS (South African Revenue Service) - EMP201 / payroll tax compliance",
        contracts=sa_tac,
        contracts_dir=args.contracts_dir,
        correlation_id=correlation_id,
        generated_at=generated_at,
        counts=dict(counts),
        extra_files=tac_extra,
    )
    intl_zip = _write_zip(
        args.output_dir / f"global-intl-{date_tag}.zip",
        title="International employment contracts (non-ZA)",
        submission_target="Employer records - international jurisdictions",
        contracts=global_intl,
        contracts_dir=args.contracts_dir,
        correlation_id=correlation_id,
        generated_at=generated_at,
        counts=dict(counts),
    )

    summary = {
        "generatedAtUtc": generated_at,
        "sourceManifest": str(args.manifest),
        "correlationId": correlation_id,
        "counts": dict(counts),
        "tacStatutoryTotals": tac_summary.get("statutoryTotals"),
        "emp201Prn": tac_summary.get("emp201", {}).get("prn"),
        "packs": {
            "saLabourZa": str(sa_labour_zip),
            "saTaxTac": str(tac_zip),
            "globalIntl": str(intl_zip),
            "tacStatutorySummaryJson": str(tac_json_path),
            "tacStatutorySummaryPdf": str(tac_pdf_path),
        },
    }
    summary_path = args.output_dir / f"split-submission-summary-{date_tag}.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
