using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Logging;

namespace OnOffRamp.Module.Services;

/// <summary>
/// Durable state store for On/Off-Ramp domain state backed by Azure SQL:
/// orders, user payment methods, linked bank accounts, user limits, KYC
/// status and webhook subscriptions. Uses the same migration-free
/// "CREATE TABLE IF NOT EXISTS" pattern as <see cref="SqlOnOffRampQuoteStore"/>
/// — no EF migrations required.
///
/// Multi-replica safety: limit consumption is enforced atomically in the
/// database (single UPDATE ... WHERE with the limit predicate in the WHERE
/// clause), so two replicas cannot both pass the same daily/monthly ceiling.
/// </summary>
internal sealed class SqlOnOffRampStateStore
{
    private readonly string _connectionString;
    private readonly ILogger _logger;
    private readonly SemaphoreSlim _initGate = new(1, 1);
    private bool _initialized;

    public SqlOnOffRampStateStore(string connectionString, ILogger logger)
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    private async Task EnsureTablesAsync(CancellationToken cancellationToken)
    {
        if (_initialized) return;
        await _initGate.WaitAsync(cancellationToken);
        try
        {
            if (_initialized) return;
            const string ddl = """
                IF OBJECT_ID('dbo.onofframp_orders', 'U') IS NULL
                CREATE TABLE dbo.onofframp_orders (
                    order_id NVARCHAR(80) NOT NULL PRIMARY KEY,
                    kind NVARCHAR(10) NOT NULL,
                    user_id NVARCHAR(128) NOT NULL,
                    status NVARCHAR(40) NOT NULL,
                    payload NVARCHAR(MAX) NOT NULL,
                    created_at DATETIMEOFFSET NOT NULL,
                    updated_at DATETIMEOFFSET NOT NULL
                );
                IF OBJECT_ID('dbo.onofframp_payment_methods', 'U') IS NULL
                CREATE TABLE dbo.onofframp_payment_methods (
                    method_id NVARCHAR(80) NOT NULL PRIMARY KEY,
                    user_id NVARCHAR(128) NOT NULL,
                    payload NVARCHAR(MAX) NOT NULL,
                    created_at DATETIMEOFFSET NOT NULL
                );
                IF OBJECT_ID('dbo.onofframp_bank_accounts', 'U') IS NULL
                CREATE TABLE dbo.onofframp_bank_accounts (
                    account_id NVARCHAR(80) NOT NULL PRIMARY KEY,
                    user_id NVARCHAR(128) NOT NULL,
                    payload NVARCHAR(MAX) NOT NULL,
                    created_at DATETIMEOFFSET NOT NULL,
                    updated_at DATETIMEOFFSET NOT NULL
                );
                IF OBJECT_ID('dbo.onofframp_user_limits', 'U') IS NULL
                CREATE TABLE dbo.onofframp_user_limits (
                    user_id NVARCHAR(128) NOT NULL PRIMARY KEY,
                    payload NVARCHAR(MAX) NOT NULL,
                    updated_at DATETIMEOFFSET NOT NULL
                );
                IF OBJECT_ID('dbo.onofframp_kyc', 'U') IS NULL
                CREATE TABLE dbo.onofframp_kyc (
                    user_id NVARCHAR(128) NOT NULL PRIMARY KEY,
                    payload NVARCHAR(MAX) NOT NULL,
                    updated_at DATETIMEOFFSET NOT NULL
                );
                IF OBJECT_ID('dbo.onofframp_webhooks', 'U') IS NULL
                CREATE TABLE dbo.onofframp_webhooks (
                    webhook_id NVARCHAR(80) NOT NULL PRIMARY KEY,
                    user_id NVARCHAR(128) NOT NULL,
                    payload NVARCHAR(MAX) NOT NULL,
                    created_at DATETIMEOFFSET NOT NULL
                );
                """;
            await using var connection = new SqlConnection(_connectionString);
            await connection.OpenAsync(cancellationToken);
            await using var command = new SqlCommand(ddl, connection);
            await command.ExecuteNonQueryAsync(cancellationToken);
            _initialized = true;
        }
        finally
        {
            _initGate.Release();
        }
    }

    private async Task<SqlConnection> OpenAsync(CancellationToken cancellationToken)
    {
        await EnsureTablesAsync(cancellationToken);
        var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        return connection;
    }

    // ---------------- generic document primitives ----------------

