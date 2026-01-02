using System;
using System.Data;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.RetroOps.Idempotency
{
    public class SqlIdempotencyStore : IIdempotencyStore
    {
        private readonly string _connectionString;
        private readonly ILogger<SqlIdempotencyStore> _logger;
        private const string TableName = "RetroOpsIdempotency";
        private const string LockTableName = "RetroOpsIdempotencyLocks";

        public SqlIdempotencyStore(
            string connectionString,
            ILogger<SqlIdempotencyStore> logger)
        {
            _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
            _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        }

        public async Task EnsureTablesExistAsync(CancellationToken cancellationToken = default)
        {
            var createTablesSql = $@"
                IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = '{TableName}')
                BEGIN
                    CREATE TABLE {TableName} (
                        IdempotencyKey NVARCHAR(128) NOT NULL PRIMARY KEY,
                        CompletionHash NVARCHAR(128) NOT NULL,
                        CompletedAt DATETIME2 NOT NULL,
                        RunId NVARCHAR(64) NOT NULL,
                        IsComplete BIT NOT NULL DEFAULT 1,
                        CreatedAt DATETIME2 NOT NULL DEFAULT GETUTCDATE()
                    );
                    CREATE INDEX IX_{TableName}_RunId ON {TableName}(RunId);
                    CREATE INDEX IX_{TableName}_CompletedAt ON {TableName}(CompletedAt);
                END

                IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = '{LockTableName}')
                BEGIN
                    CREATE TABLE {LockTableName} (
                        LockKey NVARCHAR(128) NOT NULL PRIMARY KEY,
                        LockHolder NVARCHAR(256) NOT NULL,
                        AcquiredAt DATETIME2 NOT NULL DEFAULT GETUTCDATE(),
                        ExpiresAt DATETIME2 NOT NULL
                    );
                    CREATE INDEX IX_{LockTableName}_ExpiresAt ON {LockTableName}(ExpiresAt);
                END";

            await using var connection = new SqlConnection(_connectionString);
            await connection.OpenAsync(cancellationToken);
            await using var command = new SqlCommand(createTablesSql, connection);
            await command.ExecuteNonQueryAsync(cancellationToken);
        }

        public async Task<bool> AcquireLockAsync(string key, TimeSpan ttl, CancellationToken cancellationToken = default)
        {
            try
            {
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
                var expiresAt = DateTime.UtcNow.Add(ttl);

                var sql = $@"
                    BEGIN TRANSACTION;
                    
                    DELETE FROM {LockTableName} WHERE LockKey = @LockKey AND ExpiresAt < GETUTCDATE();
                    
                    IF NOT EXISTS (SELECT 1 FROM {LockTableName} WITH (UPDLOCK, HOLDLOCK) WHERE LockKey = @LockKey)
                    BEGIN
                        INSERT INTO {LockTableName} (LockKey, LockHolder, AcquiredAt, ExpiresAt)
                        VALUES (@LockKey, @LockHolder, GETUTCDATE(), @ExpiresAt);
                        SELECT 1;
                    END
                    ELSE
                    BEGIN
                        SELECT 0;
                    END
                    
                    COMMIT TRANSACTION;";

                await using var connection = new SqlConnection(_connectionString);
                await connection.OpenAsync(cancellationToken);
                await using var command = new SqlCommand(sql, connection);
                command.Parameters.AddWithValue("@LockKey", key);
                command.Parameters.AddWithValue("@LockHolder", lockHolder);
                command.Parameters.AddWithValue("@ExpiresAt", expiresAt);

                var result = await command.ExecuteScalarAsync(cancellationToken);
                var acquired = Convert.ToInt32(result) == 1;

                if (acquired)
                {
                    _logger.LogDebug("Acquired SQL idempotency lock for key {Key} with TTL {Ttl}", key, ttl);
                }
                else
                {
                    _logger.LogDebug("Failed to acquire SQL idempotency lock for key {Key} - already held", key);
                }

                return acquired;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error acquiring SQL idempotency lock for key {Key}", key);
                throw;
            }
        }

        public async Task ReleaseLockAsync(string key, CancellationToken cancellationToken = default)
        {
            try
            {
                var sql = $"DELETE FROM {LockTableName} WHERE LockKey = @LockKey";

                await using var connection = new SqlConnection(_connectionString);
                await connection.OpenAsync(cancellationToken);
                await using var command = new SqlCommand(sql, connection);
                command.Parameters.AddWithValue("@LockKey", key);

                await command.ExecuteNonQueryAsync(cancellationToken);
                _logger.LogDebug("Released SQL idempotency lock for key {Key}", key);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error releasing SQL idempotency lock for key {Key}", key);
                throw;
            }
        }

        public async Task MarkCompleteAsync(string key, string completionHash, DateTime completedAt, string runId, CancellationToken cancellationToken = default)
        {
            try
            {
                var sql = $@"
                    MERGE {TableName} AS target
                    USING (SELECT @IdempotencyKey AS IdempotencyKey) AS source
                    ON target.IdempotencyKey = source.IdempotencyKey
                    WHEN MATCHED THEN
                        UPDATE SET CompletionHash = @CompletionHash, CompletedAt = @CompletedAt, RunId = @RunId, IsComplete = 1
                    WHEN NOT MATCHED THEN
                        INSERT (IdempotencyKey, CompletionHash, CompletedAt, RunId, IsComplete)
                        VALUES (@IdempotencyKey, @CompletionHash, @CompletedAt, @RunId, 1);";

                await using var connection = new SqlConnection(_connectionString);
                await connection.OpenAsync(cancellationToken);
                await using var command = new SqlCommand(sql, connection);
                command.Parameters.AddWithValue("@IdempotencyKey", key);
                command.Parameters.AddWithValue("@CompletionHash", completionHash);
                command.Parameters.AddWithValue("@CompletedAt", completedAt.ToUniversalTime());
                command.Parameters.AddWithValue("@RunId", runId);

                await command.ExecuteNonQueryAsync(cancellationToken);
                _logger.LogInformation("Marked SQL idempotency key {Key} as complete with hash {Hash}", key, completionHash);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error marking SQL idempotency key {Key} as complete", key);
                throw;
            }
        }

        public async Task<IdempotencyRecord?> GetRecordAsync(string key, CancellationToken cancellationToken = default)
        {
            try
            {
                var sql = $"SELECT IdempotencyKey, CompletionHash, CompletedAt, RunId, IsComplete FROM {TableName} WHERE IdempotencyKey = @IdempotencyKey";

                await using var connection = new SqlConnection(_connectionString);
                await connection.OpenAsync(cancellationToken);
                await using var command = new SqlCommand(sql, connection);
                command.Parameters.AddWithValue("@IdempotencyKey", key);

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
                _logger.LogError(ex, "Error getting SQL idempotency record for key {Key}", key);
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
