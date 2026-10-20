#!/usr/bin/env python3
"""Rebuild manifest.json from CRM employees and PDFs on disk."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CRM_PORTAL = REPO / "services" / "crm-portal"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(CRM_PORTAL))

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      sql_errors as _sql_errors)  # noqa: E402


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
        "CRM_SQL_CONNECTION_STRING",
        "KORENET_CRM_CONNECTION",
        "KORENET_CRM_SQL_CONNECTION_STRING",
        "KORENET_CRM_CONNECTION_STRING",
    ):
        val = os.environ.get(key, "").strip()
        if val:
            return val
    try:
        return _sql_connstr()
    except RuntimeError as exc:
        raise SystemExit(str(exc))


def _employee_pdf_basename(full_name: str, employee_id: str, used: set[str]) -> str:
    base = re.sub(r"[^\w]+", "_", (full_name or "").strip())
    base = re.sub(r"_+", "_", base).strip("_")
    if not base:
        base = employee_id
    if base in used:
        base = f"{base}_{employee_id}"
    used.add(base)
    return base


def _build_profile(conn, employee_id: str) -> dict | None:
    cur = conn.dict_cursor()
    cur.execute(
        "SELECT * FROM crm_payroll_employees WHERE employee_id = ?", (employee_id,)
    )
    emp = cur.fetchone()
    if not emp:
        return None
    emp_dict = dict(emp)
    cur.execute(
        """SELECT eb.*, bs.name, bs.category, bs.value_type,
                  COALESCE(eb.override_value, bs.value_usd) AS effective_value_usd
           FROM crm_employee_benefits eb
           JOIN crm_benefit_schemes bs ON bs.scheme_code = eb.scheme_code
           WHERE eb.employee_id = ? AND eb.status = 'ACTIVE'""",
        (employee_id,),
    )
    ben_rows = cur.fetchall()
    salary = float(emp_dict.get("salary_usd") or 0)
    benefits = [dict(r) for r in ben_rows]
    for r in benefits:
        if r.get("value_type") == "PCT_SALARY":
            r["effective_value_usd"] = round(
                salary * float(r.get("pct_salary") or 0) / 100, 2
            )
    return {"employee": emp_dict, "benefits": benefits}


def _run(period: str, output_dir: Path) -> dict:
    _load_dotenv()
    from kore_collective_payslip import build_payslip_context, sync_bundled_payslip_template
    from payroll_sovereign_policy import compute_payslip_statutory_deductions

    sync_bundled_payslip_template()
    funding = {
        "exists": True,
        "vault_id": os.environ.get("KORENET_PAYROLL_VAULT_ID", "FNB_ZAR_NOMFC_PRIMARY"),
        "name": os.environ.get(
            "KORENET_PAYROLL_EMPLOYER_OF_RECORD", "KORE COLLECTIVE (PTY) LTD"
        ),
        "account_number": os.environ.get(
            "KORE_PAYROLL_DEFAULT_SOURCE_ACCOUNT", "62792142095"
        ),
        "currency": os.environ.get("KORENET_PAYROLL_CURRENCY", "ZAR"),
        "jurisdiction": os.environ.get("KORENET_PAYROLL_JURISDICTION", "ZA"),
        "employer_of_record": os.environ.get(
            "KORENET_PAYROLL_EMPLOYER_OF_RECORD", "KORE COLLECTIVE (PTY) LTD"
        ),
    }
    conn = _sql_connect(_database_url())
    used: set[str] = set()
    generated = []
    errors = []
    try:
        cur = conn.dict_cursor()
        cur.execute(
            """SELECT employee_id, full_name FROM crm_payroll_employees
               WHERE status='ACTIVE' ORDER BY employee_id"""
        )
        rows = cur.fetchall()
        for row in rows:
            eid = row["employee_id"]
            stem = _employee_pdf_basename(row["full_name"], eid, used)
            pdf_path = output_dir / f"{stem}.pdf"
            if not pdf_path.is_file():
                errors.append(
                    {"employee_id": eid, "error": f"missing_pdf:{stem}.pdf"}
                )
                continue
            profile = _build_profile(conn, eid)
            if not profile:
                errors.append({"employee_id": eid, "error": "not_found"})
                continue
            statutory_rows, stat_summary = compute_payslip_statutory_deductions(
                profile, funding_vault=funding
            )
            pay_run = {
                "period_label": period,
                "statutory_deductions": statutory_rows,
                "compliance_summary": stat_summary,
                "tax_jurisdiction": stat_summary.get("tax_jurisdiction"),
            }
            ctx = build_payslip_context(
                profile,
                funding=funding,
                pay_run=pay_run,
                statutory_deductions=statutory_rows,
            )
            generated.append(
                {
                    "employee_id": eid,
                    "full_name": row["full_name"],
                    "gross": ctx["gross_total"],
                    "deductions": ctx["total_deductions"],
                    "net_pay": ctx["net_pay"],
                    "files": {"pdf": str(pdf_path)},
                }
            )
    finally:
        conn.close()

    summary = {
        "period_label": period,
        "output_dir": str(output_dir),
        "total": len(rows),
        "generated_count": len(generated),
        "error_count": len(errors),
        "generated": generated,
        "errors": errors,
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--period", default="2026-05")
    parser.add_argument("--output-dir", default="")
    args = parser.parse_args()
    output_dir = Path(args.output_dir or f"artifacts/payroll_payslips/{args.period}")
    if not output_dir.is_absolute():
        output_dir = REPO / output_dir
    summary = _run(args.period, output_dir)
    print(
        json.dumps(
            {
                "generated_count": summary["generated_count"],
                "error_count": summary["error_count"],
            },
            indent=2,
        )
    )
    return 0 if summary["error_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
