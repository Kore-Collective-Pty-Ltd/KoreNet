using System.Security.Cryptography;
using System.Text;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Logging;
using Npgsql;

namespace KoreNet.Data.Reconciler.Services;

public class ReconciliationService
{
    private readonly string _sqlCs;
    private readonly string _pgCs;
    private readonly ILogger<ReconciliationService> _logger;

    private static readonly HashSet<string> FinancialTables = new(StringComparer.OrdinalIgnoreCase)
    {
        "dbo.Transactions", "dbo.TransactionLines", "dbo.LedgerEntries", "dbo.Ledgers",
        "ledger.Transactions", "ledger.TransactionLines", "ledger.LedgerEntries", "ledger.Ledgers",
        "dbo.SettlementTransactions", "dbo.TreasuryReservations", "dbo.StagedTransactions"
    };

    public ReconciliationService(string sqlCs, string pgCs, ILogger<ReconciliationService> logger)
    {
        _sqlCs = sqlCs;
        _pgCs = pgCs;
        _logger = logger;
    }

    public async Task<ReconciliationReport> ReconcileAsync(CancellationToken ct = default)
    {
        var report = new ReconciliationReport();

        try
        {
            var sqlTables = await GetSqlServerTablesAsync(ct);
            report.TotalTables = sqlTables.Count;
            _logger.LogInformation("Found {Count} SQL Server tables to reconcile", sqlTables.Count);

            foreach (var (sqlTable, sqlRowCount) in sqlTables)
            {
                var pgTable = ConvertTableName(sqlTable);
                var result = new TableReconciliationResult
                {
                    SqlTableName = sqlTable,
                    PgTableName = pgTable,
                    SqlRowCount = sqlRowCount,
                    IsFinancialTable = FinancialTables.Contains(sqlTable)
                };

                try
                {
                    result.PgRowCount = await GetPgRowCountAsync(pgTable, ct);
                    result.RowCountMatch = result.SqlRowCount == result.PgRowCount;

                    report.TotalSqlRows += result.SqlRowCount;
                    report.TotalPgRows += result.PgRowCount;

                    if (result.IsFinancialTable && result.SqlRowCount > 0 && result.PgRowCount > 0)
                    {
                        var (sqlHash, pgHash) = await ComputeHashesAsync(sqlTable, pgTable, ct);
                        result.SqlSampleHash = sqlHash;
                        result.PgSampleHash = pgHash;
                        result.SampleHashMatch = sqlHash == pgHash;
                    }

                    if (result.RowCountMatch && (result.SampleHashMatch ?? true))
                    {
                        report.TablesMatched++;
                        _logger.LogInformation("MATCH: {Table} ({Rows} rows)", sqlTable, sqlRowCount);
                    }
                    else
                    {
                        report.TablesMismatched++;
                        _logger.LogWarning("MISMATCH: {Table} SQL={SqlRows} PG={PgRows} HashMatch={Hash}",
                            sqlTable, sqlRowCount, result.PgRowCount, result.SampleHashMatch);
                    }
                }
                catch (Exception ex)
                {
                    result.Error = ex.Message;
                    report.TablesSkipped++;
                    report.Errors.Add($"{sqlTable}: {ex.Message}");
                    _logger.LogWarning("SKIP: {Table} - {Error}", sqlTable, ex.Message);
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

    private async Task<List<(string TableName, long RowCount)>> GetSqlServerTablesAsync(CancellationToken ct)
    {
        var tables = new List<(string, long)>();

        await using var conn = new SqlConnection(_sqlCs);
        await conn.OpenAsync(ct);

        await using var cmd = new SqlCommand(@"
            SELECT s.name + '.' + t.name AS table_name, p.rows
            FROM sys.tables t
            INNER JOIN sys.schemas s ON t.schema_id = s.schema_id
            INNER JOIN sys.partitions p ON t.object_id = p.object_id AND p.index_id IN (0, 1)
            WHERE t.type = 'U'
            ORDER BY s.name, t.name", conn);

        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
            tables.Add((reader.GetString(0), reader.GetInt64(1)));

        return tables;
    }

    private async Task<long> GetPgRowCountAsync(string tableName, CancellationToken ct)
    {
        await using var conn = new NpgsqlConnection(_pgCs);
        await conn.OpenAsync(ct);

        await using var cmd = new NpgsqlCommand($"SELECT COUNT(*) FROM {tableName}", conn);
        cmd.CommandTimeout = 120;
        var result = await cmd.ExecuteScalarAsync(ct);
        return Convert.ToInt64(result);
    }

    private async Task<(string SqlHash, string PgHash)> ComputeHashesAsync(
        string sqlTable, string pgTable, CancellationToken ct)
    {
        var sqlHash = await ComputeSqlHashAsync(sqlTable, ct);
        var pgHash = await ComputePgHashAsync(pgTable, ct);
        return (sqlHash, pgHash);
    }

    private async Task<string> ComputeSqlHashAsync(string tableName, CancellationToken ct)
    {
        var parts = tableName.Split('.');
        await using var conn = new SqlConnection(_sqlCs);
        await conn.OpenAsync(ct);

        var pkCol = await GetPrimaryKeyColumnAsync(conn, parts[0], parts[1], ct);

        await using var cmd = new SqlCommand(
            $"SELECT * FROM [{parts[0]}].[{parts[1]}] ORDER BY [{pkCol}]", conn);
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

    private async Task<string> ComputePgHashAsync(string tableName, CancellationToken ct)
    {
        await using var conn = new NpgsqlConnection(_pgCs);
        await conn.OpenAsync(ct);

        var parts = tableName.Split('.');
        var pkCol = await GetPgPrimaryKeyColumnAsync(conn, parts[0], parts[1], ct);

        await using var cmd = new NpgsqlCommand(
            $"SELECT * FROM {tableName} ORDER BY \"{pkCol}\"", conn);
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
        SqlConnection conn, string schema, string table, CancellationToken ct)
    {
        await using var cmd = new SqlCommand(@"
            SELECT c.name
            FROM sys.index_columns ic
            INNER JOIN sys.columns c ON ic.object_id = c.object_id AND ic.column_id = c.column_id
            INNER JOIN sys.indexes i ON ic.object_id = i.object_id AND ic.index_id = i.index_id
            WHERE i.is_primary_key = 1
              AND ic.object_id = OBJECT_ID(@TableName)
            ORDER BY ic.key_ordinal", conn);
        cmd.Parameters.AddWithValue("@TableName", $"{schema}.{table}");

        var result = await cmd.ExecuteScalarAsync(ct);
        return result?.ToString() ?? "Id";
    }

    private static async Task<string> GetPgPrimaryKeyColumnAsync(
        NpgsqlConnection conn, string schema, string table, CancellationToken ct)
    {
        await using var cmd = new NpgsqlCommand(@"
            SELECT a.attname
            FROM pg_index i
            JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)
            WHERE i.indrelid = ($1 || '.' || $2)::regclass
              AND i.indisprimary
            ORDER BY array_position(i.indkey, a.attnum)
            LIMIT 1", conn);
        cmd.Parameters.AddWithValue(schema);
        cmd.Parameters.AddWithValue(table);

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

    private static string ConvertTableName(string sqlName)
    {
        var parts = sqlName.Split('.');
        var schema = parts[0].ToLower() == "dbo" ? "public" : ToSnakeCase(parts[0]);
        var table = ToSnakeCase(parts[1]);
        return $"{schema}.{table}";
    }

    private static string ToSnakeCase(string name)
    {
        return System.Text.RegularExpressions.Regex.Replace(name, "([a-z0-9])([A-Z])", "$1_$2").ToLower();
    }
}
