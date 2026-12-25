import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL (crm schema): one database carries every schema, so no per-db URL rewrite
# is needed. KORENET_CRM_SQL_CONNECTION_STRING else the shared _sql_env resolution.
raw = os.environ.get("KORENET_CRM_SQL_CONNECTION_STRING", "").strip()


def main():
    try:
        c = connect(raw or None, timeout=12)
    except RuntimeError as e:
        print("no CRM connection string env found:", str(e)[:160])
        return
    except Exception as e:
        print("err:", str(e)[:160])
        return
    try:
        db = c.fetchval("SELECT DB_NAME()")
        print("connected db:", db)
        for t in ("crm_cases", "crm_case_events", "crm_contacts"):
            reg = c.fetchval("SELECT OBJECT_ID($1, 'U')", "crm." + t)
            print(t, "->", "EXISTS" if reg else "MISSING")
        try:
            print("crm_cases rows:", c.fetchval("SELECT COUNT(*) FROM crm.crm_cases"))
        except Exception as e:
            print("count err:", str(e)[:80])
    except Exception as e:
        print("err:", str(e)[:160])
    finally:
        c.close()


main()
