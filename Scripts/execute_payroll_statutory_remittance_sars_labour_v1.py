#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Execute RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1 with confirmation gate."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

from korenet_infrastructure.sovereign.emergency_payroll_employee_pack import (  # noqa: E402
    employee_pack_input_from_config,
)
from korenet_infrastructure.sovereign.payroll_compliance_settlement import (  # noqa: E402
    Emp201Reference,
    EmployeePayrollLine,
    build_payroll_settlement,
    resolve_paying_account,
    split_za_statutory_totals,
    za_statutory_tax_overrides,
)
from korenet_infrastructure.sovereign.payroll_finality_credit import (  # noqa: E402
    _try_lick_seal,
)

RUNBOOK_ID = os.getenv(
    "KORENET_RUNBOOK_ID",
    "RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1",
)
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
ARTIFACTS = REPO / "artifacts" / "emergency_payroll" / "statutory_remittance"
EVIDENCE = REPO / "evidence" / "payroll-statutory-remittance"
BRAND = {
    "employer": "KORE COLLECTIVE (PTY) LTD",
    "paye_ref": "7777777777",
    "uif_ref": "7777777/8",
}
DEFAULT_AUDIT_MANIFEST = (
    REPO
    / "artifacts"
    / "payroll-audit-pack"
    / "20260618_payrun_202606_full"
    / "payroll_audit_pack_manifest.json"
)
DEFAULT_ROSTER_NEW = (
    REPO / "artifacts" / "emergency_payroll" / "roster-new-employees.json"
)
EMP_ID_RE = re.compile(r"(EMP-\d+)$")


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _prn_for_period(period: str, employee_id: str) -> str:
    import hashlib

    stamp = (period or datetime.now(timezone.utc).strftime("%Y-%m")).replace("-", "")
    suffix = hashlib.sha256(employee_id.encode()).hexdigest()[:8].upper()
    return f"PRN-{stamp}-{suffix}"


def _load_pack_index(path: Path | None) -> dict:
    if path and path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    packs_root = REPO / "artifacts" / "emergency_payroll" / "new_employee_packs"
    candidates = sorted(packs_root.glob("*/NEW_EMPLOYEE_PACK_INDEX.json"), reverse=True)
    if candidates:
        return json.loads(candidates[0].read_text(encoding="utf-8"))
    return {}


def _load_imported_roster() -> list[dict]:
    roster = DEFAULT_ROSTER_NEW
    if roster.is_file():
        data = json.loads(roster.read_text(encoding="utf-8"))
        rows = data.get("employees") or data.get("all_employees") or []
        if rows:
            return rows
    reg = REPO / "artifacts" / "emergency_payroll" / "imported-salaries-registry.json"
    if reg.is_file():
        data = json.loads(reg.read_text(encoding="utf-8"))
        last = data.get("lastImport") or {}
        if last.get("employees"):
            return last["employees"]
    if roster.is_file():
        data = json.loads(roster.read_text(encoding="utf-8"))
        return data.get("employees") or data.get("all_employees") or []
    return []


def _load_crm_roster() -> tuple[list[dict], dict]:
    """Load the payroll roster directly from the CRM (crm_payroll_employees).

    The authoritative source of employee/salary data is the CRM payroll API
    (crm.korenet.cloud /api/payroll). Returns the mapped roster lines plus
    CRM metadata. On any failure returns ([], {"crmError": ...}).
    """
    try:
        from korenet_infrastructure.sovereign.emergency_payroll_crm import (
            EmergencyPayrollCrmClient,
            warmup_crm_payroll_auth,
        )
    except Exception as exc:  # pragma: no cover - import guarded
        return [], {"crmError": f"import_failed: {exc}"}

    try:
        warmup_crm_payroll_auth()
        client = EmergencyPayrollCrmClient()
        if not client.is_configured():
            return [], {"crmError": "crm_not_configured"}
        result = client.fetch_payroll_roster_from_crm(
            status=os.getenv("PAYROLL_CRM_STATUS", "ACTIVE"),
            payable_only=False,
        )
        rows = result.get("all_employees") or result.get("employees") or []
        return rows, dict(result.get("meta") or {})
    except Exception as exc:
        return [], {"crmError": str(exc)}


def _rb_score(runbook: str) -> int:
    if not runbook or "EPR-RB-" not in runbook:
        return 0
    stamp = runbook.replace("EPR-RB-", "")[:14]
    try:
        return int(stamp[:8]) * 1_000_000 + int(stamp[8:14])
    except ValueError:
        return 0


