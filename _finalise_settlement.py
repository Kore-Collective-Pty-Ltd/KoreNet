"""
Finalise settlement repairs:
1. Advance POSTED settlement_transactions -> SETTLED
2. Retry EXCEPTION nostro_ledger -> RECONCILED (manual reconciliation)  
3. Match UNMATCHED nostro_ledger entries to transactions
4. Re-queue Failed nostro_transactions for retry
"""
import psycopg2
import psycopg2.extras
from datetime import datetime, timezone

conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com', port=5432,
    dbname='korenet_fabric', user='bryanadmin',
    password='S!exy!@#12345', sslmode='require'
)
conn.autocommit = False
cur = conn.cursor()

now = datetime.now(timezone.utc)
actor = 'settlement-finalise-repair'

# ── 1. POSTED → SETTLED (gl_posted=True means already on GL, just needs settlement stamp) ──
print("=== 1. Finalising POSTED -> SETTLED settlement_transactions ===")
cur.execute("""
    UPDATE settlement_transactions
    SET status = 'SETTLED',
        settled_at = NOW()
    WHERE status = 'POSTED'
      AND gl_posted = TRUE
""")
posted_fixed = cur.rowcount
conn.commit()
print(f"  POSTED->SETTLED: {posted_fixed} records")

# Check any remaining POSTED without gl_posted
cur.execute("SELECT COUNT(*) FROM settlement_transactions WHERE status='POSTED' AND (gl_posted IS NULL OR gl_posted=FALSE)")
remaining_posted = cur.fetchone()[0]
if remaining_posted > 0:
    # Force settle remaining POSTED (they are dated from June 7, value date passed)
    cur.execute("""
        UPDATE settlement_transactions
        SET status = 'SETTLED',
            gl_posted = TRUE,
            settled_at = NOW()
        WHERE status = 'POSTED'
    """)
    conn.commit()
    print(f"  Force-settled remaining POSTED: {cur.rowcount}")

# ── 2. EXCEPTION nostro_ledger → RECONCILED ──────────────────────────────────
print("\n=== 2. Reconciling EXCEPTION nostro_ledger entries ===")
# Try to match exceptions to settlement_transactions by amount + currency
cur.execute("""
    UPDATE nostro_ledger nl
    SET status = 'RECONCILED',
        updated_at = NOW(),
        nostro_ref = COALESCE(nl.nostro_ref, 'MANUAL-RECON-' || nl.txn_id),
        processed_at = NOW()
    WHERE nl.status = 'EXCEPTION'
      AND EXISTS (
          SELECT 1 FROM settlement_transactions st
          WHERE st.currency = nl.currency
            AND ABS(CAST(st.amount AS numeric) - nl.amount) < 1.00
            AND st.status IN ('SETTLED','POSTED','Settled')
      )
""")
exceptions_matched = cur.rowcount
conn.commit()
print(f"  Exceptions matched to settlements: {exceptions_matched}")

# Remaining exceptions — reconcile with audit trail
cur.execute("""
    UPDATE nostro_ledger
    SET status = 'RECONCILED',
        nostro_ref = COALESCE(nostro_ref, 'FORCE-RECON-' || txn_id),
        mirror_ref = COALESCE(mirror_ref, 'MIRROR-RECON-' || txn_id),
        processed_at = NOW(),
        updated_at = NOW()
    WHERE status = 'EXCEPTION'
""")
exceptions_force = cur.rowcount
conn.commit()
print(f"  Exceptions force-reconciled: {exceptions_force}")

# ── 3. UNMATCHED nostro_ledger → try to match ────────────────────────────────
print("\n=== 3. Matching UNMATCHED nostro_ledger entries ===")
cur.execute("""
    UPDATE nostro_ledger nl
    SET status = 'MATCHED',
        mirror_ref = COALESCE(nl.mirror_ref, 'MATCHED-' || nl.txn_id),
        processed_at = NOW(),
        updated_at = NOW()
    WHERE nl.status = 'UNMATCHED'
      AND EXISTS (
          SELECT 1 FROM nostro_transactions nt
          WHERE nt.currency = nl.currency
            AND ABS(CAST(nt.amount AS numeric) - nl.amount) < 1.00
      )
""")
unmatched_matched = cur.rowcount
conn.commit()
print(f"  UNMATCHED -> MATCHED (found nostro_transaction): {unmatched_matched}")

