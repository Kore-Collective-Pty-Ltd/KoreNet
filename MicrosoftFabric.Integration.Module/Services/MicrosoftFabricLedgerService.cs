using System.Data.Common;
using System.Text.Json;
using Azure.Core;
using Common.Fabric.Audit;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Options;

namespace MicrosoftFabric.Integration.Module.Services;

public sealed record LedgerVerificationResult(
    bool Verified,
    int DigestCount,
    long? LastVerifiedBlockId,
    DateTimeOffset VerifiedAtUtc,
    string? ErrorMessage);

public interface IMicrosoftFabricLedgerService
{
    Task<LedgerVerificationResult> VerifyLedgerAsync(CancellationToken cancellationToken = default);
}

/// <summary>Opens the dedicated Azure SQL ledger database connection; separated so tests can substitute a fake.</summary>
public interface IFabricSqlConnectionFactory
{
    Task<DbConnection> OpenAsync(CancellationToken cancellationToken);
}

public sealed class FabricSqlConnectionFactory : IFabricSqlConnectionFactory
{
    private readonly TokenCredential _credential;
    private readonly MicrosoftFabricLedgerOptions _options;

    public FabricSqlConnectionFactory(TokenCredential credential, IOptions<MicrosoftFabricLedgerOptions> options)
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
            throw new InvalidOperationException("Azure SQL ledger token acquisition returned an empty token");
        }

        var connection = new SqlConnection(
            $"Server=tcp:{_options.Server},1433;Database={_options.Database};Encrypt=True;TrustServerCertificate=False;Connection Timeout=30;")
        {
            AccessToken = token.Token,
        };
        await connection.OpenAsync(cancellationToken);
        return connection;
    }
}

/// <summary>
/// Verifies the tamper-evident ledger tables in the configured Azure SQL Database using the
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

            var digestLocations = await ReadDigestLocationsAsync(connection, cancellationToken);
            if (digestLocations.Count == 0)
            {
                var noDigests = new LedgerVerificationResult(
                    false, 0, null, DateTimeOffset.UtcNow, "No ledger digests are registered for this Azure SQL database");
                await _auditTrail.LogAsync("MicrosoftFabric.Ledger.NoDigests", noDigests);
                return noDigests;
            }

            await using var verifyCommand = connection.CreateCommand();
            verifyCommand.CommandText =
                "EXEC sys.sp_verify_database_ledger_from_digest_storage @locations = @locations;";
            verifyCommand.CommandTimeout = 120;
            var locationsParameter = verifyCommand.CreateParameter();
            locationsParameter.ParameterName = "@locations";
            locationsParameter.Value = JsonSerializer.Serialize(digestLocations);
            verifyCommand.Parameters.Add(locationsParameter);
            var scalar = await verifyCommand.ExecuteScalarAsync(cancellationToken);
            long? lastVerifiedBlockId = scalar is null or DBNull ? null : Convert.ToInt64(scalar);
            if (lastVerifiedBlockId is null)
            {
                throw new InvalidOperationException("Azure SQL ledger verification returned no verified block ID");
            }

            var verified = new LedgerVerificationResult(
                true, digestLocations.Count, lastVerifiedBlockId, DateTimeOffset.UtcNow, null);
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

    private static async Task<List<LedgerDigestLocation>> ReadDigestLocationsAsync(
        DbConnection connection, CancellationToken cancellationToken)
    {
        await using var command = connection.CreateCommand();
        command.CommandText =
            "SELECT path, last_digest_block_id, is_current FROM sys.database_ledger_digest_locations;";
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        var locations = new List<LedgerDigestLocation>();
        while (await reader.ReadAsync(cancellationToken))
        {
            locations.Add(new LedgerDigestLocation(
                reader.GetString(0),
                reader.GetInt64(1),
                reader.GetBoolean(2)));
        }
        return locations;
    }

    private sealed record LedgerDigestLocation(
        string path,
        long last_digest_block_id,
        bool is_current);
}
