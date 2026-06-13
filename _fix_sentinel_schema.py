import asyncio, asyncpg

async def fix():
    conn = await asyncpg.connect(
        host='korenetprog.postgres.database.azure.com', port=5432,
        user='bryanadmin', password='S!exy!@#12345',
        database='korenet_fabric', ssl='require'
    )
    await conn.execute('CREATE SCHEMA IF NOT EXISTS sentinel')
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS sentinel.escalation_task (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            task_id TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            severity TEXT DEFAULT 'MEDIUM',
            source TEXT,
            status TEXT DEFAULT 'OPEN',
            assigned_to TEXT,
            escalated_at TIMESTAMPTZ DEFAULT NOW(),
            resolved_at TIMESTAMPTZ,
            resolution TEXT,
            metadata JSONB DEFAULT '{}'::jsonb,
            correlation_id TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    await conn.execute("CREATE INDEX IF NOT EXISTS idx_sentinel_esc_status ON sentinel.escalation_task(status)")
    await conn.execute("CREATE INDEX IF NOT EXISTS idx_sentinel_esc_severity ON sentinel.escalation_task(severity)")
    print("sentinel.escalation_task: CREATED")
    await conn.close()

asyncio.run(fix())
