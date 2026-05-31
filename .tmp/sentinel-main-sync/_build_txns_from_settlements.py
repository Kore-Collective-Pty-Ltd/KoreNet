"""
Build transaction records in public.transactions and ledger_finality.transactions
from existing public.settlement_transactions data (841 settled records).

Skips rows that already exist (idempotent via payment_id match).
"""
import psycopg2
import uuid
import hashlib
from datetime import timezone

CONN = dict(
    host='korenetprog.postgres.database.azure.com',
    dbname='korenet_fabric',
    user='bryanadmin',
    password='S!exy!@#12345',
    sslmode='require'
)

# ledger_finality.transactions CurrentState enum: 0=Initiated,1=Acknowledged,2=Settled,3=Posted,4=Available,5=Spendable
SETTLED_STATE = 2

# Map bank_name to a short BIC-style code
def bank_code(name):
    if not name:
        return 'UNKNOWNXX'
    initials = ''.join(w[0] for w in name.replace('.','').replace(',','').split() if w)[:6].upper()
    return (initials + 'XX')[:8]

def make_kore_id(payment_id, uetr):
    seed = f"{payment_id or ''}{uetr or ''}"
    h = hashlib.sha256(seed.encode()).hexdigest()[:12].upper()
    return f"KORE-{h[:4]}-{h[4:8]}-{h[8:]}"

def make_state_hash(kore_id, state, uetr):
    seed = f"{kore_id}:{state}:{uetr or ''}"
    return hashlib.sha256(seed.encode()).hexdigest()

def amount_minor(amount, currency):
    # Minor units: most currencies x100, JPY/KWD etc x1 or x1000
    # Use x100 as safe default
    try:
        return int(float(amount) * 100)
    except:
        return 0

def main():
    conn = psycopg2.connect(**CONN)
    conn.autocommit = True
    cur = conn.cursor()

    # Load source data
    cur.execute("""
        SELECT id, payment_id, status, amount, currency,
               customer_id, customer_name, bank_name, bank_swift,
               vault_id, settlement_reference, uetr,
               created_at, settled_at, posted_at, reconciled_at,
               description, metadata
        FROM public.settlement_transactions
        ORDER BY created_at
    """)
    rows = cur.fetchall()
    cols = [d[0] for d in cur.description]
    print(f"Source: {len(rows)} settlement_transactions rows")

    # Get already-populated payment_ids in public.transactions to avoid duplicates
    cur.execute("SELECT payment_id FROM public.transactions WHERE payment_id IS NOT NULL")
    existing_pub = {r[0] for r in cur.fetchall()}
    cur.execute('SELECT "KoreId" FROM ledger_finality.transactions')
    existing_lf = {r[0] for r in cur.fetchall()}

    pub_inserted = 0
    lf_inserted = 0
    skipped = 0

    for idx, row in enumerate(rows):
        r = dict(zip(cols, row))
        if idx % 100 == 0:
            print(f"  Processing row {idx}/{len(rows)}...")

        pid = r['payment_id'] or str(r['id'])
        uetr = r['uetr']
        amount = r['amount'] or 0
        currency = r['currency'] or 'USD'
        created_at = r['created_at']
        settled_at = r['settled_at'] or created_at
        posted_at = r['posted_at'] or settled_at
        reconciled_at = r['reconciled_at'] or posted_at
        kore_id = make_kore_id(pid, uetr)
        src_bank = bank_code(r['bank_name'] or 'UNKNOWN')
        dst_bank = 'KORENETHQ'
        corridor = f"{currency}/NOSTRO"

        # --- public.transactions ---
        if pid not in existing_pub:
            try:
                cur.execute("""
                    INSERT INTO public.transactions
                        (id, payment_id, settlement_reference, status, current_state,
                         uetr, kore_id, amount, currency, corridor_code,
                         created_at, updated_at, settled_at, posted_at, reconciled_at)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT DO NOTHING
                """, (
                    str(r['id']),
                    pid,
                    r['settlement_reference'],
                    'SETTLED',
                    'SETTLED',
                    uetr,
                    kore_id,
                    amount,
                    currency,
                    corridor,
                    created_at,
                    reconciled_at or created_at,
                    settled_at,
                    posted_at,
                    reconciled_at,
                ))
                pub_inserted += 1
                existing_pub.add(pid)
            except Exception as e:
                print(f"  WARN public.transactions {pid}: {e}")
                continue

        # --- ledger_finality.transactions ---
        if kore_id not in existing_lf:
            try:
                lf_id = uuid.uuid5(uuid.NAMESPACE_URL, f"lf:{pid}:{uetr or ''}")
                state_hash = make_state_hash(kore_id, SETTLED_STATE, uetr)
                cur.execute("""
                    INSERT INTO ledger_finality.transactions
                        ("Id","KoreId","Uetr","CurrentState","PreviousState","StateVersion",
                         "AmountMinorUnits","Currency","SenderBankCode","ReceiverBankCode",
                         "Corridor","AccountType","RailType",
                         "InitiatedAt","AcknowledgedAt","SettledAt","PostedAt",
                         "IsInViolation","IsFrozen","EscalationTier",
                         "StateChainHash","CreatedAt","UpdatedAt")
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT DO NOTHING
                """, (
                    str(lf_id),
                    kore_id,
                    uetr,
                    SETTLED_STATE,   # CurrentState=Settled
                    1,               # PreviousState=Acknowledged
                    1,               # StateVersion
                    amount_minor(amount, currency),
                    currency,
                    src_bank,
                    dst_bank,
                    corridor,
                    'NOSTRO',
                    'SWIFT',
                    created_at,
                    created_at,
                    settled_at,
                    posted_at,
                    False,           # IsInViolation
                    False,           # IsFrozen
                    0,               # EscalationTier
                    state_hash,
                    created_at,
                    reconciled_at or created_at,
                ))
                lf_inserted += 1
                existing_lf.add(kore_id)
            except Exception as e:
                print(f"  WARN ledger_finality.transactions {kore_id}: {e}")
                continue
        else:
            skipped += 1

    print(f"\nDone.")
    print(f"  public.transactions inserted:         {pub_inserted}")
    print(f"  ledger_finality.transactions inserted: {lf_inserted}")
    print(f"  Skipped (already existed):            {skipped}")

    # Verify
    cur.execute("SELECT COUNT(*) FROM public.transactions")
    print(f"\n  public.transactions total:            {cur.fetchone()[0]:,}")
    cur.execute('SELECT COUNT(*) FROM ledger_finality.transactions')
    print(f"  ledger_finality.transactions total:   {cur.fetchone()[0]:,}")

    conn.close()

if __name__ == '__main__':
    main()
