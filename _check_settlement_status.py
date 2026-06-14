import psycopg2

conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com', port=5432,
    dbname='korenet_fabric', user='bryanadmin',
    password='S!exy!@#12345', sslmode='require'
)
cur = conn.cursor()

# Payment/settlement tables
cur.execute("""
    SELECT tablename FROM pg_tables
    WHERE schemaname='public'
    AND (tablename LIKE '%payment%' OR tablename LIKE '%settle%'
         OR tablename LIKE '%transaction%' OR tablename LIKE '%recon%'
         OR tablename LIKE '%ledger%' OR tablename LIKE '%nostro%')
    ORDER BY tablename
""")
tables = [r[0] for r in cur.fetchall()]

print(f"=== Settlement/Payment Table Status ({len(tables)} tables) ===")
for t in tables:
    try:
        cur.execute(f"SELECT COUNT(*) FROM {t}")
        cnt = cur.fetchone()[0]
    except Exception:
        conn.rollback()
        continue
    if cnt == 0:
        continue
    try:
        cur.execute(f"SELECT status, COUNT(*) FROM {t} GROUP BY status ORDER BY COUNT(*) DESC LIMIT 6")
        statuses = dict(cur.fetchall())
        print(f"  {t:50s} total={cnt:5d}  {statuses}")
    except Exception:
        conn.rollback()
        print(f"  {t:50s} [error]")

# Specific nostro check
print("\n=== Nostro Payment Authorizations ===")
cur.execute("""
    SELECT status, currency, COUNT(*), SUM(amount)
    FROM nostro_payment_authorizations
    GROUP BY status, currency
    ORDER BY status, currency
""")
for row in cur.fetchall():
    print(f"  {row[0]} {row[1]}: count={row[2]} amount={row[3]:,.2f}" if row[3] else f"  {row[0]} {row[1]}: count={row[2]}")

# Ledger entries
print("\n=== Ledger sync state ===")
cur.execute("SELECT sync_status, COUNT(*) FROM ledger_sync_status GROUP BY sync_status ORDER BY COUNT(*) DESC")
for row in cur.fetchall():
    print(f"  {row[0]}: {row[1]}")

cur.close()
conn.close()
print("\nDone.")
