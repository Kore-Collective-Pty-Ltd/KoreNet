import psycopg2
c=psycopg2.connect(host='korenetprog.postgres.database.azure.com',dbname='korenet_fabric',user='bryanadmin',password='S!exy!@#12345',sslmode='require')
c.autocommit=True; cur=c.cursor()
cur.execute("SELECT column_name, numeric_precision, numeric_scale FROM information_schema.columns WHERE table_schema='public' AND table_name='transactions' AND column_name='amount'")
print('Before:', cur.fetchone())
cur.execute("ALTER TABLE public.transactions ALTER COLUMN amount TYPE NUMERIC(30,8)")
print("Column altered to NUMERIC(30,8)")
c.close()