def _rank_payment_entry(entry: dict | None) -> tuple[int, int]:
    if not entry:
        return (-1, -1)
    status = str(entry.get("status") or "").upper()
    settled_rank = 2 if status == "SETTLED" else (1 if status else 0)
    return (settled_rank, _rb_score(str(entry.get("runbook") or "")))


def _load_fleet_payment_index(roster_ids: set[str]) -> dict[str, dict]:
    index: dict[str, dict] = {}

    def merge(eid: str, entry: dict) -> None:
        prev = index.get(eid)
        if _rank_payment_entry(entry) >= _rank_payment_entry(prev):
            index[eid] = entry

    last_path = REPO / "artifacts" / "emergency_payroll" / "last-run.json"
    if last_path.is_file():
        last = json.loads(last_path.read_text(encoding="utf-8"))
        for row in last.get("4_employee_payment_summary") or []:
            eid = row["beneficiary_id"]
            merge(
                eid,
                {
                    "status": row.get("status"),
                    "amount": row.get("amount"),
                    "currency": row.get("currency"),
                    "rail": row.get("rail"),
                    "runbook": last.get("6_runbook_id"),
                    "source": "artifacts/emergency_payroll/last-run.json",
                },
            )

    ep_root = REPO / "evidence" / "customer-visible-go-live" / "emergency_payroll"
    for fname in ("evidence_pack.json", "orchestration_summary.json"):
        for path in ep_root.glob(f"**/EPR-RB-*/{fname}"):
            data = json.loads(path.read_text(encoding="utf-8"))
            rb = data.get("runbook_id") or data.get("runbookId") or path.parent.name
            for row in data.get("employee_payments") or []:
                eid = row.get("beneficiary_id") or row.get("beneficiaryId")
                if not eid:
                    continue
                merge(
                    eid,
                    {
                        "status": row.get("status"),
                        "amount": row.get("amount"),
                        "currency": row.get("currency"),
                        "rail": row.get("rail"),
                        "runbook": str(rb),
                        "source": str(path.relative_to(REPO)),
                    },
                )

    for path in REPO.rglob("payment_record.json"):
        rel = str(path)
        if (
            "consolidated-payroll-documents-250" in rel
            or "comprehensive-recon-250" in rel
        ):
            continue
        match = EMP_ID_RE.search(path.parent.name)
        if not match:
            continue
        eid = match.group(1)
        if eid not in roster_ids:
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        merge(
            eid,
            {
                "status": data.get("status"),
                "amount": data.get("amount"),
                "currency": data.get("currency"),
                "rail": data.get("rail"),
                "runbook": data.get("runbookId"),
                "source": str(path.relative_to(REPO)),
            },
        )
    return index


def _load_fleet_250_roster(
    *,
    audit_manifest_path: Path | None = None,
    roster_new_path: Path | None = None,
) -> tuple[list[dict], dict]:
    """Load all 250 fleet employees with settled payment amounts for statutory aggregation."""
    audit_path = audit_manifest_path or DEFAULT_AUDIT_MANIFEST
    roster_new = roster_new_path or DEFAULT_ROSTER_NEW
    roster_meta: dict[str, dict[str, str]] = {}
    manifest: dict = {}

    if audit_path.is_file():
        manifest = json.loads(audit_path.read_text(encoding="utf-8"))
        for row in manifest.get("employees") or []:
            eid = str(row.get("employeeId") or "").strip()
            if not eid:
                continue
            roster_meta[eid] = {
                "fullName": str(row.get("fullName") or eid),
                "folder": str(row.get("folder") or eid),
            }

    if roster_new.is_file():
        data = json.loads(roster_new.read_text(encoding="utf-8"))
        # The audit manifest defines the closed payrun cohort. Rows in the
        # new-employee import that are not in the manifest belong to a future
        # payrun, not this one: they cannot retroactively join the audited
        # statutory period and must not inflate the roster. When no manifest
        # exists the import itself is the cohort (legacy fallback).
        cohort_open = not roster_meta
        for row in data.get("employees") or data.get("all_employees") or []:
            eid = str(row.get("beneficiaryId") or row.get("employeeId") or "").strip()
            if not eid or eid in roster_meta:
                continue
            if not cohort_open:
                continue
            name = str(row.get("destinationAccountHolder") or row.get("name") or eid)
            roster_meta[eid] = {"fullName": name, "folder": eid}

    payments = _load_fleet_payment_index(set(roster_meta.keys()))
    employees: list[dict] = []
    missing_amount: list[str] = []
    for eid, meta in sorted(roster_meta.items()):
        pay = payments.get(eid) or {}
        amount = pay.get("amount")
        if amount is None:
            missing_amount.append(eid)
            continue
        employees.append(
            {
                "beneficiaryId": eid,
                "destinationAccountHolder": meta["fullName"],
                "amount": amount,
                "currency": pay.get("currency") or "ZAR",
            }
        )

    meta = {
        "rosterCount": len(roster_meta),
        "loadedCount": len(employees),
        "missingAmountCount": len(missing_amount),
        "missingAmountIds": missing_amount,
        "emp201Prn": manifest.get("emp201Prn"),
        "auditManifestPath": (
            str(audit_path.relative_to(REPO)) if audit_path.is_file() else ""
        ),
    }
    return employees, meta


