using Microsoft.Data.SqlClient;
using Stp.Module.Models;
using Stp.Module.Services;

namespace Stp.Engine.Services;

/// <summary>
/// Durable funds service — account balances and atomic earmarks in SQL.
/// Available = posted balance minus live earmarks. TryEarmark is atomic and
/// idempotent per paymentId: a replay returns true without double-holding.
/// Never fabricates availability — an unknown account reports 0, which the
/// orchestrator turns into a deterministic INSUFFICIENT_FUNDS refusal.
/// </summary>
public sealed class SqlFundsService : IFundsService
{
    private readonly string _connectionString;
    private readonly ILogger<SqlFundsService> _logger;
    private bool _schemaReady;

    public SqlFundsService(IConfiguration configuration, ILogger<SqlFundsService> logger)
    {
        _connectionString = configuration.GetConnectionString("FabricSqlDb")
            ?? configuration.GetConnectionString("FabricDb")
            ?? configuration["DATABASE_CONNECTION_STRING"]
            ?? throw new InvalidOperationException("SqlFundsService requires ConnectionStrings:FabricSqlDb");
        _logger = logger;
    }

    public async Task<decimal> GetAvailableAsync(FundingSource source, string currency, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            SELECT
                COALESCE((SELECT PostedBalance FROM stp_accounts
                          WHERE AccountId = @AccountId AND Currency = @Currency), 0)
              - COALESCE((SELECT SUM(Amount) FROM stp_earmarks
                          WHERE AccountId = @AccountId AND Currency = @Currency
                            AND Status = 'ACTIVE'), 0)
            """;
        cmd.Parameters.AddWithValue("@AccountId", source.SourceAccountId);
        cmd.Parameters.AddWithValue("@Currency", currency);
        var result = await cmd.ExecuteScalarAsync(ct);
        return result is decimal d ? d : 0m;
    }

    public async Task<bool> TryEarmarkAsync(
        string paymentId, FundingSource source, decimal amount, string currency, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var tx = conn.BeginTransaction();

        // Idempotent replay: an existing ACTIVE earmark for this payment wins.
        await using (var check = conn.CreateCommand())
        {
            check.Transaction = tx;
            check.CommandText = """
                SELECT COUNT(1) FROM stp_earmarks WITH (UPDLOCK, HOLDLOCK)
                WHERE PaymentId = @PaymentId AND Status = 'ACTIVE'
                """;
            check.Parameters.AddWithValue("@PaymentId", paymentId);
            if ((int)(await check.ExecuteScalarAsync(ct))! > 0)
            {
                await tx.CommitAsync(ct);
                return true;
            }
        }

        // Atomic earmark: only succeeds if posted minus active earmarks covers amount.
        await using var cmd = conn.CreateCommand();
        cmd.Transaction = tx;
        cmd.CommandText = """
            DECLARE @posted DECIMAL(38,18) =
                COALESCE((SELECT PostedBalance FROM stp_accounts WITH (UPDLOCK, HOLDLOCK)
                          WHERE AccountId = @AccountId AND Currency = @Currency), 0);
            DECLARE @held DECIMAL(38,18) =
                COALESCE((SELECT SUM(Amount) FROM stp_earmarks WITH (UPDLOCK, HOLDLOCK)
                          WHERE AccountId = @AccountId AND Currency = @Currency
                            AND Status = 'ACTIVE'), 0);
            IF @posted - @held >= @Amount
            BEGIN
                INSERT INTO stp_earmarks (PaymentId, AccountId, Currency, Amount, Status, CreatedUtc)
                VALUES (@PaymentId, @AccountId, @Currency, @Amount, 'ACTIVE', SYSUTCDATETIME());
                SELECT 1;
            END
            ELSE SELECT 0;
            """;
        cmd.Parameters.AddWithValue("@PaymentId", paymentId);
        cmd.Parameters.AddWithValue("@AccountId", source.SourceAccountId);
        cmd.Parameters.AddWithValue("@Currency", currency);
        cmd.Parameters.AddWithValue("@Amount", amount);
        var ok = (int)(await cmd.ExecuteScalarAsync(ct))! == 1;
        await tx.CommitAsync(ct);

        if (!ok)
            _logger.LogWarning("Earmark refused for {PaymentId}: insufficient funds on {AccountId} ({Amount} {Currency})",
                paymentId, source.SourceAccountId, amount, currency);
        return ok;
    }

    /// <summary>Release an earmark (e.g. on deterministic refusal post-funding).</summary>
    public async Task ReleaseAsync(string paymentId, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            UPDATE stp_earmarks SET Status = 'RELEASED'
            WHERE PaymentId = @PaymentId AND Status = 'ACTIVE'
            """;
        cmd.Parameters.AddWithValue("@PaymentId", paymentId);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    private async Task EnsureSchemaAsync(CancellationToken ct)
    {
        if (_schemaReady) return;
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            IF OBJECT_ID('dbo.stp_accounts', 'U') IS NULL
            CREATE TABLE dbo.stp_accounts (
                AccountId NVARCHAR(128) NOT NULL,
                Currency NVARCHAR(12) NOT NULL,
                PostedBalance DECIMAL(38,18) NOT NULL DEFAULT 0,
                UpdatedAtUtc DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
                CONSTRAINT PK_stp_accounts PRIMARY KEY (AccountId, Currency)
            );
            IF OBJECT_ID('dbo.stp_earmarks', 'U') IS NULL
            CREATE TABLE dbo.stp_earmarks (
                PaymentId NVARCHAR(128) NOT NULL PRIMARY KEY,
                AccountId NVARCHAR(128) NOT NULL,
                Currency NVARCHAR(12) NOT NULL,
                Amount DECIMAL(38,18) NOT NULL,
                Status NVARCHAR(16) NOT NULL,
                CreatedUtc DATETIME2 NOT NULL
            );
            """;
        await cmd.ExecuteNonQueryAsync(ct);
        _schemaReady = true;
    }
}
