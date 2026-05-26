#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build a one-employee emergency payroll roster and run sovereign orchestration."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def _load_dotenv() -> None:
    env_path = REPO / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def _database_url() -> str:
    for key in (
        "CRM_DATABASE_URL",
        "KORENET_CRM_PG_CONNECTION_STRING",
        "DATABASE_URL",
        "KORENET_CRM_DATABASE_URL",
        "POSTGRES_URL",
    ):
        val = os.environ.get(key, "").strip()
        if val:
            return val
    raise SystemExit("Set CRM_DATABASE_URL or DATABASE_URL.")


async def _build_roster(employee_id: str, name_hint: str) -> Path:
    import asyncpg
    from korenet_infrastructure.sovereign.emergency_payroll_crm import (
        crm_payroll_row_to_roster_line,
    )

    conn = await asyncpg.connect(_database_url())
    try:
        if employee_id:
            row = await conn.fetchrow(
                "SELECT * FROM crm_payroll_employees WHERE employee_id=$1", employee_id
            )
        else:
            row = await conn.fetchrow(
                """SELECT * FROM crm_payroll_employees
                   WHERE status='ACTIVE' AND full_name ILIKE $1
                   ORDER BY employee_id LIMIT 1""",
                f"%{name_hint}%",
            )
    finally:
        await conn.close()

    if not row:
        raise SystemExit(f"No ACTIVE payroll employee for id={employee_id!r} name={name_hint!r}")

    emp = dict(row)
    for key, val in list(emp.items()):
        if hasattr(val, "isoformat"):
            emp[key] = val.isoformat()
    line = crm_payroll_row_to_roster_line(emp)
    if not line.get("payable"):
        raise SystemExit(
            f"Employee {line.get('beneficiaryId')} not payable "
            f"(bank/salary missing): {line}"
        )

    roster = {
        "employees": [line],
        "all_employees": [line],
        "meta": {
            "source": "crm-single",
            "beneficiaryId": line["beneficiaryId"],
            "destinationAccountHolder": line.get("destinationAccountHolder"),
        },
    }
    out = REPO / "artifacts" / "emergency_payroll" / f"roster-{line['beneficiaryId']}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(roster, indent=2), encoding="utf-8")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Emergency payroll for one CRM employee")
    parser.add_argument(
        "name_or_id",
        help="Employee ID (EMP-xxx) or name substring (e.g. sturgeon)",
    )
    parser.add_argument("--readiness-only", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="Only write roster JSON")
    parser.add_argument("--payroll-funds-zar", type=float, default=50_000_000.0)
    args = parser.parse_args()

    token = args.name_or_id.strip()
    employee_id = token if token.upper().startswith("EMP-") else ""
    name_hint = "" if employee_id else token

    _load_dotenv()
    roster_path = asyncio.run(_build_roster(employee_id, name_hint))
    print(f"Roster: {roster_path}")
    print(json.dumps(json.loads(roster_path.read_text(encoding="utf-8"))["employees"][0], indent=2))

    if args.dry_run:
        return 0

    cmd = [
        sys.executable,
        str(REPO / "Scripts" / "execute_emergency_payroll_sovereign_orchestration.py"),
        "--roster-source",
        "file",
        "--roster",
        str(roster_path),
        "--payroll-funds-zar",
        str(args.payroll_funds_zar),
        "--output-json",
        str(REPO / "artifacts" / "emergency_payroll" / "last-run-single.json"),
    ]
    if args.readiness_only:
        cmd.append("--readiness-only")
    else:
        cmd.extend(
            [
                "--ceo-approval",
                "--cfo-approval",
                "--sovereign-override",
                "--allow-auto-complete",
            ]
        )

    env = os.environ.copy()
    env.setdefault("PAYROLL_ROSTER_SOURCE", "file")
    env.setdefault("KIP_SKIP_LIVE_HANDSHAKE", "1")
    env.setdefault("PAYROLL_REQUIRE_CRM", "0")
    proc = subprocess.run(cmd, cwd=str(REPO), env=env)
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