    public async Task UpsertAsync(string table, string keyColumn, string key, string userId, string payloadJson, CancellationToken cancellationToken = default)
    {
        var sql = $"""
            MERGE {table} AS t
            USING (SELECT @k AS k) AS s ON t.{keyColumn} = s.k
            WHEN MATCHED THEN UPDATE SET user_id = @u, payload = @p, updated_at = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT ({keyColumn}, user_id, payload, created_at, updated_at)
                VALUES (@k, @u, @p, SYSUTCDATETIME(), SYSUTCDATETIME());
            """;
        // tables without updated_at use the insert-only variant
        if (table is "dbo.onofframp_payment_methods" or "dbo.onofframp_webhooks")
        {
            sql = $"""
                MERGE {table} AS t
                USING (SELECT @k AS k) AS s ON t.{keyColumn} = s.k
                WHEN MATCHED THEN UPDATE SET user_id = @u, payload = @p
                WHEN NOT MATCHED THEN INSERT ({keyColumn}, user_id, payload, created_at)
                    VALUES (@k, @u, @p, SYSUTCDATETIME());
                """;
        }
        await using var connection = await OpenAsync(cancellationToken);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("k", key);
        command.Parameters.AddWithValue("u", userId);
        command.Parameters.AddWithValue("p", payloadJson);
        await command.ExecuteNonQueryAsync(cancellationToken);
    }

    public async Task<string?> GetPayloadAsync(string table, string keyColumn, string key, CancellationToken cancellationToken = default)
    {
        await using var connection = await OpenAsync(cancellationToken);
        await using var command = new SqlCommand($"SELECT payload FROM {table} WHERE {keyColumn} = @k", connection);
        command.Parameters.AddWithValue("k", key);
        var result = await command.ExecuteScalarAsync(cancellationToken);
        return result as string;
    }

    public async Task<IReadOnlyList<(string Key, string Payload)>> GetByUserAsync(string table, string keyColumn, string userId, CancellationToken cancellationToken = default)
    {
        await using var connection = await OpenAsync(cancellationToken);
        await using var command = new SqlCommand($"SELECT {keyColumn}, payload FROM {table} WHERE user_id = @u", connection);
        command.Parameters.AddWithValue("u", userId);
        var rows = new List<(string, string)>();
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        while (await reader.ReadAsync(cancellationToken))
            rows.Add((reader.GetString(0), reader.GetString(1)));
        return rows;
    }

    public async Task<bool> DeleteAsync(string table, string keyColumn, string key, CancellationToken cancellationToken = default)
    {
        await using var connection = await OpenAsync(cancellationToken);
        await using var command = new SqlCommand($"DELETE FROM {table} WHERE {keyColumn} = @k", connection);
        command.Parameters.AddWithValue("k", key);
        return await command.ExecuteNonQueryAsync(cancellationToken) > 0;
    }

    public async Task<bool> DeleteOwnedAsync(string table, string keyColumn, string key, string userId, CancellationToken cancellationToken = default)
    {
        await using var connection = await OpenAsync(cancellationToken);
        await using var command = new SqlCommand($"DELETE FROM {table} WHERE {keyColumn} = @k AND user_id = @u", connection);
        command.Parameters.AddWithValue("k", key);
        command.Parameters.AddWithValue("u", userId);
        return await command.ExecuteNonQueryAsync(cancellationToken) > 0;
    }

    // ---------------- orders ----------------

    public async Task InsertOrderAsync(string orderId, string kind, string userId, string status, string payloadJson, CancellationToken cancellationToken = default)
    {
        const string sql = """
            INSERT INTO dbo.onofframp_orders (order_id, kind, user_id, status, payload, created_at, updated_at)
            VALUES (@k, @kind, @u, @s, @p, SYSUTCDATETIME(), SYSUTCDATETIME());
            """;
        await using var connection = await OpenAsync(cancellationToken);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("k", orderId);
        command.Parameters.AddWithValue("kind", kind);
        command.Parameters.AddWithValue("u", userId);
        command.Parameters.AddWithValue("s", status);
        command.Parameters.AddWithValue("p", payloadJson);
        await command.ExecuteNonQueryAsync(cancellationToken);
    }

