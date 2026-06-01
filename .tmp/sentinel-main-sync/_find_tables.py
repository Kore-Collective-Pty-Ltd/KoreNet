import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
cur = conn.cursor()

# Check all schemas
cur.execute("SELECT DISTINCT table_schema FROM information_schema.tables WHERE table_type='BASE TABLE' OR table_type='VIEW' ORDER BY 1")
schemas = [r[0] for r in cur.fetchall()]
print('Schemas:', schemas)

# Check ALL tables/views that DO have settlement_status
cur.execute("SELECT table_schema, table_name FROM information_schema.columns WHERE column_name='settlement_status' ORDER BY 1,2")
print('Tables/views WITH settlement_status:')
for r in cur.fetchall(): print(f'  {r[0]}.{r[1]}')

# Check all tables that look like payment/transaction tables but DON'T have settlement_status
cur.execute("""
SELECT t.table_schema, t.table_name 
FROM information_schema.tables t
WHERE (t.table_name ILIKE '%payment%' OR t.table_name ILIKE '%transaction%' OR t.table_name ILIKE '%ledger%' OR t.table_name ILIKE '%settlement%')
AND NOT EXISTS (
    SELECT 1 FROM information_schema.columns c 
    WHERE c.table_schema=t.table_schema AND c.table_name=t.table_name AND c.column_name='settlement_status'
)
ORDER BY 1,2
""")
print('Payment/transaction tables WITHOUT settlement_status:')
for r in cur.fetchall(): print(f'  {r[0]}.{r[1]}')
conn.close()
