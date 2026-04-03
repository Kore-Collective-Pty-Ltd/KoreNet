import psycopg2

conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com',
    port=5432,
    dbname='korenet_fabric',
    user='bryanadmin',
    password='S!exy!@#12345',
    sslmode='require'
)
cur = conn.cursor()
cur.execute("""
    SELECT table_name 
    FROM information_schema.tables 
    WHERE table_schema='public' 
    AND table_name IN ('bic_directory','vault_balances','liquidity_pools','reserve_pools','vault_reserve_backing') 
    ORDER BY table_name
""")
rows = cur.fetchall()
found = [r[0] for r in rows]
missing = [t for t in ['bic_directory','vault_balances','liquidity_pools','reserve_pools','vault_reserve_backing'] if t not in found]
print('Found:', found)
print('Missing:', missing)
conn.close()