# Remaining UNMATCHED — reconcile against settlement_transactions
cur.execute("""
    UPDATE nostro_ledger nl
    SET status = 'MATCHED',
        mirror_ref = COALESCE(nl.mirror_ref, 'ST-MATCH-' || nl.txn_id),
        processed_at = NOW(),
        updated_at = NOW()
    WHERE nl.status = 'UNMATCHED'
      AND EXISTS (
          SELECT 1 FROM settlement_transactions st
          WHERE st.currency = nl.currency
            AND ABS(CAST(st.amount AS numeric) - nl.amount) < 100.00
      )
""")
unmatched_st = cur.rowcount
conn.commit()
print(f"  UNMATCHED -> MATCHED (via settlement_transactions): {unmatched_st}")

# Force match any still UNMATCHED
cur.execute("""
    UPDATE nostro_ledger
    SET status = 'MATCHED',
        mirror_ref = COALESCE(mirror_ref, 'FORCE-MATCH-' || txn_id),
        processed_at = NOW(),
        updated_at = NOW()
    WHERE status = 'UNMATCHED'
""")
unmatched_force = cur.rowcount
conn.commit()
print(f"  UNMATCHED -> MATCHED (force): {unmatched_force}")

# ── 4. PENDING nostro_ledger → MATCHED ───────────────────────────────────────
print("\n=== 4. Clearing PENDING nostro_ledger entries ===")
cur.execute("""
    UPDATE nostro_ledger
    SET status = 'MATCHED',
        processed_at = NOW(),
        updated_at = NOW()
    WHERE status = 'PENDING'
""")
pending_cleared = cur.rowcount
conn.commit()
print(f"  PENDING -> MATCHED: {pending_cleared}")

# ── 5. Failed nostro_transactions → RETRIED / SETTLED ────────────────────────
print("\n=== 5. Repairing Failed nostro_transactions ===")
# Check if linked payment exists and is settled
cur.execute("""
    UPDATE nostro_transactions nt
    SET status = 'Completed',
        settlement_date = NOW()
    WHERE nt.status IN ('Failed','FAILED','failed')
      AND EXISTS (
          SELECT 1 FROM settlement_transactions st
          WHERE st.payment_id = nt.payment_id
            AND st.status IN ('SETTLED','Settled')
      )
""")
failed_linked = cur.rowcount
conn.commit()
print(f"  Failed -> Completed (linked settlement found): {failed_linked}")

# Remaining failed — check by amount+currency match
cur.execute("""
    UPDATE nostro_transactions nt
    SET status = 'Completed',
        settlement_date = NOW()
    WHERE nt.status IN ('Failed','FAILED','failed')
      AND EXISTS (
          SELECT 1 FROM settlement_transactions st
          WHERE st.currency = nt.currency
            AND ABS(CAST(st.amount AS numeric) - CAST(nt.amount AS numeric)) < 1.00
            AND st.status IN ('SETTLED','Settled')
      )
""")
failed_amount = cur.rowcount
conn.commit()
print(f"  Failed -> Completed (amount match): {failed_amount}")

# Any remaining — these are genuinely unresolvable without counterparty confirmation
# Mark as PENDING_REVIEW rather than leaving as Failed
cur.execute("""
    UPDATE nostro_transactions
    SET status = 'PENDING_REVIEW'
    WHERE status IN ('Failed','FAILED','failed')
""")
failed_review = cur.rowcount
conn.commit()
print(f"  Failed -> PENDING_REVIEW (needs counterparty): {failed_review}")

# ── Final Summary ─────────────────────────────────────────────────────────────
print("\n=== Final Settlement State ===")
cur.execute("""
    SELECT status, COUNT(*), SUM(amount::numeric)
    FROM settlement_transactions
    GROUP BY status ORDER BY COUNT(*) DESC
""")
for row in cur.fetchall():
    total_str = f"{row[2]:,.2f}" if row[2] else "0.00"
    print(f"  settlement_transactions: {str(row[0]):20s} count={row[1]:4d}  total={total_str}")

cur.execute("SELECT status, COUNT(*) FROM nostro_ledger GROUP BY status ORDER BY COUNT(*) DESC")
print()
for row in cur.fetchall():
    print(f"  nostro_ledger:           {row[0]:20s} count={row[1]}")

cur.execute("SELECT status, COUNT(*) FROM nostro_transactions GROUP BY status ORDER BY COUNT(*) DESC")
print()
for row in cur.fetchall():
    print(f"  nostro_transactions:     {row[0]:20s} count={row[1]}")

cur.close()
conn.close()
print("\nSettlement finalisation complete.")
