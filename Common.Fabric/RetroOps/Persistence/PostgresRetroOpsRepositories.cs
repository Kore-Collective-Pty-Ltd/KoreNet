using System;
using System.Collections.Generic;
using System.Data.Common;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Guards;
using Common.Fabric.RetroOps.Models;
using Common.Fabric.RetroOps.Watchdog;
using KoreNet.Common.Persistence;

namespace Common.Fabric.RetroOps.Persistence;

public sealed class PostgresOpsRunRepository : IOpsRunRepository
{
    private readonly string _connectionString;
    private readonly SemaphoreSlim _initializationGate = new(1, 1);
    private bool _initialized;

    private static bool SqlServer => KoreDb.IsSqlServer(KoreDb.Provider());

    public PostgresOpsRunRepository(string connectionString)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
    }

    public async Task EnsureTablesExistAsync(CancellationToken cancellationToken = default)
    {
        if (_initialized)
        {
            return;
        }

        await _initializationGate.WaitAsync(cancellationToken);
        try
        {
            if (_initialized)
            {
                return;
            }

            var sql = SqlServer
                ? """
                IF OBJECT_ID(N'dbo.retro_ops_run_records', 'U') IS NULL
                CREATE TABLE dbo.retro_ops_run_records (
                    run_id nvarchar(450) PRIMARY KEY,
                    config_hash nvarchar(max) NOT NULL,
                    operator_id nvarchar(max) NOT NULL,
                    approver_id nvarchar(max) NULL,
                    created_at datetime2 NOT NULL,
                    armed_at datetime2 NULL,
                    executed_at datetime2 NULL,
                    completed_at datetime2 NULL,
                    status nvarchar(450) NOT NULL,
                    environment nvarchar(max) NOT NULL,
                    config_json nvarchar(max) NOT NULL,
                    updated_at datetime2 NOT NULL DEFAULT SYSUTCDATETIME()
                );

                IF OBJECT_ID(N'dbo.retro_ops_run_approvals', 'U') IS NULL
                CREATE TABLE dbo.retro_ops_run_approvals (
                    run_id nvarchar(450) PRIMARY KEY,
                    config_hash nvarchar(max) NOT NULL,
                    approver_id nvarchar(max) NOT NULL,
                    approved_at datetime2 NOT NULL,
                    approval_type nvarchar(max) NOT NULL,
                    updated_at datetime2 NOT NULL DEFAULT SYSUTCDATETIME()
                );
                """
                : """
                CREATE TABLE IF NOT EXISTS retro_ops_run_records (
                    run_id TEXT PRIMARY KEY,
                    config_hash TEXT NOT NULL,
                    operator_id TEXT NOT NULL,
                    approver_id TEXT NULL,
                    created_at TIMESTAMPTZ NOT NULL,
                    armed_at TIMESTAMPTZ NULL,
                    executed_at TIMESTAMPTZ NULL,
                    completed_at TIMESTAMPTZ NULL,
                    status TEXT NOT NULL,
                    environment TEXT NOT NULL,
                    config_json TEXT NOT NULL,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS retro_ops_run_approvals (
                    run_id TEXT PRIMARY KEY,
                    config_hash TEXT NOT NULL,
                    approver_id TEXT NOT NULL,
                    approved_at TIMESTAMPTZ NOT NULL,
                    approval_type TEXT NOT NULL,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                """;

            await using var connection = KoreDb.CreateResolved(_connectionString);
            await connection.OpenAsync(cancellationToken);
            await using var command = connection.Command(sql);
            await command.ExecuteNonQueryAsync(cancellationToken);
            _initialized = true;
        }
        finally
        {
            _initializationGate.Release();
        }
    }

    public async Task SaveRunRecordAsync(OpsRunRecord record, CancellationToken cancellationToken = default)
    {
        await EnsureTablesExistAsync(cancellationToken);

        var sql = SqlServer
            ? """
            MERGE dbo.retro_ops_run_records AS t
            USING (SELECT @run_id AS run_id) AS s
            ON t.run_id = s.run_id
            WHEN MATCHED THEN UPDATE SET
                config_hash = @config_hash, operator_id = @operator_id, approver_id = @approver_id,
                created_at = @created_at, armed_at = @armed_at, executed_at = @executed_at,
                completed_at = @completed_at, status = @status, environment = @environment,
                config_json = @config_json, updated_at = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT (
                run_id, config_hash, operator_id, approver_id, created_at, armed_at,
                executed_at, completed_at, status, environment, config_json, updated_at)
                VALUES (
                @run_id, @config_hash, @operator_id, @approver_id, @created_at, @armed_at,
                @executed_at, @completed_at, @status, @environment, @config_json, SYSUTCDATETIME());
            """
            : """
            INSERT INTO retro_ops_run_records (
                run_id, config_hash, operator_id, approver_id, created_at, armed_at,
                executed_at, completed_at, status, environment, config_json, updated_at)
            VALUES (
                @run_id, @config_hash, @operator_id, @approver_id, @created_at, @armed_at,
                @executed_at, @completed_at, @status, @environment, @config_json, NOW())
            ON CONFLICT (run_id) DO UPDATE SET
                config_hash = EXCLUDED.config_hash,
                operator_id = EXCLUDED.operator_id,
                approver_id = EXCLUDED.approver_id,
                created_at = EXCLUDED.created_at,
                armed_at = EXCLUDED.armed_at,
                executed_at = EXCLUDED.executed_at,
                completed_at = EXCLUDED.completed_at,
                status = EXCLUDED.status,
                environment = EXCLUDED.environment,
                config_json = EXCLUDED.config_json,
                updated_at = NOW()
            """;

        await using var connection = KoreDb.CreateResolved(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = connection.Command(sql);
        AddRunRecordParameters(command, record);
        await command.ExecuteNonQueryAsync(cancellationToken);
    }

    public async Task<OpsRunRecord?> GetRunRecordAsync(string runId, CancellationToken cancellationToken = default)
    {
        await EnsureTablesExistAsync(cancellationToken);

        var sql = SqlServer
            ? """
            SELECT TOP 1 run_id, config_hash, operator_id, approver_id, created_at, armed_at,
                   executed_at, completed_at, status, environment, config_json
            FROM dbo.retro_ops_run_records
            WHERE run_id = @run_id
            """
            : """
            SELECT run_id, config_hash, operator_id, approver_id, created_at, armed_at,
                   executed_at, completed_at, status, environment, config_json
            FROM retro_ops_run_records
            WHERE run_id = @run_id
            LIMIT 1
            """;

        await using var connection = KoreDb.CreateResolved(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = connection.Command(sql);
        command.AddParam("run_id", runId);
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);

        return await reader.ReadAsync(cancellationToken)
            ? new OpsRunRecord
            {
                RunId = reader.GetString(0),
                ConfigHash = reader.GetString(1),
                OperatorId = reader.GetString(2),
                ApproverId = reader.IsDBNull(3) ? null : reader.GetString(3),
                CreatedAt = reader.GetDateTime(4),
                ArmedAt = reader.IsDBNull(5) ? null : reader.GetDateTime(5),
                ExecutedAt = reader.IsDBNull(6) ? null : reader.GetDateTime(6),
                CompletedAt = reader.IsDBNull(7) ? null : reader.GetDateTime(7),
                Status = reader.GetString(8),
                Environment = reader.GetString(9),
                ConfigJson = reader.GetString(10)
            }
            : null;
    }

    public async Task SaveApprovalAsync(OpsRunApproval approval, CancellationToken cancellationToken = default)
    {
        await EnsureTablesExistAsync(cancellationToken);

        var sql = SqlServer
            ? """
            MERGE dbo.retro_ops_run_approvals AS t
            USING (SELECT @run_id AS run_id) AS s
            ON t.run_id = s.run_id
            WHEN MATCHED THEN UPDATE SET
                config_hash = @config_hash, approver_id = @approver_id,
                approved_at = @approved_at, approval_type = @approval_type,
                updated_at = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT (run_id, config_hash, approver_id, approved_at, approval_type, updated_at)
                VALUES (@run_id, @config_hash, @approver_id, @approved_at, @approval_type, SYSUTCDATETIME());
            """
            : """
            INSERT INTO retro_ops_run_approvals (run_id, config_hash, approver_id, approved_at, approval_type, updated_at)
            VALUES (@run_id, @config_hash, @approver_id, @approved_at, @approval_type, NOW())
            ON CONFLICT (run_id) DO UPDATE SET
                config_hash = EXCLUDED.config_hash,
                approver_id = EXCLUDED.approver_id,
                approved_at = EXCLUDED.approved_at,
                approval_type = EXCLUDED.approval_type,
                updated_at = NOW()
            """;

        await using var connection = KoreDb.CreateResolved(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = connection.Command(sql);
        command.AddParam("run_id", approval.RunId);
        command.AddParam("config_hash", approval.ConfigHash);
        command.AddParam("approver_id", approval.ApproverId);
        command.AddParam("approved_at", approval.ApprovedAt);
        command.AddParam("approval_type", approval.ApprovalType);
        await command.ExecuteNonQueryAsync(cancellationToken);
    }

    public async Task<OpsRunApproval?> GetApprovalAsync(string runId, CancellationToken cancellationToken = default)
    {
        await EnsureTablesExistAsync(cancellationToken);

        var sql = SqlServer
            ? """
            SELECT TOP 1 run_id, config_hash, approver_id, approved_at, approval_type
            FROM dbo.retro_ops_run_approvals
            WHERE run_id = @run_id
            """
            : """
            SELECT run_id, config_hash, approver_id, approved_at, approval_type
            FROM retro_ops_run_approvals
            WHERE run_id = @run_id
            LIMIT 1
            """;

        await using var connection = KoreDb.CreateResolved(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = connection.Command(sql);
        command.AddParam("run_id", runId);
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);

        return await reader.ReadAsync(cancellationToken)
            ? new OpsRunApproval
            {
                RunId = reader.GetString(0),
                ConfigHash = reader.GetString(1),
                ApproverId = reader.GetString(2),
                ApprovedAt = reader.GetDateTime(3),
                ApprovalType = reader.GetString(4)
            }
            : null;
    }

    private static void AddRunRecordParameters(DbCommand command, OpsRunRecord record)
    {
        command.AddParam("run_id", record.RunId);
        command.AddParam("config_hash", record.ConfigHash);
        command.AddParam("operator_id", record.OperatorId);
        command.AddParam("approver_id", (object?)record.ApproverId ?? DBNull.Value);
        command.AddParam("created_at", record.CreatedAt);
        command.AddParam("armed_at", (object?)record.ArmedAt ?? DBNull.Value);
        command.AddParam("executed_at", (object?)record.ExecutedAt ?? DBNull.Value);
        command.AddParam("completed_at", (object?)record.CompletedAt ?? DBNull.Value);
        command.AddParam("status", record.Status);
        command.AddParam("environment", record.Environment);
        command.AddParam("config_json", record.ConfigJson);
    }
}

public sealed class PostgresTransactionRepository : ITransactionRepository
{
    private readonly string _connectionString;
    private readonly SemaphoreSlim _initializationGate = new(1, 1);
    private bool _initialized;
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);

    private static bool SqlServer => KoreDb.IsSqlServer(KoreDb.Provider());

    public PostgresTransactionRepository(string connectionString)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
    }

    public async Task EnsureTablesExistAsync(CancellationToken cancellationToken = default)
    {
        if (_initialized)
        {
            return;
        }

        await _initializationGate.WaitAsync(cancellationToken);
        try
        {
            if (_initialized)
            {
                return;
            }

            var sql = SqlServer
                ? """
                IF OBJECT_ID(N'dbo.retro_ops_transactions', 'U') IS NULL
                CREATE TABLE dbo.retro_ops_transactions (
                    tx_id nvarchar(450) PRIMARY KEY,
                    uetr nvarchar(max) NULL,
                    original_release_ts datetime2 NULL,
                    amount decimal(18, 2) NULL,
                    currency nvarchar(max) NULL,
                    status nvarchar(450) NOT NULL,
                    visibility_status nvarchar(450) NOT NULL,
                    vault_id nvarchar(max) NULL,
                    beneficiary_account nvarchar(max) NULL,
                    beneficiary_name nvarchar(max) NULL,
                    originator_account nvarchar(max) NULL,
                    originator_name nvarchar(max) NULL,
                    swift_code nvarchar(max) NULL,
                    metadata_json nvarchar(max) NOT NULL DEFAULT '{}',
                    updated_at datetime2 NOT NULL DEFAULT SYSUTCDATETIME()
                );

                IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_retro_ops_transactions_updated_at' AND object_id = OBJECT_ID('dbo.retro_ops_transactions'))
                CREATE INDEX ix_retro_ops_transactions_updated_at
                    ON dbo.retro_ops_transactions (updated_at);
                IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_retro_ops_transactions_status' AND object_id = OBJECT_ID('dbo.retro_ops_transactions'))
                CREATE INDEX ix_retro_ops_transactions_status
                    ON dbo.retro_ops_transactions (status, visibility_status);
                """
                : """
                CREATE TABLE IF NOT EXISTS retro_ops_transactions (
                    tx_id TEXT PRIMARY KEY,
                    uetr TEXT NULL,
                    original_release_ts TIMESTAMPTZ NULL,
                    amount NUMERIC(18, 2) NULL,
                    currency TEXT NULL,
                    status TEXT NOT NULL,
                    visibility_status TEXT NOT NULL,
                    vault_id TEXT NULL,
                    beneficiary_account TEXT NULL,
                    beneficiary_name TEXT NULL,
                    originator_account TEXT NULL,
                    originator_name TEXT NULL,
                    swift_code TEXT NULL,
                    metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );

                CREATE INDEX IF NOT EXISTS ix_retro_ops_transactions_updated_at
                    ON retro_ops_transactions (updated_at);
                CREATE INDEX IF NOT EXISTS ix_retro_ops_transactions_status
                    ON retro_ops_transactions (status, visibility_status);
                """;

            await using var connection = KoreDb.CreateResolved(_connectionString);
            await connection.OpenAsync(cancellationToken);
            await using var command = connection.Command(sql);
            await command.ExecuteNonQueryAsync(cancellationToken);
            _initialized = true;
        }
        finally
        {
            _initializationGate.Release();
        }
    }

    public async Task<List<RetroOpsTransaction>> GetStuckTransactionsAsync(DateTime olderThan, CancellationToken cancellationToken = default)
    {
        await EnsureTablesExistAsync(cancellationToken);

        var sql = SqlServer
            ? """
            SELECT tx_id, uetr, original_release_ts, amount, currency, status, visibility_status,
                   vault_id, beneficiary_account, beneficiary_name, originator_account,
                   originator_name, swift_code, metadata_json
            FROM dbo.retro_ops_transactions
            WHERE updated_at <= @older_than
              AND status NOT IN ('completed', 'reconciled', 'settled')
              AND visibility_status NOT IN ('reconciled', 'visible')
            ORDER BY updated_at ASC
            """
            : """
            SELECT tx_id, uetr, original_release_ts, amount, currency, status, visibility_status,
                   vault_id, beneficiary_account, beneficiary_name, originator_account,
                   originator_name, swift_code, metadata_json
            FROM retro_ops_transactions
            WHERE updated_at <= @older_than
              AND status NOT IN ('completed', 'reconciled', 'settled')
              AND visibility_status NOT IN ('reconciled', 'visible')
            ORDER BY updated_at ASC
            """;

        var results = new List<RetroOpsTransaction>();

        await using var connection = KoreDb.CreateResolved(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = connection.Command(sql);
        command.AddParam("older_than", olderThan);
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);

        while (await reader.ReadAsync(cancellationToken))
        {
            results.Add(MapTransaction(reader));
        }

        return results;
    }

    public async Task<RetroOpsTransaction?> GetTransactionAsync(string txId, CancellationToken cancellationToken = default)
    {
        await EnsureTablesExistAsync(cancellationToken);

        var sql = SqlServer
            ? """
            SELECT TOP 1 tx_id, uetr, original_release_ts, amount, currency, status, visibility_status,
                   vault_id, beneficiary_account, beneficiary_name, originator_account,
                   originator_name, swift_code, metadata_json
            FROM dbo.retro_ops_transactions
            WHERE tx_id = @tx_id
            """
            : """
            SELECT tx_id, uetr, original_release_ts, amount, currency, status, visibility_status,
                   vault_id, beneficiary_account, beneficiary_name, originator_account,
                   originator_name, swift_code, metadata_json
            FROM retro_ops_transactions
            WHERE tx_id = @tx_id
            LIMIT 1
            """;

        await using var connection = KoreDb.CreateResolved(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = connection.Command(sql);
        command.AddParam("tx_id", txId);
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);

        return await reader.ReadAsync(cancellationToken) ? MapTransaction(reader) : null;
    }

    public async Task UpdateTransactionStatusAsync(string txId, string status, string visibilityStatus, CancellationToken cancellationToken = default)
    {
        await EnsureTablesExistAsync(cancellationToken);

        var sql = SqlServer
            ? """
            MERGE dbo.retro_ops_transactions AS t
            USING (SELECT @tx_id AS tx_id) AS s
            ON t.tx_id = s.tx_id
            WHEN MATCHED THEN UPDATE SET
                status = @status, visibility_status = @visibility_status,
                updated_at = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT (tx_id, status, visibility_status, updated_at)
                VALUES (@tx_id, @status, @visibility_status, SYSUTCDATETIME());
            """
            : """
            INSERT INTO retro_ops_transactions (tx_id, status, visibility_status, updated_at)
            VALUES (@tx_id, @status, @visibility_status, NOW())
            ON CONFLICT (tx_id) DO UPDATE SET
                status = EXCLUDED.status,
                visibility_status = EXCLUDED.visibility_status,
                updated_at = NOW()
            """;

        await using var connection = KoreDb.CreateResolved(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = connection.Command(sql);
        command.AddParam("tx_id", txId);
        command.AddParam("status", status);
        command.AddParam("visibility_status", visibilityStatus);
        await command.ExecuteNonQueryAsync(cancellationToken);
    }

    private static RetroOpsTransaction MapTransaction(DbDataReader reader)
    {
        var metadataJson = reader.IsDBNull(13) ? null : reader.GetString(13);
        var metadata = string.IsNullOrWhiteSpace(metadataJson)
            ? new Dictionary<string, object>()
            : JsonSerializer.Deserialize<Dictionary<string, object>>(metadataJson, JsonOptions) ?? new Dictionary<string, object>();

        return new RetroOpsTransaction
        {
            TxId = reader.GetString(0),
            Uetr = reader.IsDBNull(1) ? string.Empty : reader.GetString(1),
            OriginalReleaseTs = reader.IsDBNull(2) ? DateTime.MinValue : reader.GetDateTime(2),
            Amount = reader.IsDBNull(3) ? 0m : reader.GetDecimal(3),
            Currency = reader.IsDBNull(4) ? string.Empty : reader.GetString(4),
            Status = reader.GetString(5),
            VisibilityStatus = reader.GetString(6),
            VaultId = reader.IsDBNull(7) ? string.Empty : reader.GetString(7),
            BeneficiaryAccount = reader.IsDBNull(8) ? string.Empty : reader.GetString(8),
            BeneficiaryName = reader.IsDBNull(9) ? string.Empty : reader.GetString(9),
            OriginatorAccount = reader.IsDBNull(10) ? string.Empty : reader.GetString(10),
            OriginatorName = reader.IsDBNull(11) ? string.Empty : reader.GetString(11),
            SwiftCode = reader.IsDBNull(12) ? string.Empty : reader.GetString(12),
            Metadata = metadata
        };
    }
}
