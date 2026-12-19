<<<<<<< origin/main
import json, os, sys
from pathlib import Path
sys.path.insert(0, ".")
import psycopg2
from psycopg2.extras import RealDictCursor
from korenet_infrastructure.sovereign.emergency_payroll_crm import crm_payroll_row_to_roster_line
cs = os.environ.get("KORENET_CRM_PG_CONNECTION_STRING") or os.environ.get("CRM_DATABASE_URL")
conn = psycopg2.connect(cs)
cur = conn.cursor(cursor_factory=RealDictCursor)
cur.execute("SELECT * FROM crm_payroll_employees WHERE status = %s ORDER BY employee_id", ("ACTIVE",))
rows = cur.fetchall()
mapped = [crm_payroll_row_to_roster_line(dict(r)) for r in rows]
roster = {
    "employees": mapped,
    "all_employees": mapped,
    "meta": {"source": "postgresql", "status_filter": "ACTIVE", "total_in_crm": len(mapped)},
}
out = Path("artifacts/emergency_payroll/roster-crm-active-full.json")
out.write_text(json.dumps(roster, indent=2, default=str), encoding="utf-8")
print("OK", len(mapped))
conn.close()
=======
import json, os, sys
from pathlib import Path
sys.path.insert(0, ".")
import psycopg2
from psycopg2.extras import RealDictCursor
from korenet_infrastructure.sovereign.emergency_payroll_crm import crm_payroll_row_to_roster_line
cs = os.environ.get("KORENET_CRM_PG_CONNECTION_STRING") or os.environ.get("CRM_DATABASE_URL")
conn = psycopg2.connect(cs)
cur = conn.cursor(cursor_factory=RealDictCursor)
cur.execute("SELECT * FROM crm_payroll_employees WHERE status = %s ORDER BY employee_id", ("ACTIVE",))
rows = cur.fetchall()
mapped = [crm_payroll_row_to_roster_line(dict(r)) for r in rows]
roster = {
    "employees": mapped,
    "all_employees": mapped,
    "meta": {"source": "postgresql", "status_filter": "ACTIVE", "total_in_crm": len(mapped)},
}
out = Path("artifacts/emergency_payroll/roster-crm-active-full.json")
out.write_text(json.dumps(roster, indent=2, default=str), encoding="utf-8")
print("OK", len(mapped))
conn.close()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
