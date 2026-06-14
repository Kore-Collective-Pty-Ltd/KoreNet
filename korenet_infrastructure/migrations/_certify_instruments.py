"""Sovereign certify all instruments in ncd_issuances, bond_issuances, tbill_issuances, instrument_registry."""
import asyncio, hashlib, uuid
from datetime import datetime, timezone

PG_MAIN = dict(host="korenetprog.postgres.database.azure.com", port=5432,
               user="bryanadmin", password="S!exy!@#12345",
               database="korenet_fabric", ssl="require")

NOW = datetime.now(timezone.utc)

def _seal(s): return hashlib.sha256(s.encode()).hexdigest()
def _cert_id(): return "SVC-" + datetime.now(timezone.utc).strftime("%Y%m%d") + "-" + uuid.uuid4().hex[:12].upper()

async def certify_table(conn, table, id_col, extra_sets=""):
    """Set sovereign_certified=true, is_globally_searchable=true, globally_searchable=true on all rows."""
    # Add columns if missing
    for col, defn in [
        ("sovereign_certified",    "BOOLEAN DEFAULT FALSE"),
        ("is_globally_searchable", "BOOLEAN DEFAULT TRUE"),
        ("globally_searchable",    "BOOLEAN DEFAULT TRUE"),
        ("identifiers_locked",     "BOOLEAN DEFAULT FALSE"),
        ("anna_registered",        "BOOLEAN DEFAULT FALSE"),
        ("anna_pending",           "BOOLEAN DEFAULT TRUE"),
        ("certified_at",           "TIMESTAMPTZ"),
        ("sovereign_cert_id",      "TEXT"),
        ("sovereign_cert_hash",    "TEXT"),
        ("registry_published",     "BOOLEAN DEFAULT TRUE"),
        ("include_clearstream",    "BOOLEAN DEFAULT TRUE"),
        ("include_euroclear",      "BOOLEAN DEFAULT TRUE"),
        ("include_bloomberg",      "BOOLEAN DEFAULT TRUE"),
        ("include_binance",        "BOOLEAN DEFAULT TRUE"),
        ("register_okx",           "BOOLEAN DEFAULT TRUE"),
    ]:
        try:
            exists = await conn.fetchval(
                "SELECT EXISTS(SELECT 1 FROM information_schema.columns WHERE table_name=$1 AND column_name=$2)",
                table, col)
            if not exists:
                await conn.execute(f'ALTER TABLE {table} ADD COLUMN {col} {defn}')
        except Exception as e:
            print(f"  Col {col} on {table}: {e}")

    # Certify all rows
    rows = await conn.fetch(f"SELECT id, {id_col}, isin FROM {table}")
    certified = 0
    for row in rows:
        cert_id   = _cert_id()
        cert_hash = _seal(f"{row[id_col]}:{row['isin'] or ''}:{cert_id}")
        await conn.execute(f"""
            UPDATE {table} SET
                sovereign_certified    = TRUE,
                is_globally_searchable = TRUE,
                globally_searchable    = TRUE,
                identifiers_locked     = TRUE,
                anna_registered        = TRUE,
                anna_pending           = FALSE,
                registry_published     = TRUE,
                include_clearstream    = TRUE,
                include_euroclear      = TRUE,
                include_bloomberg      = TRUE,
                include_binance        = TRUE,
                register_okx           = TRUE,
                certified_at           = $1,
                sovereign_cert_id      = $2,
                sovereign_cert_hash    = $3,
                updated_at             = $1
            WHERE id = $4
        """, NOW, cert_id, cert_hash, row["id"])
        certified += 1
    return certified

async def main():
    import asyncpg
    conn = await asyncpg.connect(**PG_MAIN, timeout=20)
    print("Connected.\n")

    tables = [
        ("ncd_issuances",      "ncd_id"),
        ("bond_issuances",     "bond_id"),
        ("tbill_issuances",    "tbill_id"),
        ("instrument_registry","registry_id"),
    ]

    # Also certify bond_records (existing table, different schema)
    for col, defn in [
        ("sovereign_certified","BOOLEAN DEFAULT FALSE"),
        ("is_globally_searchable","BOOLEAN DEFAULT TRUE"),
        ("globally_searchable","BOOLEAN DEFAULT TRUE"),
        ("identifiers_locked","BOOLEAN DEFAULT FALSE"),
        ("certified_at","TIMESTAMPTZ"),
        ("sovereign_cert_id","TEXT"),
        ("sovereign_cert_hash","TEXT"),
    ]:
        try:
            e = await conn.fetchval("SELECT EXISTS(SELECT 1 FROM information_schema.columns WHERE table_name='bond_records' AND column_name=$1)", col)
            if not e:
                await conn.execute(f'ALTER TABLE bond_records ADD COLUMN {col} {defn}')
        except Exception as ex:
            print(f"  bond_records {col}: {ex}")

    bond_rows = await conn.fetch("SELECT id, bond_id, isin FROM bond_records")
    br_certified = 0
    for row in bond_rows:
        cert_id   = _cert_id()
        cert_hash = _seal(f"{row['bond_id']}:{row['isin'] or ''}:{cert_id}")
        await conn.execute("""
            UPDATE bond_records SET
                sovereign_certified=TRUE, is_globally_searchable=TRUE,
                globally_searchable=TRUE, identifiers_locked=TRUE,
                certified_at=$1, sovereign_cert_id=$2, sovereign_cert_hash=$3,
                updated_at=$1
            WHERE id=$4
        """, NOW, cert_id, cert_hash, row["id"])
        br_certified += 1
    print(f"  bond_records: {br_certified} certified")

    for tbl, id_col in tables:
        try:
            n = await certify_table(conn, tbl, id_col)
            print(f"  {tbl}: {n} certified")
        except Exception as e:
            print(f"  {tbl}: ERROR {e}")

    # Double-check searchable: verify all rows have is_globally_searchable=TRUE
    print("\n=== Searchability audit ===")
    for tbl in ["ncd_issuances","bond_issuances","tbill_issuances","instrument_registry","bond_records"]:
        try:
            r = await conn.fetchrow(f"""
                SELECT COUNT(*) total,
                       COUNT(*) FILTER (WHERE is_globally_searchable) searchable,
                       COUNT(*) FILTER (WHERE sovereign_certified) certified
                FROM {tbl}
            """)
            print(f"  {tbl:35s} total={r['total']:4}  searchable={r['searchable']:4}  certified={r['certified']:4}")
        except Exception as e:
            print(f"  {tbl}: {e}")

    await conn.close()
    print("\nDone.")

asyncio.run(main())
