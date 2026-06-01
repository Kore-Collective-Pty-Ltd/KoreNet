import asyncio, asyncpg

async def main():
    conn = await asyncpg.connect(
        host='korenetprog.postgres.database.azure.com',
        port=5432,
        user='bryanadmin',
        password='S!exy!@#12345',
        database='postgres',
        ssl='require'
    )
    sql = (
        'ALTER TABLE "TreasuryReservations" '
        'ADD COLUMN IF NOT EXISTS "Purpose" character varying(200) NOT NULL DEFAULT ' + "''," +
        'ADD COLUMN IF NOT EXISTS "Reference" character varying(100),' +
        'ADD COLUMN IF NOT EXISTS "InitiatedBy" character varying(100),' +
        'ADD COLUMN IF NOT EXISTS "ReservedAt" timestamp with time zone,' +
        'ADD COLUMN IF NOT EXISTS "CompletedAt" timestamp with time zone,' +
        'ADD COLUMN IF NOT EXISTS "Metadata" text'
    )
    await conn.execute(sql)
    print('ALTER TABLE OK')
    rows = await conn.fetch('SELECT column_name FROM information_schema.columns WHERE table_name = ' + "'TreasuryReservations'" + ' ORDER BY column_name')
    print('Columns:', [r['column_name'] for r in rows])
    await conn.close()

asyncio.run(main())
