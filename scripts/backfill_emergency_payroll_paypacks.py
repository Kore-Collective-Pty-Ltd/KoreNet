#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Backfill or refresh per-payment PayPack folders for an emergency payroll run."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import types
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Set

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

try:
    from dotenv import load_dotenv

    load_dotenv(REPO / ".env")
except ImportError:
    pass

_infra = types.ModuleType("korenet_infrastructure")
_infra.__path__ = [str(REPO / "korenet_infrastructure")]
_sovereign = types.ModuleType("korenet_infrastructure.sovereign")
_sovereign.__path__ = [str(REPO / "korenet_infrastructure" / "sovereign")]
sys.modules.setdefault("korenet_infrastructure", _infra)
sys.modules["korenet_infrastructure.sovereign"] = _sovereign

from korenet_infrastructure.sovereign.emergency_payroll_crm import (  # noqa: E402
    EmergencyPayrollCrmClient,
)
from korenet_infrastructure.sovereign.emergency_payroll_paypack import (  # noqa: E402
    beneficiary_folder_name,
    merge_payments_index,
    write_excluded_payment_folder,
    write_payment_folder,
)
from korenet_infrastructure.sovereign.emergency_payroll_roster_diff import (  # noqa: E402
    crm_snapshot,
    find_refresh_targets,
    load_payments_index,
)


@dataclass
class EmployeePaymentSummary:
    beneficiary_id: str
    amount: float
    currency: str
    status: str
    rail: str
    masked_account: str = ""
    eft_reference: str = ""
    bank_ack: str = ""


@dataclass
class RunContext:
    runbook_id: str
    audit_reference: str
    korechain_anchor: str
    eft_batch_reference: str
    mt199_reference: str
    pasa_batch_reference: str
    swift_mx_batch_reference: str


def _load_run_context(pack_dir: Path) -> RunContext:
    summary_path = pack_dir / "orchestration_summary.json"
    evidence_path = pack_dir / "evidence_pack.json"
    if summary_path.is_file():
        data = json.loads(summary_path.read_text(encoding="utf-8"))
    elif evidence_path.is_file():
        data = json.loads(evidence_path.read_text(encoding="utf-8"))
    else:
        raise FileNotFoundError(f"No summary/evidence in {pack_dir}")
    batch = data.get("eft_batch_reference") or ""
    return RunContext(
        runbook_id=str(data.get("runbook_id") or pack_dir.name),
        audit_reference=str(data.get("audit_reference") or ""),
        korechain_anchor=str(data.get("korechain_anchor") or ""),
        eft_batch_reference=batch,
        mt199_reference=str(data.get("mt199_reference") or ""),
        pasa_batch_reference=batch,
        swift_mx_batch_reference=str(data.get("swift_mx_batch_reference") or batch),
    )


def _result_proxy(ctx: RunContext, pack_dir: Path) -> Any:
    class _R:
        pass

    r = _R()
    r.runbook_id = ctx.runbook_id
    r.audit_reference = ctx.audit_reference
    r.korechain_anchor = ctx.korechain_anchor
    r.pasa_batch_reference = ctx.pasa_batch_reference
    r.swift_mx_batch_reference = ctx.swift_mx_batch_reference
    r.iban_amd_batch_reference = ctx.swift_mx_batch_reference
    r.eft_batch_reference = ctx.eft_batch_reference
    r.evidence_pack_dir = str(pack_dir)
    return r


def _indexed_ids(payments_root: Path) -> Set[str]:
    return set(load_payments_index(payments_root).keys())


def _pay_by_id(pack_dir: Path) -> Dict[str, EmployeePaymentSummary]:
    evidence_path = pack_dir / "evidence_pack.json"
    if not evidence_path.is_file():
        return {}
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    out: Dict[str, EmployeePaymentSummary] = {}
    for row in evidence.get("employee_payments", []):
        bid = str(row.get("beneficiary_id") or row.get("beneficiaryId") or "")
        if not bid:
            continue
        out[bid] = EmployeePaymentSummary(
            beneficiary_id=bid,
            amount=float(row.get("amount", 0)),
            currency=str(row.get("currency", "ZAR")).upper(),
            status=str(row.get("status", "SETTLED")),
            rail=str(row.get("rail", "")),
            masked_account=str(row.get("masked_account", "")),
            eft_reference=str(row.get("eft_reference", "")),
            bank_ack=str(row.get("bank_ack", "")),
        )
    return out


def _load_uetr_manifests(pack_dir: Path) -> dict[str, str]:
    merged: dict[str, str] = {}
    for name in (
        "swift-uetr-manifest.json",
        "samos-rtgs-uetr-manifest.json",
        "iban-amd-uetr-manifest.json",
    ):
        path = pack_dir / name
        if not path.is_file():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        merged.update({str(k): str(v) for k, v in (data.get("uetrs") or {}).items()})
    return merged


