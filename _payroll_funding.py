
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import os, psycopg2

conn = psycopg2.connect(os.environ["PG_CONN"])
conn.set_session(readonly=True, autocommit=True)
cur = conn.cursor()

def run(title, sql):
    print("=== " + title + " ===")
    try:
        cur.execute(sql)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        if not rows:
            print("  (no rows)")
        for r in rows:
            print("  " + " | ".join(f"{c}={v}" for c, v in zip(cols, r)))
    except Exception as e:
        print("  ERROR: " + str(e).splitlines()[0])
    print()

run("payroll-related tables", """
SELECT table_schema, table_name FROM information_schema.tables
WHERE table_name ILIKE '%payroll%' OR table_name ILIKE '%salar%' OR table_name ILIKE '%employee%'
ORDER BY 1,2
""")

run("any account flagged as a payroll / disbursement funding account", """
SELECT 'linked' AS src, id, account_name, bank_name, account_number, currency,
       role, available_balance, is_reconciled::text
FROM public.linked_bank_accounts
WHERE role ILIKE '%payroll%' OR account_name ILIKE '%payroll%'
UNION ALL
SELECT 'nostro', nostro_account_id, bank_name, bank_name, account_number, currency,
       account_role, current_balance, is_reconciled::text
FROM public.nostro_accounts
WHERE account_role ILIKE '%payroll%' OR account_number ILIKE '%payroll%'
""")

cur.close()
conn.close()
