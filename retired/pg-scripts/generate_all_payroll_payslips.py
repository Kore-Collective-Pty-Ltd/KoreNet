<<<<<<< origin/main
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate compliance-correct payslips for all ACTIVE CRM payroll employees.

Requires PostgreSQL (CRM_DATABASE_URL or DATABASE_URL).

Example:
  set CRM_DATABASE_URL=postgresql://...
  set KORENET_PAYROLL_TAX_ON_NET_RATE=1.00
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


def _purge_legacy_payslip_id_files(output_dir: Path) -> None:
    """Remove Payslip_EMP-* artifacts when output should be employee-name PDFs only."""
    for pattern in ("Payslip_EMP-*", "Payslip_EMP-*.*"):
        for path in output_dir.glob(pattern):
            try:
                if path.is_file():
                    path.unlink()
            except OSError as exc:
                print(f"  WARN could not remove {path.name}: {exc}", file=sys.stderr)


def _batch_convert_docx_to_pdf(output_dir: Path, tmp_dir: Path) -> int:
    """Convert temp DOCX files to PDF (one LibreOffice invocation per file on Windows)."""
    from kore_collective_payslip import convert_payslip_docx_to_pdf

    docxs = sorted(tmp_dir.glob("*.docx"))
    if not docxs:
        return 0
    converted = 0
    failed: list[str] = []
    for idx, docx_path in enumerate(docxs, start=1):
        pdf_path = output_dir / f"{docx_path.stem}.pdf"
        if convert_payslip_docx_to_pdf(docx_path, pdf_path):
            converted += 1
        else:
            failed.append(docx_path.stem)
        if idx % 25 == 0 or idx == len(docxs):
            print(f"  PDF progress: {idx}/{len(docxs)} ({converted} ok)", flush=True)
    if failed:
        print(
            f"  WARN PDF conversion failed for {len(failed)} file(s): "
            f"{', '.join(failed[:8])}{'...' if len(failed) > 8 else ''}",
            file=sys.stderr,
        )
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
                        "compliance_summary": stat_summary,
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
                            hp.write_text(
                                render_payslip_html(ctx, funding), encoding="utf-8"
                            )
                        except OSError as ose:
                            if getattr(ose, "winerror", None) not in (32, 5):
                                raise
                            alt = output_dir / f"Payslip_{safe}_new.html"
                            alt.write_text(
                                render_payslip_html(ctx, funding), encoding="utf-8"
                            )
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
                if pdf_name_by_employee:
                    _purge_legacy_payslip_id_files(output_dir)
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
    manifest_path = output_dir / "manifest.json"
    if args.employee_ids and manifest_path.is_file() and not args.clear_output:
        try:
            prior = json.loads(manifest_path.read_text(encoding="utf-8"))
            by_id = {g["employee_id"]: g for g in prior.get("generated", [])}
            for g in generated:
                by_id[g["employee_id"]] = g
            errors_by = {e["employee_id"]: e for e in prior.get("errors", [])}
            for e in errors:
                errors_by[e["employee_id"]] = e
            summary["generated"] = sorted(
                by_id.values(), key=lambda g: g["employee_id"]
            )
            summary["errors"] = sorted(
                errors_by.values(), key=lambda e: e["employee_id"]
            )
            summary["generated_count"] = len(summary["generated"])
            summary["error_count"] = len(summary["errors"])
            summary["total"] = max(
                int(prior.get("total") or 0), len(summary["generated"])
            )
        except (json.JSONDecodeError, OSError, KeyError):
            pass
    manifest_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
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
        default=1.00,
        help=(
            "Tax-on-net rate for payslips (1.00 = tax equals CRM captured "
            "nett pay, so gross = nett * 2)"
        ),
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
    if args.default_paye_rate and not os.environ.get("KORENET_PAYROLL_TAX_ON_NET_RATE"):
        os.environ["KORENET_PAYROLL_TAX_ON_NET_RATE"] = str(args.default_paye_rate)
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
=======
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate compliance-correct payslips for all ACTIVE CRM payroll employees.

Requires Azure SQL (KORENET_SQL_CONNECTION_STRING; crm schema).

Example:
  set KORENET_SQL_CONNECTION_STRING=Server=tcp:<server>.database.windows.net,1433;Database=<db>;...
  set KORENET_PAYROLL_TAX_ON_NET_RATE=1.00
  python Scripts/generate_all_payroll_payslips.py --period 2026-05
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from contextlib import nullcontext
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CRM_PORTAL = REPO / "services" / "crm-portal"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(CRM_PORTAL))
sys.path.insert(0, str(REPO / "Scripts"))

from _sql_env import connect as sql_connect  # noqa: E402
from _sql_env import try_sql_connection_string  # noqa: E402


def _sql_connection_string() -> str:
    """Resolve the Azure SQL (crm schema) connection string; never printed."""
    val = os.environ.get("KORENET_CRM_SQL_CONNECTION_STRING", "").strip()
    if val:
        return val
    val = try_sql_connection_string()
    if val:
        return val
    raise SystemExit(
        "Set KORENET_SQL_CONNECTION_STRING (or KORENET_CRM_SQL_CONNECTION_STRING) "
        "to the Azure SQL connection string (crm schema)."
    )


