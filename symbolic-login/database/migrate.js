const sql = require('mssql');
require('dotenv').config();

// DATABASE_URL may be an ADO string or mssql:// URL; PostgreSQL DSNs fail closed.
function buildSqlConfig() {
  const url = process.env.DATABASE_URL || '';
  if (/^postgres(ql)?:\/\//i.test(url)) {
    throw new Error('PostgreSQL DSN rejected — Azure SQL/SQL Server only');
  }
  if (url) {
    return url;
  }
  return {
    server: process.env.DB_HOST || '',
    port: parseInt(process.env.DB_PORT || '1433', 10),
    user: process.env.DB_USER,
    password: process.env.DB_PASS,
    database: process.env.DB_NAME || 'KoreNetProd',
    options: { encrypt: true, trustServerCertificate: false },
  };
}

const poolPromise = sql.connect(buildSqlConfig());

// T-SQL migrations. Separate batches: CREATE OR ALTER TRIGGER/PROCEDURE must be
// the first statement in a batch, so the array order matters.
const migrationBatches = [
  // Users table
  `IF OBJECT_ID(N'dbo.users', N'U') IS NULL
   CREATE TABLE dbo.users (
    id INT IDENTITY(1,1) PRIMARY KEY,
    email NVARCHAR(255) NOT NULL,
    password_hash NVARCHAR(255) NOT NULL,
    first_name NVARCHAR(100) NOT NULL,
    last_name NVARCHAR(100) NOT NULL,
    role NVARCHAR(50) DEFAULT 'user' CHECK (role IN ('admin', 'settlement_manager', 'user')),
    is_active BIT DEFAULT 1,
    created_at DATETIME2 DEFAULT SYSUTCDATETIME(),
    updated_at DATETIME2 DEFAULT SYSUTCDATETIME(),
    last_login DATETIME2 NULL,
    failed_login_attempts INT DEFAULT 0,
    account_locked_until DATETIME2 NULL,
    blockchain_did NVARCHAR(255) NULL,
    settlement_permissions NVARCHAR(MAX) DEFAULT '{}',
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT email_format CHECK (email LIKE '%_@_%._%' AND email NOT LIKE '% %')
   );`,

  // Refresh tokens table
  `IF OBJECT_ID(N'dbo.refresh_tokens', N'U') IS NULL
   CREATE TABLE dbo.refresh_tokens (
    id INT IDENTITY(1,1) PRIMARY KEY,
    user_id INT REFERENCES dbo.users(id) ON DELETE CASCADE,
    token NVARCHAR(850) NOT NULL,
    expires_at DATETIME2 NOT NULL,
    created_at DATETIME2 DEFAULT SYSUTCDATETIME()
   );`,
  `IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'uq_refresh_tokens_token' AND object_id = OBJECT_ID('dbo.refresh_tokens'))
   CREATE UNIQUE INDEX uq_refresh_tokens_token ON dbo.refresh_tokens(token);`,

  // Audit logs table
  `IF OBJECT_ID(N'dbo.audit_logs', N'U') IS NULL
   CREATE TABLE dbo.audit_logs (
    id INT IDENTITY(1,1) PRIMARY KEY,
    action NVARCHAR(100) NOT NULL,
    user_id INT REFERENCES dbo.users(id) ON DELETE SET NULL,
    details NVARCHAR(MAX) NULL,
    timestamp DATETIME2 DEFAULT SYSUTCDATETIME(),
    ip_address NVARCHAR(45) NULL,
    user_agent NVARCHAR(MAX) NULL
   );`,

  // User sessions table for active session tracking
  `IF OBJECT_ID(N'dbo.user_sessions', N'U') IS NULL
   CREATE TABLE dbo.user_sessions (
    id INT IDENTITY(1,1) PRIMARY KEY,
    user_id INT REFERENCES dbo.users(id) ON DELETE CASCADE,
    session_token NVARCHAR(255) NOT NULL,
    ip_address NVARCHAR(45) NULL,
    user_agent NVARCHAR(MAX) NULL,
    created_at DATETIME2 DEFAULT SYSUTCDATETIME(),
    last_activity DATETIME2 DEFAULT SYSUTCDATETIME(),
    expires_at DATETIME2 NOT NULL,
    is_active BIT DEFAULT 1,
    CONSTRAINT uq_user_sessions_token UNIQUE (session_token)
   );`,

  // Settlement permissions table for granular control
  `IF OBJECT_ID(N'dbo.settlement_permissions', N'U') IS NULL
   CREATE TABLE dbo.settlement_permissions (
    id INT IDENTITY(1,1) PRIMARY KEY,
    user_id INT REFERENCES dbo.users(id) ON DELETE CASCADE,
    permission_type NVARCHAR(100) NOT NULL,
    resource_id NVARCHAR(255) NULL,
    granted_by INT REFERENCES dbo.users(id),
    granted_at DATETIME2 DEFAULT SYSUTCDATETIME(),
    expires_at DATETIME2 NULL,
    is_active BIT DEFAULT 1,
    CONSTRAINT uq_settlement_perm UNIQUE (user_id, permission_type, resource_id)
   );`,
];

