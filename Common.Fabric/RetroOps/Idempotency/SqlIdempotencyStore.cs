using System;
using System.Data;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;
using Npgsql;
using Microsoft.Extensions.Logging;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace Common.Fabric.RetroOps.Idempotency
{
    public class SqlIdempotencyStore : IIdempotencyStore
    {
        private readonly string _connectionString;
        private readonly ILogger<SqlIdempotencyStore> _logger;
        private const string TableName = "retro_ops_idempotency";
        private const string LockTableName = "retro_ops_idempotency_locks";

        public SqlIdempotencyStore(
            string connectionString,
            ILogger<SqlIdempotencyStore> logger)
        {
            _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString)); // Production: null guard
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
        }

        public async Task EnsureTablesExistAsync(CancellationToken cancellationToken = default)
        {
            var createTablesSql = KoreDb.IsSqlServer(KoreDb.Provider())
                ? $@"
                IF OBJECT_ID(N'dbo.{TableName}') IS NULL
                CREATE TABLE dbo.{TableName} (
                    idempotency_key NVARCHAR(128) NOT NULL PRIMARY KEY,
                    completion_hash NVARCHAR(128) NOT NULL,
                    completed_at DATETIME2 NOT NULL,
                    run_id NVARCHAR(64) NOT NULL,
                    is_complete BIT NOT NULL DEFAULT 1,
                    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
                );
                IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_{TableName}_run_id' AND object_id = OBJECT_ID('dbo.{TableName}')) AND OBJECTPROPERTY(OBJECT_ID('dbo.{TableName}'),'IsTable') = 1
                CREATE INDEX ix_{TableName}_run_id ON dbo.{TableName}(run_id);
                IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_{TableName}_completed_at' AND object_id = OBJECT_ID('dbo.{TableName}')) AND OBJECTPROPERTY(OBJECT_ID('dbo.{TableName}'),'IsTable') = 1
                CREATE INDEX ix_{TableName}_completed_at ON dbo.{TableName}(completed_at);

                IF OBJECT_ID(N'dbo.{LockTableName}') IS NULL
                CREATE TABLE dbo.{LockTableName} (
                    lock_key NVARCHAR(128) NOT NULL PRIMARY KEY,
                    lock_holder NVARCHAR(256) NOT NULL,
                    acquired_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
                    expires_at DATETIME2 NOT NULL
                );
                IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_{LockTableName}_expires_at' AND object_id = OBJECT_ID('dbo.{LockTableName}')) AND OBJECTPROPERTY(OBJECT_ID('dbo.{LockTableName}'),'IsTable') = 1
                CREATE INDEX ix_{LockTableName}_expires_at ON dbo.{LockTableName}(expires_at);"
                : $@"
                CREATE TABLE IF NOT EXISTS {TableName} (
                    idempotency_key VARCHAR(128) NOT NULL PRIMARY KEY,
                    completion_hash VARCHAR(128) NOT NULL,
                    completed_at TIMESTAMPTZ NOT NULL,
                    run_id VARCHAR(64) NOT NULL,
                    is_complete BOOLEAN NOT NULL DEFAULT TRUE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                CREATE INDEX IF NOT EXISTS ix_{TableName}_run_id ON {TableName}(run_id);
                CREATE INDEX IF NOT EXISTS ix_{TableName}_completed_at ON {TableName}(completed_at);

                CREATE TABLE IF NOT EXISTS {LockTableName} (
                    lock_key VARCHAR(128) NOT NULL PRIMARY KEY,
                    lock_holder VARCHAR(256) NOT NULL,
                    acquired_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    expires_at TIMESTAMPTZ NOT NULL
                );
                CREATE INDEX IF NOT EXISTS ix_{LockTableName}_expires_at ON {LockTableName}(expires_at);";

            await using var connection = KoreDb.CreateResolved(_connectionString);
            await connection.OpenAsync(cancellationToken);
            await using var command = connection.Command(createTablesSql);
            await command.ExecuteNonQueryAsync(cancellationToken);
        }

        public async Task<bool> AcquireLockAsync(string key, TimeSpan ttl, CancellationToken cancellationToken = default)
        {
            var lockHolder = $"HOLDER-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                var expiresAt = DateTime.UtcNow.Add(ttl);

                var sql = $@"
                    DELETE FROM {LockTableName} WHERE lock_key = @LockKey AND expires_at < NOW();

                    INSERT INTO {LockTableName} (lock_key, lock_holder, acquired_at, expires_at)
                    SELECT @LockKey, @LockHolder, NOW(), @ExpiresAt
                    WHERE NOT EXISTS (
                        SELECT 1 FROM {LockTableName} WHERE lock_key = @LockKey
                    );";

                await using var connection = KoreDb.CreateResolved(_connectionString);
                await connection.OpenAsync(cancellationToken);
                await using var command = connection.Command(KoreDb.Sql(sql, null, null));
                command.AddParam("@LockKey", key);
                command.AddParam("@LockHolder", lockHolder);
                command.AddParam("@ExpiresAt", expiresAt);

                var rowsAffected = await command.ExecuteNonQueryAsync(cancellationToken);
                var acquired = rowsAffected > 0;

                if (acquired)
                {
                    _logger.LogDebug("Acquired idempotency lock for key {Key} with TTL {Ttl}", key, ttl);
                }
                else
                {
                    _logger.LogDebug("Failed to acquire idempotency lock for key {Key} - already held", key);
                }

                return acquired;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error acquiring idempotency lock for key {Key}", key);
                throw;
            }
        }

        public async Task ReleaseLockAsync(string key, CancellationToken cancellationToken = default)
        {
            try
            {
                var sql = $"DELETE FROM {LockTableName} WHERE lock_key = @LockKey";

                await using var connection = KoreDb.CreateResolved(_connectionString);
                await connection.OpenAsync(cancellationToken);
                await using var command = connection.Command(KoreDb.Sql(sql, null, null));
                command.AddParam("@LockKey", key);

                await command.ExecuteNonQueryAsync(cancellationToken);
                _logger.LogDebug("Released idempotency lock for key {Key}", key);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error releasing idempotency lock for key {Key}", key);
                throw;
            }
        }

        public async Task MarkCompleteAsync(string key, string completionHash, DateTime completedAt, string runId, CancellationToken cancellationToken = default)
        {
            try
            {
                var sql = KoreDb.IsSqlServer(KoreDb.Provider())
                    ? $@"
                    MERGE dbo.{TableName} AS t
                    USING (SELECT @IdempotencyKey AS idempotency_key) AS s
                    ON t.idempotency_key = s.idempotency_key
                    WHEN MATCHED THEN UPDATE SET
                        completion_hash = @CompletionHash,
                        completed_at = @CompletedAt,
                        run_id = @RunId,
                        is_complete = 1
                    WHEN NOT MATCHED THEN INSERT (idempotency_key, completion_hash, completed_at, run_id, is_complete)
                        VALUES (@IdempotencyKey, @CompletionHash, @CompletedAt, @RunId, 1);"
                    : $@"
                    INSERT INTO {TableName} (idempotency_key, completion_hash, completed_at, run_id, is_complete)
                    VALUES (@IdempotencyKey, @CompletionHash, @CompletedAt, @RunId, TRUE)
                    ON CONFLICT (idempotency_key) DO UPDATE SET
                        completion_hash = EXCLUDED.completion_hash,
                        completed_at = EXCLUDED.completed_at,
                        run_id = EXCLUDED.run_id,
                        is_complete = TRUE;";

                await using var connection = KoreDb.CreateResolved(_connectionString);
                await connection.OpenAsync(cancellationToken);
                await using var command = connection.Command(sql);
                command.AddParam("@IdempotencyKey", key);
                command.AddParam("@CompletionHash", completionHash);
                command.AddParam("@CompletedAt", completedAt.ToUniversalTime());
                command.AddParam("@RunId", runId);

                await command.ExecuteNonQueryAsync(cancellationToken);
                _logger.LogInformation("Marked idempotency key {Key} as complete with hash {Hash}", key, completionHash);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error marking idempotency key {Key} as complete", key);
                throw;
            }
        }

        public async Task<IdempotencyRecord?> GetRecordAsync(string key, CancellationToken cancellationToken = default)
        {
            try
            {
                var sql = $"SELECT idempotency_key, completion_hash, completed_at, run_id, is_complete FROM {TableName} WHERE idempotency_key = @IdempotencyKey";

                await using var connection = KoreDb.CreateResolved(_connectionString);
                await connection.OpenAsync(cancellationToken);
                await using var command = connection.Command(KoreDb.Sql(sql, null, null));
                command.AddParam("@IdempotencyKey", key);

                await using var reader = await command.ExecuteReaderAsync(cancellationToken);
                if (await reader.ReadAsync(cancellationToken))
                {
                    return new IdempotencyRecord
                    {
                        Key = reader.GetString(0),
                        CompletionHash = reader.GetString(1),
                        CompletedAt = reader.GetDateTime(2),
                        RunId = reader.GetString(3),
                        IsComplete = reader.GetBoolean(4)
                    };
                }

                return null;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting idempotency record for key {Key}", key);
                throw;
            }
        }

        public async Task<bool> IsCompleteAsync(string key, CancellationToken cancellationToken = default)
        {
            var record = await GetRecordAsync(key, cancellationToken);
            return record?.IsComplete ?? false;
        }

        public string GenerateIdempotencyKey(string txId, string uetr, DateTime originalReleaseTs, decimal amount, string currency)
        {
            return IdempotencyKeyGenerator.Generate(txId, uetr, originalReleaseTs, amount, currency);
        }
    }
}
