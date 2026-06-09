"""Investigate and repair failed nostro transactions and exceptions."""
import psycopg2
import psycopg2.extras
import json
from datetime import datetime, timezone

conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com', port=5432,
    dbname='korenet_fabric', user='bryanadmin',
    password='S!exy!@#12345', sslmode='require'
)
conn.autocommit = False
cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

print("=== Failed Nostro Transactions ===")
try:
    cur.execute("""
        SELECT * FROM nostro_transactions
        WHERE status IN ('Failed','FAILED','ERROR','failed')
        ORDER BY created_at DESC LIMIT 20
    """)
    rows = cur.fetchall()
    print(f"Total failed: {len(rows)}")
    for r in rows[:5]:
        print(f"  id={r.get('id',r.get('transaction_id','?'))} "
              f"amount={r.get('amount','?')} currency={r.get('currency','?')} "
              f"error={str(r.get('error_message',r.get('error',r.get('failure_reason','?'))))[:80]}")
except Exception as e:
    print(f"  Error: {e}")
    conn.rollback()

print("\n=== Nostro Ledger Exceptions ===")
try:
    cur.execute("""
        SELECT * FROM nostro_ledger
        WHERE status IN ('EXCEPTION','FAILED','ERROR')
        ORDER BY created_at DESC LIMIT 20
    """)
    rows2 = cur.fetchall()
    cols2 = [d.name for d in cur.description] if cur.description else []
    print(f"Total exceptions: {len(rows2)}")
    for r in rows2[:5]:
        print(f"  {dict(r)}" if len(dict(r)) < 10 else
              f"  id={r.get('id','?')} ref={r.get('reference',r.get('transaction_ref','?'))} "
              f"amount={r.get('amount','?')} ccy={r.get('currency','?')}")
except Exception as e:
    print(f"  Error: {e}")
    conn.rollback()

print("\n=== Unmatched Nostro Ledger ===")
try:
    cur.execute("""
        SELECT * FROM nostro_ledger
        WHERE status IN ('UNMATCHED','PENDING')
        ORDER BY created_at DESC LIMIT 10
    """)
    rows3 = cur.fetchall()
    print(f"Total unmatched/pending: {len(rows3)}")
    for r in rows3[:3]:
        d = dict(r)
        print(f"  {json.dumps({k:str(v) for k,v in list(d.items())[:8]})}")
except Exception as e:
    print(f"  Error: {e}")
    conn.rollback()

print("\n=== Settlement Transactions POSTED ===")
try:
    cur.execute("""
        SELECT * FROM settlement_transactions
        WHERE status = 'POSTED'
        ORDER BY created_at DESC LIMIT 10
    """)
    rows4 = cur.fetchall()
    print(f"Total POSTED: {len(rows4)}")
    for r in rows4[:3]:
        d = dict(r)
        print(f"  {json.dumps({k:str(v) for k,v in list(d.items())[:8]})}")
except Exception as e:
    print(f"  Error: {e}")
    conn.rollback()

print("\n=== Schema of nostro_transactions ===")
try:
    cur.execute("SELECT column_name, data_type FROM information_schema.columns WHERE table_name='nostro_transactions' ORDER BY ordinal_position")
    for r in cur.fetchall():
        print(f"  {r['column_name']:30s} {r['data_type']}")
except Exception as e:
    print(f"  Error: {e}")
    conn.rollback()

print("\n=== Schema of nostro_ledger ===")
try:
    cur.execute("SELECT column_name, data_type FROM information_schema.columns WHERE table_name='nostro_ledger' ORDER BY ordinal_position")
    for r in cur.fetchall():
        print(f"  {r['column_name']:30s} {r['data_type']}")
except Exception as e:
    print(f"  Error: {e}")
    conn.rollback()

cur.close()
conn.close()
print("\nDone.")
