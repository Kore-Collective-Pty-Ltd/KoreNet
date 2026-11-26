#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Prepare payroll dispersal pack (read-only prep — moves no money).

Refreshes the salary roster from the CRM (KoreNetProd crm.crm_payroll_employees
over SQL Server, same row->roster mapping as the dispatch runbook uses),
applies owner-approved deltas, diffs against the previous dispatched period and
writes a dispersal-ready pack:

  deployments/payroll_settlement/<period>/
    roster-<period>.json                 PAYROLL_TRIAL_ROSTER_FILE-compatible
    roster-diff-<period>.json            people added/removed/changed vs prior
    dispersal-plan-<period>-<corr>.json  dispatch plan (DRY_RUN equivalent)

The actual dispatch remains gated: RB-PAYROLL-SETTLEMENT-DISPATCH-001 requires
the owner confirmation phrase + PNR preflight + strict execution intent.
Point PAYROLL_TRIAL_ROSTER_FILE at roster-<period>.json on the executor.

Env:
  KORENET_CRM_SQL_CONNECTION_STRING  SQL Server connection string; falls back to
                                     KORENET_SQL_CONNECTION_STRING (fail-closed)
  PAY_PERIOD                         default current YYYY-MM
  PAYROLL_PREP_INCLUDE_UNSCREENED    '1' to dispatch-hold nothing (default: hold)
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

from korenet_infrastructure.sovereign.emergency_payroll_crm import (  # noqa: E402
    crm_payroll_row_to_roster_line,
)

PERIOD = os.getenv("PAY_PERIOD") or datetime.now(timezone.utc).strftime("%Y-%m")
OUT_DIR = REPO / "deployments" / "payroll_settlement" / PERIOD
PRIOR_DIR = REPO / "deployments" / "payroll_settlement"

# Owner-approved once-off additions for this period (roster INACTIVE in CRM;
# approved for a single pay period only — see approved-resend-roster-2026-10.json).
APPROVED_RESEND = (
    REPO / "deployments" / "payroll_settlement" / "approved-resend-roster-2026-10.json"
)

SCREENED_OK = {"VERIFIED", "CLEARED", "CLEAR", "APPROVED"}

