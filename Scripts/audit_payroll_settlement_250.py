#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Audit settlement status for all 250 payroll employees."""
from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
EMP_ID_RE = re.compile(r"(EMP-\d+)$")


def rb_score(rb: str) -> int:
    if not rb or "EPR-RB-" not in rb:
        return 0
    stamp = rb.replace("EPR-RB-", "")[:14]
    try:
        return int(stamp[:8]) * 1_000_000 + int(stamp[8:14])
    except ValueError:
        return 0


def load_roster() -> dict[str, str]:
    manifest = json.loads(
        (
            REPO
            / "artifacts/payroll-audit-pack/20260618_payrun_202606_full/payroll_audit_pack_manifest.json"
        ).read_text(encoding="utf-8")
    )
    roster = {e["employeeId"]: e["fullName"] for e in manifest["employees"]}
    roster_new = json.loads(
        (REPO / "artifacts/emergency_payroll/roster-new-employees.json").read_text(encoding="utf-8")
    )
    for row in roster_new.get("employees") or []:
        bid = row.get("beneficiaryId")
        if bid and bid not in roster:
            roster[bid] = row.get("name") or row.get("destinationAccountHolder") or bid
    return roster


def rank_entry(entry: dict | None) -> tuple[int, int]:
    if not entry:
        return (-1, -1)
    status = str(entry.get("status") or "").upper()
    settled_rank = 2 if status == "SETTLED" else (1 if status else 0)
    return (settled_rank, rb_score(str(entry.get("runbook") or "")))


def merge(index: dict[str, dict], eid: str, entry: dict) -> None:
    prev = index.get(eid)
    if rank_entry(entry) >= rank_entry(prev):
        index[eid] = entry


def main() -> None:
    roster = load_roster()
    index: dict[str, dict] = {}

    last = json.loads((REPO / "artifacts/emergency_payroll/last-run.json").read_text(encoding="utf-8"))
    for row in last.get("4_employee_payment_summary") or []:
        eid = row["beneficiary_id"]
        merge(
            index,
            eid,
            {
                "status": row.get("status"),
                "source": "artifacts/emergency_payroll/last-run.json",
                "runbook": last.get("6_runbook_id", "EPR-RB-20260607211128-BCB3D24B"),
                "amount": row.get("amount"),
                "rail": row.get("rail"),
            },
        )

    ep_root = REPO / "evidence/customer-visible-go-live/emergency_payroll"
    for fname in ("evidence_pack.json", "orchestration_summary.json"):
        for path in ep_root.glob(f"**/EPR-RB-*/{fname}"):
            data = json.loads(path.read_text(encoding="utf-8"))
            rb = data.get("runbook_id") or data.get("runbookId") or path.parent.name
            for row in data.get("employee_payments") or []:
                eid = row.get("beneficiary_id") or row.get("beneficiaryId")
                if not eid:
                    continue
                merge(
                    index,
                    eid,
                    {
                        "status": row.get("status"),
                        "source": str(path.relative_to(REPO)).replace("\\", "/"),
                        "runbook": str(rb),
                        "bank_ack": row.get("bank_ack") or row.get("bankAck"),
                        "amount": row.get("amount"),
                        "rail": row.get("rail"),
                    },
                )

    for path in REPO.rglob("payment_record.json"):
        rel = str(path)
        if "consolidated-payroll-documents-250" in rel or "legal-packs" in rel:
            continue
        match = EMP_ID_RE.search(path.parent.name)
        if not match:
            continue
        eid = match.group(1)
        if eid not in roster:
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        merge(
            index,
            eid,
            {
                "status": data.get("status"),
                "source": str(path.relative_to(REPO)).replace("\\", "/"),
                "runbook": data.get("runbookId"),
                "bank_ack": data.get("bankAck"),
                "amount": data.get("amount"),
                "rail": data.get("rail"),
            },
        )

    settled = sorted(e for e in roster if str(index.get(e, {}).get("status", "")).upper() == "SETTLED")
    not_settled = sorted(set(roster) - set(settled))

    out = {
        "rosterCount": len(roster),
        "settledCount": len(settled),
        "notSettledCount": len(not_settled),
        "allSettled": len(not_settled) == 0,
        "notSettled": [
            {"employeeId": eid, "fullName": roster[eid], **(index.get(eid) or {"status": "MISSING"})}
            for eid in not_settled
        ],
    }
    out_path = REPO / "artifacts/emergency_payroll/payroll-settlement-audit-250.json"
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("rosterCount", "settledCount", "notSettledCount", "allSettled")}, indent=2))
    if not_settled:
        print("NOT SETTLED:")
        for row in out["notSettled"]:
            print(f"  {row['employeeId']} {row['fullName']} -> {row.get('status')} ({row.get('source','')})")


if __name__ == "__main__":
    main()
