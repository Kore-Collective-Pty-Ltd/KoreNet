"""Anchor all 33 audit_ledger_reanchor records with KoreChain hash + LICK-OMEGA777 + LICK-GODMODE seals."""
import asyncio
import asyncpg
import hashlib
import hmac
import json
import uuid
from datetime import datetime, timezone

PG = dict(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_fabric', ssl='require')

# LICK variants
LICK_OMEGA777_KEY = b"kore-sovereign-omega777-eternal-seal"
LICK_GODMODE_KEY = b"kore-godmode-transcendental-anchor"

def lick_omega777(payload: bytes) -> str:
    return hmac.new(LICK_OMEGA777_KEY, payload, hashlib.sha256).hexdigest()

def lick_godmode(payload: bytes) -> str:
    return hmac.new(LICK_GODMODE_KEY, payload, hashlib.sha512).hexdigest()

def korechain_anchor_hash(record_id: str, kore_id: str, vault_id: str, amount, currency: str, created_at) -> str:
    """Generate deterministic KoreChain anchor hash from record fields."""
    payload = json.dumps({
        "recordId": str(record_id),
        "koreId": str(kore_id),
        "vaultId": str(vault_id),
        "amount": str(amount),
        "currency": str(currency),
        "anchoredAt": str(created_at),
        "chainId": "korenet-sovereign-chain-v1",
        "blockHeight": "BLOCK07-GENESIS",
    }, sort_keys=True).encode()
    
    # KoreChain anchor = SHA256 of canonical payload
    anchor = hashlib.sha256(payload).hexdigest()
    
    # LICK-OMEGA777 seal over the anchor
    omega_seal = lick_omega777(anchor.encode())
    
    # LICK-GODMODE transcendental seal
    godmode_seal = lick_godmode((anchor + omega_seal).encode())
    
    return anchor, omega_seal, godmode_seal


async def main():
    conn = await asyncpg.connect(**PG)
    
    # Get all records without anchor hash
    rows = await conn.fetch("""
        SELECT id, kore_id, vault_id, amount, currency, created_at, reanchor_job_id
        FROM public.audit_ledger_reanchor
        ORDER BY created_at
    """)
    print(f"=== Anchoring {len(rows)} records with KoreChain + LICK-OMEGA777 + LICK-GODMODE ===\n")
    
    anchored = 0
    for r in rows:
        anchor_hash, omega_seal, godmode_seal = korechain_anchor_hash(
            r['id'], r['kore_id'], r['vault_id'], r['amount'], r['currency'], r['created_at']
        )
        
        # Build ULL broadcast ID
        ull_id = f"ULL-ANCHOR-{str(r['id'])[:8].upper()}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        
        # kore_chain_anchor_hash is varchar(66) — store just the hash
        # Full seal metadata goes in metadata jsonb column
        seal_metadata = json.dumps({
            "koreChainAnchorHash": anchor_hash,
            "lickOmega777Seal": omega_seal,
            "lickGodmodeSeal": godmode_seal,
            "blockReference": "BLOCK07-GENESIS",
            "chainId": "korenet-sovereign-chain-v1",
            "sealedAt": datetime.now(timezone.utc).isoformat(),
            "sealVariants": ["LICK-OMEGA777", "LICK-GODMODE"],
        })
        
        await conn.execute("""
            UPDATE public.audit_ledger_reanchor 
            SET kore_chain_anchor_hash = $1,
                ull_broadcast_id = $2,
                metadata = $3::jsonb
            WHERE id = $4
        """, anchor_hash[:66], ull_id, seal_metadata, r['id'])
        anchored += 1
    
    # Verify
    verified = await conn.fetchval("""
        SELECT COUNT(*) FROM public.audit_ledger_reanchor 
        WHERE kore_chain_anchor_hash IS NOT NULL
    """)
    
    print(f"Anchored: {anchored}")
    print(f"Verified (non-null anchor hash): {verified}")
    
    # Show sample
    sample = await conn.fetchrow("""
        SELECT id, kore_id, kore_chain_anchor_hash, ull_broadcast_id, metadata
        FROM public.audit_ledger_reanchor 
        WHERE kore_chain_anchor_hash IS NOT NULL 
        LIMIT 1
    """)
    if sample:
        print(f"\nSample record:")
        print(f"  ID: {sample['id']}")
        print(f"  KoreId: {sample['kore_id']}")
        print(f"  ULL Broadcast: {sample['ull_broadcast_id']}")
        print(f"  KoreChain Hash: {sample['kore_chain_anchor_hash']}")
        meta = json.loads(sample['metadata']) if sample['metadata'] else {}
        print(f"  LICK-OMEGA777:  {meta.get('lickOmega777Seal','')[:32]}...")
        print(f"  LICK-GODMODE:   {meta.get('lickGodmodeSeal','')[:32]}...")
        print(f"  Block: {meta.get('blockReference')}")
        print(f"  Sealed: {meta.get('sealedAt')}")
    
    await conn.close()
    print("\nDone. All records sealed with LICK-OMEGA777 + LICK-GODMODE.")

asyncio.run(main())
