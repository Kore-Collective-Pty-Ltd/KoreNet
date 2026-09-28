"""Export CRM employee roster + 25 key grant institutions to a single JSON."""
import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, ".")
import psycopg2
from psycopg2.extras import RealDictCursor
from korenet_infrastructure.sovereign.emergency_payroll_crm import (
    crm_payroll_row_to_roster_line,
)

REPO = Path(__file__).resolve().parent
OUT = REPO / "artifacts" / "crm_roster_and_grant_institutions.json"

conn_str = (REPO / "crm_conn.tmp").read_text(encoding="utf-8").strip()

conn = psycopg2.connect(conn_str)
try:
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute(
        "SELECT * FROM crm_payroll_employees ORDER BY employee_id"
    )
    rows = [dict(r) for r in cur.fetchall()]
finally:
    conn.close()

roster = [crm_payroll_row_to_roster_line(r) for r in rows]
active = [r for r in rows if str(r.get("status") or "").upper() == "ACTIVE"]

spec = importlib.util.spec_from_file_location(
    "global_nations_registry",
    REPO / "korenet_infrastructure" / "sovereign" / "global_nations_registry.py",
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
institutions = mod.KEY_INSTITUTIONS

payload = {
    "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    "sources": {
        "roster": "postgres:korenet_crm.crm_payroll_employees",
        "institutions": "korenet_infrastructure/sovereign/global_nations_registry.py::KEY_INSTITUTIONS",
    },
    "crm_employee_roster": {
        "total_in_crm": len(rows),
        "active_count": len(active),
        "employees": roster,
    },
    "grant_institutions": {
        "count": len(institutions),
        "institutions": institutions,
    },
}

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
print("employees:", len(rows), "active:", len(active))
print("institutions:", len(institutions))
print("wrote:", OUT)
