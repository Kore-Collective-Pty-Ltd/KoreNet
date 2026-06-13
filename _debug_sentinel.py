import asyncio, asyncpg

async def f():
    conn = await asyncpg.connect(
        host='korenetprog.postgres.database.azure.com', port=5432,
        user='bryanadmin', password='S!exy!@#12345',
        database='korenet_fabric', ssl='require'
    )
    rows = await conn.fetch("SELECT tablename FROM pg_tables WHERE schemaname='sentinel' ORDER BY tablename")
    print("Sentinel tables:", [r['tablename'] for r in rows])

    # Check migration history
    try:
        mig = await conn.fetch('SELECT * FROM sentinel."__EFMigrationsHistory"')
        print(f"Migrations applied: {len(mig)}")
        for m in mig:
            print(f"  {m['migration_id']}")
    except Exception as e:
        print(f"No __EFMigrationsHistory: {e}")

    # Test the exact table
    try:
        await conn.fetch("SELECT id FROM sentinel.escalation_task LIMIT 1")
        print("escalation_task: OK")
    except Exception as e:
        print(f"escalation_task: {e}")

    # Check columns
    cols = await conn.fetch(
        "SELECT column_name FROM information_schema.columns WHERE table_schema='sentinel' AND table_name='escalation_task' ORDER BY ordinal_position"
    )
    print(f"escalation_task columns ({len(cols)}):", [c['column_name'] for c in cols])

    await conn.close()

asyncio.run(f())
