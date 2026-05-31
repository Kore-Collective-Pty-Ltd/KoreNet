import psycopg2

conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com',
    dbname='korenet_fabric',
    user='bryanadmin',
    password='S!exy!@#12345',
    sslmode='require'
)
cur = conn.cursor()

# Check public.ledger_entries columns
cur.execute("""
    SELECT column_name, data_type 
    FROM information_schema.columns 
    WHERE table_schema='public' AND table_name='ledger_entries' 
    ORDER BY ordinal_position
""")
rows = cur.fetchall()
print('Table: public.ledger_entries')
if rows:
    for r in rows:
        print(f'  {r[0]:35s} {r[1]}')
else:
    print('  TABLE DOES NOT EXIST')

# Check audit_entries columns
cur.execute("""
    SELECT column_name, data_type 
    FROM information_schema.columns 
    WHERE table_name='audit_entries' 
    ORDER BY table_schema, ordinal_position
""")
rows = cur.fetchall()
print('\nTable: audit_entries')
if rows:
    for r in rows:
        print(f'  {r[0]:35s} {r[1]}')
else:
    print('  TABLE DOES NOT EXIST')

conn.close()
