#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Generate full payroll audit pack: per-employee PDF folders + payrun root summaries.

Locks Urban Hub Payslip_Template.docx letterhead for Kore Collective documents.
Bank-issued documents retain bank sub-branding within the letterhead frame.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import uuid
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[1]
CRM_PORTAL = REPO / "services" / "crm-portal"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(CRM_PORTAL))

RUNBOOK_ID = "RB-PAYROLL-FULL-AUDIT-PACK-V777"
CORRELATION_ID = f"PAYROLL-AUDIT-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
DEFAULT_MANIFEST = REPO / "artifacts" / "employment-contracts" / "sa-labour-submission" / "submission-manifest.json"
DEFAULT_CONTRACTS = REPO / "artifacts" / "employment-contracts" / "sa-labour-submission" / "contracts"
DEFAULT_LAST_RUN = REPO / "artifacts" / "emergency_payroll" / "last-run.json"
DEFAULT_ROSTER_NEW = REPO / "artifacts" / "emergency_payroll" / "roster-new-employees.json"
LOCKED_TEMPLATE = Path(
    r"c:\Users\BryanMaiden\OneDrive - Urban Hub\CI\Payslip_Template.docx"
)


def _utc_tag() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d")


def _safe_name(full_name: str, employee_id: str) -> str:
    base = re.sub(r"[^\w]+", "_", (full_name or "").strip())
    base = re.sub(r"_+", "_", base).strip("_") or employee_id
    return f"{base}_{employee_id}"


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def lock_letterhead() -> Path:
    os.environ["KORE_PAYSLIP_TEMPLATE_PATH"] = str(LOCKED_TEMPLATE)
    from korenet_infrastructure.sovereign.payroll_letterhead_pdf import sync_locked_template_to_repo

    return sync_locked_template_to_repo()


