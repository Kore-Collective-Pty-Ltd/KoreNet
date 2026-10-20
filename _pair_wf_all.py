
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os
from datetime import datetime, timezone

db = os.environ.get('KORENET_CRM_PG_CONNECTION_STRING', '')

# Bryan Maiden WF Treasury beneficiary (created in previous pairing operation)
BEN_ID = '04eda338-9184-4364-b8f5-82b3aef96aa6'

# All WF vault/sovereign instruments to pair
TARGET_INSTRUMENT_IDS = [
    'VAULT-WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203',   # VAULT_FIAT  USD 40B
    'VAULT-KORE-VLT-2020731F-90E5',                     # VAULT_FIAT  USD 1B
    'VAULT-KORE-VLT-8BF34A78-53A2',                     # VAULT_FIAT  USD 1B
    'BOND-WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203',    # Notarised Sovereign  USD 500B
    # CORPORATE_NCD instruments
    'WFBI-NCD-USD-20260506-BC78C495',
    'WFBI-NCD-USD-20260507-30822F5D',
    'WFBI-NCD-USD-20260507-D3BA2754',
    '0250-NCD-USD-20260508-D3409937',
]

async def run():
    conn = await asyncpg.connect(db)
    now = datetime.now(timezone.utc)

    print(f"Pairing all WF instruments → beneficiary {BEN_ID}")
    print("=" * 120)

    for iid in TARGET_INSTRUMENT_IDS:
        r = await conn.execute(
            "UPDATE crm_instruments SET beneficiary_id = $1, updated_at = $2 WHERE instrument_id = $3",
            BEN_ID, now, iid
        )
        print(f"[{r}]  {iid}")

    print()
    print("=" * 120)
    print("VERIFICATION")
    print("=" * 120)
    rows = await conn.fetch(
        "SELECT id, instrument_id, name, instrument_type, currency, face_value, beneficiary_id, status "
        "FROM crm_instruments "
        "WHERE instrument_id = ANY($1::text[]) "
        "ORDER BY instrument_type, instrument_id",
        TARGET_INSTRUMENT_IDS
    )
    print(f"{'UUID':<40}  {'INSTRUMENT ID':<45}  {'TYPE':<22}  CCY      FACE VALUE           BENEF")
    print("-" * 190)
    for r in rows:
        print(f"{str(r['id']):<40}  {r['instrument_id']:<45}  {r['instrument_type']:<22}  {r['currency']:<8} {str(r['face_value']):<20} {r['beneficiary_id']}")
    print(f"\nTotal updated: {len(rows)}")

    await conn.close()
    print("\nDONE.")

asyncio.run(run())