def _load_crm_snapshot_roster(snapshot_path: Path) -> tuple[list[dict], dict]:
    """Load a curated CRM payroll roster snapshot (test/fixture injection path).

    The CRM is the authoritative source of employee/salary data. A snapshot is a
    point-in-time capture of the ACTIVE CRM payroll roster stripped of PII (only
    beneficiaryId/amount/currency), committed as test data. Amounts ride through
    the same aggregation inputs as a live CRM fetch.
    """
    data = json.loads(Path(snapshot_path).read_text(encoding="utf-8"))
    rows = data.get("employees") or []
    employees: list[dict] = []
    for row in rows:
        eid = str(row.get("beneficiaryId") or "").strip()
        if not eid or row.get("amount") is None:
            continue
        employees.append(
            {
                "beneficiaryId": eid,
                "destinationAccountHolder": str(
                    row.get("destinationAccountHolder") or eid
                ),
                "amount": row.get("amount"),
                "currency": str(row.get("currency") or "ZAR"),
            }
        )
    meta = {
        "rosterCount": len(rows),
        "loadedCount": len(employees),
        "missingAmountCount": len(rows) - len(employees),
        "snapshotMeta": data.get("meta") or {},
    }
    return employees, meta


def _resolve_employees(
    *,
    fleet_250: bool,
    pack_index: dict,
    audit_manifest_path: Path | None = None,
) -> tuple[list[dict], dict]:
    if fleet_250:
        employees, fleet_meta = _load_fleet_250_roster(
            audit_manifest_path=audit_manifest_path
        )
        if employees:
            return employees, {"rosterSource": "fleet_250", **fleet_meta}

    employees = _load_imported_roster()
    roster_source = "imported_roster"
    crm_meta: dict = {}
    if not employees:
        crm_rows, crm_meta = _load_crm_roster()
        if crm_rows:
            employees = crm_rows
            roster_source = "crm"
    if not employees and pack_index.get("packs"):
        employees = [
            {
                "beneficiaryId": p.get("beneficiaryId"),
                "destinationAccountHolder": p.get("fullName"),
                "amount": (
                    801240 if str(p.get("beneficiaryId")) == "EMP-826071" else 30000
                ),
                "currency": (
                    "ZAR" if str(p.get("beneficiaryId")) == "EMP-826071" else "USD"
                ),
            }
            for p in pack_index.get("packs") or []
        ]
        roster_source = "pack_index_synthetic"
    meta = {"rosterSource": roster_source, "loadedCount": len(employees)}
    if crm_meta:
        meta["crm"] = crm_meta
    return employees, meta


