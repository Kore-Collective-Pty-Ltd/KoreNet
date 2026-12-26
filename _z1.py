import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: korenet_fabric.public.settlement_transactions -> [fabric].[settlement_transactions].
# Connection from KORENET_SQL_CONNECTION_STRING (no cluster secret read).
D = "(uetr IS NULL OR LTRIM(RTRIM(uetr))='') AND (bank_name IS NULL OR LTRIM(RTRIM(bank_name))='')"
with connect(timeout=30) as c, c.cursor() as cur:
    print("=== the 29 ZAR TT rows ===")
    cur.execute(
        f"""SELECT payment_id, amount, COALESCE(account_number,'-'), COALESCE(branch_code,'-'),
                           COALESCE(vault_id,'-'), CAST(created_at AS DATE), COALESCE(description,'-')
                    FROM [fabric].[settlement_transactions]
                    WHERE {D} AND payment_id LIKE 'TT-%' AND currency='ZAR'
                    ORDER BY amount DESC"""
    )
    rows = cur.fetchall()
    for r in rows:
        print(
            f"   {r[1]:>16,}  acct={r[2][:14]:14} br={r[3][:8]:8} vault={r[4][:20]:20} {r[5]}  {r[6][:46]}"
        )
    print(f"   total {len(rows)} rows")
    print()
    print("=== metadata sample (does it name a beneficiary?) ===")
    cur.execute(
        f"SELECT TOP (2) metadata FROM [fabric].[settlement_transactions] WHERE {D} AND payment_id LIKE 'TT-%' AND currency='ZAR' AND metadata IS NOT NULL ORDER BY amount DESC"
    )
    for r in cur.fetchall():
        print("   " + str(r[0])[:600])
        print()
