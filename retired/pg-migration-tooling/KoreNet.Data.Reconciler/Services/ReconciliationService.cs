using System.Data.Common;
using System.Security.Cryptography;
using System.Text;
using KoreNet.Common.Persistence;
using Microsoft.Extensions.Logging;

namespace KoreNet.Data.Reconciler.Services;

// Intra-database schema parity validator:
// Compares public.* tables against ledger.* counterparts within the same
// managed database instance (Azure SQL under the sqlserver provider;
// legacy pg arm retained until WO-2026-1005 WS-07).
public class ReconciliationService
{
    private readonly string _cs;
    private readonly bool _isSql;
    private readonly ILogger<ReconciliationService> _logger;

    private static readonly HashSet<string> FinancialTables = new(StringComparer.OrdinalIgnoreCase)
    {
        "transactions", "transaction_lines", "ledger_entries", "ledgers",
        "settlement_transactions", "treasury_reservations", "staged_transactions"
    };

    public ReconciliationService(string connectionString, ILogger<ReconciliationService> logger)
    {
        _cs = connectionString;
        _isSql = KoreDb.IsSqlServer(KoreDb.Provider());
        _logger = logger;
    }

    public async Task<ReconciliationReport> ReconcileAsync(CancellationToken ct = default)
    {
        var report = new ReconciliationReport();

        try
        {
            var publicTables = await GetSourceTablesAsync("public", ct);
            report.TotalTables = publicTables.Count;
            _logger.LogInformation("Found {Count} public schema tables to reconcile against ledger schema", publicTables.Count);

            foreach (var (tableName, publicRowCount) in publicTables)
            {
                var publicFqn  = $"public.{tableName}";
                var ledgerFqn  = $"ledger.{tableName}";

                var result = new TableReconciliationResult
                {
                    SqlTableName = publicFqn,
                    PgTableName  = ledgerFqn,
                    SqlRowCount  = publicRowCount,
                    IsFinancialTable = FinancialTables.Contains(tableName)
                };

                try
                {
                    result.PgRowCount = await GetRowCountAsync(ledgerFqn, ct);
                    result.RowCountMatch = result.SqlRowCount == result.PgRowCount;

                    report.TotalSqlRows += result.SqlRowCount;
                    report.TotalPgRows  += result.PgRowCount;

                    if (result.IsFinancialTable && result.SqlRowCount > 0 && result.PgRowCount > 0)
                    {
                        var (publicHash, ledgerHash) = await ComputeHashesAsync(publicFqn, ledgerFqn, ct);
                        result.SqlSampleHash   = publicHash;
                        result.PgSampleHash    = ledgerHash;
                        result.SampleHashMatch = publicHash == ledgerHash;
                    }

                    if (result.RowCountMatch && (result.SampleHashMatch ?? true))
                    {
                        report.TablesMatched++;
                        _logger.LogInformation("MATCH: {Table} ({Rows} rows)", publicFqn, publicRowCount);
                    }
                    else
                    {
                        report.TablesMismatched++;
                        _logger.LogWarning("MISMATCH: {Table} public={Public} ledger={Ledger} HashMatch={Hash}",
                            tableName, publicRowCount, result.PgRowCount, result.SampleHashMatch);
                    }
                }
                catch (Exception ex)
                {
                    result.Error = ex.Message;
                    report.TablesSkipped++;
                    report.Errors.Add($"{publicFqn}: {ex.Message}");
                    _logger.LogWarning("SKIP: {Table} - {Error}", publicFqn, ex.Message);
                }

                report.TableResults.Add(result);
            }

            report.OverallStatus = report.TablesMismatched == 0 && report.TablesSkipped == 0
                ? "PARITY_CONFIRMED"
                : report.TablesMismatched > 0
                    ? "PARITY_FAILED"
                    : "PARITY_PARTIAL";

            _logger.LogInformation("Reconciliation complete: {Status} (Matched={M}, Mismatched={MM}, Skipped={S})",
                report.OverallStatus, report.TablesMatched, report.TablesMismatched, report.TablesSkipped);
        }
        catch (Exception ex)
        {
            report.OverallStatus = "ERROR";
            report.Errors.Add(ex.Message);
            _logger.LogError(ex, "Reconciliation failed");
        }

        return report;
    }

