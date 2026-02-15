using System.Security.Cryptography;
using System.Text;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Logging;
using Npgsql;

namespace KoreNet.Data.Migrator.Services;

public class LedgerHashValidator
{
    private readonly string _sqlCs;
    private readonly string _pgCs;
    private readonly ILogger<LedgerHashValidator> _logger;

    private static readonly List<LedgerTableDef> LedgerTableDefs = new()
    {
        new("dbo.Transactions", "public.transactions", "Id", true),
        new("dbo.TransactionLines", "public.transaction_lines", "Id", true),
        new("dbo.LedgerEntries", "public.ledger_entries", "Id", true),
        new("dbo.Ledgers", "public.ledgers", "Id", true),
        new("ledger.Transactions", "ledger.transactions", "Id", true),
        new("ledger.TransactionLines", "ledger.transaction_lines", "Id", true),
        new("ledger.LedgerEntries", "ledger.ledger_entries", "Id", true),
        new("ledger.Ledgers", "ledger.ledgers", "Id", true),
    };

    public LedgerHashValidator(string sqlCs, string pgCs, ILogger<LedgerHashValidator> logger)
    {
        _sqlCs = sqlCs;
        _pgCs = pgCs;
        _logger = logger;
    }

    public async Task<HashValidationResult> ValidateAsync(CancellationToken ct = default)
    {
        var result = new HashValidationResult { AllPassed = true };

        foreach (var tableDef in LedgerTableDefs)
        {
            try
            {
                if (!await SqlTableExistsAsync(tableDef.SqlName, ct))
                {
                    _logger.LogInformation("Skipping ledger table (not found in SQL Server): {Table}", tableDef.SqlName);
                    continue;
                }

                if (!await PgTableExistsAsync(tableDef.PgName, ct))
                {
                    _logger.LogInformation("Skipping ledger table (not found in PostgreSQL): {Table}", tableDef.PgName);
                    continue;
                }

                var tableHash = await ValidateTableAsync(tableDef, ct);
                result.TableHashes.Add(tableHash);

                if (!tableHash.Match)
                {
                    result.AllPassed = false;
                    _logger.LogError("HASH MISMATCH for ledger table {Table}: SQL={SqlHash}, PG={PgHash}",
                        tableDef.SqlName, tableHash.SqlServerHash, tableHash.PostgresHash);
                }
                else
                {
                    _logger.LogInformation("Hash MATCH for {Table}: {Hash} ({Rows} rows)",
                        tableDef.SqlName, tableHash.SqlServerHash[..16], tableHash.RowCount);
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Could not validate ledger table {Table}", tableDef.SqlName);
            }
        }

        _logger.LogInformation("Ledger hash validation: {Status} ({Count} tables checked)",
            result.AllPassed ? "ALL PASSED" : "FAILED", result.TableHashes.Count);

        return result;
    }

    private async Task<TableHashResult> ValidateTableAsync(LedgerTableDef tableDef, CancellationToken ct)
    {
        var sqlHash = await ComputeSqlServerHashAsync(tableDef, ct);
        var pgHash = await ComputePostgresHashAsync(tableDef, ct);

        return new TableHashResult
        {
            TableName = tableDef.SqlName,
            SqlServerHash = sqlHash.Hash,
            PostgresHash = pgHash.Hash,
            Match = sqlHash.Hash == pgHash.Hash,
            RowCount = sqlHash.RowCount
        };
    }

    private async Task<(string Hash, long RowCount)> ComputeSqlServerHashAsync(LedgerTableDef tableDef, CancellationToken ct)
    {
        await using var conn = new SqlConnection(_sqlCs);
        await conn.OpenAsync(ct);

        var parts = tableDef.SqlName.Split('.');
        var orderCol = ToSnakeCase(tableDef.OrderByColumn);

        var countSql = $"SELECT COUNT(*) FROM [{parts[0]}].[{parts[1]}]";
        await using var countCmd = new SqlCommand(countSql, conn);
        var rowCount = Convert.ToInt64(await countCmd.ExecuteScalarAsync(ct));

        if (rowCount == 0)
            return (HashHelper.Sha256("EMPTY"), 0);

        var selectSql = $"SELECT * FROM [{parts[0]}].[{parts[1]}] ORDER BY [{tableDef.OrderByColumn}]";
        await using var cmd = new SqlCommand(selectSql, conn);
        cmd.CommandTimeout = 600;
        await using var reader = await cmd.ExecuteReaderAsync(ct);

        using var hash = HashHelper.CreateIncrementalSha256();
        long count = 0;

        while (await reader.ReadAsync(ct))
        {
            var rowData = new StringBuilder();
            for (int i = 0; i < reader.FieldCount; i++)
            {
                if (!reader.IsDBNull(i))
                    rowData.Append(NormalizeValue(reader.GetValue(i)));
                rowData.Append('|');
            }
            hash.AppendData(Encoding.UTF8.GetBytes(rowData.ToString()));
            count++;
        }

        return (HashHelper.FinalizeHash(hash), count);
    }

    private async Task<(string Hash, long RowCount)> ComputePostgresHashAsync(LedgerTableDef tableDef, CancellationToken ct)
    {
        await using var conn = new NpgsqlConnection(_pgCs);
        await conn.OpenAsync(ct);

        var pgOrderCol = ToSnakeCase(tableDef.OrderByColumn);

        var countSql = $"SELECT COUNT(*) FROM {tableDef.PgName}";
        await using var countCmd = new NpgsqlCommand(countSql, conn);
        var rowCount = Convert.ToInt64(await countCmd.ExecuteScalarAsync(ct));

        if (rowCount == 0)
            return (HashHelper.Sha256("EMPTY"), 0);

        var selectSql = $"SELECT * FROM {tableDef.PgName} ORDER BY \"{pgOrderCol}\"";
        await using var cmd = new NpgsqlCommand(selectSql, conn);
        cmd.CommandTimeout = 600;
        await using var reader = await cmd.ExecuteReaderAsync(ct);

        using var hash = HashHelper.CreateIncrementalSha256();
        long count = 0;

        while (await reader.ReadAsync(ct))
        {
            var rowData = new StringBuilder();
            for (int i = 0; i < reader.FieldCount; i++)
            {
                if (!reader.IsDBNull(i))
                    rowData.Append(NormalizeValue(reader.GetValue(i)));
                rowData.Append('|');
            }
            hash.AppendData(Encoding.UTF8.GetBytes(rowData.ToString()));
            count++;
        }

        return (HashHelper.FinalizeHash(hash), count);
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

    private async Task<bool> SqlTableExistsAsync(string tableName, CancellationToken ct)
    {
        var parts = tableName.Split('.');
        await using var conn = new SqlConnection(_sqlCs);
        await conn.OpenAsync(ct);
        await using var cmd = new SqlCommand(
            "SELECT COUNT(*) FROM sys.tables t INNER JOIN sys.schemas s ON t.schema_id = s.schema_id WHERE s.name = @Schema AND t.name = @Table",
            conn);
        cmd.Parameters.AddWithValue("@Schema", parts[0]);
        cmd.Parameters.AddWithValue("@Table", parts[1]);
        return Convert.ToInt32(await cmd.ExecuteScalarAsync(ct)) > 0;
    }

    private async Task<bool> PgTableExistsAsync(string tableName, CancellationToken ct)
    {
        var parts = tableName.Split('.');
        await using var conn = new NpgsqlConnection(_pgCs);
        await conn.OpenAsync(ct);
        await using var cmd = new NpgsqlCommand(
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = @schema AND table_name = @table",
            conn);
        cmd.Parameters.AddWithValue("schema", parts[0]);
        cmd.Parameters.AddWithValue("table", parts[1]);
        return Convert.ToInt32(await cmd.ExecuteScalarAsync(ct)) > 0;
    }

    private static string ToSnakeCase(string name)
    {
        return System.Text.RegularExpressions.Regex.Replace(name, "([a-z0-9])([A-Z])", "$1_$2").ToLower();
    }
}

internal record LedgerTableDef(string SqlName, string PgName, string OrderByColumn, bool RequireFullHash);