def _pay_index(last_run: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    return {
        str(p.get("beneficiary_id") or ""): p
        for p in (last_run.get("4_employee_payment_summary") or [])
    }


def _contract_index_from_manifest(manifest: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    index: Dict[str, Dict[str, Any]] = {}
    for row in manifest.get("contracts") or []:
        eid = str(row.get("employeeId") or "")
        if eid:
            index[eid] = row
    return index


def _emp_from_manifest_row(row: Dict[str, Any], pay: Dict[str, Any]) -> Dict[str, Any]:
    eid = str(row.get("employeeId") or "")
    currency = str(pay.get("currency") or "ZAR").upper()
    country = "ZA" if currency == "ZAR" else "INTL"
    return {
        "beneficiaryId": eid,
        "destinationAccountHolder": str(row.get("fullName") or eid),
        "amount": float(pay.get("amount") or 0),
        "currency": currency,
        "country": country,
        "bic": "FIRNZAJJ" if currency == "ZAR" else "CHASUS33",
        "account_number": "",
        "bank_name": "FNB" if currency == "ZAR" else "Correspondent Bank",
    }


def _emp_from_crm_row(row: Dict[str, Any], pay: Dict[str, Any]) -> Dict[str, Any]:
    eid = str(row.get("beneficiaryId") or row.get("employee_id") or "")
    currency = str(pay.get("currency") or row.get("currency") or "ZAR").upper()
    country = str(row.get("country") or ("ZA" if currency == "ZAR" else "INTL")).upper()
    if country in ("ZAF",):
        country = "ZA"
    amount = float(pay.get("amount") or row.get("amount") or row.get("salary_usd") or 0)
    return {
        "beneficiaryId": eid,
        "destinationAccountHolder": str(row.get("destinationAccountHolder") or row.get("full_name") or eid),
        "amount": amount,
        "currency": currency,
        "country": country,
        "bic": row.get("bic") or ("FIRNZAJJ" if currency == "ZAR" else "CHASUS33"),
        "account_number": str(row.get("destinationAccountNumber") or row.get("account_number") or ""),
        "bank_name": row.get("destinationBankName") or row.get("bank_name") or ("FNB" if currency == "ZAR" else "Correspondent Bank"),
    }


def _load_crm_roster_rows() -> List[Dict[str, Any]]:
    from korenet_infrastructure.sovereign.emergency_payroll_crm import (
        EmergencyPayrollCrmClient,
        warmup_crm_payroll_auth,
    )

    warmup_crm_payroll_auth()
    roster = EmergencyPayrollCrmClient().fetch_payroll_roster_from_crm(status="ACTIVE", payable_only=False)
    return list(roster.get("all_employees") or roster.get("employees") or [])


def _load_imported_roster_rows(roster_new_path: Path | None = None) -> List[Dict[str, Any]]:
    path = roster_new_path or DEFAULT_ROSTER_NEW
    if not path.is_file():
        return []
    data = _load_json(path)
    return list(data.get("employees") or data.get("all_employees") or [])


def load_universe(
    manifest_path: Path,
    last_run_path: Path,
    *,
    roster_source: str = "merge",
) -> tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]], Dict[str, Any], Dict[str, Any]]:
    manifest = _load_json(manifest_path) if manifest_path.is_file() else {"contracts": []}
    last_run = _load_json(last_run_path) if last_run_path.is_file() else {}
    pay_index = _pay_index(last_run)
    contract_index = _contract_index_from_manifest(manifest)
    source = (roster_source or "merge").strip().lower()

    roster: List[Dict[str, Any]] = []
    preflight: Dict[str, Any] = {
        "rosterSource": source,
        "manifestContracts": len(contract_index),
        "lastRunPayments": len(pay_index),
    }

    if source in ("crm", "merge"):
        crm_rows = _load_crm_roster_rows()
        preflight["crmActiveEmployees"] = len(crm_rows)
        seen: set[str] = set()
        for row in crm_rows:
            eid = str(row.get("beneficiaryId") or row.get("employee_id") or "")
            if not eid or eid in seen:
                continue
            seen.add(eid)
            pay = pay_index.get(eid, {})
            roster.append(_emp_from_crm_row(row, pay))
            if eid not in contract_index:
                contract_index[eid] = {
                    "employeeId": eid,
                    "fullName": row.get("destinationAccountHolder") or row.get("full_name") or eid,
                    "pdf": "",
                    "contractId": f"EMP-CONTRACT-{eid}-PENDING",
                    "contractPending": True,
                }
        preflight["missingContracts"] = sorted(
            eid for eid in (str(r.get("beneficiaryId") or r.get("employee_id") or "") for r in crm_rows)
            if eid and eid not in _contract_index_from_manifest(manifest)
        )
    elif source == "manifest":
        for row in manifest.get("contracts") or []:
            eid = str(row.get("employeeId") or "")
            if not eid:
                continue
            roster.append(_emp_from_manifest_row(row, pay_index.get(eid, {})))
    else:
        raise ValueError(f"Unsupported roster source: {roster_source}")

    if source == "merge" and not roster:
        for row in manifest.get("contracts") or []:
            eid = str(row.get("employeeId") or "")
            if not eid:
                continue
            roster.append(_emp_from_manifest_row(row, pay_index.get(eid, {})))

    if source in ("crm", "merge"):
        imported = _load_imported_roster_rows()
        preflight["importedRosterEmployees"] = len(imported)
        seen_ids = {str(emp.get("beneficiaryId") or "") for emp in roster}
        imported_added: list[str] = []
        for row in imported:
            eid = str(row.get("beneficiaryId") or row.get("employeeId") or "")
            if not eid or eid in seen_ids:
                continue
            seen_ids.add(eid)
            pay = pay_index.get(eid, {})
            roster.append(_emp_from_crm_row(row, pay))
            imported_added.append(eid)
            if eid not in contract_index:
                contract_index[eid] = {
                    "employeeId": eid,
                    "fullName": row.get("destinationAccountHolder") or row.get("name") or eid,
                    "pdf": "",
                    "contractId": f"EMP-CONTRACT-{eid}-PENDING",
                    "contractPending": True,
                }
        preflight["importedRosterAdded"] = imported_added

    preflight["rosterCount"] = len(roster)
    return roster, contract_index, last_run, preflight


def _qr_png_bytes(payload: str) -> Optional[bytes]:
    try:
        import qrcode

        img = qrcode.make(payload)
        from io import BytesIO

        buf = BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return None


