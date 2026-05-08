import psycopg2
conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com', port=5432,
    dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require'
)
cur = conn.cursor()
cur.execute('SELECT "Id" FROM "Vaults" WHERE "Id" LIKE \'%SOVEREIGN%\' OR "Id" LIKE \'%PERPETUAL%\' ORDER BY "Id"')
rows = cur.fetchall()
print(f'Sovereign/Perpetual vaults ({len(rows)}):')
for r in rows:
    print(' ', r[0])
conn.close()
