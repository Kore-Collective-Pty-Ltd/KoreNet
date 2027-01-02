using System.Text.Json;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Logging;

namespace OnOffRamp.Module.Services;

/// <summary>
/// Durable quote store for On/Off-Ramp quotes backed by Azure SQL.
/// Uses the same migration-free "CREATE TABLE IF NOT EXISTS" pattern as
/// Common.Fabric.Persistence.SqlJsonStateStore — no EF migrations required.
///
/// Consume-once semantics are enforced atomically: a single
/// UPDATE ... OUTPUT statement flips used=0 → used=1 only when the quote is
/// unconsumed and unexpired, so concurrent redeemers cannot both succeed.
/// </summary>
internal sealed class SqlOnOffRampQuoteStore
{
    private const string TableName = "dbo.onofframp_quotes";
    private readonly string _connectionString;
    private readonly ILogger _logger;
    private readonly SemaphoreSlim _initGate = new(1, 1);
    private bool _initialized;

    private SqlOnOffRampQuoteStore(string connectionString, ILogger logger)
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    /// <summary>
    /// Resolves the Fabric SQL connection string from configuration or the
    /// environment (same key order as Common.Fabric.Persistence.SqlJsonStateStore).
    /// Returns null when no connection string is configured.
    /// </summary>
    public static SqlOnOffRampQuoteStore? TryCreate(Microsoft.Extensions.Configuration.IConfiguration configuration, ILogger logger)
    {
        var connectionString = ResolveConnectionString(configuration);
        return string.IsNullOrWhiteSpace(connectionString) ? null : new SqlOnOffRampQuoteStore(connectionString, logger);
    }

    /// <summary>
    /// Resolves the Fabric SQL connection string from configuration or the
    /// environment. Returns null when no connection string is configured.
    /// </summary>
    public static string? ResolveConnectionString(Microsoft.Extensions.Configuration.IConfiguration configuration)
    {
        ArgumentNullException.ThrowIfNull(configuration);

        var connectionString = configuration.GetConnectionString("FabricSqlDb")
            ?? configuration.GetConnectionString("FabricDb");
        if (string.IsNullOrWhiteSpace(connectionString) || connectionString.StartsWith("${", StringComparison.Ordinal) || connectionString.StartsWith("#{", StringComparison.Ordinal))
        {
            connectionString = Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricDb")
                ?? Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING");
        }

        return connectionString;
    }

    /// <summary>Persists a quote payload. Kind is "ONRAMP" or "OFFRAMP".</summary>
    public async Task SaveQuoteAsync(string quoteId, string kind, string payloadJson, DateTime expiresAtUtc, CancellationToken cancellationToken = default)
    {
        await EnsureTableExistsAsync(cancellationToken);

        const string sql = """
            MERGE dbo.onofframp_quotes AS t
            USING (SELECT @quote_id AS quote_id) AS s ON t.quote_id = s.quote_id
            WHEN MATCHED THEN UPDATE SET kind = @kind, payload = @payload, used = 0,
                expires_at = @expires_at, created_at = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT (quote_id, kind, payload, used, expires_at, created_at)
                VALUES (@quote_id, @kind, @payload, 0, @expires_at, SYSUTCDATETIME());
            """;

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("quote_id", quoteId);
        command.Parameters.AddWithValue("kind", kind);
        command.Parameters.AddWithValue("payload", payloadJson);
        command.Parameters.AddWithValue("expires_at", new DateTimeOffset(expiresAtUtc, TimeSpan.Zero));
        await command.ExecuteNonQueryAsync(cancellationToken);
    }

    /// <summary>
    /// Non-authoritative read of a quote for pre-validation (limit checks).
    /// The authoritative consume-once gate remains <see cref="TryConsumeQuoteAsync"/>.
    /// </summary>
    public async Task<QuoteSnapshot?> PeekQuoteAsync(string quoteId, string kind, CancellationToken cancellationToken = default)
    {
        await EnsureTableExistsAsync(cancellationToken);

        const string sql = """
            SELECT payload, used, expires_at FROM dbo.onofframp_quotes WHERE quote_id = @quote_id AND kind = @kind;
            """;

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("quote_id", quoteId);
        command.Parameters.AddWithValue("kind", kind);

        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        if (!await reader.ReadAsync(cancellationToken)) return null;
        return new QuoteSnapshot(
            reader.GetString(0),
            reader.GetBoolean(1),
            reader.GetFieldValue<DateTimeOffset>(2).UtcDateTime);
    }

