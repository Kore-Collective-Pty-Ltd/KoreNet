import asyncio, asyncpg

async def check():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_fabric', ssl='require')
    
    print("=== Eternal Seal & Block07 Genesis Verification ===\n")
    
    # 1. ULL Snapshots (Universal Ledger Layer anchors)
    ull = await conn.fetch('SELECT * FROM public."ULLSnapshots" LIMIT 5')
    ull_total = await conn.fetchval('SELECT COUNT(*) FROM public."ULLSnapshots"')
    print(f"ULL Snapshots: {len(ull)} (total: {ull_total})")
    if ull:
        d = dict(ull[0])
        print(f"  Sample: UllValue={d.get('UllValue')}, Aggregated={d.get('Aggregated')}, SnapshotAt={d.get('SnapshotAt')}")
    
    # 2. Audit Ledger Reanchor (seal chain)
    seal_count = await conn.fetchval("SELECT COUNT(*) FROM public.audit_ledger_reanchor")
    sealed = await conn.fetchval("SELECT COUNT(*) FROM public.audit_ledger_reanchor WHERE kore_chain_anchor_hash IS NOT NULL")
    print(f"\nAudit Ledger Reanchor: {seal_count} total, {sealed} with KoreChain anchor hash")
    sample = await conn.fetchrow("SELECT kore_chain_anchor_hash, ull_broadcast_id, created_at FROM public.audit_ledger_reanchor WHERE kore_chain_anchor_hash IS NOT NULL LIMIT 1")
    if sample:
        print(f"  Sample anchor: hash={sample['kore_chain_anchor_hash']}, ull_broadcast={sample['ull_broadcast_id']}, at={sample['created_at']}")
    
    # 3. Blackscreen Attestations (sovereign attestations)
    att_cols = await conn.fetch("SELECT column_name FROM information_schema.columns WHERE table_name='BlackscreenAttestations' ORDER BY ordinal_position")
    cols = [c['column_name'] for c in att_cols]
    print(f"\nBlackscreen Attestations columns: {cols[:10]}")
    att_count = await conn.fetchval('SELECT COUNT(*) FROM public."BlackscreenAttestations"')
    print(f"  Total: {att_count}")
    att_sample = await conn.fetch(f'SELECT * FROM public."BlackscreenAttestations" LIMIT 3')
    for a in att_sample:
        d = dict(a)
        print(f"  {d}")
    
    # 4. KoreGuid Registry
    guid = await conn.fetch('SELECT * FROM public."KoreGuidRegistry" LIMIT 5')
    print(f"\nKoreGuid Registry: {len(guid)}")
    for g in guid:
        print(f"  {dict(g)}")
    
    # 5. Kore ID Anchors (genesis block anchors)
    anchor_count = await conn.fetchval("SELECT COUNT(*) FROM public.kore_id_anchors")
    print(f"\nKore ID Anchors: {anchor_count}")
    anchors = await conn.fetch("SELECT * FROM public.kore_id_anchors LIMIT 3")
    for a in anchors:
        d = dict(a)
        for k, v in d.items():
            if v is not None:
                print(f"  {k}: {str(v)[:100]}")
        print()
    
    # 6. ULL Broadcasts
    ull_bc = await conn.fetch('SELECT * FROM public."UllBroadcasts" LIMIT 3')
    print(f"ULL Broadcasts: {len(ull_bc)}")
    for b in ull_bc:
        print(f"  {dict(b)}")
    
    # 7. Ledger entries (genesis entries)
    ledger = await conn.fetch("SELECT * FROM ledger.ledger_entries LIMIT 3")
    print(f"\nLedger Entries: {len(ledger)}")
    for l in ledger:
        print(f"  {dict(l)}")
    
    # 8. Ledger accounts
    accts = await conn.fetch("SELECT * FROM ledger.ledger_accounts")
    print(f"\nLedger Accounts: {len(accts)}")
    for a in accts:
        print(f"  {dict(a)}")
    
    await conn.close()

asyncio.run(check())
