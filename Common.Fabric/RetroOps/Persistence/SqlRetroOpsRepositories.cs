using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Guards;
using Common.Fabric.RetroOps.Models;
using Common.Fabric.RetroOps.Watchdog;
using Microsoft.Data.SqlClient;

namespace Common.Fabric.RetroOps.Persistence;

public sealed class SqlOpsRunRepository : IOpsRunRepository
{
    private readonly string _connectionString;
    private readonly SemaphoreSlim _initializationGate = new(1, 1);
    private bool _initialized;

    public SqlOpsRunRepository(string connectionString)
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

            const string sql = """
                IF OBJECT_ID(N'dbo.retro_ops_run_records', N'U') IS NULL
                CREATE TABLE dbo.retro_ops_run_records (
                    run_id NVARCHAR(450) NOT NULL PRIMARY KEY,
                    config_hash NVARCHAR(MAX) NOT NULL,
                    operator_id NVARCHAR(MAX) NOT NULL,
                    approver_id NVARCHAR(MAX) NULL,
                    created_at DATETIMEOFFSET NOT NULL,
                    armed_at DATETIMEOFFSET NULL,
                    executed_at DATETIMEOFFSET NULL,
                    completed_at DATETIMEOFFSET NULL,
                    status NVARCHAR(MAX) NOT NULL,
                    environment NVARCHAR(MAX) NOT NULL,
                    config_json NVARCHAR(MAX) NOT NULL,
                    updated_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
                );

                IF OBJECT_ID(N'dbo.retro_ops_run_approvals', N'U') IS NULL
                CREATE TABLE dbo.retro_ops_run_approvals (
                    run_id NVARCHAR(450) NOT NULL PRIMARY KEY,
                    config_hash NVARCHAR(MAX) NOT NULL,
                    approver_id NVARCHAR(MAX) NOT NULL,
                    approved_at DATETIMEOFFSET NOT NULL,
                    approval_type NVARCHAR(MAX) NOT NULL,
                    updated_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
                );
                """;

            await using var connection = new SqlConnection(_connectionString);
            await connection.OpenAsync(cancellationToken);
            await using var command = new SqlCommand(sql, connection);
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

        const string sql = """
            MERGE dbo.retro_ops_run_records AS t
            USING (SELECT @run_id AS run_id) AS s ON t.run_id = s.run_id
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
            """;

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = new SqlCommand(sql, connection);
        AddRunRecordParameters(command, record);
        await command.ExecuteNonQueryAsync(cancellationToken);
    }

    public async Task<OpsRunRecord?> GetRunRecordAsync(string runId, CancellationToken cancellationToken = default)
    {
        await EnsureTablesExistAsync(cancellationToken);

        const string sql = """
            SELECT TOP 1 run_id, config_hash, operator_id, approver_id, created_at, armed_at,
                   executed_at, completed_at, status, environment, config_json
            FROM retro_ops_run_records
            WHERE run_id = @run_id
            """;

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("run_id", runId);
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

        const string sql = """
            MERGE dbo.retro_ops_run_approvals AS t
            USING (SELECT @run_id AS run_id) AS s ON t.run_id = s.run_id
            WHEN MATCHED THEN UPDATE SET
                config_hash = @config_hash, approver_id = @approver_id,
                approved_at = @approved_at, approval_type = @approval_type,
                updated_at = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT (run_id, config_hash, approver_id, approved_at, approval_type, updated_at)
                VALUES (@run_id, @config_hash, @approver_id, @approved_at, @approval_type, SYSUTCDATETIME());
            """;

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("run_id", approval.RunId);
        command.Parameters.AddWithValue("config_hash", approval.ConfigHash);
        command.Parameters.AddWithValue("approver_id", approval.ApproverId);
        command.Parameters.AddWithValue("approved_at", approval.ApprovedAt);
        command.Parameters.AddWithValue("approval_type", approval.ApprovalType);
        await command.ExecuteNonQueryAsync(cancellationToken);
    }

    public async Task<OpsRunApproval?> GetApprovalAsync(string runId, CancellationToken cancellationToken = default)
    {
        await EnsureTablesExistAsync(cancellationToken);

        const string sql = """
            SELECT TOP 1 run_id, config_hash, approver_id, approved_at, approval_type
            FROM retro_ops_run_approvals
            WHERE run_id = @run_id
            """;

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("run_id", runId);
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

    private static void AddRunRecordParameters(SqlCommand command, OpsRunRecord record)
    {
        command.Parameters.AddWithValue("run_id", record.RunId);
        command.Parameters.AddWithValue("config_hash", record.ConfigHash);
        command.Parameters.AddWithValue("operator_id", record.OperatorId);
        command.Parameters.AddWithValue("approver_id", (object?)record.ApproverId ?? DBNull.Value);
        command.Parameters.AddWithValue("created_at", record.CreatedAt);
        command.Parameters.AddWithValue("armed_at", (object?)record.ArmedAt ?? DBNull.Value);
        command.Parameters.AddWithValue("executed_at", (object?)record.ExecutedAt ?? DBNull.Value);
        command.Parameters.AddWithValue("completed_at", (object?)record.CompletedAt ?? DBNull.Value);
        command.Parameters.AddWithValue("status", record.Status);
        command.Parameters.AddWithValue("environment", record.Environment);
        command.Parameters.AddWithValue("config_json", record.ConfigJson);
    }
}

