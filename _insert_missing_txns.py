import psycopg2, uuid, hashlib

CONN = dict(
    host='korenetprog.postgres.database.azure.com',
    dbname='korenet_fabric',
    user='bryanadmin',
    password='S!exy!@#12345',
    sslmode='require'
)

def bank_code(name):
    if not name:
        return 'UNKNOWNXX'
    initials = ''.join(w[0] for w in name.replace('.','').replace(',','').split() if w)[:6].upper()
    return (initials + 'XX')[:8]

def make_kore_id(pid, uetr):
    seed = (pid or '') + (uetr or '')
    h = hashlib.sha256(seed.encode()).hexdigest()[:12].upper()
    return f'KORE-{h[:4]}-{h[4:8]}-{h[8:]}'

def amount_minor(amount):
    try:
        return int(float(amount) * 100)
    except:
        return 0

def make_state_hash(kore_id, uetr):
    seed = f'{kore_id}:2:{uetr or ""}'
    return hashlib.sha256(seed.encode()).hexdigest()

c = psycopg2.connect(**CONN)
c.autocommit = True
cur = c.cursor()

# Find settlement rows not yet in public.transactions
cur.execute("""
    SELECT s.id, s.payment_id, s.amount, s.currency,
           s.bank_name, s.uetr, s.settlement_reference,
           s.created_at, s.settled_at, s.posted_at, s.reconciled_at
    FROM public.settlement_transactions s
    WHERE NOT EXISTS (
        SELECT 1 FROM public.transactions t
        WHERE t.payment_id = COALESCE(s.payment_id, s.id::text)
    )
    ORDER BY s.created_at
""")
missing = cur.fetchall()
print(f'Missing rows to insert: {len(missing)}')

ins_pub = ins_lf = warn_pub = warn_lf = 0

for row in missing:
    sid, raw_pid, amount, currency, bank_name, uetr, sref, created_at, settled_at, posted_at, reconciled_at = row
    pid = raw_pid or str(sid)
    settled_at = settled_at or created_at
    posted_at = posted_at or settled_at
    reconciled_at = reconciled_at or posted_at
    kore_id = make_kore_id(pid, uetr)
    corridor = f'{currency}/NOSTRO'
    print(f'  Inserting: {pid} ({currency} {amount})')

    try:
        cur.execute("""
            INSERT INTO public.transactions
                (id, payment_id, settlement_reference, status, current_state,
                 uetr, kore_id, amount, currency, corridor_code,
                 created_at, updated_at, settled_at, posted_at, reconciled_at)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT DO NOTHING
        """, (
            str(sid), pid, sref, 'SETTLED', 'SETTLED',
            uetr, kore_id, amount, currency, corridor,
            created_at, reconciled_at or created_at,
            settled_at, posted_at, reconciled_at
        ))
        ins_pub += 1
    except Exception as e:
        warn_pub += 1
        print(f'    WARN pub: {e}')

    try:
        lf_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f'lf:{pid}:{uetr or ""}'))
        state_hash = make_state_hash(kore_id, uetr)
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
            lf_id, kore_id, uetr, 2, 1, 1,
            amount_minor(amount), currency,
            bank_code(bank_name), 'KORENETHQ', corridor, 'NOSTRO', 'SWIFT',
            created_at, created_at, settled_at, posted_at,
            False, False, 0, state_hash,
            created_at, reconciled_at or created_at
        ))
        ins_lf += 1
    except Exception as e:
        warn_lf += 1
        print(f'    WARN lf: {e}')

print(f'\nInserted: pub={ins_pub} lf={ins_lf} | Warnings: pub={warn_pub} lf={warn_lf}')

cur.execute('SELECT COUNT(*) FROM public.transactions')
print('public.transactions total:', cur.fetchone()[0])
cur.execute('SELECT COUNT(*) FROM ledger_finality.transactions')
print('ledger_finality.transactions total:', cur.fetchone()[0])
c.close()
