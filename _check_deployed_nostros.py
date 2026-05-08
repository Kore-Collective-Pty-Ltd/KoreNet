import psycopg2
conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com', port=5432,
    dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require'
)
cur = conn.cursor()

# Count existing KORE-ENT accounts from previous deploy
cur.execute("SELECT COUNT(*) FROM nostro_accounts WHERE nostro_account_id LIKE 'KORE-ENT-%'")
print(f'Existing KORE-ENT accounts: {cur.fetchone()[0]}')

# Show all accounts from nostro-deploy runs
cur.execute("""SELECT nostro_account_id, vault_id, currency, account_number, created_at
               FROM nostro_accounts
               WHERE created_by = 'system'
               ORDER BY created_at DESC
               LIMIT 30""")
rows = cur.fetchall()
print(f'\nMost recent system-created nostro accounts ({len(rows)}):')
for r in rows:
    print(f'  {r[0][:40]} | vault={r[1][:45]} | {r[2]} | {r[3]}')

conn.close()