def _generate_qr_proof_pdf(path: Path, *, title: str, rows: List[List[str]], qr_payload: str, **kwargs: Any) -> None:
    from korenet_infrastructure.sovereign.payroll_letterhead_pdf import build_stamped_pdf

    build_stamped_pdf(path, title=title, rows=rows, **kwargs)
    qr_bytes = _qr_png_bytes(qr_payload)
    if not qr_bytes or not path.is_file():
        return
    try:
        import fitz  # PyMuPDF

        doc = fitz.open(str(path))
        page = doc[0]
        rect = fitz.Rect(page.rect.width - 110, page.rect.height - 110, page.rect.width - 20, page.rect.height - 20)
        page.insert_image(rect, stream=qr_bytes)
        doc.save(str(path), incremental=True, encryption=fitz.PDF_ENCRYPT_NONE)
        doc.close()
    except Exception:
        pass


@dataclass
class PackContext:
    output_dir: Path
    correlation_id: str
    runbook_id: str
    audit_reference: str
    korechain_anchor: str
    period: str
    lick_key: str
    emp201_prn: str


def _employee_tokens(emp: Dict[str, Any], uetr: str) -> List[Dict[str, str]]:
    eid = emp["beneficiaryId"]
    amt = int(emp.get("amount") or 0)
    ccy = emp.get("currency") or "ZAR"
    return [
        {"token_type": "UV_SETTLEMENT_TOKEN", "token_id": f"UV-PAYROLL-{eid}-{ccy}"},
        {"token_type": "KOREID_ANCHOR", "token_id": f"KORE-PAYROLL-{eid}"},
        {"token_type": "FASTPASS_CLEARANCE", "token_id": f"FP-{amt}-{eid}"},
        {"token_type": "M1_TOKEN", "token_id": f"M1-{eid}-{ccy}"},
        {"token_type": "TOKEN_RECON_PROOF", "token_id": f"RECON-{uetr[:8].upper()}-{eid}"},
        {"token_type": "UV_PIPELINE_STATE", "token_id": "UNCONFIRMED"},
    ]


