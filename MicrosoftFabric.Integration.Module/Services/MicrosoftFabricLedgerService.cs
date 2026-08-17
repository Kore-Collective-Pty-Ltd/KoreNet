using System.Data.Common;
using Azure.Core;
using Common.Fabric.Audit;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Options;

namespace MicrosoftFabric.Integration.Module.Services;

public sealed record LedgerVerificationResult(
    bool Verified,
    int DigestCount,
    DateTimeOffset? LatestDigestCommitTimeUtc,
    DateTimeOffset VerifiedAtUtc,
    string? ErrorMessage);

public interface IMicrosoftFabricLedgerService
{
    Task<LedgerVerificationResult> VerifyLedgerAsync(CancellationToken cancellationToken = default);
}

/// <summary>Opens the actual Fabric Warehouse SQL analytics-endpoint connection; separated so tests can substitute a fake.</summary>
public interface IFabricSqlConnectionFactory
{
    Task<DbConnection> OpenAsync(CancellationToken cancellationToken);
}

public sealed class FabricSqlConnectionFactory : IFabricSqlConnectionFactory
{
    private readonly TokenCredential _credential;
    private readonly MicrosoftFabricOptions _options;

    public FabricSqlConnectionFactory(TokenCredential credential, IOptions<MicrosoftFabricOptions> options)
    {
        _credential = credential;
        _options = options.Value;
    }

    public async Task<DbConnection> OpenAsync(CancellationToken cancellationToken)
    {
        var token = await _credential.GetTokenAsync(
            new TokenRequestContext([_options.SqlScope]),
            cancellationToken);
        if (string.IsNullOrWhiteSpace(token.Token))
        {
            throw new InvalidOperationException("Microsoft Fabric SQL token acquisition returned an empty token");
        }

        var connection = new SqlConnection(
            $"Server=tcp:{_options.SqlEndpointServer},1433;Database={_options.WarehouseName};Encrypt=True;TrustServerCertificate=False;Connection Timeout=30;")
        {
            AccessToken = token.Token,
        };
        await connection.OpenAsync(cancellationToken);
        return connection;
    }
}

/// <summary>
/// Verifies the tamper-evident ledger tables in the configured Fabric Warehouse using the
/// SQL Server-compatible ledger digest chain (sys.database_ledger_digest_locations,
/// sys.sp_verify_database_ledger). Read-only: never mutates ledger state.
/// </summary>
public sealed class MicrosoftFabricLedgerService : IMicrosoftFabricLedgerService
{
    private readonly IFabricSqlConnectionFactory _connectionFactory;
    private readonly IAuditTrail _auditTrail;

    public MicrosoftFabricLedgerService(IFabricSqlConnectionFactory connectionFactory, IAuditTrail auditTrail)
    {
        _connectionFactory = connectionFactory;
        _auditTrail = auditTrail;
    }

    public async Task<LedgerVerificationResult> VerifyLedgerAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            await using var connection = await _connectionFactory.OpenAsync(cancellationToken);

            var (digestCount, latestCommitTime) = await ReadDigestLocationsAsync(connection, cancellationToken);
            if (digestCount == 0)
            {
                var noDigests = new LedgerVerificationResult(
                    false, 0, null, DateTimeOffset.UtcNow, "No ledger digests are registered for this warehouse");
                await _auditTrail.LogAsync("MicrosoftFabric.Ledger.NoDigests", noDigests);
                return noDigests;
            }

            await using (var verifyCommand = connection.CreateCommand())
            {
                verifyCommand.CommandText = "EXEC sys.sp_verify_database_ledger;";
                verifyCommand.CommandTimeout = 120;
                await verifyCommand.ExecuteNonQueryAsync(cancellationToken);
            }

            var verified = new LedgerVerificationResult(true, digestCount, latestCommitTime, DateTimeOffset.UtcNow, null);
            await _auditTrail.LogAsync("MicrosoftFabric.Ledger.Verified", verified);
            return verified;
        }
        catch (Exception ex)
        {
            var failed = new LedgerVerificationResult(false, 0, null, DateTimeOffset.UtcNow, ex.Message);
            await _auditTrail.LogAsync("MicrosoftFabric.Ledger.VerificationFailed", failed);
            return failed;
        }
    }

    private static async Task<(int Count, DateTimeOffset? LatestCommitTimeUtc)> ReadDigestLocationsAsync(
        DbConnection connection, CancellationToken cancellationToken)
    {
        await using var command = connection.CreateCommand();
        command.CommandText =
            "SELECT COUNT(*) AS digest_count, MAX(commit_time) AS latest_commit_time FROM sys.database_ledger_digest_locations;";
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        if (!await reader.ReadAsync(cancellationToken))
        {
            return (0, null);
        }
        var count = reader.IsDBNull(0) ? 0 : reader.GetInt32(0);
        var latest = reader.IsDBNull(1) ? (DateTimeOffset?)null : new DateTimeOffset(reader.GetDateTime(1), TimeSpan.Zero);
        return (count, latest);
    }
}