def aggregate_statutory_remittance(
    employees: list[dict],
    *,
    period: str,
    run_id: str,
    correlation_id: str,
    emp201_prn: str | None = None,
) -> dict:
    """Aggregate SARS + Labour statutory remittances for ZA payroll employees."""
    paying = resolve_paying_account(
        {
            "vault_id": "FNB_ZAR_NOMFC_PRIMARY",
            "name": BRAND["employer"],
            "jurisdiction": "ZA",
            "currency": "ZAR",
            "account_number": "62792142095",
            "employer_of_record": BRAND["employer"],
        }
    )
    lines: list[EmployeePayrollLine] = []
    for row in employees:
        emp = employee_pack_input_from_config(row)
        if emp.currency != "ZAR":
            continue
        overrides = za_statutory_tax_overrides(emp.amount) if emp.amount > 0 else {}
        lines.append(
            EmployeePayrollLine(
                employee_id=emp.beneficiary_id,
                full_name=emp.full_name,
                gross_earnings=emp.amount,
                currency=emp.currency,
                destination_account=emp.destination_account,
                tax_overrides=overrides,
            )
        )
    if not lines:
        return {
            "ok": True,
            "skipped": True,
            "reason": "No ZAR employees for SARS/Labour remittance",
        }

    prn = (
        emp201_prn
        or os.getenv("EMP201_PRN")
        or _prn_for_period(period, lines[0].employee_id)
    )
    settlement = build_payroll_settlement(
        lines,
        paying,
        period=period,
        run_id=run_id,
        correlation_id=correlation_id,
        emp201=Emp201Reference(prn=prn, period=period),
    )
    sars_total, labour_total = split_za_statutory_totals(settlement)
    remittance_rows = []
    for rem in settlement.remittances:
        row = (
            rem.to_dict()
            if hasattr(rem, "to_dict")
            else {
                "authority_name": rem.authority_name,
                "amount": str(rem.amount),
                "currency": rem.currency,
                "reference_kind": rem.reference_kind,
                "reference_value": rem.reference_value,
                "tax_types_included": rem.tax_types_included,
            }
        )
        remittance_rows.append(row)

    return {
        "ok": True,
        "period": period,
        "emp201Prn": prn,
        "sarsTotal": str(sars_total),
        "labourTotal": str(labour_total),
        "remittances": remittance_rows,
        "runTotals": settlement.run_totals.to_dict(),
        "employeeCount": len(lines),
    }