    /// <summary>
    /// Atomically consumes a quote: flips used=0 → used=1 in a single UPDATE
    /// guarded by kind, used=0 and expires_at &gt; now. Returns the stored
    /// payload on success; null when the quote does not exist, was already
    /// consumed, or has expired.
    /// </summary>
    public async Task<ConsumedQuote?> TryConsumeQuoteAsync(string quoteId, string kind, CancellationToken cancellationToken = default)
    {
        await EnsureTableExistsAsync(cancellationToken);

        const string sql = """
            UPDATE dbo.onofframp_quotes WITH (UPDLOCK, HOLDLOCK)
            SET used = 1
            OUTPUT deleted.payload, deleted.expires_at, deleted.kind
            WHERE quote_id = @quote_id AND kind = @kind AND used = 0 AND expires_at > SYSUTCDATETIME();
            """;

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("quote_id", quoteId);
        command.Parameters.AddWithValue("kind", kind);

        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        if (await reader.ReadAsync(cancellationToken))
        {
            return new ConsumedQuote(
                reader.GetString(0),
                reader.GetFieldValue<DateTimeOffset>(1).UtcDateTime,
                reader.GetString(2));
        }

        // No row consumed — determine the honest reason for the failure.
        return await DescribeFailureAsync(quoteId, kind, connection, cancellationToken);
    }

    private async Task<ConsumedQuote?> DescribeFailureAsync(string quoteId, string kind, SqlConnection connection, CancellationToken cancellationToken)
    {
        const string sql = """
            SELECT kind, used, expires_at FROM dbo.onofframp_quotes WHERE quote_id = @quote_id;
            """;
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("quote_id", quoteId);
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        if (!await reader.ReadAsync(cancellationToken))
            return null; // genuinely not found

        var storedKind = reader.GetString(0);
        var used = reader.GetBoolean(1);
        var expiresAt = reader.GetFieldValue<DateTimeOffset>(2).UtcDateTime;

        // Encode the failure reason in the payload slot so callers can map it
        // to the same messages the in-memory path produced.
        var reason = storedKind != kind ? "Quote not found"
            : used ? "Quote already used"
            : expiresAt <= DateTime.UtcNow ? "Quote expired"
            : "Quote not found";
        return new ConsumedQuote($"__QUOTE_FAILURE__:{reason}", expiresAt, storedKind);
    }

    private async Task EnsureTableExistsAsync(CancellationToken cancellationToken)
    {
        if (_initialized) return;
        await _initGate.WaitAsync(cancellationToken);
        try
        {
            if (_initialized) return;

            const string sql = """
                IF OBJECT_ID(N'dbo.onofframp_quotes', N'U') IS NULL
                CREATE TABLE dbo.onofframp_quotes (
                    quote_id NVARCHAR(64) NOT NULL PRIMARY KEY,
                    kind NVARCHAR(10) NOT NULL,
                    payload NVARCHAR(MAX) NOT NULL,
                    used BIT NOT NULL DEFAULT 0,
                    expires_at DATETIMEOFFSET NOT NULL,
                    created_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
                );
                """;

            await using var connection = new SqlConnection(_connectionString);
            await connection.OpenAsync(cancellationToken);
            await using var command = new SqlCommand(sql, connection);
            await command.ExecuteNonQueryAsync(cancellationToken);

            _initialized = true;
            _logger.LogInformation("onofframp_quotes table ensured");
        }
        finally
        {
            _initGate.Release();
        }
    }

    /// <summary>Non-authoritative quote snapshot for pre-validation.</summary>
    public sealed record QuoteSnapshot(string Payload, bool Used, DateTime ExpiresAtUtc);

    /// <summary>Result of an atomic consume attempt.</summary>
    /// <param name="Payload">Stored quote JSON, or "__QUOTE_FAILURE__:&lt;reason&gt;".</param>
    /// <param name="ExpiresAtUtc">Quote expiry (UTC).</param>
    /// <param name="Kind">Stored quote kind.</param>
    public sealed record ConsumedQuote(string Payload, DateTime ExpiresAtUtc, string Kind);
}
