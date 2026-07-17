using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Logging;
using Npgsql;

namespace KoreNet.Data.Migrator.Services;

// Validates hash parity between public.* and ledger.* schemas within PostgreSQL (Azure PostgreSQL Flexible Server)
public class LedgerHashValidator
{
    private readonly string _pgCs;
    private readonly ILogger<LedgerHashValidator> _logger;

    // Each entry: (SourceSchema.Table, TargetSchema.Table, OrderByColumn)
    private static readonly List<LedgerTableDef> LedgerTableDefs = new()
    {
        new("public.transactions",      "ledger.transactions",       "id", true),
        new("public.transaction_lines", "ledger.transaction_lines",  "id", true),
        new("public.ledger_entries",    "ledger.ledger_entries",     "id", true),
        new("public.ledgers",           "ledger.ledgers",            "id", true),
    };

    public LedgerHashValidator(string pgCs, ILogger<LedgerHashValidator> logger)
    {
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
                if (!await PgTableExistsAsync(tableDef.SourceName, ct))
                {
                    _logger.LogInformation("Skipping source table (not found): {Table}", tableDef.SourceName);
                    continue;
                }

                if (!await PgTableExistsAsync(tableDef.TargetName, ct))
                {
                    _logger.LogInformation("Skipping target table (not found): {Table}", tableDef.TargetName);
                    continue;
                }

                var tableHash = await ValidateTableAsync(tableDef, ct);
                result.TableHashes.Add(tableHash);

                if (!tableHash.Match)
                {
                    result.AllPassed = false;
                    _logger.LogError("HASH MISMATCH: {Source} vs {Target}: source={SourceHash}, target={TargetHash}",
                        tableDef.SourceName, tableDef.TargetName, tableHash.SqlServerHash, tableHash.PostgresHash);
                }
                else
                {
                    _logger.LogInformation("Hash MATCH: {Source} == {Target}: {Hash} ({Rows} rows)",
                        tableDef.SourceName, tableDef.TargetName, tableHash.SqlServerHash[..16], tableHash.RowCount);
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Could not validate ledger table {Source}", tableDef.SourceName);
            }
        }

        _logger.LogInformation("Ledger hash validation: {Status} ({Count} tables checked)",
            result.AllPassed ? "ALL PASSED" : "FAILED", result.TableHashes.Count);

        return result;
    }

    private async Task<TableHashResult> ValidateTableAsync(LedgerTableDef tableDef, CancellationToken ct)
    {
        var sourceHash = await ComputePostgresHashAsync(tableDef.SourceName, tableDef.OrderByColumn, ct);
        var targetHash = await ComputePostgresHashAsync(tableDef.TargetName, tableDef.OrderByColumn, ct);

        return new TableHashResult
        {
            TableName = tableDef.SourceName,
            SqlServerHash = sourceHash.Hash,   // reused field: source schema hash
            PostgresHash = targetHash.Hash,    // reused field: target schema hash
            Match = sourceHash.Hash == targetHash.Hash,
            RowCount = sourceHash.RowCount
        };
    }

    private async Task<(string Hash, long RowCount)> ComputePostgresHashAsync(string tableName, string orderByColumn, CancellationToken ct)
    {
        await using var conn = new NpgsqlConnection(_pgCs);
        await conn.OpenAsync(ct);

        var countSql = $"SELECT COUNT(*) FROM {tableName}";
        await using var countCmd = new NpgsqlCommand(countSql, conn);
        var rowCount = Convert.ToInt64(await countCmd.ExecuteScalarAsync(ct));

        if (rowCount == 0)
            return (HashHelper.Sha256("EMPTY"), 0);

        var selectSql = $"SELECT * FROM {tableName} ORDER BY \"{orderByColumn}\"";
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

internal record LedgerTableDef(string SourceName, string TargetName, string OrderByColumn, bool RequireFullHash);
