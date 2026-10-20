# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import psycopg2
conn = psycopg2.connect(host="korenetprog.postgres.database.azure.com", database="korenet_fabric", user="bryanadmin", password="S!exy1!@#12345", sslmode="require")
cur = conn.cursor()
for tbl in ["uetr_sync_ledger","uv_sync_ledger","rail_sync_ledger","ledger_sync_status"]:
    cur.execute(f"SELECT COUNT(*) FROM {tbl}")
    print(f"{tbl}: {cur.fetchone()[0]}")
cur.close()
conn.close()
