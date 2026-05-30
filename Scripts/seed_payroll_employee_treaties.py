#!/usr/bin/env python3
"""Seed bilateral treaties: KoreNet + Kore Collective <-> each ACTIVE payroll employee."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

DEFAULT_GATEWAY = os.environ.get(
    "ETERNAL_GATEWAY_BASE_URL",
    "http://eternal-gateway.kore-gateway.svc.cluster.local",
)
HUB_PARTIES = [
    ("sovereign/korenet", "ZA", "KoreNet Sovereign Stack"),
    ("sovereign/kore-collective", "ZA", "Kore Collective"),
]
SCOPES = "SETTLEMENT,IDENTITY,MESSAGING,RESERVE_SYNC"


def constitution_hash(sovereign_id: str) -> str:
    return hashlib.sha256(f"korenet-constitution-v1:{sovereign_id}".encode()).hexdigest()


def payroll_sovereign_id(employee_id: str) -> str:
    eid = (employee_id or "").strip()
    if not eid:
        raise ValueError("employee_id required")
    return eid if eid.startswith("sovereign/") else f"sovereign/payroll/{eid}"


def http_json(method: str, url: str, *, headers: Optional[Dict[str, str]] = None, body: Optional[Dict[str, Any]] = None) -> Tuple[int, Any]:
    req_headers = {"Accept": "application/json", **(headers or {})}
    data = json.dumps(body).encode("utf-8") if body is not None else None
    if data is not None:
        req_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as ex:
        raw = ex.read().decode("utf-8") if ex.fp else ""
        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            payload = {"message": raw}
        return ex.code, payload


def register_treaty(gateway: str, party_a: Tuple[str, str, str], party_b: Tuple[str, str, str], *, dry_run: bool) -> bool:
    a_id, a_jur, a_name = party_a
    b_id, b_jur, b_name = party_b
    body = {
        "treatyName": f"Bilateral Payroll Treaty - {a_name} / {b_name}",
        "participantASovereignId": a_id,
        "participantAJurisdiction": a_jur,
        "participantAConstitutionHash": constitution_hash(a_id),
        "participantBSovereignId": b_id,
        "participantBJurisdiction": b_jur,
        "participantBConstitutionHash": constitution_hash(b_id),
        "permittedScopes": SCOPES,
        "withdrawalNoticeDays": 90,
    }
    if dry_run:
        print(f"[dry-run] {a_id} <-> {b_id}")
        return True
    url = f"{gateway.rstrip('/')}/api/v1/treaties/register"
    status, payload = http_json("POST", url, headers={
        "X-Sovereign-Id": a_id, "X-Target-Sovereign-Id": b_id, "X-Sovereign-Scope": "SETTLEMENT",
    }, body=body)
    if status in (200, 201):
        print(f"OK  {a_id} <-> {b_id}")
        return True
    print(f"FAIL {a_id} <-> {b_id} HTTP {status} {payload}", file=sys.stderr)
    return False


def load_from_roster(path: Path) -> List[Dict[str, str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data.get("all_employees") or data.get("employees") or []
    out = []
    for row in rows:
        eid = str(row.get("beneficiaryId") or row.get("employee_id") or "").strip()
        if not eid:
            continue
        country = str(row.get("country") or "ZA").upper()
        jur = "ZA" if country in ("ZA", "ZAF") else "US" if country in ("US", "USA") else "INTL"
        out.append({"employee_id": eid, "full_name": str(row.get("destinationAccountHolder") or row.get("full_name") or eid), "jurisdiction": jur})
    return out


def load_from_crm() -> List[Dict[str, str]]:
    from korenet_infrastructure.sovereign.emergency_payroll_crm import EmergencyPayrollCrmClient
    roster = EmergencyPayrollCrmClient().fetch_payroll_roster_from_crm(status="ACTIVE", payable_only=False)
    out = []
    for row in roster.get("all_employees") or []:
        eid = str(row.get("beneficiaryId") or "").strip()
        if not eid:
            continue
        country = str(row.get("country") or "ZA").upper()
        jur = "ZA" if country in ("ZA", "ZAF") else "US" if country in ("US", "USA") else "INTL"
        out.append({"employee_id": eid, "full_name": str(row.get("destinationAccountHolder") or eid), "jurisdiction": jur})
    return out


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--gateway", default=DEFAULT_GATEWAY)
    p.add_argument("--roster", type=Path)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--manifest-out", type=Path, default=REPO / "config" / "sovereign" / "payroll-employee-treaty-manifest.json")
    args = p.parse_args()

    employees = load_from_roster(args.roster) if args.roster else load_from_crm()
    manifest = {
        "employeeCount": len(employees),
        "employees": [{"employeeId": e["employee_id"], "sovereignId": payroll_sovereign_id(e["employee_id"]), "legalName": e["full_name"], "jurisdiction": e["jurisdiction"]} for e in employees],
    }
    if not args.dry_run:
        args.manifest_out.parent.mkdir(parents=True, exist_ok=True)
        args.manifest_out.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        lines = args.manifest_out.with_suffix(".lines")
        lines.write_text("\n".join(f"{x['sovereignId']}|{x['jurisdiction']}|{x['legalName']}" for x in manifest["employees"]) + ("\n" if employees else ""), encoding="utf-8")
        print(f"Wrote {args.manifest_out} and {lines}")

    ok = fail = 0
    for emp in employees:
        ep = (payroll_sovereign_id(emp["employee_id"]), emp["jurisdiction"], emp["full_name"])
        for hub in HUB_PARTIES:
            if register_treaty(args.gateway, hub, ep, dry_run=args.dry_run):
                ok += 1
            else:
                fail += 1
    print(f"Done employees={len(employees)} ok={ok} fail={fail}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