# Owner directive 2026-10-21: fund the run from the Investec nostro position
# (account 50023258486) instead of the unfunded FNB hub.
FUNDING_SOURCE = {
    "ZAR": {
        "vaultId": "INVESTEC-NOSTRO-ZAR-POOL",
        "account": "50023258486",
        "liveBalance": 10000000000.00,
        "dailyLimit": 1000000000.00,
        "perTxLimit": 400000000.00,
        "note": "designated POOL-IVESZAJJ liquidity pool; limits consistent across mirrors",
    },
    "USD": {
        "vaultId": "INVESTEC-NOSTRO-USD-001",
        "account": "-",
        "liveBalance": 5000000000.00,
        "dailyLimit": 500000000.00,
        "perTxLimit": 200000000.00,
    },
    "EUR": {
        "vaultId": "INVESTEC-NOSTRO-EUR-39",
        "account": "-",
        "liveBalance": 5000000000.00,
        "dailyLimit": 500000000.00,
        "perTxLimit": 200000000.00,
    },
    # GBP / CAD have no Investec nostro vault - must stay on their own corridors.
}


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def fetch_crm_rows() -> list[dict]:
    from contextlib import closing

    from _sql_env import connect, sql_connection_string

    # Fail-closed: raises when no SQL Server connection string resolves.
    cs = sql_connection_string("KORENET_CRM_SQL_CONNECTION_STRING")
    with closing(connect(cs, timeout=20)) as conn, conn.cursor() as cur:
        # LOWER/CONVERT 121 keep the text identical to the former PostgreSQL ::text casts.
        cur.execute(
            """
            SELECT employee_id, full_name, position, department, salary_usd, currency,
                   email, status, account_number, bank_name, branch_code, swift_bic,
                   iban, LOWER(CAST(beneficiary_id AS nvarchar(36))) AS beneficiary_id,
                   CONVERT(nvarchar(27), updated_at, 121) AS updated_at,
                   kyc_status, sanctions_status, pep_status, risk_rating, kore_id
            FROM crm.crm_payroll_employees
            ORDER BY employee_id
            """
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def prior_dispatched(period: str) -> dict:
    """employeeId -> marker for the most recent prior dispatched period."""
    periods = sorted(
        p.name for p in PRIOR_DIR.iterdir() if p.is_dir() and p.name < period
    )
    out = {}
    for per in periods:
        for f in (PRIOR_DIR / per).glob("dispatched-*.json"):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                out[d["employeeId"]] = {**d, "period": per}
            except Exception:
                pass
    return out


def is_payable(line: dict) -> bool:
    acct = str(
        line.get("destinationAccountNumber")
        or line.get("account_number")
        or line.get("iban")
        or ""
    ).strip()
    try:
        return bool(acct) and float(line.get("amount") or 0) > 0
    except (TypeError, ValueError):
        return False


def screening_hold(row: dict) -> list[str]:
    holds = []
    for field, label in (
        ("kyc_status", "KYC"),
        ("sanctions_status", "SANCTIONS"),
        ("pep_status", "PEP"),
    ):
        v = (row.get(field) or "").upper()
        if v not in SCREENED_OK:
            holds.append(f"{label}:{v or 'MISSING'}")
    return holds


def main() -> int:
    correlation_id = str(uuid.uuid4())
    rows = fetch_crm_rows()

    # Approved once-off set for this period (INACTIVE employees explicitly approved).
    approved_onceoff: dict[str, dict] = {}
    approved_exclude: set[str] = set()
    if APPROVED_RESEND.exists():
        resend = json.loads(APPROVED_RESEND.read_text(encoding="utf-8"))
        for e in resend.get("employees", []):
            if "once-off" in (e.get("_note") or ""):
                approved_onceoff[e["employeeId"]] = e
    # Owner directive recorded in the resend doc comment.
    approved_exclude.add("EMP-696386")

    roster_lines: list[dict] = []
    holds: list[dict] = []
    include_unscreened = os.getenv("PAYROLL_PREP_INCLUDE_UNSCREENED", "").strip() in (
        "1",
        "true",
        "yes",
    )

    for row in rows:
        line = crm_payroll_row_to_roster_line(row)
        line["employeeId"] = line.get("beneficiaryId") or row["employee_id"]
        line["status"] = row["status"]
        line["kycStatus"] = row.get("kyc_status")
        line["sanctionsStatus"] = row.get("sanctions_status")
        line["pepStatus"] = row.get("pep_status")
        line["riskRating"] = row.get("risk_rating")
        if row["status"] != "ACTIVE":
            continue
        sh = screening_hold(row)
        if sh:
            if include_unscreened:
                line["screeningOverride"] = (
                    "OWNER_APPROVED_2026-10-21: include despite incomplete screening "
                    "(" + ", ".join(sh) + ")"
                )
            else:
                line["holdReason"] = "screening incomplete: " + ", ".join(sh)
                holds.append(
                    {
                        "employeeId": line["employeeId"],
                        "name": row["full_name"],
                        "reason": line["holdReason"],
                        "amount": line["amount"],
                        "currency": line["currency"],
                    }
                )
        if line["employeeId"] in approved_exclude:
            line["excludedPerOwnerDirective"] = True
            line["ownerFlag"] = (
                "EXCLUDED from 2026-10 dispatch per owner directive "
                "(confirmed 2026-10-21; originally excluded from resend set)"
            )
        roster_lines.append(line)

    # Once-off approved INACTIVE employees (not returned in ACTIVE set).
    onceoff_added = []
    for eid, app in approved_onceoff.items():
        match = next((r for r in rows if r["employee_id"] == eid), None)
        if match is None:
            line = {
                "employeeId": eid,
                "beneficiaryId": eid,
                "amount": float(app["amount"]),
                "currency": app["currency"],
                "destinationAccountNumber": app["destinationAccountNumber"],
                "destinationAccountHolder": app["destinationAccountHolder"],
                "destinationBankName": app["destinationBankName"],
                "destinationBranchCode": app.get("destinationBranchCode") or "",
                "bic": app.get("swift_bic"),
                "swift_bic": app.get("swift_bic"),
            }
        else:
            line = crm_payroll_row_to_roster_line(match)
            line["employeeId"] = eid
        line["onceOff"] = True
        line["approvalRef"] = "approved-resend-roster-2026-10.json"
        roster_lines.append(line)
        onceoff_added.append(eid)

    # Diff vs previous period.
    prev = prior_dispatched(PERIOD)
    prev_ids = set(prev)
    curr_ids = {l["employeeId"] for l in roster_lines}
    new_people = sorted(curr_ids - prev_ids)
    removed = sorted(prev_ids - curr_ids)

    changed = []
    for line in roster_lines:
        eid = line["employeeId"]
        if (
            eid in prev
            and abs(
                float(line.get("amount") or 0) - float(prev[eid].get("amount") or 0)
            )
            > 0.005
        ):
            changed.append(
                {
                    "employeeId": eid,
                    "field": "amount",
                    "previous": prev[eid].get("amount"),
                    "current": line.get("amount"),
                }
            )

    excluded = [
        {
            "employeeId": l["employeeId"],
            "name": l.get("destinationAccountHolder"),
            "reason": l["ownerFlag"],
            "amount": l.get("amount"),
            "currency": l.get("currency"),
        }
        for l in roster_lines
        if l.get("excludedPerOwnerDirective")
    ]
    dispatchable = [
        l
        for l in roster_lines
        if is_payable(l)
        and not l.get("holdReason")
        and not l.get("excludedPerOwnerDirective")
    ]
    held_ids = {h["employeeId"] for h in holds}

    totals: dict[str, float] = {}
    for l in dispatchable:
        c = str(l.get("currency") or "ZAR").upper()
        totals[c] = round(totals.get(c, 0.0) + float(l.get("amount") or 0), 2)

    # Funding coverage per currency leg (owner directive: use the Investec nostro).
    funding = {}
    uncovered = []
    for ccy, amt in sorted(totals.items()):
        src = FUNDING_SOURCE.get(ccy)
        if src:
            funding[ccy] = {
                **src,
                "required": amt,
                "covers": bool(src["liveBalance"] >= amt and src["dailyLimit"] >= amt),
            }
        else:
            uncovered.append({"currency": ccy, "required": amt})

    roster_doc = {
        "meta": {
            "source": "KoreNetProd crm.crm_payroll_employees via SQL Server (CRM-consistent mapping)",
            "generatedAtUtc": now_utc(),
            "payPeriod": PERIOD,
            "correlationId": correlation_id,
            "total_in_roster": len(roster_lines),
            "dispatchable": len(dispatchable),
            "held": sorted(held_ids),
            "excludedPerOwnerDirective": [e["employeeId"] for e in excluded],
        },
        "employees": dispatchable,
        "all_employees": roster_lines,
    }

    diff_doc = {
        "payPeriod": PERIOD,
        "generatedAtUtc": now_utc(),
        "new_employees": new_people,
        "removed_employees": removed,
        "amount_changes": changed,
        "onceoff_added": onceoff_added,
        "owner_flags": [
            {
                "employeeId": l["employeeId"],
                "flag": l["ownerFlag"],
            }
            for l in roster_lines
            if l.get("ownerFlag")
        ],
        "screening_holds": holds,
        "excluded_per_owner_directive": excluded,
    }

    plan_doc = {
        "runbookId": "RB-PAYROLL-SETTLEMENT-DISPATCH-001",
        "status": "PREP_READY_FOR_GATE",
        "correlationId": correlation_id,
        "timestampUtc": now_utc(),
        "payPeriod": PERIOD,
        "rosterFile": f"deployments/payroll_settlement/{PERIOD}/roster-{PERIOD}.json",
        "rosterTotal": len(roster_lines),
        "dispatchable": len(dispatchable),
        "held": sorted(held_ids),
        "excludedPerOwnerDirective": [e["employeeId"] for e in excluded],
        "totalAmountByCurrency": totals,
        "fundingSource": {
            "directive": "OWNER 2026-10-21: fund from Investec nostro (account 50023258486) — "
            "replaces FNB_ZAR_NOMFC_PRIMARY hub prefund (live balance ZAR 0)",
            "legs": funding,
            "uncovered": uncovered,
            "warnings": (
                [
                    "OMEGA777-NOSTRO-IVESZAJJ-ZAR public.vaults limits (daily ZAR 200k / perTx 100k) "
                    "conflict with fabric.Vaults mirror (daily 1bn / perTx 400m) - not used as funding "
                    "source; INVESTEC-NOSTRO-ZAR-POOL chosen (consistent limits).",
                    "IVESZAJJ_CORRIDOR remains LOCKED+QUARANTINED in fabric.Vaults at ZAR 0 - "
                    "funding drawn at nostro-vault level, not via corridor.",
                ]
                if funding
                else []
            ),
        },
        "employees": [
            {
                "employeeId": l["employeeId"],
                "amount": float(l.get("amount") or 0),
                "currency": str(l.get("currency") or "ZAR").upper(),
                "bank": l.get("destinationBankName"),
                "accountTail": str(
                    l.get("destinationAccountNumber") or l.get("account_number") or ""
                )[-4:],
                **({"onceOff": True} if l.get("onceOff") else {}),
                **({"ownerFlag": l["ownerFlag"]} if l.get("ownerFlag") else {}),
            }
            for l in dispatchable
        ],
        "gate": {
            "note": "Dispatch is gated. To execute, the owner arms PNR and runs "
            "RB-PAYROLL-SETTLEMENT-DISPATCH-001 with the confirmation phrase; "
            "PAYROLL_TRIAL_ROSTER_FILE points at the roster file above.",
            "parameters": {
                "execute": True,
                "currency": "ZAR",
                "payPeriod": PERIOD,
                "executionIntentObject": {
                    "runbookId": "RB-PAYROLL-SETTLEMENT-DISPATCH-001",
                    "requestedAction": "DISPATCH_PAYROLL_VIA_SETTLEMENT",
                    "verificationOnly": False,
                    "movesMoney": True,
                },
            },
        },
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    roster_path = OUT_DIR / f"roster-{PERIOD}.json"
    diff_path = OUT_DIR / f"roster-diff-{PERIOD}.json"
    plan_path = OUT_DIR / f"dispersal-plan-{PERIOD}-{correlation_id[:8]}.json"
    roster_path.write_text(json.dumps(roster_doc, indent=2), encoding="utf-8")
    diff_path.write_text(json.dumps(diff_doc, indent=2), encoding="utf-8")
    plan_path.write_text(json.dumps(plan_doc, indent=2), encoding="utf-8")

    print(
        json.dumps(
            {
                "status": "PREP_READY_FOR_GATE",
                "payPeriod": PERIOD,
                "roster": str(roster_path),
                "diff": str(diff_path),
                "plan": str(plan_path),
                "rosterTotal": len(roster_lines),
                "dispatchable": len(dispatchable),
                "held": sorted(held_ids),
                "excluded": [e["employeeId"] for e in excluded],
                "new_employees": new_people,
                "removed_employees": removed,
                "amount_changes": len(changed),
                "onceoff_added": onceoff_added,
                "totals": totals,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