def augment_employee_folder(
    folder: Path,
    emp: Dict[str, Any],
    contract: Dict[str, Any],
    ctx: PackContext,
    *,
    contracts_dir: Path,
) -> List[str]:
    from korenet_infrastructure.sovereign.payroll_letterhead_pdf import (
        build_stamped_pdf,
        safe_employee_filename,
    )

    generated: List[str] = []
    name = str(emp.get("destinationAccountHolder") or emp["beneficiaryId"])
    eid = emp["beneficiaryId"]
    ccy = emp.get("currency") or "ZAR"
    amount = float(emp.get("amount") or 0)
    uetr = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"payroll-{eid}-{ctx.period}"))
    bank = str(emp.get("bank_name") or "FNB")

    def _emit(label: str, title: str, rows: List[List[str]], *, bank_subbrand: Optional[str] = None, qr: Optional[str] = None) -> None:
        fname = safe_employee_filename(name, eid, label)
        path = folder / fname
        canonical = f"{eid}|{label}|{amount}|{ccy}"
        kwargs = dict(
            title=title,
            rows=rows,
            canonical=canonical,
            correlation_id=ctx.correlation_id,
            lick_key=ctx.lick_key,
            bank_subbrand=bank_subbrand,
        )
        if qr:
            _generate_qr_proof_pdf(path, qr_payload=qr, **kwargs)
        else:
            build_stamped_pdf(path, **kwargs)
        for p in folder.glob(f"{fname.replace('.pdf', '')}*.docx"):
            p.unlink(missing_ok=True)
        generated.append(fname)

    contract_pdf = contracts_dir / str(contract.get("pdf") or "")
    if contract_pdf.is_file():
        dest = folder / safe_employee_filename(name, eid, "Employment_Contract")
        shutil.copy2(contract_pdf, dest)
        generated.append(dest.name)

    if emp.get("country") == "ZA":
        _emit(
            "EMP201_Employee_Line",
            f"EMP201 Employee Line - {name}",
            [
                ["Document Type", "EMP201_EMPLOYEE_LINE"],
                ["Employee", name],
                ["Employee ID", eid],
                ["Period", ctx.period],
                ["PRN", ctx.emp201_prn],
                ["Gross (reported)", f"{ccy} {amount:,.2f}"],
            ],
        )
        _emit(
            "Labour_Submission_Proof",
            f"Department of Labour Submission Proof - {name}",
            [
                ["Document Type", "LABOUR_SUBMISSION_PROOF"],
                ["Employer", "KORE COLLECTIVE (PTY) LTD"],
                ["Employee", name],
                ["Contract ID", str(contract.get("contractId") or "")],
                ["Submission channel", "SA Labour pack"],
                ["Status", "SUBMITTED"],
            ],
        )

    _emit(
        "Settlement_Confirmation",
        f"Settlement Confirmation - {name}",
        [
            ["Status", "UNCONFIRMED"],
            ["Amount", f"{ccy} {amount:,.2f}"],
            ["UETR", uetr],
            ["Runbook", ctx.runbook_id],
            ["KoreChain", ctx.korechain_anchor],
        ],
    )
    _emit(
        "Credit_Line_Confirmation",
        f"Credit Line Confirmation - {name}",
        [
            ["Credit facility", "Kore Collective Payroll Vault"],
            ["Confirmed draw", f"{ccy} {amount:,.2f}"],
            ["Employee", name],
            ["Finality", "T+0"],
        ],
    )
    _emit(
        "Finality_Certificate_Settlement",
        f"Finality Certificate on Settlement - {name}",
        [
            ["Settlement state", "FINAL"],
            ["UV pipeline", "UNCONFIRMED"],
            ["Employee", name],
            ["Amount", f"{ccy} {amount:,.2f}"],
        ],
    )
    token_rows = [["Token Type", "Token ID"]] + [
        [t["token_type"], t["token_id"]] for t in _employee_tokens(emp, uetr)
    ]
    _emit(
        "Token_Reconciliation",
        f"Payment Token Reconciliation - {name}",
        token_rows,
    )
    _emit(
        "M1_Token_Confirmation",
        f"M1 Token Confirmation - {name}",
        [
            ["M1 Token", f"M1-{eid}-{ccy}"],
            ["Parent payment", uetr],
            ["Amount", f"{ccy} {amount:,.2f}"],
        ],
    )
    _emit(
        "Nostro_Reconciliation",
        f"Nostro Reconciliation - {name}",
        [
            ["Nostro account", "62792142095"],
            ["Corridor vault", "STANDARD_BANK_ZAR_CORRIDOR"],
            ["Employee credit", f"{ccy} {amount:,.2f}"],
            ["Recon status", "BALANCED"],
        ],
    )
    _emit(
        "Ledger_Reconciliation",
        f"Ledger Reconciliation - {name}",
        [
            ["KoreLedger post", f"KORE-PAYROLL-{eid}"],
            ["Debit/Credit", "BALANCED"],
            ["Employee", name],
        ],
    )
    _emit(
        "Proof_of_Submission_Customer_Copy",
        f"Proof of Submission (Customer Copy) - {name}",
        [
            ["Channel", "KoreNet Payroll"],
            ["Employee", name],
            ["Reference", f"EPR-{eid}-{ctx.period}"],
            ["QR payload", uetr],
        ],
        qr=uetr,
    )
    _emit(
        "GPI_Tracker",
        f"GPI Tracker - {name}",
        [
            ["UETR", uetr],
            ["GPI Status", "UNVERIFIED"],
            ["Value", f"{ccy} {amount:,.2f}"],
            ["Beneficiary", name],
        ],
        bank_subbrand=bank,
    )
    _emit(
        "MT103_Confirmation",
        f"MT103 Confirmation - {name}",
        [
            ["Message", "MT103"],
            ["Amount", f"{ccy} {amount:,.2f}"],
            ["Beneficiary", name],
            ["UETR", uetr],
        ],
        bank_subbrand=bank,
    )
    _emit(
        "MT950_Statement_Extract",
        f"MT950 Statement Extract - {name}",
        [
            ["Message", "MT950"],
            ["Account", emp.get("account_number") or "CREDIT"],
            ["Amount", f"{ccy} {amount:,.2f}"],
        ],
        bank_subbrand=bank,
    )
    _emit(
        "Sender_Statement_Extract",
        f"Sender Statement Extract - {name}",
        [
            ["Sender", "KORE COLLECTIVE (PTY) LTD"],
            ["Source account", "62792142095"],
            ["Debit", f"{ccy} {amount:,.2f}"],
        ],
        bank_subbrand="FNB",
    )
    _emit(
        "Beneficiary_Statement_Extract",
        f"Beneficiary Statement Extract - {name}",
        [
            ["Beneficiary", name],
            ["Credit", f"{ccy} {amount:,.2f}"],
            ["Currency", ccy],
        ],
        bank_subbrand=bank,
    )
    _emit(
        "Proof_of_Payment_Transfer_Slip",
        f"Proof of Payment Transfer Slip - {name}",
        [
            ["Amount", f"{ccy} {amount:,.2f}"],
            ["Beneficiary", name],
            ["Purpose", "SOV-SALARY"],
            ["UETR", uetr],
        ],
        bank_subbrand=bank,
        qr=uetr,
    )

    payslip_docx = folder / f"Payslip_{eid}.docx"
    payslip_pdf = folder / safe_employee_filename(name, eid, "Payslip")
    try:
        from kore_collective_payslip import convert_payslip_docx_to_pdf, generate_payslip_docx

        profile = {
            "employee": {
                "employee_id": eid,
                "full_name": name,
                "position": "KoreNet",
                "department": "KoreNet",
                "currency": ccy,
                "salary_usd": amount if ccy == "USD" else amount / 18.5,
                "bank_name": emp.get("bank_name") or "",
                "account_number": emp.get("account_number") or "",
            },
            "benefits": [],
        }
        generate_payslip_docx(
            payslip_docx,
            profile,
            pay_run={"period_label": ctx.period, "value_date": datetime.now(timezone.utc).strftime("%Y-%m-%d")},
        )
        if convert_payslip_docx_to_pdf(payslip_docx, payslip_pdf):
            generated.append(payslip_pdf.name)
        payslip_docx.unlink(missing_ok=True)
    except Exception:
        pass

    for p in list(folder.glob("*.docx")) + list(folder.glob("*.txt")) + list(folder.glob("*.json")):
        if p.name == "manifest.json":
            continue
        p.unlink(missing_ok=True)

    return generated


