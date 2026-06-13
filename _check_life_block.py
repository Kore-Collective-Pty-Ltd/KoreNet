import asyncio, asyncpg, json

async def check():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_fabric', ssl='require')
    
    print("=== LIFE BLOCK SEAL CHECK ===\n")
    
    # ULL Snapshots for genesis/life/supreme
    ull = await conn.fetch("""SELECT "Id", "VaultId", "Aggregated", "SnapshotAt", "Metadata" FROM public."ULLSnapshots" WHERE "VaultId" ILIKE '%GENESIS%' OR "VaultId" ILIKE '%LIFE%' OR "VaultId" ILIKE '%SUPREME%' ORDER BY "SnapshotAt" DESC LIMIT 5""")
    print(f"Genesis/Life/Supreme ULL records: {len(ull)}")
    for u in ull:
        meta = json.loads(u['Metadata']) if u['Metadata'] else {}
        print(f"  VaultId: {u['VaultId']}")
        print(f"  Aggregated: {u['Aggregated']}")
        print(f"  SnapshotAt: {u['SnapshotAt']}")
        gt = meta.get('genesisType', 'N/A')
        rid = str(meta.get('reconciliationId', ''))[:12]
        print(f"  Genesis Type: {gt}, ReconciliationId: {rid}")
        print()
    
    # Blackscreen attestations for life block
    life = await conn.fetch("""SELECT * FROM public."BlackscreenAttestations" WHERE "KoreId" ILIKE '%life%' OR "KoreId" ILIKE '%LIFE%' OR "SourceModule" ILIKE '%life%' LIMIT 5""")
    print(f"Life Block attestations: {len(life)}")
    for l in life:
        print(f"  {dict(l)}")
    
    # Kore ID anchors for life
    life_anchors = await conn.fetch("SELECT * FROM public.kore_id_anchors WHERE kore_id ILIKE '%life%' OR anchor_type ILIKE '%life%' LIMIT 5")
    print(f"\nLife anchors in kore_id_anchors: {len(life_anchors)}")
    
    # Check all attestation types
    att_types = await conn.fetch("""SELECT DISTINCT "SourceModule" FROM public."BlackscreenAttestations" ORDER BY "SourceModule" """)
    print(f"\nAttestation source modules: {[a['SourceModule'] for a in att_types]}")
    
    # Check for any "life" or "eternal" in metadata
    eternal_ull = await conn.fetch("""SELECT "Id", "VaultId", "Metadata" FROM public."ULLSnapshots" WHERE "Metadata" IS NOT NULL AND ("Metadata"::text ILIKE '%life%' OR "Metadata"::text ILIKE '%eternal%') LIMIT 5""")
    print(f"\nULL with life/eternal metadata: {len(eternal_ull)}")
    for e in eternal_ull:
        meta = json.loads(e['Metadata']) if e['Metadata'] else {}
        svars = meta.get('sealVariants', [])
        print(f"  VaultId={e['VaultId']} | sealVariants={svars}")
    
    await conn.close()

asyncio.run(check())
