import psycopg2, json
conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com',
    database='korenet_fabric',
    user='bryanadmin',
    password='S!exy!@#12345',
    sslmode='require'
)
cur = conn.cursor()
cur.execute(
    "SELECT column_name, data_type FROM information_schema.columns "
    "WHERE table_name='transaction_legs' ORDER BY ordinal_position"
)
cols = cur.fetchall()
conn.close()
print(json.dumps(cols))
