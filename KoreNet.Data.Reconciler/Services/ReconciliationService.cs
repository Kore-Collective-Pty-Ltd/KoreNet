using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Logging;
using KoreNet.Common.Persistence;

namespace KoreNet.Data.Reconciler.Services;

// SQL Server intra-database parity validator:
// Compares tables in the source schema against the target schema within the
// same Azure SQL database.
public class ReconciliationService
{
    private readonly string _connectionString;
    private readonly string _sourceSchema;
    private readonly string _targetSchema;
    private readonly ILogger<ReconciliationService> _logger;

    private static readonly HashSet<string> FinancialTables = new(StringComparer.OrdinalIgnoreCase)
    {
        "transactions", "transaction_lines", "ledger_entries", "ledgers",
        "settlement_transactions", "treasury_reservations", "staged_transactions"
    };

    public ReconciliationService(string connectionString, ILogger<ReconciliationService> logger,
        string sourceSchema = "persistence", string targetSchema = "ledger")
    {
        _connectionString = connectionString;
        _sourceSchema = sourceSchema;
        _targetSchema = targetSchema;
        _logger = logger;
    }

    public async Task<ReconciliationReport> ReconcileAsync(CancellationToken ct = default)
    {
        var report = new ReconciliationReport();

        try
        {
            var sourceTables = await GetTablesAsync(_sourceSchema, ct);
            report.TotalTables = sourceTables.Count;
            _logger.LogInformation("Found {Count} {Schema} tables to reconcile against {Target} schema",
                sourceTables.Count, _sourceSchema, _targetSchema);

            foreach (var (tableName, sourceRowCount) in sourceTables)
            {
                var sourceFqn  = $"{_sourceSchema}.{tableName}";
                var targetFqn  = $"{_targetSchema}.{tableName}";

                var result = new TableReconciliationResult
                {
                    SqlTableName = sourceFqn,
                    PgTableName  = targetFqn,
                    SqlRowCount  = sourceRowCount,
                    IsFinancialTable = FinancialTables.Contains(tableName)
                };

                try
                {
                    result.PgRowCount = await GetRowCountAsync(_targetSchema, tableName, ct);
                    result.RowCountMatch = result.SqlRowCount == result.PgRowCount;

                    report.TotalSqlRows += result.SqlRowCount;
                    report.TotalPgRows  += result.PgRowCount;

                    if (result.IsFinancialTable && result.SqlRowCount > 0 && result.PgRowCount > 0)
                    {
                        var (sourceHash, targetHash) = await ComputeHashesAsync(sourceFqn, targetFqn, ct);
                        result.SqlSampleHash   = sourceHash;
                        result.PgSampleHash    = targetHash;
                        result.SampleHashMatch = sourceHash == targetHash;
                    }

                    if (result.RowCountMatch && (result.SampleHashMatch ?? true))
                    {
                        report.TablesMatched++;
                        _logger.LogInformation("MATCH: {Table} ({Rows} rows)", sourceFqn, sourceRowCount);
                    }
                    else
                    {
                        report.TablesMismatched++;
                        _logger.LogWarning("MISMATCH: {Table} source={Source} target={Target} HashMatch={Hash}",
                            tableName, sourceRowCount, result.PgRowCount, result.SampleHashMatch);
                    }
                }
                catch (Exception ex)
                {
                    result.Error = ex.Message;
                    report.TablesSkipped++;
                    report.Errors.Add($"{sourceFqn}: {ex.Message}");
                    _logger.LogWarning("SKIP: {Table} - {Error}", sourceFqn, ex.Message);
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

    private async Task<List<(string TableName, long RowCount)>> GetTablesAsync(string schema, CancellationToken ct)
    {
        var tables = new List<(string, long)>();

        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);

        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"
            SELECT t.name, ISNULL(SUM(p.rows), 0)
            FROM sys.tables t
            JOIN sys.schemas s ON s.schema_id = t.schema_id
            LEFT JOIN sys.partitions p ON p.object_id = t.object_id AND p.index_id IN (0, 1)
            WHERE s.name = @schema
            GROUP BY t.name
            ORDER BY t.name";
        cmd.AddParam("schema", schema);

        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
            tables.Add((reader.GetString(0), reader.GetInt64(1)));

        return tables;
    }

    private static string QuoteIdent(string ident) => "[" + ident.Replace("]", "]]") + "]";

    private static string QuoteName(string schema, string table)
        => QuoteIdent(schema) + "." + QuoteIdent(table);

    private async Task<long> GetRowCountAsync(string schema, string tableName, CancellationToken ct)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);

        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $"SELECT COUNT_BIG(*) FROM {QuoteName(schema, tableName)}";
        cmd.CommandTimeout = 120;
        var result = await cmd.ExecuteScalarAsync(ct);
        return Convert.ToInt64(result);
    }

    private async Task<(string SourceHash, string TargetHash)> ComputeHashesAsync(
        string sourceTable, string targetTable, CancellationToken ct)
    {
        var sourceHash = await ComputeHashAsync(sourceTable, ct);
        var targetHash = await ComputeHashAsync(targetTable, ct);
        return (sourceHash, targetHash);
    }

    private async Task<string> ComputeHashAsync(string tableName, CancellationToken ct)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);

        var parts = tableName.Split('.');
        var pkCol = await GetPrimaryKeyColumnAsync(conn, parts[0], parts[1], ct);

        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT * FROM " + QuoteName(parts[0], parts[1]) + " ORDER BY " + QuoteIdent(pkCol);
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

    private static async Task<string> GetPrimaryKeyColumnAsync(
        System.Data.Common.DbConnection conn, string schema, string table, CancellationToken ct)
    {
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"
            SELECT c.name
            FROM sys.indexes i
            JOIN sys.index_columns ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
            JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
            JOIN sys.tables t ON t.object_id = i.object_id
            JOIN sys.schemas s ON s.schema_id = t.schema_id
            WHERE i.is_primary_key = 1 AND s.name = @schema AND t.name = @table
            ORDER BY ic.key_ordinal
            OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY";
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
}