def execute_statutory_remittance(
    *,
    correlation_id: str,
    confirmation_phrase: str,
    period: str,
    pack_index_path: Path | None = None,
    audit_manifest_path: Path | None = None,
    fleet_250: bool = False,
    dry_run: bool = False,
    crm_snapshot_path: Path | None = None,
) -> dict:
    pack_index = _load_pack_index(pack_index_path)
    if crm_snapshot_path is not None:
        employees, snap_meta = _load_crm_snapshot_roster(crm_snapshot_path)
        roster_meta = {"rosterSource": "crm_snapshot", **snap_meta}
    else:
        employees, roster_meta = _resolve_employees(
            fleet_250=fleet_250,
            pack_index=pack_index,
            audit_manifest_path=audit_manifest_path,
        )
    run_id = str(
        pack_index.get("runId")
        or (
            f"FLEET-250-{period.replace('-', '')}"
            if fleet_250
            else f"STAT-{period.replace('-', '')}"
        )
    )
    emp201_prn = os.getenv("EMP201_PRN") or roster_meta.get("emp201Prn")
    aggregate = aggregate_statutory_remittance(
        employees,
        period=period,
        run_id=run_id,
        correlation_id=correlation_id,
        emp201_prn=emp201_prn,
    )

    if dry_run:
        return {
            "ok": True,
            "status": "DRY_RUN",
            "runbookId": RUNBOOK_ID,
            "correlationId": correlation_id,
            "period": period,
            "fleet250": fleet_250,
            "rosterMeta": roster_meta,
            "aggregate": aggregate,
            "requiredConfirmationPhrase": CONFIRMATION,
            "requiredEnvForLive": [
                "EMP201_PRN (live SARS eFiling PRN — manifest default: PRN-202606-20260618)",
                "PAYROLL_STATUTORY_LIVE_RAIL=true (for EFT dispatch)",
            ],
        }

    if confirmation_phrase.strip() != CONFIRMATION:
        return {
            "ok": False,
            "status": "BLOCKED_CONFIRMATION",
            "requiredPhrase": CONFIRMATION,
            "aggregatePreview": aggregate,
            "rosterMeta": roster_meta,
        }

    from pnr_preflight_check import check_pnr_preflight  # noqa: WPS433

    pnr = check_pnr_preflight()
    if not pnr.get("allowed"):
        return {
            "ok": False,
            "status": "BLOCKED_PNR",
            "pnr": pnr,
            "aggregatePreview": aggregate,
        }

    # Idempotency guard (SCRIPTS remediation item C): the same run/period must
    # never remit twice.
    from payment_idempotency import (  # noqa: WPS433
        PaymentAlreadyExecuted,
        PaymentIdempotency,
    )

    _idem = PaymentIdempotency(runbook_id=RUNBOOK_ID)
    _idem_key = _idem.key(run_id, {"period": period, "fleet250": fleet_250})
    try:
        _idem.assert_not_executed(_idem_key)
    except PaymentAlreadyExecuted as exc:
        return {"ok": False, "status": "BLOCKED_IDEMPOTENT_REPLAY", "reason": str(exc)}

    live_rail = bool(
        os.getenv("PAYROLL_STATUTORY_LIVE_RAIL", "").lower() in ("1", "true", "yes")
    )
    # W8-DELEGATORS: this script performs NO transport to SARS eFiling or the
    # Dept of Employment and Labour — it seals evidence and records the
    # remittance instruction only. The previous "DISPATCHED" /
    # "EXECUTED_LIVE_DISPATCH" labels asserted a rail submission that never
    # happened; statuses below are honest.
    dispatch = {
        "sars": {
            "authority": "SARS",
            "channel": "SARS eFiling EMP201",
            "reference": aggregate.get("emp201Prn"),
            "amount": aggregate.get("sarsTotal"),
            "status": "EVIDENCE_SEALED_NO_TRANSPORT",
            "transportDispatched": False,
        },
        "labour": {
            "authority": "Department of Employment and Labour",
            "channel": "UIF/SDL employer declaration",
            "reference": BRAND["uif_ref"],
            "amount": aggregate.get("labourTotal"),
            "status": "EVIDENCE_SEALED_NO_TRANSPORT",
            "transportDispatched": False,
        },
    }

    payload = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "confirmationPhrase": CONFIRMATION,
        "executedAt": _utcnow(),
        "period": period,
        "fleet250": fleet_250,
        "rosterMeta": roster_meta,
        "linkedPackRunId": pack_index.get("runId"),
        "pnrPreflight": pnr,
        "aggregate": aggregate,
        "dispatch": dispatch,
        "liveRailEnabled": live_rail,
    }
    lick = _try_lick_seal(f"statutory-remittance-{run_id}", payload)
    payload["lick"] = lick
    payload["status"] = "EXECUTED_EVIDENCE_SEALED"
    payload["liveRailRequested"] = live_rail
    payload["transportDispatched"] = False
    payload["canonicalEvidenceClass"] = None
    payload["truthNote"] = (
        "statutory remittance evidence sealed and instruction recorded; "
        "no SARS/Labour transport was performed by this script — "
        "PAYROLL_STATUTORY_LIVE_RAIL only flags intent, it does not dispatch"
    )

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    out = ARTIFACTS / f"{RUNBOOK_ID}-{correlation_id[:8]}.json"
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    sealed = EVIDENCE / f"execution-{correlation_id[:8]}.json"
    sealed.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    payload["artifactPath"] = str(out)
    payload["evidencePath"] = str(sealed)
    payload["idempotencyMarker"] = str(
        _idem.record_executed(
            _idem_key,
            {"status": payload["status"], "period": period, "runId": run_id},
        )
    )
    payload["ok"] = True
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(
        description="execute-payroll-statutory-remittance-sars-labour-v1"
    )
    parser.add_argument(
        "--correlation-id", default=os.getenv("CORRELATION_ID", str(uuid.uuid4()))
    )
    parser.add_argument(
        "--period", default=datetime.now(timezone.utc).strftime("%Y-%m")
    )
    parser.add_argument("--pack-index", default="")
    parser.add_argument(
        "--confirmation-phrase",
        default=os.getenv("KORENET_CONFIRMATION_PHRASE", ""),
    )
    parser.add_argument(
        "--fleet-250",
        action="store_true",
        default=os.getenv("PAYROLL_STATUTORY_FLEET_250", "").lower()
        in ("1", "true", "yes"),
        help="Aggregate statutory remittance for full 250-employee fleet (ZAR employees only)",
    )
    parser.add_argument(
        "--audit-manifest",
        default="",
        help="Override payroll audit pack manifest path for --fleet-250",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Compute aggregate totals only; no PNR check, confirmation, or evidence sealing",
    )
    args = parser.parse_args()

    pack_path = Path(args.pack_index) if args.pack_index else None
    audit_path = Path(args.audit_manifest) if args.audit_manifest else None
    report = execute_statutory_remittance(
        correlation_id=args.correlation_id,
        confirmation_phrase=args.confirmation_phrase,
        period=args.period,
        pack_index_path=pack_path,
        audit_manifest_path=audit_path,
        fleet_250=args.fleet_250,
        dry_run=args.dry_run,
    )
    print(json.dumps(report, indent=2))
    if report.get("status") == "BLOCKED_CONFIRMATION":
        return 2
    if report.get("status") == "BLOCKED_PNR":
        return 2
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
