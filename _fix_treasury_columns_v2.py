import asyncio, asyncpg

PW  = "S!exy!@#12345"
HOST = "korenetprog.postgres.database.azure.com"

async def check_and_fix(database):
    conn = await asyncpg.connect(
        host=HOST, port=5432, user="bryanadmin",
        password=PW, database=database, ssl="require"
    )
    print(f"\n=== DB: {database} ===")

    # Check if table exists (all schemas)
    rows = await conn.fetch(
        "SELECT table_schema, table_name FROM information_schema.tables "
        "WHERE table_name = 'TreasuryReservations'"
    )
    print("Table locations:", [(r["table_schema"], r["table_name"]) for r in rows])

    if not rows:
        print("  -> Table NOT found in this database")
        await conn.close()
        return

    # List existing columns
    cols = await conn.fetch(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_name = 'TreasuryReservations' ORDER BY column_name"
    )
    existing = [r["column_name"] for r in cols]
    print("  Existing columns:", existing)

    missing = {"Purpose", "Reference", "InitiatedBy", "ReservedAt", "CompletedAt", "Metadata"} - set(existing)
    print("  Missing:", missing)

    if missing:
        # Build per-column statements (ADD COLUMN IF NOT EXISTS one at a time is safest)
        stmts = []
        if "Purpose" in missing:
            stmts.append('ALTER TABLE "TreasuryReservations" ADD COLUMN IF NOT EXISTS "Purpose" character varying(200) NOT NULL DEFAULT \'\'')
        if "Reference" in missing:
            stmts.append('ALTER TABLE "TreasuryReservations" ADD COLUMN IF NOT EXISTS "Reference" character varying(100)')
        if "InitiatedBy" in missing:
            stmts.append('ALTER TABLE "TreasuryReservations" ADD COLUMN IF NOT EXISTS "InitiatedBy" character varying(100)')
        if "ReservedAt" in missing:
            stmts.append('ALTER TABLE "TreasuryReservations" ADD COLUMN IF NOT EXISTS "ReservedAt" timestamp with time zone')
        if "CompletedAt" in missing:
            stmts.append('ALTER TABLE "TreasuryReservations" ADD COLUMN IF NOT EXISTS "CompletedAt" timestamp with time zone')
        if "Metadata" in missing:
            stmts.append('ALTER TABLE "TreasuryReservations" ADD COLUMN IF NOT EXISTS "Metadata" text')

        for stmt in stmts:
            await conn.execute(stmt)
            print(f"  Executed: {stmt[:80]}...")

        print("  ALTER TABLE DONE")
    else:
        print("  -> All columns present, no changes needed")

    await conn.close()

async def main():
    await check_and_fix("korenet_fabric")
    await check_and_fix("postgres")

asyncio.run(main())
