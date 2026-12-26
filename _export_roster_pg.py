import json
import os
import sys
from pathlib import Path

sys.path.insert(0, ".")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "Scripts"))
from _sql_env import connect  # noqa: E402

from korenet_infrastructure.sovereign.emergency_payroll_crm import (
    crm_payroll_row_to_roster_line,
)

# Azure SQL (crm schema); KORENET_CRM_SQL_CONNECTION_STRING else KORENET_SQL_CONNECTION_STRING.
conn = connect(os.environ.get("KORENET_CRM_SQL_CONNECTION_STRING") or None, timeout=30)
cur = conn.dict_cursor()
cur.execute(
    "SELECT * FROM crm.crm_payroll_employees WHERE status = %s ORDER BY employee_id",
    ("ACTIVE",),
)
rows = cur.fetchall()
mapped = [crm_payroll_row_to_roster_line(dict(r)) for r in rows]
roster = {
    "employees": mapped,
    "all_employees": mapped,
    "meta": {
        "source": "azure-sql",
        "status_filter": "ACTIVE",
        "total_in_crm": len(mapped),
    },
}
out = Path("artifacts/emergency_payroll/roster-crm-active-full.json")
out.write_text(json.dumps(roster, indent=2, default=str), encoding="utf-8")
print("OK", len(mapped))
conn.close()