public sealed class SqlTransactionRepository : ITransactionRepository
{
    private readonly string _connectionString;
    private readonly SemaphoreSlim _initializationGate = new(1, 1);
    private bool _initialized;
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);

    public SqlTransactionRepository(string connectionString)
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

            const string sql = """
                IF OBJECT_ID(N'dbo.retro_ops_transactions', N'U') IS NULL
                CREATE TABLE dbo.retro_ops_transactions (
                    tx_id NVARCHAR(450) NOT NULL PRIMARY KEY,
                    uetr NVARCHAR(MAX) NULL,
                    original_release_ts DATETIMEOFFSET NULL,
                    amount DECIMAL(18, 2) NULL,
                    currency NVARCHAR(MAX) NULL,
                    status NVARCHAR(MAX) NOT NULL,
                    visibility_status NVARCHAR(MAX) NOT NULL,
                    vault_id NVARCHAR(MAX) NULL,
                    beneficiary_account NVARCHAR(MAX) NULL,
                    beneficiary_name NVARCHAR(MAX) NULL,
                    originator_account NVARCHAR(MAX) NULL,
                    originator_name NVARCHAR(MAX) NULL,
                    swift_code NVARCHAR(MAX) NULL,
                    metadata_json NVARCHAR(MAX) NOT NULL DEFAULT '{}',
                    updated_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
                );

                IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_retro_ops_transactions_updated_at')
                    CREATE INDEX ix_retro_ops_transactions_updated_at ON dbo.retro_ops_transactions (updated_at);
                IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_retro_ops_transactions_status')
                    CREATE INDEX ix_retro_ops_transactions_status ON dbo.retro_ops_transactions (status, visibility_status);
                """;

            await using var connection = new SqlConnection(_connectionString);
            await connection.OpenAsync(cancellationToken);
            await using var command = new SqlCommand(sql, connection);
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

        const string sql = """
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

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("older_than", olderThan);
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

        const string sql = """
            SELECT TOP 1 tx_id, uetr, original_release_ts, amount, currency, status, visibility_status,
                   vault_id, beneficiary_account, beneficiary_name, originator_account,
                   originator_name, swift_code, metadata_json
            FROM retro_ops_transactions
            WHERE tx_id = @tx_id
            """;

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("tx_id", txId);
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);

        return await reader.ReadAsync(cancellationToken) ? MapTransaction(reader) : null;
    }

    public async Task UpdateTransactionStatusAsync(string txId, string status, string visibilityStatus, CancellationToken cancellationToken = default)
    {
        await EnsureTablesExistAsync(cancellationToken);

        const string sql = """
            MERGE dbo.retro_ops_transactions AS t
            USING (SELECT @tx_id AS tx_id) AS s ON t.tx_id = s.tx_id
            WHEN MATCHED THEN UPDATE SET
                status = @status, visibility_status = @visibility_status, updated_at = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT (tx_id, status, visibility_status, updated_at)
                VALUES (@tx_id, @status, @visibility_status, SYSUTCDATETIME());
            """;

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("tx_id", txId);
        command.Parameters.AddWithValue("status", status);
        command.Parameters.AddWithValue("visibility_status", visibilityStatus);
        await command.ExecuteNonQueryAsync(cancellationToken);
    }

    private static RetroOpsTransaction MapTransaction(SqlDataReader reader)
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