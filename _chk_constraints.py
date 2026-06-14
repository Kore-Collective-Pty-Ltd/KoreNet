import asyncio, asyncpg
async def chk():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_fabric', ssl='require')
    r = await conn.fetch("SELECT conname, pg_get_constraintdef(oid) as def FROM pg_constraint WHERE conrelid='public.kore_id_anchors'::regclass AND contype='c'")
    for row in r:
        print(f"{row['conname']}: {row['def']}")
    await conn.close()
asyncio.run(chk())