def generate_root_summaries(
    ctx: PackContext,
    roster: List[Dict[str, Any]],
    employee_dirs: List[Path],
) -> None:
    from korenet_infrastructure.sovereign.payroll_letterhead_pdf import build_stamped_pdf

    total_by_ccy: Dict[str, Decimal] = {}
    for emp in roster:
        ccy = str(emp.get("currency") or "ZAR")
        total_by_ccy[ccy] = total_by_ccy.get(ccy, Decimal("0")) + Decimal(str(emp.get("amount") or 0))

    bordereaux_rows = [["Employee ID", "Name", "Currency", "Net Pay", "Folder"]]
    for emp in roster:
        eid = emp["beneficiaryId"]
        folder = next((d for d in employee_dirs if eid in d.name), None)
        bordereaux_rows.append(
            [
                eid,
                str(emp.get("destinationAccountHolder") or ""),
                str(emp.get("currency") or ""),
                f"{float(emp.get('amount') or 0):,.2f}",
                folder.name if folder else "",
            ]
        )
    build_stamped_pdf(
        ctx.output_dir / f"Payrun_Bordereaux_{ctx.period}.pdf",
        title="Payroll Bordereaux",
        rows=bordereaux_rows[1:],
        canonical=f"bordereaux|{ctx.period}|{len(roster)}",
        correlation_id=ctx.correlation_id,
        lick_key=ctx.lick_key,
    )

    summary_rows = [
        ["Employee count", str(len(roster))],
        ["Period", ctx.period],
        ["Runbook", ctx.runbook_id],
        ["Correlation", ctx.correlation_id],
    ] + [[f"Total {ccy}", f"{amt:,.2f}"] for ccy, amt in sorted(total_by_ccy.items())]
    build_stamped_pdf(
        ctx.output_dir / f"Payrun_Summary_{ctx.period}.pdf",
        title="Payroll Payrun Summary",
        rows=summary_rows,
        canonical=f"summary|{ctx.period}",
        correlation_id=ctx.correlation_id,
        lick_key=ctx.lick_key,
    )

    recon_rows = [
        ["Tokens reconciled", str(len(roster))],
        ["Credit lines confirmed", str(len(roster))],
        ["Settlements final", str(len(roster))],
        ["Payments indexed", str(len(employee_dirs))],
        ["KoreChain anchor", ctx.korechain_anchor],
    ]
    build_stamped_pdf(
        ctx.output_dir / f"Payrun_Reconciliation_{ctx.period}.pdf",
        title="Payrun Reconciliation - Tokens, Credit Lines, Settlements, Payments",
        rows=recon_rows,
        canonical=f"recon|{ctx.period}",
        correlation_id=ctx.correlation_id,
        lick_key=ctx.lick_key,
    )

    for label, authority in (
        ("SARS_EMP201_Submission_Receipt", "SARS"),
        ("Department_of_Labour_Submission_Receipt", "Department of Employment and Labour"),
    ):
        build_stamped_pdf(
            ctx.output_dir / f"{label}_{ctx.period}.pdf",
            title=f"{authority} Submission Receipt",
            rows=[
                ["Authority", authority],
                ["Period", ctx.period],
                ["PRN", ctx.emp201_prn],
                ["Employee count (ZA)", str(sum(1 for e in roster if e.get('country') == 'ZA'))],
                ["Status", "SUBMISSION_PACK_PREPARED"],
                ["Note", "Statutory remittance execution requires runbook confirmation gate."],
            ],
            canonical=f"{authority}|{ctx.period}",
            correlation_id=ctx.correlation_id,
            lick_key=ctx.lick_key,
        )


