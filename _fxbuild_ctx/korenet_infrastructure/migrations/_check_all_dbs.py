import psycopg2, json
for db, pw in [('postgres', 'KoreNet!Secure2026'), ('korenet_fabric', 'S!exy!@#12345'), ('korenet_ledger_finality', 'S!exy!@#12345')]:
    try:
        conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', database=db, user='bryanadmin', password=pw, sslmode='require')
        cur = conn.cursor()
        cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name='transaction_legs' ORDER BY ordinal_position")
        cols = [r[0] for r in cur.fetchall()]
        conn.close()
        print(db + ': ' + json.dumps(cols))
    except Exception as e:
        print(db + ' ERROR: ' + str(e))
