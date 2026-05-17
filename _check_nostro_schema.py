import psycopg2
conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com', port=5432,
    dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require'
)
cur = conn.cursor()
# Check columns
cur.execute('SELECT column_name FROM information_schema.columns WHERE table_name=\'nostro_accounts\' ORDER BY ordinal_position')
cols = [r[0] for r in cur.fetchall()]
print('nostro_accounts columns:', cols)

# Sample some USD accounts with their vault info
cur.execute('SELECT * FROM nostro_accounts WHERE currency=\'USD\' LIMIT 5')
rows = cur.fetchall()
print(f'\nSample USD nostro accounts:')
for row in rows:
    print(dict(zip(cols, row)))

conn.close()