def _apply_confirmed_uetr(emp: dict, uetr_map: dict[str, str]) -> dict:
    bid = str(emp.get("beneficiaryId", ""))
    uetr = uetr_map.get(bid)
    if uetr:
        emp = dict(emp)
        emp["uetr"] = uetr
    return emp


def _patch_payment_record_confirmed(rec_path: Path, *, uetr: str, bank_ack: str, eft_reference: str) -> None:
    if not rec_path.is_file():
        return
    rec = json.loads(rec_path.read_text(encoding="utf-8"))
    rec["bankAck"] = bank_ack
    rec["eftReference"] = eft_reference
    rec["status"] = "SETTLED"
    rec["confirmedSettlement"] = True
    rp = rec.get("railPayload")
    if isinstance(rp, dict) and uetr:
        rp["uetr"] = uetr
        if not rp.get("koreId"):
            runbook = str(rec.get("runbookId") or "")
            bid = str(rec.get("beneficiaryId") or "")
            if runbook and bid:
                rp["koreId"] = f"EPR-{runbook}-{bid}"
    rec_path.write_text(json.dumps(rec, indent=2), encoding="utf-8")


def _clear_paypack_artifacts(folder: Path) -> None:
    if not folder.is_dir():
        return
    for child in folder.iterdir():
        if child.is_file():
            child.unlink()
        elif child.is_dir():
            shutil.rmtree(child)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runbook-dir", required=True)
    parser.add_argument(
        "--scope",
        choices=("crm-missing", "payable-missing", "refresh", "all-settled"),
        default="refresh",
        help="all-settled=every line in evidence_pack; payable-missing=missing folders only",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--force-id",
        action="append",
        default=[],
        metavar="EMP-ID",
        help="Always regenerate this beneficiary (e.g. EMP-279075)",
    )
    parser.add_argument(
        "--force-name",
        default="",
        help="Always regenerate when holder name contains substring (e.g. portes)",
    )
    args = parser.parse_args()

    pack_dir = Path(args.runbook_dir).resolve()
    if not pack_dir.is_dir():
        print(f"ERROR: not a directory: {pack_dir}", file=sys.stderr)
        return 2

    env = dict(os.environ)
    env.setdefault("PAYROLL_ALLOW_SYNTHETIC_DOCS", "1")
    env.setdefault("PAYROLL_ROSTER_SOURCE", "crm")
    env.setdefault("PAYROLL_CRM_PAYABLE_ONLY", "0")

    payments_root = pack_dir / "payments"
    payments_root.mkdir(parents=True, exist_ok=True)
    indexed = _indexed_ids(payments_root)
    pay_by_id = _pay_by_id(pack_dir)
    uetr_map = _load_uetr_manifests(pack_dir)
    ctx = _load_run_context(pack_dir)
    result = _result_proxy(ctx, pack_dir)
    index = load_payments_index(payments_root)

    crm = EmergencyPayrollCrmClient(env)
    roster = crm.fetch_payroll_roster_from_crm(payable_only=False)
    all_employees = roster.get("all_employees") or roster.get("employees", [])

    force_ids = {x.strip() for x in args.force_id if x.strip()}
    if args.force_name:
        force_name = args.force_name
    else:
        force_name = ""

    if args.scope == "refresh":
        targets, tags = find_refresh_targets(
            payments_root=payments_root,
            all_employees=all_employees,
            force_ids=force_ids,
            force_name=force_name,
        )
        tag_map = dict(tags)
    elif args.scope == "all-settled":
        emp_map = {str(e.get("beneficiaryId", "")): e for e in all_employees}
        targets = []
        tag_map = {}
        for bid in sorted(pay_by_id.keys()):
            emp = emp_map.get(bid)
            if not emp:
                continue
            targets.append(emp)
            tag_map[bid] = "all-settled"
    else:
        targets = []
        tag_map = {}
        payable_ids = {str(e.get("beneficiaryId", "")) for e in roster.get("employees", [])}
        for emp in all_employees:
            bid = str(emp.get("beneficiaryId", ""))
            if not bid or bid in indexed:
                continue
            if args.scope == "payable-missing" and bid not in pay_by_id:
                continue
            targets.append(emp)
            tag_map[bid] = "missing"

    print(f"Runbook: {ctx.runbook_id}")
    print(f"Indexed folders: {len(indexed)}")
    print(f"CRM total: {len(all_employees)}")
    print(f"To regenerate ({args.scope}): {len(targets)}")

    if args.dry_run:
        for emp in targets:
            bid = str(emp.get("beneficiaryId", ""))
            print(
                f"  [{tag_map.get(bid, '?')}] {bid} | {emp.get('destinationAccountHolder')} | "
                f"payable={emp.get('payable')} | {emp.get('currency')} {emp.get('amount')}"
            )
        return 0

    if not targets:
        print("Nothing to regenerate.")
        return 0

    primary_entity = env.get("PAYROLL_SOURCE_LABEL", "The 4one7 Movement NPO")
    primary_account = env.get("PAYROLL_SOURCE_ACCOUNT", "62792142095")
    primary_vault = env.get("PAYROLL_SOURCE_VAULT", "FNB_ZAR_NOMFC_PRIMARY")
    corridor_vault = env.get("PAYROLL_CORRIDOR_VAULT", "STANDBANK_ZAR_CORRIDOR")

    used: Dict[str, int] = {}
    new_rows: List[Dict[str, str]] = []
    ok = 0
    for emp in targets:
        bid = str(emp.get("beneficiaryId", ""))
        emp = _apply_confirmed_uetr(emp, uetr_map)
        existing = index.get(bid)
        if existing and existing.get("folder"):
            folder_name = str(existing["folder"])
        else:
            folder_name = beneficiary_folder_name(emp, used)
        folder_path = payments_root / folder_name
        _clear_paypack_artifacts(folder_path)
        folder_path.mkdir(parents=True, exist_ok=True)

        pay = pay_by_id.get(bid)
        reason = tag_map.get(bid, "refresh")
        try:
            if pay is not None and emp.get("payable", True):
                path = write_payment_folder(
                    payments_root=payments_root,
                    folder_name=folder_name,
                    emp=emp,
                    pay={
                        "status": pay.status,
                        "eft_reference": pay.eft_reference,
                        "bank_ack": pay.bank_ack,
                        "rail": pay.rail,
                    },
                    result=result,
                    primary_entity=primary_entity,
                    primary_account=primary_account,
                    primary_vault=primary_vault,
                    corridor_vault=corridor_vault,
                    env=env,
                )
            else:
                detail = (
                    f"Regenerated ({reason}): excluded from disbursement or no settlement."
                    if not emp.get("payable")
                    else f"Regenerated ({reason}): awaiting settlement in evidence pack."
                )
                path = write_excluded_payment_folder(
                    payments_root=payments_root,
                    folder_name=folder_name,
                    emp=emp,
                    result=result,
                    primary_entity=primary_entity,
                    primary_account=primary_account,
                    primary_vault=primary_vault,
                    corridor_vault=corridor_vault,
                    reason=detail,
                )
            rec_path = folder_path / "payment_record.json"
            if rec_path.is_file():
                rec = json.loads(rec_path.read_text(encoding="utf-8"))
                rec["crmSnapshot"] = crm_snapshot(emp)
                rec["refreshReason"] = reason
                rec_path.write_text(json.dumps(rec, indent=2), encoding="utf-8")
                if pay is not None:
                    uetr = uetr_map.get(bid, "")
                    eft_ref = pay.eft_reference
                    if pay.rail in ("SWIFT_MX", "IBAN_AMD") and uetr:
                        eft_ref = uetr
                    _patch_payment_record_confirmed(
                        rec_path,
                        uetr=uetr,
                        bank_ack=pay.bank_ack,
                        eft_reference=eft_ref,
                    )

            new_rows.append(
                {
                    "beneficiaryId": bid,
                    "beneficiaryName": str(emp.get("destinationAccountHolder") or ""),
                    "folder": folder_name,
                    "path": path,
                }
            )
            print(f"OK [{reason}] {bid} -> {folder_name}")
            ok += 1
        except Exception as exc:
            print(f"FAIL [{reason}] {bid}: {exc}", file=sys.stderr)

    if new_rows:
        merged = merge_payments_index(payments_root, new_rows, runbook_id=ctx.runbook_id)
        print(f"Updated PAYMENTS_INDEX.json - total folders: {merged['paymentCount']}")

    # Evidence completeness marker
    total_records = len(list(payments_root.rglob("payment_record.json")))
    completeness = {
        "runbook_id": ctx.runbook_id,
        "generated_at_utc": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc
        ).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expected_payments": len(pay_by_id),
        "paypack_folders": total_records,
        "paypack_evidence_complete": total_records >= len(pay_by_id),
        "regenerated_this_run": ok,
    }
    (pack_dir / "paypack_completeness.json").write_text(
        json.dumps(completeness, indent=2), encoding="utf-8"
    )
    print(json.dumps(completeness, indent=2))

    return 0 if ok == len(targets) and total_records >= len(pay_by_id) else 1


if __name__ == "__main__":
    raise SystemExit(main())
