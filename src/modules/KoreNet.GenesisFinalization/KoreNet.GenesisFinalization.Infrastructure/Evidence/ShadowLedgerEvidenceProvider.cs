using System.Data;
using System.Data.Common;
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
    private const string PostgresTableName = "public.\"ShadowLedgerEntries\"";
    private const string SqlServerTableName = "[fabric].[ShadowLedgerEntries]";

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

            var sqlServer = IsSqlServer(connection);
            var tableName = sqlServer ? SqlServerTableName : PostgresTableName;
            var entryHashCol = sqlServer ? "[EntryHash]" : "\"EntryHash\"";
            var previousEntryHashCol = sqlServer ? "[PreviousEntryHash]" : "\"PreviousEntryHash\"";

            await using var snapshot = await connection.BeginTransactionAsync(IsolationLevel.RepeatableRead, ct);
            if (!sqlServer)
            {
                // PostgreSQL-only read-only guard; SQL Server has no per-transaction
                // READ ONLY mode, and every statement below is a SELECT anyway.
                await using var readOnly = connection.CreateCommand();
                readOnly.Transaction = snapshot;
                readOnly.CommandText = "SET TRANSACTION READ ONLY";
                await readOnly.ExecuteNonQueryAsync(ct);
            }

            var entryCount = await ScalarIntAsync(connection, snapshot, $"SELECT COUNT(*) FROM {tableName};", ct);

            var orphans = await ScalarIntAsync(connection, snapshot,
                $"SELECT COUNT(*) FROM {tableName} a WHERE a.{previousEntryHashCol} IS NOT NULL " +
                $"AND NOT EXISTS (SELECT 1 FROM {tableName} b WHERE b.{entryHashCol} = a.{previousEntryHashCol});", ct);

            var duplicates = await ScalarIntAsync(connection, snapshot,
                $"SELECT COALESCE(SUM(c - 1), 0) FROM (SELECT COUNT(*) AS c FROM {tableName} " +
                $"GROUP BY {entryHashCol} HAVING COUNT(*) > 1) d;", ct);

            var checksum = await ComputeChecksumAsync(connection, snapshot, tableName, entryHashCol, ct);
            await snapshot.CommitAsync(ct);

            return new LedgerEvidence
            {
                EntryCount = entryCount,
                OrphanChainLinks = orphans,
                DuplicateEntryHashes = duplicates,
                Checksum = checksum,
                Source = tableName,
                ObservedAtUtc = DateTime.UtcNow
            };
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw;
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

    private static bool IsSqlServer(DbConnection connection)
    {
        var ns = connection.GetType().FullName ?? string.Empty;
        return ns.StartsWith("Microsoft.Data.SqlClient", StringComparison.Ordinal)
            || ns.StartsWith("System.Data.SqlClient", StringComparison.Ordinal);
    }

    private static async Task<int> ScalarIntAsync(DbConnection connection, DbTransaction snapshot, string sql, CancellationToken ct)
    {
        using var command = connection.CreateCommand();
        command.Transaction = snapshot;
        command.CommandText = sql;
        var result = await command.ExecuteScalarAsync(ct);
        if (result is null or DBNull) throw new DataException("Ledger count is unavailable");
        return Convert.ToInt32(result);
    }

    private static async Task<string> ComputeChecksumAsync(DbConnection connection, DbTransaction snapshot, string tableName, string entryHashCol, CancellationToken ct)
    {
        using var command = connection.CreateCommand();
        command.Transaction = snapshot;
        command.CommandText =
            $"SELECT {entryHashCol} FROM {tableName} ORDER BY {entryHashCol};";

        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        using var reader = await command.ExecuteReaderAsync(ct);

        while (await reader.ReadAsync(ct))
        {
            ct.ThrowIfCancellationRequested();
            if (reader.IsDBNull(0)) throw new DataException("Ledger entry hash is missing");
            var entryHash = reader.GetString(0);
            if (entryHash.Length != 64 || !entryHash.All(Uri.IsHexDigit))
                throw new DataException("Ledger entry hash is not SHA-256 hex");
            hash.AppendData(Encoding.UTF8.GetBytes(entryHash));
        }

        return Convert.ToHexStringLower(hash.GetHashAndReset());
    }
}
