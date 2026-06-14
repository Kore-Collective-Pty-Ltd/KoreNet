import asyncio, asyncpg

async def fix():
    # Sentinel connects to Database=postgres
    conn = await asyncpg.connect(
        host='korenetprog.postgres.database.azure.com', port=5432,
        user='bryanadmin', password='S!exy!@#12345',
        database='postgres', ssl='require'
    )
    await conn.execute("CREATE SCHEMA IF NOT EXISTS sentinel")
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS sentinel.sentinel_transaction (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            correlation_id UUID NOT NULL DEFAULT gen_random_uuid(),
            transaction_type INTEGER DEFAULT 0,
            status INTEGER DEFAULT 0,
            source_system TEXT,
            target_system TEXT,
            amount NUMERIC(24,8),
            currency TEXT,
            description TEXT,
            metadata_json JSONB,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ
        )
    """)
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS sentinel.external_observation (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            observation_type INTEGER DEFAULT 0,
            source TEXT,
            status INTEGER DEFAULT 0,
            payload_json JSONB,
            transaction_id UUID REFERENCES sentinel.sentinel_transaction(id),
            created_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS sentinel.expected_evidence (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            evidence_type INTEGER DEFAULT 0,
            status INTEGER DEFAULT 0,
            description TEXT,
            due_by_utc TIMESTAMPTZ,
            transaction_id UUID REFERENCES sentinel.sentinel_transaction(id),
            created_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS sentinel.incident_pack (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            title TEXT,
            severity INTEGER DEFAULT 0,
            status INTEGER DEFAULT 0,
            description TEXT,
            transaction_id UUID REFERENCES sentinel.sentinel_transaction(id),
            created_at TIMESTAMPTZ DEFAULT NOW(),
            closed_at TIMESTAMPTZ
        )
    """)
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS sentinel.escalation_task (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            transaction_id UUID NOT NULL REFERENCES sentinel.sentinel_transaction(id),
            task_type INTEGER NOT NULL DEFAULT 0,
            status INTEGER NOT NULL DEFAULT 0,
            severity INTEGER NOT NULL DEFAULT 0,
            escalation_tier INTEGER NOT NULL DEFAULT 0,
            description VARCHAR(2000) NOT NULL DEFAULT '',
            due_by_utc TIMESTAMPTZ,
            assigned_to VARCHAR(255),
            target_entity VARCHAR(255),
            target_contact_email VARCHAR(255),
            trigger_evidence_id UUID REFERENCES sentinel.external_observation(id),
            trigger_expected_evidence_id UUID REFERENCES sentinel.expected_evidence(id),
            incident_pack_id UUID REFERENCES sentinel.incident_pack(id),
            started_at TIMESTAMPTZ,
            completed_at TIMESTAMPTZ,
            completion_notes VARCHAR(2000),
            failure_reason VARCHAR(1000),
            retry_count INTEGER NOT NULL DEFAULT 0,
            max_retries INTEGER NOT NULL DEFAULT 3,
            requires_approval BOOLEAN NOT NULL DEFAULT FALSE,
            approved_by VARCHAR(255),
            approved_at TIMESTAMPTZ,
            correlation_id UUID NOT NULL DEFAULT gen_random_uuid(),
            metadata_json JSONB,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ
        )
    """)
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS sentinel.escalation_action (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            escalation_task_id UUID REFERENCES sentinel.escalation_task(id),
            action_type INTEGER DEFAULT 0,
            status INTEGER DEFAULT 0,
            description TEXT,
            performed_by VARCHAR(255),
            performed_at TIMESTAMPTZ DEFAULT NOW(),
            result_json JSONB,
            created_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS sentinel.sentinel_event (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            event_type INTEGER DEFAULT 0,
            severity INTEGER DEFAULT 0,
            source TEXT,
            description TEXT,
            transaction_id UUID REFERENCES sentinel.sentinel_transaction(id),
            payload_json JSONB,
            created_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS sentinel.transaction_state_transition (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            transaction_id UUID NOT NULL REFERENCES sentinel.sentinel_transaction(id),
            from_status INTEGER,
            to_status INTEGER NOT NULL,
            reason TEXT,
            actor TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    # Indexes
    await conn.execute("CREATE INDEX IF NOT EXISTS IX_esc_task_created ON sentinel.escalation_task(created_at)")
    await conn.execute("CREATE INDEX IF NOT EXISTS IX_esc_task_severity ON sentinel.escalation_task(severity)")
    await conn.execute("CREATE INDEX IF NOT EXISTS IX_esc_task_status ON sentinel.escalation_task(status)")
    await conn.execute("CREATE INDEX IF NOT EXISTS IX_esc_task_due ON sentinel.escalation_task(due_by_utc)")

    # Grant permissions
    await conn.execute("GRANT USAGE ON SCHEMA sentinel TO PUBLIC")
    await conn.execute("GRANT ALL ON ALL TABLES IN SCHEMA sentinel TO PUBLIC")
    await conn.execute("GRANT ALL ON ALL SEQUENCES IN SCHEMA sentinel TO PUBLIC")

    # Verify
    rows = await conn.fetch("SELECT tablename FROM pg_tables WHERE schemaname='sentinel' ORDER BY tablename")
    print(f"postgres.sentinel tables: {[r['tablename'] for r in rows]}")
    # Test query
    await conn.fetch("SELECT id FROM sentinel.escalation_task LIMIT 1")
    print("escalation_task: ACCESSIBLE")
    await conn.close()
    print("DONE - sentinel schema created in postgres DB")

asyncio.run(fix())
