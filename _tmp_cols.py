import asyncio, asyncpg
async def c():
    conn = await asyncpg.connect("postgresql://bryanadmin:S!exy!%40%2312345@korenetprog.postgres.database.azure.com:5432/korenet_fabric?sslmode=require")
    cols = await conn.fetch("SELECT column_name FROM information_schema.columns WHERE table_name = 'nostro_accounts' ORDER BY ordinal_position")
    print([c["column_name"] for c in cols])
    cols2 = await conn.fetch("SELECT column_name FROM information_schema.columns WHERE table_name = 'linked_bank_accounts' ORDER BY ordinal_position")
    print([c["column_name"] for c in cols2])
    await conn.close()
asyncio.run(c())