const indexBatches = [
  ['idx_users_email', 'users', 'email'],
  ['idx_users_role', 'users', 'role'],
  ['idx_users_is_active', 'users', 'is_active'],
  ['idx_users_last_login', 'users', 'last_login'],
  ['idx_refresh_tokens_user_id', 'refresh_tokens', 'user_id'],
  ['idx_refresh_tokens_expires_at', 'refresh_tokens', 'expires_at'],
  ['idx_audit_logs_user_id', 'audit_logs', 'user_id'],
  ['idx_audit_logs_action', 'audit_logs', 'action'],
  ['idx_audit_logs_timestamp', 'audit_logs', 'timestamp'],
  ['idx_user_sessions_user_id', 'user_sessions', 'user_id'],
  ['idx_user_sessions_token', 'user_sessions', 'session_token'],
  ['idx_user_sessions_active', 'user_sessions', 'is_active'],
  ['idx_settlement_permissions_user_id', 'settlement_permissions', 'user_id'],
  ['idx_settlement_permissions_type', 'settlement_permissions', 'permission_type'],
].map(([name, table, col]) =>
  `IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = '${name}' AND object_id = OBJECT_ID('dbo.${table}'))
   CREATE INDEX ${name} ON dbo.${table}(${col});`
);

const programmabilityBatches = [
  // updated_at trigger
  `CREATE OR ALTER TRIGGER dbo.update_users_updated_at
   ON dbo.users
   AFTER UPDATE
   AS
   BEGIN
    SET NOCOUNT ON;
    UPDATE u SET updated_at = SYSUTCDATETIME()
    FROM dbo.users u
    INNER JOIN inserted i ON u.id = i.id;
   END;`,

  // Clean up expired tokens procedure
  `CREATE OR ALTER PROCEDURE dbo.cleanup_expired_tokens
   AS
   BEGIN
    SET NOCOUNT ON;
    DELETE FROM dbo.refresh_tokens WHERE expires_at < SYSUTCDATETIME();
    DELETE FROM dbo.user_sessions WHERE expires_at < SYSUTCDATETIME();
   END;`,
];

async function runMigrations() {
  console.log('Running database migrations (SQL Server)...');

  const pool = await poolPromise;
  try {
    for (const batch of [...migrationBatches, ...indexBatches, ...programmabilityBatches]) {
      await pool.request().batch(batch);
    }
    console.log('Database migrations completed successfully');

    // Verify tables were created
    const tablesResult = await pool.request().query(`
      SELECT TABLE_NAME
      FROM INFORMATION_SCHEMA.TABLES
      WHERE TABLE_SCHEMA = 'dbo'
      AND TABLE_NAME IN ('users', 'refresh_tokens', 'audit_logs', 'user_sessions', 'settlement_permissions')
      ORDER BY TABLE_NAME
    `);

    console.log('Created tables:', tablesResult.recordset.map(row => row.TABLE_NAME));

  } catch (error) {
    console.error('Migration failed:', error);
    throw error;
  } finally {
    await pool.close();
  }
}

if (require.main === module) {
  runMigrations()
    .then(() => {
      console.log('Migration completed');
      process.exit(0);
    })
    .catch((error) => {
      console.error('Migration failed:', error);
      process.exit(1);
    });
}

module.exports = { runMigrations };