    public async Task<IReadOnlyList<(string OrderId, string Payload, DateTimeOffset CreatedAt)>> GetOrdersByUserAsync(string kind, string userId, int limit, CancellationToken cancellationToken = default)
    {
        await using var connection = await OpenAsync(cancellationToken);
        await using var command = new SqlCommand(
            "SELECT TOP (@lim) order_id, payload, created_at FROM dbo.onofframp_orders WHERE kind = @kind AND user_id = @u ORDER BY created_at DESC", connection);
        command.Parameters.AddWithValue("lim", limit);
        command.Parameters.AddWithValue("kind", kind);
        command.Parameters.AddWithValue("u", userId);
        var rows = new List<(string, string, DateTimeOffset)>();
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        while (await reader.ReadAsync(cancellationToken))
            rows.Add((reader.GetString(0), reader.GetString(1), reader.GetDateTimeOffset(2)));
        return rows;
    }

    // ---------------- atomic limit consumption ----------------

    /// <summary>
    /// Atomically add amount to the user's daily/monthly usage iff neither
    /// ceiling is breached. Returns true when the consumption was committed.
    /// Creates the limits row on first use with the supplied seed payload.
    /// </summary>
    public async Task<bool> TryConsumeLimitsAsync(string userId, decimal amount, string seedPayloadJson, CancellationToken cancellationToken = default)
    {
        await using var connection = await OpenAsync(cancellationToken);

        // Ensure the row exists (idempotent seed).
        const string seedSql = """
            IF NOT EXISTS (SELECT 1 FROM dbo.onofframp_user_limits WHERE user_id = @u)
                INSERT INTO dbo.onofframp_user_limits (user_id, payload, updated_at)
                VALUES (@u, @seed, SYSUTCDATETIME());
            """;
        await using (var seed = new SqlCommand(seedSql, connection))
        {
            seed.Parameters.AddWithValue("u", userId);
            seed.Parameters.AddWithValue("seed", seedPayloadJson);
            await seed.ExecuteNonQueryAsync(cancellationToken);
        }

        // Atomic consumption: the predicate lives in the WHERE clause, so a
        // breaching update matches zero rows and nothing is mutated. The usage
        // counters are stored as real columns shadowed into the JSON payload by
        // the caller on read — to keep this store JSON-agnostic the atomic
        // arithmetic happens on payload-extracted values via JSON_VALUE.
        const string consumeSql = """
            UPDATE dbo.onofframp_user_limits
            SET payload = JSON_MODIFY(JSON_MODIFY(payload, '$.DailyUsed',
                        CAST(JSON_VALUE(payload, '$.DailyUsed') AS DECIMAL(38,8)) + @amt),
                    '$.MonthlyUsed',
                        CAST(JSON_VALUE(payload, '$.MonthlyUsed') AS DECIMAL(38,8)) + @amt),
                updated_at = SYSUTCDATETIME()
            WHERE user_id = @u
              AND CAST(JSON_VALUE(payload, '$.DailyUsed') AS DECIMAL(38,8)) + @amt <= CAST(JSON_VALUE(payload, '$.DailyLimit') AS DECIMAL(38,8))
              AND CAST(JSON_VALUE(payload, '$.MonthlyUsed') AS DECIMAL(38,8)) + @amt <= CAST(JSON_VALUE(payload, '$.MonthlyLimit') AS DECIMAL(38,8));
            """;
        await using var command = new SqlCommand(consumeSql, connection);
        command.Parameters.AddWithValue("u", userId);
        command.Parameters.AddWithValue("amt", amount);
        return await command.ExecuteNonQueryAsync(cancellationToken) > 0;
    }

    /// <summary>Compensating reversal of a previously committed consumption.</summary>
    public async Task RevertLimitConsumptionAsync(string userId, decimal amount, CancellationToken cancellationToken = default)
    {
        const string sql = """
            UPDATE dbo.onofframp_user_limits
            SET payload = JSON_MODIFY(JSON_MODIFY(payload, '$.DailyUsed',
                        CAST(JSON_VALUE(payload, '$.DailyUsed') AS DECIMAL(38,8)) - @amt),
                    '$.MonthlyUsed',
                        CAST(JSON_VALUE(payload, '$.MonthlyUsed') AS DECIMAL(38,8)) - @amt),
                updated_at = SYSUTCDATETIME()
            WHERE user_id = @u;
            """;
        await using var connection = await OpenAsync(cancellationToken);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("u", userId);
        command.Parameters.AddWithValue("amt", amount);
        await command.ExecuteNonQueryAsync(cancellationToken);
    }
}
