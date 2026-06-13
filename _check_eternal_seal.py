import asyncio, asyncpg

async def check():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_fabric', ssl='require')
    
    print("=== Checking Eternal Seal & Block07 Genesis ===\n")
    
    # ULL Snapshots (Universal Ledger Layer)
    ull = await conn.fetch('SELECT * FROM public."ULLSnapshots" ORDER BY "Id" DESC LIMIT 5')
    print(f"ULL Snapshots: {len(ull)}")
    for u in ull[:3]:
        d = dict(u)
        print(f"  Id={d.get('Id')} | Keys: {list(d.keys())[:8]}")
    
    # Audit ledger reanchor (LICK seal records)
    seals = await conn.fetch("SELECT * FROM public.audit_ledger_reanchor ORDER BY id DESC LIMIT 5")
    print(f"\nAudit Ledger Reanchor (seals): {len(seals)}")
    for s in seals[:3]:
        d = dict(s)
        print(f"  id={d.get('id')} | {list(d.keys())}")
    
    # Blackscreen attestations
    att = await conn.fetch('SELECT "Id","AttestationType","Status","Hash","CreatedAt" FROM public."BlackscreenAttestations" ORDER BY "CreatedAt" DESC LIMIT 10')
    print(f"\nBlackscreen Attestations: {len(att)}")
    for a in att[:5]:
        print(f"  {a['Id']}: type={a['AttestationType']} status={a['Status']} hash={str(a.get('Hash',''))[:20]}...")
    
    # KoreGuid Registry
    guid = await conn.fetch('SELECT * FROM public."KoreGuidRegistry" LIMIT 5')
    print(f"\nKoreGuid Registry: {len(guid)}")
    for g in guid:
        print(f"  {dict(g)}")
    
    # Kore ID anchors (genesis anchors)
    anchors = await conn.fetch("SELECT * FROM public.kore_id_anchors ORDER BY id DESC LIMIT 5")
    print(f"\nKore ID Anchors: {len(anchors)}")
    for a in anchors[:3]:
        d = dict(a)
        print(f"  id={d.get('id')} | keys={list(d.keys())}")
        for k, v in d.items():
            if v and k != 'id':
                print(f"    {k}: {str(v)[:80]}")
    
    # Check for Block07 specifically
    print("\n=== Searching for Block07 / Genesis / Eternal Seal ===")
    
    # Search attestations for genesis/eternal
    genesis_att = await conn.fetch("""
        SELECT * FROM public."BlackscreenAttestations" 
        WHERE "AttestationType" ILIKE '%genesis%' 
           OR "AttestationType" ILIKE '%eternal%'
           OR "AttestationType" ILIKE '%block%'
        LIMIT 10
    """)
    print(f"\nGenesis/Eternal/Block attestations: {len(genesis_att)}")
    for g in genesis_att:
        print(f"  {dict(g)}")
    
    # Check ledger entries for genesis
    try:
        ledger = await conn.fetch("""
            SELECT * FROM ledger.ledger_entries LIMIT 5
        """)
        print(f"\nLedger entries: {len(ledger)}")
        for l in ledger:
            print(f"  {dict(l)}")
    except Exception as e:
        print(f"\nLedger entries: {e}")
    
    # Check ledger accounts
    try:
        accts = await conn.fetch("SELECT * FROM ledger.ledger_accounts LIMIT 10")
        print(f"\nLedger accounts: {len(accts)}")
        for a in accts:
            print(f"  {dict(a)}")
    except Exception as e:
        print(f"\nLedger accounts: {e}")
    
    await conn.close()

asyncio.run(check())
