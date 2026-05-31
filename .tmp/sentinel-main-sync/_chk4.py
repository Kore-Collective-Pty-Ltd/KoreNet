import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
cur = conn.cursor()
# Check system_clearance_certificates
cur.execute("SELECT column_name, data_type FROM information_schema.columns WHERE table_name='system_clearance_certificates' ORDER BY ordinal_position")
rows = cur.fetchall()
print('system_clearance_certificates:')
for r in rows: print(f'  {r[0]} ({r[1]})')
print()
# Check system_invalidation_records
cur.execute("SELECT column_name, data_type FROM information_schema.columns WHERE table_name='system_invalidation_records' ORDER BY ordinal_position")
rows2 = cur.fetchall()
print('system_invalidation_records:')
for r in rows2: print(f'  {r[0]} ({r[1]})')
conn.close()
