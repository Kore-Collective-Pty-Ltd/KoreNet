"""Generate employment contracts with benefits annexures for Kore Collective (Pty) Ltd.

Each contract carries a LICK integrity seal (HMAC-SHA256 over the document body) so any
later alteration is detectable. Signature blocks are left for wet/e-signature by the
parties - the seal proves document integrity, not consent.
"""
import hashlib
import hmac
import os
import re
import subprocess
from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

OUT = os.path.join("artifacts", "contracts")

EMPLOYER = "KORE COLLECTIVE (PTY) LTD"
EMPLOYER_REG = "2020/118214/07"
EMPLOYER_TAX = "9043142281"
EMPLOYER_ADDR = "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685"
SIGNATORY = "BRYAN WAYNE MAIDEN"
SIGNATORY_ROLE = "Director"

BODY = """\
CONTRACT OF EMPLOYMENT

entered into between

{employer}
Registration Number: {reg}
Income Tax Number: {tax}
Registered Address: {addr}
(hereinafter "the Employer")

and

{name}
(hereinafter "the Employee")


1.  APPOINTMENT
    The Employer appoints the Employee in the position of {position} within the
    {department} department, which appointment the Employee accepts.

2.  COMMENCEMENT
    Employment commences on {start_date} and continues indefinitely until terminated
    in accordance with clause 9 or by operation of law.

3.  PLACE OF WORK
    The Employee's principal place of work is {addr}, or such other place as the
    Employer may reasonably require, including remote work where agreed.

4.  HOURS OF WORK
    Ordinary hours are 40 hours per week, Monday to Friday, in accordance with the
    Basic Conditions of Employment Act 75 of 1997.

5.  REMUNERATION
    The Employee's remuneration is {currency} {salary} per month, payable monthly in
    arrears by electronic transfer to the bank account nominated by the Employee.

    The Employer shall deduct from remuneration all amounts required by law, including
    employees' tax (PAYE) and the employee's contribution to the Unemployment Insurance
    Fund, and shall pay these over to the South African Revenue Service.

6.  BENEFITS
    The Employee is entitled to the benefits set out in Annexure A, subject to the
    rules of each scheme. Benefits marked as taxable constitute fringe benefits and
    are included in the Employee's gross remuneration for tax purposes.

    The Employer may amend or withdraw a benefit on reasonable notice where the
    underlying scheme changes or is discontinued.

7.  LEAVE
    The Employee is entitled to 21 consecutive days' annual leave per leave cycle,
    sick leave in terms of section 22 of the Basic Conditions of Employment Act,
    and family responsibility leave in terms of section 27.

8.  CONFIDENTIALITY
    The Employee shall not, during or after employment, disclose confidential
    information of the Employer, its clients or counterparties, save where required
    by law or with the Employer's written consent.

9.  TERMINATION
    Either party may terminate this contract on written notice of:
      one week   - during the first six months of employment
      two weeks  - thereafter but within the first year
      four weeks - after one year of employment
    The Employer may terminate summarily for misconduct justifying such action,
    following a fair procedure.

10. PROTECTION OF PERSONAL INFORMATION
    The Employer processes the Employee's personal information for employment,
    payroll and statutory reporting purposes in accordance with the Protection of
    Personal Information Act 4 of 2013.

11. ENTIRE AGREEMENT
    This contract, with Annexure A, constitutes the entire agreement between the
    parties. No variation is effective unless reduced to writing and signed by both.

12. GOVERNING LAW
    This contract is governed by the laws of the Republic of South Africa.


ANNEXURE A - BENEFITS
{benefits}

SIGNED AT ________________________ ON ________________________

For the Employer:


_______________________________
{signatory}
{signatory_role}
{employer}


SIGNED AT ________________________ ON ________________________

The Employee:


_______________________________
{name}
Identity Number: ______________________
"""


