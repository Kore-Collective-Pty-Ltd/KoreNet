import psycopg2

conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com',
    port=5432,
    dbname='korenet_fabric',
    user='bryanadmin',
    password='S!exy!@#12345',
    sslmode='require'
)
conn.autocommit = True
cur = conn.cursor()

statements = [
    """
    CREATE TABLE IF NOT EXISTS liquidity_pools (
        id          BIGSERIAL PRIMARY KEY,
        pool_id     VARCHAR(100) NOT NULL,
        currency    VARCHAR(10)  NOT NULL,
        balance     NUMERIC(28,8) NOT NULL DEFAULT 0,
        updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT uq_liquidity_pools_pool_currency UNIQUE (pool_id, currency)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_liquidity_pools_pool_currency ON liquidity_pools (pool_id, currency)",
    """
    CREATE TABLE IF NOT EXISTS reserve_pools (
        id          BIGSERIAL PRIMARY KEY,
        pool_id     VARCHAR(100) NOT NULL,
        currency    VARCHAR(10)  NOT NULL,
        balance     NUMERIC(28,8) NOT NULL DEFAULT 0,
        updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT uq_reserve_pools_pool_currency UNIQUE (pool_id, currency)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_reserve_pools_pool_currency ON reserve_pools (pool_id, currency)",
    """
    CREATE TABLE IF NOT EXISTS vault_reserve_backing (
        id               BIGSERIAL PRIMARY KEY,
        vault_id         VARCHAR(100) NOT NULL,
        currency         VARCHAR(10)  NOT NULL,
        backing_amount   NUMERIC(28,8) NOT NULL DEFAULT 0,
        updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT uq_vault_reserve_backing UNIQUE (vault_id, currency)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_vault_reserve_backing_vault ON vault_reserve_backing (vault_id, currency)",
]

for stmt in statements:
    name = stmt.strip().split('\n')[0].strip()[:60]
    try:
        cur.execute(stmt)
        print(f'OK: {name}')
    except Exception as e:
        print(f'FAIL ({name}): {e}')

conn.close()
print('\nDone.')