async def _build_profile(conn, employee_id: str) -> dict | None:
    # Azure SQL (crm schema) via Scripts/_sql_env.py compat connection: the
    # fetch/fetchrow (row-dict) helpers translate $n -> ? and return dict
    # rows; DECIMAL columns arrive as decimal.Decimal (exact).
    emp = conn.fetchrow(
        "SELECT * FROM crm.crm_payroll_employees WHERE employee_id=$1", employee_id
    )
    if not emp:
        return None
    emp_dict = dict(emp)
    ben_rows = conn.fetch(
        """SELECT eb.*, bs.name, bs.category, bs.value_type,
                  COALESCE(eb.override_value, bs.value_usd) AS effective_value_usd
           FROM crm.crm_employee_benefits eb
           JOIN crm.crm_benefit_schemes bs ON bs.scheme_code = eb.scheme_code
           WHERE eb.employee_id = $1 AND eb.status = 'ACTIVE'""",
        employee_id,
    )
    salary = Decimal(str(emp_dict.get("salary_usd") or 0))
    benefits = [dict(r) for r in ben_rows]
    for r in benefits:
        if r.get("value_type") == "PCT_SALARY":
            r["effective_value_usd"] = (
                salary * Decimal(str(r.get("pct_salary") or 0)) / Decimal(100)
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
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


def _purge_legacy_payslip_id_files(output_dir: Path) -> None:
    """Remove Payslip_EMP-* artifacts when output should be employee-name PDFs only."""
    for pattern in ("Payslip_EMP-*", "Payslip_EMP-*.*"):
        for path in output_dir.glob(pattern):
            try:
                if path.is_file():
                    path.unlink()
            except OSError as exc:
                print(f"  WARN could not remove {path.name}: {exc}", file=sys.stderr)


def _batch_convert_docx_to_pdf(output_dir: Path, tmp_dir: Path) -> int:
    """Convert temp DOCX files to PDF (one LibreOffice invocation per file on Windows)."""
    from kore_collective_payslip import convert_payslip_docx_to_pdf

    docxs = sorted(tmp_dir.glob("*.docx"))
    if not docxs:
        return 0
    converted = 0
    failed: list[str] = []
    for idx, docx_path in enumerate(docxs, start=1):
        pdf_path = output_dir / f"{docx_path.stem}.pdf"
        if convert_payslip_docx_to_pdf(docx_path, pdf_path):
            converted += 1
        else:
            failed.append(docx_path.stem)
        if idx % 25 == 0 or idx == len(docxs):
            print(f"  PDF progress: {idx}/{len(docxs)} ({converted} ok)", flush=True)
    if failed:
        print(
            f"  WARN PDF conversion failed for {len(failed)} file(s): "
            f"{', '.join(failed[:8])}{'...' if len(failed) > 8 else ''}",
            file=sys.stderr,
        )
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

    sql_conn = sql_connect(_sql_connection_string(), timeout=30)
    output_dir = Path(args.output_dir)
    if not output_dir.is_absolute():
        output_dir = REPO / output_dir
    if args.clear_output:
        _clear_payslip_output_dir(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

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
        with nullcontext(sql_conn) as conn:
            if args.employee_ids:
                marks = ", ".join("?" for _ in args.employee_ids)
                rows = conn.fetch(
                    "SELECT employee_id, full_name FROM crm.crm_payroll_employees "
                    f"WHERE status='ACTIVE' AND employee_id IN ({marks}) "
                    "ORDER BY employee_id",
                    *args.employee_ids,
                )
            else:
                rows = conn.fetch(
                    """SELECT employee_id, full_name FROM crm.crm_payroll_employees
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
                        "compliance_summary": stat_summary,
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
                            hp.write_text(
                                render_payslip_html(ctx, funding), encoding="utf-8"
                            )
                        except OSError as ose:
                            if getattr(ose, "winerror", None) not in (32, 5):
                                raise
                            alt = output_dir / f"Payslip_{safe}_new.html"
                            alt.write_text(
                                render_payslip_html(ctx, funding), encoding="utf-8"
                            )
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
                if pdf_name_by_employee:
                    _purge_legacy_payslip_id_files(output_dir)
                for item in generated:
                    pdf_path = Path(item["files"].get("pdf", ""))
                    if pdf_path.is_file():
                        continue
                    item["files"].pop("pdf", None)
    finally:
        close_word_pdf_application()
        sql_conn.close()

    summary = {
        "period_label": args.period,
        "output_dir": str(output_dir),
        "total": len(rows),
        "generated_count": len(generated),
        "error_count": len(errors),
        "generated": generated,
        "errors": errors,
    }
    manifest_path = output_dir / "manifest.json"
    if args.employee_ids and manifest_path.is_file() and not args.clear_output:
        try:
            prior = json.loads(manifest_path.read_text(encoding="utf-8"))
            by_id = {g["employee_id"]: g for g in prior.get("generated", [])}
            for g in generated:
                by_id[g["employee_id"]] = g
            errors_by = {e["employee_id"]: e for e in prior.get("errors", [])}
            for e in errors:
                errors_by[e["employee_id"]] = e
            summary["generated"] = sorted(
                by_id.values(), key=lambda g: g["employee_id"]
            )
            summary["errors"] = sorted(
                errors_by.values(), key=lambda e: e["employee_id"]
            )
            summary["generated_count"] = len(summary["generated"])
            summary["error_count"] = len(summary["errors"])
            summary["total"] = max(
                int(prior.get("total") or 0), len(summary["generated"])
            )
        except (json.JSONDecodeError, OSError, KeyError):
            pass
    manifest_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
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
        default=1.00,
        help=(
            "Tax-on-net rate for payslips (1.00 = tax equals CRM captured "
            "nett pay, so gross = nett * 2)"
        ),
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
    if args.default_paye_rate and not os.environ.get("KORENET_PAYROLL_TAX_ON_NET_RATE"):
        os.environ["KORENET_PAYROLL_TAX_ON_NET_RATE"] = str(args.default_paye_rate)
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
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
