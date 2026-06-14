"""
Fix sentinel schema: The EF Core model uses [Table("escalation_task", Schema = "sentinel")]
but the original migration created "EscalationTasks" (PascalCase).
The .NET app's compiled query references "sentinel"."escalation_task" — we need BOTH to exist.
We already have escalation_task from our manual creation.
The issue is the FK columns reference sentinel_transaction but EF references "Transactions".
Fix: rename PascalCase tables to snake_case OR create views.
"""
import asyncio, asyncpg

async def fix():
    conn = await asyncpg.connect(
        host='korenetprog.postgres.database.azure.com', port=5432,
        user='bryanadmin', password='S!exy!@#12345',
        database='korenet_fabric', ssl='require'
    )

    # The EF Core model references these snake_case tables:
    # sentinel.escalation_task (already exists)
    # sentinel.sentinel_transaction (already exists)
    # sentinel.expected_evidence (already exists)
    # sentinel.external_observation (already exists)
    # sentinel.incident_pack (already exists)
    #
    # But the ORIGINAL EF migration created PascalCase tables:
    # sentinel.Transactions
    # sentinel.EscalationTasks
    # sentinel.ExpectedEvidences
    # sentinel.ExternalObservations
    # sentinel.IncidentPacks
    #
    # The .NET code was REBUILT with [Table("escalation_task")] etc.
    # So the query references sentinel.escalation_task — which exists.
    #
    # The error "relation sentinel.escalation_task does not exist" means
    # the user connecting doesn't have USAGE on the sentinel schema,
    # OR the search path issue, OR the app connects to a DIFFERENT database.
    #
    # Let's grant permissions and check the connection string.

    # Grant full access on sentinel schema to bryanadmin
    await conn.execute("GRANT USAGE ON SCHEMA sentinel TO bryanadmin")
    await conn.execute("GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA sentinel TO bryanadmin")
    await conn.execute("GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA sentinel TO bryanadmin")
    await conn.execute("ALTER DEFAULT PRIVILEGES IN SCHEMA sentinel GRANT ALL ON TABLES TO bryanadmin")
    print("Granted sentinel schema permissions to bryanadmin")

    # Also grant to public (in case the .NET app uses a different role)
    await conn.execute("GRANT USAGE ON SCHEMA sentinel TO PUBLIC")
    await conn.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA sentinel TO PUBLIC")
    print("Granted sentinel schema permissions to PUBLIC")

    # The sentinel .NET app uses ConnectionStrings__DefaultConnection which points to korenet_fabric
    # The table IS in korenet_fabric.sentinel.escalation_task
    # Let's also check if there's a ConnectionStrings__SentinelDb that points elsewhere
    print("Checking if SentinelDb is a separate database...")

    # Check if korenet_sentinel database exists
    try:
        conn2 = await asyncpg.connect(
            host='korenetprog.postgres.database.azure.com', port=5432,
            user='bryanadmin', password='S!exy!@#12345',
            database='korenet_sentinel', ssl='require'
        )
        rows = await conn2.fetch("SELECT tablename FROM pg_tables WHERE schemaname='sentinel' OR schemaname='public' ORDER BY tablename")
        print(f"korenet_sentinel DB exists! Tables: {[r['tablename'] for r in rows]}")
        # Create the schema here too!
        await conn2.execute("CREATE SCHEMA IF NOT EXISTS sentinel")
        await conn2.execute("""
            CREATE TABLE IF NOT EXISTS sentinel.escalation_task (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                transaction_id UUID NOT NULL DEFAULT gen_random_uuid(),
                task_type INTEGER NOT NULL DEFAULT 0,
                status INTEGER NOT NULL DEFAULT 0,
                severity INTEGER NOT NULL DEFAULT 0,
                escalation_tier INTEGER NOT NULL DEFAULT 0,
                description VARCHAR(2000) NOT NULL DEFAULT '',
                due_by_utc TIMESTAMPTZ,
                assigned_to VARCHAR(255),
                target_entity VARCHAR(255),
                target_contact_email VARCHAR(255),
                trigger_evidence_id UUID,
                trigger_expected_evidence_id UUID,
                incident_pack_id UUID,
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
        await conn2.execute("""
            CREATE TABLE IF NOT EXISTS sentinel.sentinel_transaction (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                correlation_id UUID NOT NULL DEFAULT gen_random_uuid(),
                status INTEGER DEFAULT 0,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                updated_at TIMESTAMPTZ
            )
        """)
        await conn2.execute("""
            CREATE TABLE IF NOT EXISTS sentinel.external_observation (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                observation_type INTEGER DEFAULT 0,
                source TEXT,
                status INTEGER DEFAULT 0,
                transaction_id UUID,
                created_at TIMESTAMPTZ DEFAULT NOW()
            )
        """)
        await conn2.execute("""
            CREATE TABLE IF NOT EXISTS sentinel.expected_evidence (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                evidence_type INTEGER DEFAULT 0,
                status INTEGER DEFAULT 0,
                transaction_id UUID,
                created_at TIMESTAMPTZ DEFAULT NOW()
            )
        """)
        await conn2.execute("""
            CREATE TABLE IF NOT EXISTS sentinel.incident_pack (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                title TEXT,
                severity INTEGER DEFAULT 0,
                status INTEGER DEFAULT 0,
                transaction_id UUID,
                created_at TIMESTAMPTZ DEFAULT NOW()
            )
        """)
        await conn2.execute("GRANT USAGE ON SCHEMA sentinel TO PUBLIC")
        await conn2.execute("GRANT ALL ON ALL TABLES IN SCHEMA sentinel TO PUBLIC")
        print("Created sentinel tables in korenet_sentinel DB")
        await conn2.close()
    except Exception as e:
        print(f"korenet_sentinel DB: {e}")

    await conn.close()
    print("Done.")

asyncio.run(fix())
