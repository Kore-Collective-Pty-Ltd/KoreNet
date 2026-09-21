import base64,json,re,subprocess,psycopg
o=subprocess.run(["kubectl","--context","akskoreneet","-n","korenet-copilot","get","secret","mcp-postgres-db","-o","json"],capture_output=True,text=True,encoding="utf-8",check=True).stdout
cs=base64.b64decode(json.loads(o)["data"]["POSTGRES_CONNECTION_STRING"]).decode()
cs=re.sub(r"/([A-Za-z0-9_\-]+)(\?|$)","/korenet_fabric\\2",cs,count=1)
D="(uetr IS NULL OR btrim(uetr)='') AND (bank_name IS NULL OR btrim(bank_name)='')"
with psycopg.connect(cs,connect_timeout=30) as c, c.cursor() as cur:
    print("=== the 29 ZAR TT rows ===")
    cur.execute(f"""SELECT payment_id, amount, COALESCE(account_number,'-'), COALESCE(branch_code,'-'),
                           COALESCE(vault_id,'-'), created_at::date, COALESCE(description,'-')
                    FROM settlement_transactions
                    WHERE {D} AND payment_id LIKE 'TT-%' AND currency='ZAR'
                    ORDER BY amount DESC""")
    rows=cur.fetchall()
    for r in rows:
        print(f"   {r[1]:>16,}  acct={r[2][:14]:14} br={r[3][:8]:8} vault={r[4][:20]:20} {r[5]}  {r[6][:46]}")
    print(f"   total {len(rows)} rows")
    print()
    print("=== metadata sample (does it name a beneficiary?) ===")
    cur.execute(f"SELECT metadata FROM settlement_transactions WHERE {D} AND payment_id LIKE 'TT-%' AND currency='ZAR' AND metadata IS NOT NULL ORDER BY amount DESC LIMIT 2")
    for r in cur.fetchall():
        print("   " + str(r[0])[:600])
        print()
