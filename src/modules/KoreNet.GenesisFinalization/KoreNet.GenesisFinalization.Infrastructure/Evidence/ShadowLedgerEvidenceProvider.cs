using System.Data;
using System.Security.Cryptography;
using System.Text;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Infrastructure.Evidence;

/// <summary>
/// Reads measured evidence from the shadow ledger over the Genesis connection.
/// </summary>
/// <remarks>
/// ShadowLedgerEntries lives in the Fabric schema, which shares a database with Genesis.
/// If it is absent the source is treated as unreachable and null is returned, so the
/// calling section fails closed rather than assuming a clean ledger.
/// </remarks>
public sealed class ShadowLedgerEvidenceProvider : IGenesisLedgerEvidence
{
    private const string TableName = "public.\"ShadowLedgerEntries\"";

    private readonly GenesisDbContext _db;
    private readonly ILogger<ShadowLedgerEvidenceProvider> _logger;

    public ShadowLedgerEvidenceProvider(GenesisDbContext db, ILogger<ShadowLedgerEvidenceProvider> logger)
    {
        _db = db;
        _logger = logger;
    }

    public async Task<LedgerEvidence?> GetEvidenceAsync(CancellationToken ct = default)
    {
        var connection = _db.Database.GetDbConnection();
        var opened = false;

        try
        {
            if (connection.State != ConnectionState.Open)
            {
                await _db.Database.OpenConnectionAsync(ct);
                opened = true;
            }

            var entryCount = await ScalarIntAsync(connection, $"SELECT COUNT(*) FROM {TableName};", ct);

            var orphans = await ScalarIntAsync(connection,
                $"SELECT COUNT(*) FROM {TableName} a WHERE a.\"PreviousEntryHash\" IS NOT NULL " +
                $"AND NOT EXISTS (SELECT 1 FROM {TableName} b WHERE b.\"EntryHash\" = a.\"PreviousEntryHash\");", ct);

            var duplicates = await ScalarIntAsync(connection,
                $"SELECT COALESCE(SUM(c - 1), 0) FROM (SELECT COUNT(*) AS c FROM {TableName} " +
                "GROUP BY \"EntryHash\" HAVING COUNT(*) > 1) d;", ct);

            var checksum = await ComputeChecksumAsync(connection, ct);

            return new LedgerEvidence
            {
                EntryCount = entryCount,
                OrphanChainLinks = orphans,
                DuplicateEntryHashes = duplicates,
                Checksum = checksum,
                Source = TableName,
                ObservedAtUtc = DateTime.UtcNow
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Shadow ledger evidence is unavailable; Genesis ledger sections will fail closed");
            return null;
        }
        finally
        {
            if (opened)
            {
                await _db.Database.CloseConnectionAsync();
            }
        }
    }

    private static async Task<int> ScalarIntAsync(IDbConnection connection, string sql, CancellationToken ct)
    {
        using var command = connection.CreateCommand();
        command.CommandText = sql;
        var result = await Task.Run(() => command.ExecuteScalar(), ct);
        return result is null or DBNull ? 0 : Convert.ToInt32(result);
    }

    private static async Task<string> ComputeChecksumAsync(IDbConnection connection, CancellationToken ct)
    {
        using var command = connection.CreateCommand();
        command.CommandText =
            $"SELECT \"EntryHash\" FROM {TableName} ORDER BY \"EntryHash\";";

        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        using var reader = await Task.Run(() => command.ExecuteReader(), ct);

        while (reader.Read())
        {
            ct.ThrowIfCancellationRequested();
            if (reader.IsDBNull(0)) continue;
            hash.AppendData(Encoding.UTF8.GetBytes(reader.GetString(0)));
        }

        return Convert.ToHexStringLower(hash.GetHashAndReset());
    }
}
