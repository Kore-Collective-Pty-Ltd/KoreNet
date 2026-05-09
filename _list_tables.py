import psycopg2

conn = psycopg2.connect(
    host="korenetprog.postgres.database.azure.com",
    port=5432,
    dbname="korenet_fabric",
    user="bryanadmin",
    password="S!exy!@#12345",
    sslmode="require"
)
cur = conn.cursor()
cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
for r in cur.fetchall():
    print(r[0])
cur.close()
conn.close()
