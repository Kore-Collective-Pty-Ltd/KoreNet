using System.Data.Common;
using Common.Fabric.Audit;
using Microsoft.Extensions.Options;
using Npgsql;
using KoreNet.Common.Persistence;

namespace MicrosoftFabric.Integration.Module.Services;

public sealed record LedgerVerificationResult(
    bool Verified,
    long EntryCount,
    long AccountCount,
    long CurrencyMismatchCount,
    long LatestBalanceMismatchCount,
    DateTimeOffset? LastEntryUtc,
    DateTimeOffset VerifiedAtUtc,
    string? ErrorMessage);

public sealed record PostgresLedgerSnapshot(
    long EntryCount,
    long AccountCount,
    long CurrencyMismatchCount,
    long LatestBalanceMismatchCount,
    DateTimeOffset? LastEntryUtc);

public interface IMicrosoftFabricLedgerService
{
    Task<LedgerVerificationResult> VerifyLedgerAsync(CancellationToken cancellationToken = default);
}

public interface IPostgresLedgerConnectionFactory
{
    Task<DbConnection> OpenAsync(CancellationToken cancellationToken);
}

public sealed class PostgresLedgerConnectionFactory : IPostgresLedgerConnectionFactory
{
    private readonly MicrosoftFabricLedgerOptions _options;

    public PostgresLedgerConnectionFactory(IOptions<MicrosoftFabricLedgerOptions> options)
    {
        _options = options.Value;
    }

    public async Task<DbConnection> OpenAsync(CancellationToken cancellationToken)
    {
        var connection = KoreDb.CreateResolved(_options.ConnectionString);
        await connection.OpenAsync(cancellationToken);
        return connection;
    }
}

public interface IPostgresLedgerReader
{
    Task<PostgresLedgerSnapshot> ReadAsync(CancellationToken cancellationToken = default);
}

public sealed class PostgresLedgerReader : IPostgresLedgerReader
{
    public const string ReconciliationQuery = """
        WITH latest AS (
            SELECT DISTINCT ON (account_id)
                account_id,
                balance_after_cents
            FROM ledger.ledger_entries
            ORDER BY account_id, created_at DESC, id DESC
        )
        SELECT
            (SELECT COUNT(*) FROM ledger.ledger_entries) AS entry_count,
            (SELECT COUNT(*) FROM ledger.ledger_accounts) AS account_count,
            (
                SELECT COUNT(*)
                FROM ledger.ledger_entries AS entry
                JOIN ledger.ledger_accounts AS account USING (account_id)
                WHERE entry.currency <> account.currency
            ) AS currency_mismatch_count,
            (
                SELECT COUNT(*)
                FROM latest
                JOIN ledger.ledger_accounts AS account USING (account_id)
                WHERE latest.balance_after_cents <> account.balance_cents
            ) AS latest_balance_mismatch_count,
            (SELECT MAX(created_at) FROM ledger.ledger_entries) AS last_entry_utc;
        """;

    private readonly IPostgresLedgerConnectionFactory _connectionFactory;

    public PostgresLedgerReader(IPostgresLedgerConnectionFactory connectionFactory)
    {
        _connectionFactory = connectionFactory;
    }

    public async Task<PostgresLedgerSnapshot> ReadAsync(CancellationToken cancellationToken = default)
    {
        await using var connection = await _connectionFactory.OpenAsync(cancellationToken);
        await using var command = connection.CreateCommand();
        command.CommandText = KoreDb.Sql(ReconciliationQuery, null, null);
        command.CommandTimeout = 30;
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        if (!await reader.ReadAsync(cancellationToken))
        {
            throw new InvalidOperationException("Azure PostgreSQL ledger reconciliation returned no result");
        }

        DateTimeOffset? lastEntryUtc = null;
        if (!reader.IsDBNull(4))
        {
            var value = reader.GetDateTime(4);
            lastEntryUtc = new DateTimeOffset(DateTime.SpecifyKind(value, DateTimeKind.Utc));
        }

        return new PostgresLedgerSnapshot(
            reader.GetInt64(0),
            reader.GetInt64(1),
            reader.GetInt64(2),
            reader.GetInt64(3),
            lastEntryUtc);
    }
}

/// <summary>
/// Reconciles the append-only Azure PostgreSQL ledger against current account balances.
/// Read-only: never inserts, updates, deletes, posts, or settles ledger state.
/// </summary>
public sealed class MicrosoftFabricLedgerService : IMicrosoftFabricLedgerService
{
    private readonly IPostgresLedgerReader _ledgerReader;
    private readonly IAuditTrail _auditTrail;

    public MicrosoftFabricLedgerService(IPostgresLedgerReader ledgerReader, IAuditTrail auditTrail)
    {
        _ledgerReader = ledgerReader;
        _auditTrail = auditTrail;
    }

    public async Task<LedgerVerificationResult> VerifyLedgerAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            var snapshot = await _ledgerReader.ReadAsync(cancellationToken);
            var verified = snapshot.EntryCount > 0
                && snapshot.AccountCount > 0
                && snapshot.CurrencyMismatchCount == 0
                && snapshot.LatestBalanceMismatchCount == 0;
            var error = verified
                ? null
                : snapshot.EntryCount == 0
                    ? "Azure PostgreSQL ledger contains no entries"
                    : "Azure PostgreSQL ledger reconciliation found mismatches";
            var result = new LedgerVerificationResult(
                verified,
                snapshot.EntryCount,
                snapshot.AccountCount,
                snapshot.CurrencyMismatchCount,
                snapshot.LatestBalanceMismatchCount,
                snapshot.LastEntryUtc,
                DateTimeOffset.UtcNow,
                error);
            await _auditTrail.LogAsync(
                verified ? "MicrosoftFabric.PostgresLedger.Verified" : "MicrosoftFabric.PostgresLedger.ReconciliationFailed",
                result);
            return result;
        }
        catch (Exception exception)
        {
            var failed = new LedgerVerificationResult(
                false, 0, 0, 0, 0, null, DateTimeOffset.UtcNow, exception.Message);
            await _auditTrail.LogAsync("MicrosoftFabric.PostgresLedger.VerificationFailed", failed);
            return failed;
        }
    }
}
