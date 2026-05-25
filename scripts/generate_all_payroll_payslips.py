#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate compliance-correct payslips for all ACTIVE CRM payroll employees.

Requires PostgreSQL (CRM_DATABASE_URL or DATABASE_URL).

Example:
  set CRM_DATABASE_URL=postgresql://...
  set KORENET_PAYROLL_ZA_PAYE_RATE=0.45
  python Scripts/generate_all_payroll_payslips.py --period 2026-05
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CRM_PORTAL = REPO / "services" / "crm-portal"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(CRM_PORTAL))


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
    raise SystemExit(
        "Set CRM_DATABASE_URL or DATABASE_URL to the korenet_crm PostgreSQL connection string."
    )


async def _build_profile(conn, employee_id: str) -> dict | None:
    emp = await conn.fetchrow(
        "SELECT * FROM crm_payroll_employees WHERE employee_id=$1", employee_id
    )
    if not emp:
        return None
    emp_dict = dict(emp)
    ben_rows = await conn.fetch(
        """SELECT eb.*, bs.name, bs.category, bs.value_type,
                  COALESCE(eb.override_value, bs.value_usd) AS effective_value_usd
           FROM crm_employee_benefits eb
           JOIN crm_benefit_schemes bs ON bs.scheme_code = eb.scheme_code
           WHERE eb.employee_id = $1 AND eb.status = 'ACTIVE'""",
        employee_id,
    )
    salary = float(emp_dict.get("salary_usd") or 0)
    benefits = [dict(r) for r in ben_rows]
    for r in benefits:
        if r.get("value_type") == "PCT_SALARY":
            r["effective_value_usd"] = round(
                salary * float(r.get("pct_salary") or 0) / 100, 2
            )
    return {"employee": emp_dict, "benefits": benefits}


def _funding_vault() -> dict:
    return {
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


def _employee_pdf_basename(full_name: str, employee_id: str, used: set[str]) -> str:
    """Filesystem-safe PDF stem from employee full name (unique within run)."""
    base = re.sub(r"[^\w]+", "_", (full_name or "").strip())
    base = re.sub(r"_+", "_", base).strip("_")
    if not base:
        base = employee_id
    if base in used:
        base = f"{base}_{employee_id}"
    used.add(base)
    return base


def _clear_payslip_output_dir(output_dir: Path) -> None:
    """Remove prior payslip artifacts so PDFs are only employee-named files."""
    import shutil

    if not output_dir.is_dir():
        return
    for entry in list(output_dir.iterdir()):
        try:
            if entry.is_file():
                entry.unlink()
            elif entry.is_dir():
                shutil.rmtree(entry)
        except OSError as exc:
            print(f"  WARN could not remove {entry.name}: {exc}", file=sys.stderr)


def _batch_convert_docx_to_pdf(output_dir: Path, tmp_dir: Path) -> int:
    """Convert all temp DOCX files to PDF in output_dir (LibreOffice, one invocation)."""
    import subprocess

    from kore_collective_payslip import _find_soffice_executable

    soffice = _find_soffice_executable()
    docxs = sorted(tmp_dir.glob("*.docx"))
    if not soffice or not docxs:
        return 0
    cmd = [
        soffice,
        "--headless",
        "--convert-to",
        "pdf",
        "--outdir",
        str(output_dir.resolve()),
        *[str(d.resolve()) for d in docxs],
    ]
    converted = 0
    chunk_size = 25
    for i in range(0, len(docxs), chunk_size):
        chunk = docxs[i : i + chunk_size]
        cmd = [
            soffice,
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(output_dir.resolve()),
            *[str(d.resolve()) for d in chunk],
        ]
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=max(300, len(chunk) * 15),
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "LibreOffice failed").strip()
            print(f"  WARN LibreOffice chunk {i // chunk_size + 1}: {err[:200]}", file=sys.stderr)
        converted = sum(1 for d in docxs if (output_dir / f"{d.stem}.pdf").is_file())
    return converted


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