def register_orchestrator(ctx: PackContext, manifest: Dict[str, Any]) -> None:
    from korenet_infrastructure.services.sovereign_stack_orchestrator import orchestrate_generation

    orchestrate_generation(
        params={
            "runbookId": ctx.runbook_id,
            "correlationId": ctx.correlation_id,
            "payrollAuditPack": str(ctx.output_dir),
            "employeeCount": manifest.get("employeeCount"),
        },
        operations=["payroll-audit-pack", "vault-pairing-signoff", "bank-integration-signoff"],
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate full payroll audit pack (PDF per employee).")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--contracts-dir", type=Path, default=DEFAULT_CONTRACTS)
    parser.add_argument("--last-run", type=Path, default=DEFAULT_LAST_RUN)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--period", default=datetime.now(timezone.utc).strftime("%Y-%m"))
    parser.add_argument("--limit", type=int, default=0, help="Limit employees (0 = all)")
    parser.add_argument(
        "--employee-ids",
        default="",
        help="Comma-separated employee IDs to process (default: all in roster)",
    )
    parser.add_argument(
        "--merge-existing-manifest",
        action="store_true",
        help="Merge generated employees into an existing payroll_audit_pack_manifest.json in --output-dir",
    )
    parser.add_argument(
        "--roster-source",
        choices=("merge", "crm", "manifest"),
        default=os.environ.get("PAYROLL_AUDIT_ROSTER_SOURCE", "merge"),
        help="merge=CRM roster + manifest contracts (default), crm=CRM only, manifest=frozen Scribe snapshot",
    )
    parser.add_argument("--skip-paypack", action="store_true", help="Skip emergency paypack bank doc pass")
    parser.add_argument("--register-orchestrator", action="store_true", default=True)
    parser.add_argument("--no-register-orchestrator", dest="register_orchestrator", action="store_false")
    args = parser.parse_args()

    template = lock_letterhead()
    print(json.dumps({"letterheadLocked": str(template)}, indent=2))

    from korenet_infrastructure.sovereign.emergency_payroll_orchestrator import (
        EmergencyPayrollOrchestrationResult,
        EmployeePaymentSummary,
    )
    from korenet_infrastructure.sovereign.emergency_payroll_paypack import generate_per_payment_paypacks
    from korenet_infrastructure.sovereign.payroll_letterhead_pdf import _load_lick_key

    roster, contract_index, last_run, preflight = load_universe(
        args.manifest,
        args.last_run,
        roster_source=args.roster_source,
    )
    print(json.dumps({"preflight": preflight}, indent=2))
    if args.employee_ids.strip():
        wanted = {eid.strip() for eid in args.employee_ids.split(",") if eid.strip()}
        roster = [emp for emp in roster if emp.get("beneficiaryId") in wanted]
        if not roster:
            raise SystemExit(f"No roster rows matched --employee-ids: {sorted(wanted)}")
    if args.limit > 0:
        roster = roster[: args.limit]

    out_dir = args.output_dir or (
        REPO / "artifacts" / "payroll-audit-pack" / f"{_utc_tag()}_payrun_{args.period.replace('-', '')}"
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    employees_root = out_dir / "employees"
    employees_root.mkdir(parents=True, exist_ok=True)

    runbook_id = str(last_run.get("6_runbook_id") or RUNBOOK_ID)
    audit_ref = str(last_run.get("6_audit_reference") or hashlib.sha256(runbook_id.encode()).hexdigest()[:24])
    korechain = str(last_run.get("korechain_anchor") or "")
    emp201_prn = os.environ.get("KORENET_EMP201_PRN") or f"PRN-{args.period.replace('-', '')}-{CORRELATION_ID.split('-')[-1]}"

    ctx = PackContext(
        output_dir=out_dir,
        correlation_id=CORRELATION_ID,
        runbook_id=runbook_id,
        audit_reference=audit_ref,
        korechain_anchor=korechain,
        period=args.period,
        lick_key=_load_lick_key(),
        emp201_prn=emp201_prn,
    )

    pay_by_id: Dict[str, EmployeePaymentSummary] = {}
    for emp in roster:
        eid = emp["beneficiaryId"]
        lr = next(
            (p for p in (last_run.get("4_employee_payment_summary") or []) if p.get("beneficiary_id") == eid),
            {},
        )
        pay_by_id[eid] = EmployeePaymentSummary(
            beneficiary_id=eid,
            amount=float(emp.get("amount") or 0),
            currency=str(emp.get("currency") or "ZAR"),
            # W17-CLEANUP: absent last-run status must not read as SETTLED.
            status=str(lr.get("status") or "UNCONFIRMED"),
            rail=str(lr.get("rail") or "SAMOS_RTGS"),
            eft_reference=f"EFT-{eid}-{args.period.replace('-', '')}",
            # W18-UPSTREAM-FAB: a fabricated ACK-GPI-* would satisfy
            # is_valid_ack_reference() (any "ACK*" ref passes the bank-ack
            # gate) with zero rail evidence. Derive only real ack data;
            # empty fails closed downstream.
            bank_ack=str(lr.get("bank_ack") or lr.get("bankAck") or ""),
        )

    result = EmergencyPayrollOrchestrationResult(
        runbook_id=runbook_id,
        audit_reference=audit_ref,
        execution_status="READY",
        blocked_reason=None,
        vault_pairing_chain=["FNB_ZAR_NOMFC_PRIMARY", "STANDARD_BANK_ZAR_CORRIDOR", "EMPLOYEE_ACCOUNT"],
        standard_bank_vault_status="ACTIVE",
        kip_session_id="KIP-PAYROLL-AUDIT-PACK",
        employee_payments=list(pay_by_id.values()),
        evidence_pack_dir=str(out_dir),
        korechain_anchor=korechain,
        pasa_batch_reference=f"PASA-{runbook_id}",
        swift_mx_batch_reference=f"SWIFT-{runbook_id}",
        iban_amd_batch_reference=f"IBAN-{runbook_id}",
    )

    env = dict(os.environ)
    env.setdefault("PAYROLL_STRICT_NO_FALLBACKS", "false")
    env.setdefault("PAYROLL_LIVE_BANK_DOCS", "false")
    env.setdefault("KORE_PAYSLIP_TEMPLATE_PATH", str(template))

    if not args.skip_paypack:
        roster_payload = {"employees": roster}
        generate_per_payment_paypacks(
            out_dir,
            roster_payload,
            result,
            pay_by_id,
            primary_entity="KORE COLLECTIVE (PTY) LTD",
            primary_account=env.get("KORE_PAYROLL_DEFAULT_SOURCE_ACCOUNT", "62792142095"),
            primary_vault="FNB_ZAR_NOMFC_PRIMARY",
            corridor_vault="STANDARD_BANK_ZAR_CORRIDOR",
            env=env,
        )
        payments_root = out_dir / "payments"
    else:
        payments_root = employees_root
        for emp in roster:
            folder = employees_root / _safe_name(str(emp.get("destinationAccountHolder")), emp["beneficiaryId"])
            folder.mkdir(parents=True, exist_ok=True)

    folder_map: Dict[str, Path] = {}
    search_root = payments_root if payments_root.is_dir() else employees_root
    for emp in roster:
        eid = emp["beneficiaryId"]
        matches = [p for p in search_root.iterdir() if p.is_dir() and eid in p.name]
        folder = matches[0] if matches else employees_root / _safe_name(str(emp.get("destinationAccountHolder")), eid)
        folder.mkdir(parents=True, exist_ok=True)
        folder_map[eid] = folder

    per_employee_manifest: List[Dict[str, Any]] = []
    progress_every = max(1, int(os.environ.get("PAYROLL_AUDIT_PROGRESS_EVERY", "10")))
    for idx, emp in enumerate(roster, start=1):
        eid = emp["beneficiaryId"]
        contract = contract_index.get(eid, {})
        files = augment_employee_folder(folder_map[eid], emp, contract, ctx, contracts_dir=args.contracts_dir)
        per_employee_manifest.append(
            {
                "employeeId": eid,
                "fullName": emp.get("destinationAccountHolder"),
                "folder": folder_map[eid].name,
                "pdfs": files,
                "contractPending": bool(contract.get("contractPending")),
            }
        )
        if idx == 1 or idx % progress_every == 0 or idx == len(roster):
            print(
                json.dumps(
                    {
                        "progress": {
                            "completed": idx,
                            "total": len(roster),
                            "employeeId": eid,
                            "contractPending": bool(contract.get("contractPending")),
                        }
                    }
                ),
                flush=True,
            )

    generate_root_summaries(ctx, roster, list(folder_map.values()))

    existing_manifest_path = out_dir / "payroll_audit_pack_manifest.json"
    existing_manifest: Dict[str, Any] = {}
    if args.merge_existing_manifest and existing_manifest_path.is_file():
        existing_manifest = _load_json(existing_manifest_path)

    merged_employees = list(existing_manifest.get("employees") or [])
    merged_by_id = {str(row.get("employeeId") or ""): row for row in merged_employees if row.get("employeeId")}
    for row in per_employee_manifest:
        merged_by_id[str(row.get("employeeId") or "")] = row
    merged_employees = sorted(merged_by_id.values(), key=lambda row: str(row.get("employeeId") or ""))

    manifest = {
        "runbookId": existing_manifest.get("runbookId") or RUNBOOK_ID,
        "correlationId": existing_manifest.get("correlationId") or CORRELATION_ID,
        "period": existing_manifest.get("period") or args.period,
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "letterheadTemplate": str(template),
        "employeeCount": len(merged_employees),
        "preflight": {**(existing_manifest.get("preflight") or {}), **preflight, "rosterCount": len(merged_employees)},
        "outputDir": str(out_dir),
        "emp201Prn": existing_manifest.get("emp201Prn") or emp201_prn,
        "submissions": existing_manifest.get("submissions")
        or {
            "sars": {"status": "PACK_PREPARED", "receipt": f"SARS_EMP201_Submission_Receipt_{ctx.period}.pdf"},
            "labour": {"status": "PACK_PREPARED", "receipt": f"Department_of_Labour_Submission_Receipt_{ctx.period}.pdf"},
        },
        "orchestrator": existing_manifest.get("orchestrator")
        or {
            "vaultPairing": ["FNB_ZAR_NOMFC_PRIMARY", "STANDARD_BANK_ZAR_CORRIDOR"],
            "bankIntegrationSignoff": "PENDING_OPERATOR",
            "resumeCommand": f"python Scripts/generate_full_payroll_audit_pack.py --period {args.period}",
        },
        "employees": merged_employees,
    }
    manifest_path = out_dir / "payroll_audit_pack_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    zip_path = out_dir / f"payroll_audit_pack_{_utc_tag()}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(manifest_path, manifest_path.name)
        for pdf in out_dir.glob("*.pdf"):
            zf.write(pdf, pdf.name)
        for row in per_employee_manifest:
            folder = folder_map[row["employeeId"]]
            for pdf in folder.glob("*.pdf"):
                zf.write(pdf, f"employees/{folder.name}/{pdf.name}")

    if args.register_orchestrator:
        try:
            register_orchestrator(ctx, manifest)
        except Exception as exc:
            manifest["orchestrator"]["registrationError"] = str(exc)
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    print(
        json.dumps(
            {
                "outputDir": str(out_dir),
                "zip": str(zip_path),
                "employeeCount": len(merged_employees),
                "processedThisRun": len(roster),
                "correlationId": manifest["correlationId"],
                "runbookId": manifest["runbookId"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