    private async Task<List<(string TableName, long RowCount)>> GetSourceTablesAsync(string schema, CancellationToken ct)
    {
        var tables = new List<(string, long)>();

        await using var conn = KoreDb.CreateResolved(_cs);
        await conn.OpenAsync(ct);

        var names = new List<string>();
        await using (var cmd = conn.CreateCommand())
        {
            cmd.CommandText = @"
                SELECT t.table_name
                FROM information_schema.tables t
                WHERE t.table_schema = @schema
                  AND t.table_type = 'BASE TABLE'
                ORDER BY t.table_name";
            cmd.AddParam("schema", schema);
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
                names.Add(reader.GetString(0));
        }

        foreach (var name in names)
            tables.Add((name, await GetRowCountAsync($"{schema}.{name}", ct)));

        return tables;
    }

    private async Task<long> GetRowCountAsync(string tableName, CancellationToken ct)
    {
        await using var conn = KoreDb.CreateResolved(_cs);
        await conn.OpenAsync(ct);

        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $"SELECT COUNT(*) FROM {KoreDb.QuoteFqn(tableName)}";
        cmd.CommandTimeout = 120;
        var result = await cmd.ExecuteScalarAsync(ct);
        return Convert.ToInt64(result);
    }

    private async Task<(string PublicHash, string LedgerHash)> ComputeHashesAsync(
        string publicTable, string ledgerTable, CancellationToken ct)
    {
        var publicHash = await ComputeTableHashAsync(publicTable, ct);
        var ledgerHash = await ComputeTableHashAsync(ledgerTable, ct);
        return (publicHash, ledgerHash);
    }

    private async Task<string> ComputeTableHashAsync(string tableName, CancellationToken ct)
    {
        await using var conn = KoreDb.CreateResolved(_cs);
        await conn.OpenAsync(ct);

        var parts = tableName.Split('.');
        var pkCol = await GetPrimaryKeyColumnAsync(conn, parts[0], parts[1], ct);

        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $"SELECT * FROM {KoreDb.QuoteFqn(tableName)} ORDER BY {KoreDb.QuoteIdent(pkCol)}";
        cmd.CommandTimeout = 600;
        await using var reader = await cmd.ExecuteReaderAsync(ct);

        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        while (await reader.ReadAsync(ct))
        {
            var row = new StringBuilder();
            for (int i = 0; i < reader.FieldCount; i++)
            {
                if (!reader.IsDBNull(i))
                    row.Append(NormalizeValue(reader.GetValue(i)));
                row.Append('|');
            }
            hash.AppendData(Encoding.UTF8.GetBytes(row.ToString()));
        }

        return Convert.ToHexStringLower(hash.GetHashAndReset());
    }

    private async Task<string> GetPrimaryKeyColumnAsync(
        DbConnection conn, string schema, string table, CancellationToken ct)
    {
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = _isSql
            ? """
              SELECT TOP 1 c.name
              FROM sys.indexes i
              JOIN sys.index_columns ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
              JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
              JOIN sys.tables t ON t.object_id = i.object_id
              JOIN sys.schemas s ON s.schema_id = t.schema_id
              WHERE i.is_primary_key = 1 AND s.name = @schema AND t.name = @table
              ORDER BY ic.key_ordinal
              """
            : """
              SELECT a.attname
              FROM pg_index i
              JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)
              WHERE i.indrelid = (@schema || '.' || @table)::regclass
                AND i.indisprimary
              ORDER BY array_position(i.indkey, a.attnum)
              LIMIT 1
              """;
        cmd.AddParam("schema", schema);
        cmd.AddParam("table", table);

        try
        {
            var result = await cmd.ExecuteScalarAsync(ct);
            return result?.ToString() ?? "id";
        }
        catch
        {
            return "id";
        }
    }

    private static string NormalizeValue(object value)
    {
        return value switch
        {
            DateTime dt => dt.ToUniversalTime().ToString("O"),
            DateTimeOffset dto => dto.UtcDateTime.ToString("O"),
            decimal d => d.ToString("F4"),
            double dbl => dbl.ToString("F4"),
            float f => f.ToString("F4"),
            Guid g => g.ToString("D").ToLower(),
            bool b => b ? "true" : "false",
            byte[] bytes => Convert.ToHexStringLower(bytes),
            _ => value.ToString() ?? ""
        };
    }

    private static string ToSnakeCase(string name)
    {
        return System.Text.RegularExpressions.Regex.Replace(name, "([a-z0-9])([A-Z])", "$1_$2").ToLower();
    }
}