def money(v) -> Decimal:
    return Decimal(str(v or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def kv(name: str) -> str:
    return subprocess.run(
        ["az", "keyvault", "secret", "show", "--vault-name", "koreconfigsa",
         "--name", name, "--query", "value", "-o", "tsv"],
        capture_output=True, text=True, shell=True,
    ).stdout.strip()


def main() -> None:
    _pg_cs = kv("FabricDb-ConnectionString")
    pw = re.search(r"Password=([^;]+)", _pg_cs).group(1)
    pg_user = re.search(r"Username=([^;]+)", _pg_cs)
    _lick_raw = kv("UNIVERSAL-LICK-HMAC-KEY")
    if not _lick_raw:
        raise RuntimeError(
            "UNIVERSAL-LICK-HMAC-KEY empty in Key Vault — no hardcoded "
            "LICK fallback permitted (W26)."
        )
    lick_key = _lick_raw.encode()

    conn = _sql_connect(
        host="korenetprog.postgres.database.azure.com", dbname="korenet_crm",
        user=(pg_user.group(1) if pg_user else os.environ["KORENET_PG_USER"]),
        password=pw, sslmode="require", connect_timeout=30,
    )
    cur = conn.cursor()
    cur.execute(
        """SELECT employee_id, full_name, position, department, salary_usd,
                  currency, start_date
           FROM dbo.crm_payroll_employees
           WHERE status = 'ACTIVE' ORDER BY full_name"""
    )
    employees = cur.fetchall()

    cur.execute(
        """SELECT eb.employee_id, s.name, s.category, s.value_type, s.value_usd,
                  s.pct_salary, s.taxable, eb.override_value
           FROM dbo.crm_employee_benefits eb
           JOIN dbo.crm_benefit_schemes s ON s.scheme_code = eb.scheme_code
           WHERE s.status = 'ACTIVE'"""
    )
    benefits = defaultdict(list)
    for emp, nm, cat, vt, val, pct, taxable, override in cur.fetchall():
        benefits[emp].append((nm, cat, vt, val, pct, taxable, override))
    cur.close()
    conn.close()

    os.makedirs(OUT, exist_ok=True)
    today = date.today().strftime("%d %B %Y")
    written = 0

    for (emp, name, pos, dept, salary, ccy, start) in employees:
        rows = sorted(benefits.get(emp, []), key=lambda r: (r[1], r[0]))
        lines = []
        for (nm, cat, vt, val, pct, taxable, override) in rows:
            if override is not None:
                amount = f"{ccy} {money(override)} per month"
            elif vt == "PCT_SALARY" and pct:
                amount = f"{money(pct)}% of salary"
            elif vt == "ANNUAL_LUMP" and val:
                amount = f"{ccy} {money(val)} per annum"
            elif val:
                amount = f"{ccy} {money(val)} per month"
            else:
                amount = "as per scheme rules"
            tax = "taxable" if taxable else "not taxable"
            lines.append(f"    {nm:<36} {amount:<28} ({tax})")
        benefit_block = "\n".join(lines) if lines else "    No benefits currently enrolled."

        doc = BODY.format(
            employer=EMPLOYER, reg=EMPLOYER_REG, tax=EMPLOYER_TAX, addr=EMPLOYER_ADDR,
            name=name or "", position=pos or "(to be confirmed)",
            department=dept or "(to be confirmed)",
            start_date=start.strftime("%d %B %Y") if start else "(to be confirmed)",
            currency=ccy or "ZAR", salary=f"{money(salary):,}",
            benefits=benefit_block, signatory=SIGNATORY, signatory_role=SIGNATORY_ROLE,
        )

        seal = hmac.new(lick_key, doc.encode("utf-8"), hashlib.sha256).hexdigest()
        doc += (
            "\n\n" + "-" * 78 +
            f"\nLICK DOCUMENT INTEGRITY SEAL"
            f"\n  Algorithm  : HMAC-SHA256"
            f"\n  Seal       : {seal}"
            f"\n  Generated  : {today}"
            f"\n  Employee   : {emp}"
            f"\nThis seal verifies the integrity of the document text above. It is not a"
            f"\nsignature and does not evidence agreement by either party.\n"
        )

        safe = re.sub(r"[^A-Za-z0-9]+", "_", name or emp).strip("_")
        with open(os.path.join(OUT, f"{safe}_{emp}_contract.txt"), "w",
                  encoding="utf-8") as fh:
            fh.write(doc)
        written += 1

    print(f"contracts written : {written}  -> {OUT}")
    print(f"employer          : {EMPLOYER} ({EMPLOYER_REG}), tax {EMPLOYER_TAX}")
    print(f"signatory         : {SIGNATORY}, {SIGNATORY_ROLE}")


if __name__ == "__main__":
    main()
