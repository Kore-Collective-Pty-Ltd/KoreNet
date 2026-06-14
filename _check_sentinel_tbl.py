import asyncio, asyncpg

async def check():
    conn = await asyncpg.connect(
        host='korenetprog.postgres.database.azure.com', port=5432,
        user='bryanadmin', password='S!exy!@#12345',
        database='korenet_fabric', ssl='require'
    )
    r = await conn.fetchval(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='sentinel' AND table_name='escalation_task'"
    )
    print(f"sentinel.escalation_task exists: {r}")

    try:
        rows = await conn.fetch("SELECT * FROM sentinel.escalation_task LIMIT 1")
        print(f"SELECT OK, rows={len(rows)}")
    except Exception as e:
        print(f"SELECT failed: {e}")

    await conn.close()

asyncio.run(check())
