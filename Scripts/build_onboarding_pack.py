"""Generate welcome letters and the M365 account gap list from the CRM roster.

Read-only against CRM; writes letters + a provisioning CSV. Sends nothing.
"""
import csv
import os
import re
import subprocess
from datetime import date

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

OUT = os.path.join("artifacts", "onboarding")
LETTERS = os.path.join(OUT, "welcome_letters")

TEMPLATE = """\
{today}

{full_name}
{email}

Dear {first_name}

WELCOME TO {company}

We are delighted to confirm your appointment as {position} in the {department}
department, effective {start_date}.

YOUR DETAILS
  Employee number   : {employee_id}
  Position          : {position}
  Department        : {department}
  Start date        : {start_date}
  Work email        : {email}

YOUR ONLINE ACCOUNT
Your Microsoft 365 account gives you access to email, Teams, and the staff portal.
  Username          : {username}
  Sign-in           : https://portal.office.com
  Status            : {m365_status}

You will receive your temporary password separately. Please change it on first
sign-in and enable multi-factor authentication when prompted.

YOUR SALARY
Your salary is paid monthly by electronic transfer to the account we hold on
record for you:
  Bank              : {bank_name}
  Account ending    : {acct_tail}

If these details are incorrect, please notify payroll before the next pay run.

Your payslips will be available through the staff portal each month, and your
tax certificate (IRP5) will be issued annually for your SARS return.

We are very pleased to have you with us.

Yours sincerely

{company}
Human Resources
"""

COMPANY = "The 4one7 Movement"


def main() -> None:
    cs = subprocess.run(
        ["az", "keyvault", "secret", "show", "--vault-name", "koreconfigsa",
         "--name", "FabricDb-ConnectionString", "--query", "value", "-o", "tsv"],
        capture_output=True, text=True, shell=True,
    ).stdout
    pw = re.search(r"Password=([^;]+)", cs).group(1)
    pg_user = re.search(r"Username=([^;]+)", cs)

    conn = _sql_connect(
        host="korenetprog.postgres.database.azure.com", dbname="korenet_crm",
        user=(pg_user.group(1) if pg_user else os.environ["KORENET_PG_USER"]), password=pw, sslmode="require", connect_timeout=30,
    )
    cur = conn.cursor()
    cur.execute(
        """SELECT e.employee_id, e.full_name, e.position, e.department, e.email,
                  e.username, e.start_date, e.bank_name, e.account_number,
                  e.m365_object_id, e.welcome_sent_at,
                  (SELECT u.m365_user_id FROM dbo.crm_m365_users u
                    WHERE lower(u.email) = lower(e.email)
                      AND u.m365_user_id NOT LIKE 'local-%' LIMIT 1)
           FROM dbo.crm_payroll_employees e
           WHERE e.status = 'ACTIVE'
           ORDER BY e.full_name"""
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()

    os.makedirs(LETTERS, exist_ok=True)
    today = date.today().strftime("%d %B %Y")
    needs_m365 = []
    written = 0

    for (emp, name, pos, dept, email, uname, start, bank, acct, m365id, sent, m365row) in rows:
        has_account = bool(m365id) or bool(m365row)
        if not has_account:
            needs_m365.append([emp, name, email, uname or "", pos or "", dept or ""])

        letter = TEMPLATE.format(
            today=today,
            company=COMPANY,
            full_name=name or "",
            first_name=(name or "").split(" ")[0],
            email=email or "(to be issued)",
            employee_id=emp or "",
            position=pos or "",
            department=dept or "",
            start_date=start.strftime("%d %B %Y") if start else "(to be confirmed)",
            username=uname or email or "(to be issued)",
            m365_status="Active" if has_account else "Being provisioned",
            bank_name=bank or "(on record)",
            acct_tail=("****" + acct[-4:]) if acct and len(acct) >= 4 else "(on record)",
        )
        safe = re.sub(r"[^A-Za-z0-9]+", "_", name or emp).strip("_")
        with open(os.path.join(LETTERS, f"{safe}_{emp}.txt"), "w", encoding="utf-8") as fh:
            fh.write(letter)
        written += 1

    gap = os.path.join(OUT, "M365_provisioning_required.csv")
    with open(gap, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["EmployeeId", "FullName", "Email", "Username", "Position", "Department"])
        w.writerows(needs_m365)

    print(f"welcome letters written : {written}  -> {LETTERS}")
    print(f"M365 provisioning needed: {len(needs_m365)}  -> {gap}")
    print(f"already have M365       : {written - len(needs_m365)}")


if __name__ == "__main__":
    main()