async def _run(args: argparse.Namespace) -> dict:
    _load_dotenv()
    import asyncpg
    from kore_collective_payslip import (
        build_payslip_context,
        close_word_pdf_application,
        convert_payslip_docx_to_pdf,
        generate_payslip_docx,
        generate_payslip_pdf_reportlab,
        render_payslip_html,
        sync_bundled_payslip_template,
    )

    tpl = sync_bundled_payslip_template()
    print(f"Payslip template: {tpl} ({tpl.stat().st_size:,} bytes)")
    from payroll_sovereign_policy import compute_payslip_statutory_deductions

    pool = await asyncpg.create_pool(_database_url(), min_size=1, max_size=4)
    output_dir = Path(args.output_dir)
    if not output_dir.is_absolute():
        output_dir = REPO / output_dir
    if args.clear_output:
        _clear_payslip_output_dir(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if args.default_paye_rate and not os.environ.get("KORENET_PAYROLL_ZA_PAYE_RATE"):
        os.environ["KORENET_PAYROLL_ZA_PAYE_RATE"] = str(args.default_paye_rate)

    funding = _funding_vault()
    generated = []
    errors = []
    rows = []
    pdf_name_by_employee = not args.pdf_name_by_id
    used_pdf_names: set[str] = set()
    tmp_dir = output_dir / ".tmp_docx"
    pdf_only = set(args.formats) == {"pdf"}
    batch_pdf = "pdf" in args.formats and pdf_only and pdf_name_by_employee

    try:
        async with pool.acquire() as conn:
            if args.employee_ids:
                rows = await conn.fetch(
                    """SELECT employee_id, full_name FROM crm_payroll_employees
                       WHERE status='ACTIVE' AND employee_id = ANY($1::text[])
                       ORDER BY employee_id""",
                    args.employee_ids,
                )
            else:
                rows = await conn.fetch(
                    """SELECT employee_id, full_name FROM crm_payroll_employees
                       WHERE status='ACTIVE' ORDER BY employee_id"""
                )

            for row in rows:
                eid = row["employee_id"]
                safe = re.sub(r"[^\w\-]", "_", eid)
                try:
                    profile = await _build_profile(conn, eid)
                    if not profile:
                        errors.append({"employee_id": eid, "error": "not_found"})
                        continue
                    statutory_rows, stat_summary = compute_payslip_statutory_deductions(
                        profile, funding_vault=funding
                    )
                    pay_run = {
                        "period_label": args.period,
                        "statutory_deductions": statutory_rows,
                        "tax_jurisdiction": stat_summary.get("tax_jurisdiction"),
                    }
                    ctx = build_payslip_context(
                        profile,
                        funding=funding,
                        pay_run=pay_run,
                        statutory_deductions=statutory_rows,
                    )
                    paths = {}
                    if "html" in args.formats:
                        hp = output_dir / f"Payslip_{safe}.html"
                        html_out = hp
                        try:
                            hp.write_text(render_payslip_html(ctx, funding), encoding="utf-8")
                        except OSError as ose:
                            if getattr(ose, "winerror", None) not in (32, 5):
                                raise
                            alt = output_dir / f"Payslip_{safe}_new.html"
                            alt.write_text(render_payslip_html(ctx, funding), encoding="utf-8")
                            try:
                                alt.replace(hp)
                            except OSError:
                                html_out = alt
                        paths["html"] = str(html_out)
                    if "docx" in args.formats:
                        dp = output_dir / f"Payslip_{safe}.docx"
                        docx_out = dp
                        try:
                            generate_payslip_docx(
                                dp, profile, funding=funding, pay_run=pay_run
                            )
                        except OSError as ose:
                            if getattr(ose, "winerror", None) not in (32, 5):
                                raise
                            alt = output_dir / f"Payslip_{safe}_new.docx"
                            generate_payslip_docx(
                                alt, profile, funding=funding, pay_run=pay_run
                            )
                            try:
                                alt.replace(dp)
                            except OSError:
                                docx_out = alt
                                print(
                                    f"  WARN {eid}: wrote {alt.name} "
                                    f"(close {dp.name} to replace)",
                                    file=sys.stderr,
                                )
                        paths["docx"] = str(docx_out)
                    if "pdf" in args.formats:
                        if pdf_name_by_employee:
                            pdf_stem = _employee_pdf_basename(
                                row["full_name"], eid, used_pdf_names
                            )
                        else:
                            pdf_stem = f"Payslip_{safe}"
                        pp = output_dir / f"{pdf_stem}.pdf"
                        paths["pdf"] = str(pp)
                        if batch_pdf:
                            tmp_dir.mkdir(parents=True, exist_ok=True)
                            docx_path = tmp_dir / f"{pdf_stem}.docx"
                            generate_payslip_docx(
                                docx_path,
                                profile,
                                funding=funding,
                                pay_run=pay_run,
                            )
                        else:
                            docx_for_pdf = paths.get("docx")
                            if not docx_for_pdf:
                                tmp_dir.mkdir(parents=True, exist_ok=True)
                                docx_for_pdf = str(tmp_dir / f"{pdf_stem}.docx")
                                generate_payslip_docx(
                                    Path(docx_for_pdf),
                                    profile,
                                    funding=funding,
                                    pay_run=pay_run,
                                )
                            if not convert_payslip_docx_to_pdf(
                                Path(docx_for_pdf), pp
                            ) and not generate_payslip_pdf_reportlab(
                                pp, profile, funding=funding, pay_run=pay_run
                            ):
                                paths.pop("pdf", None)
                            if "docx" not in args.formats:
                                try:
                                    Path(docx_for_pdf).unlink(missing_ok=True)
                                except OSError:
                                    pass
                    generated.append(
                        {
                            "employee_id": eid,
                            "full_name": row["full_name"],
                            "gross": ctx["gross_total"],
                            "deductions": ctx["total_deductions"],
                            "net_pay": ctx["net_pay"],
                            "files": paths,
                        }
                    )
                    pdf_file = paths.get("pdf", "")
                    print(
                        f"OK {eid} {Path(pdf_file).name if pdf_file else ''} "
                        f"net={ctx['net_pay']} gross={ctx['gross_total']}",
                        flush=True,
                    )
                except Exception as exc:
                    errors.append({"employee_id": eid, "error": str(exc)})
                    print(f"FAIL {eid}: {exc}", file=sys.stderr)
            if batch_pdf:
                print(
                    f"Converting {len(list(tmp_dir.glob('*.docx')))} payslips to PDF (LibreOffice)...",
                    flush=True,
                )
                count = _batch_convert_docx_to_pdf(output_dir, tmp_dir)
                print(f"PDF batch complete: {count} files", flush=True)
                import shutil

                shutil.rmtree(tmp_dir, ignore_errors=True)
                for item in generated:
                    pdf_path = Path(item["files"].get("pdf", ""))
                    if pdf_path.is_file():
                        continue
                    item["files"].pop("pdf", None)
    finally:
        close_word_pdf_application()
        await pool.close()

    summary = {
        "period_label": args.period,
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
    _load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--period", default=date.today().isoformat()[:7])
    parser.add_argument("--output-dir", default="")
    parser.add_argument(
        "--formats",
        nargs="+",
        default=["html", "docx", "pdf"],
        choices=["html", "docx", "pdf"],
    )
    parser.add_argument("--employee-ids", nargs="*", default=None)
    parser.add_argument(
        "--default-paye-rate",
        type=float,
        default=0.0,
        help="Decimal fraction of gross (0.45 = 45%% PAYE)",
    )
    parser.add_argument(
        "--clear-output",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Clear output folder before generating (default: clear)",
    )
    parser.add_argument(
        "--pdf-name-by-id",
        action="store_true",
        help="Use Payslip_EMP-XXX.pdf instead of employee full name",
    )
    args = parser.parse_args()
    if not args.output_dir:
        args.output_dir = f"artifacts/payroll_payslips/{args.period}"
    summary = asyncio.run(_run(args))
    print(
        json.dumps(
            {
                "output_dir": summary["output_dir"],
                "generated_count": summary["generated_count"],
                "error_count": summary["error_count"],
            },
            indent=2,
        )
    )
    return 0 if summary["error_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
