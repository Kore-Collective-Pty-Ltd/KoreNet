using System.Data;
using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using Npgsql;

namespace KoreNet.Data.Migrator.Services;

public class LedgerHashValidator
{
    private readonly string _pgCs;
    private readonly ILogger<LedgerHashValidator> _logger;
    private readonly LedgerTableDef[] _tables;

    public LedgerHashValidator(string pgCs, ILogger<LedgerHashValidator> logger, IEnumerable<LedgerTableDef>? tables = null)
    {
        _pgCs = pgCs;
        _logger = logger;
        _tables = tables?.ToArray() ?? [];
    }

    public async Task<HashValidationResult> ValidateAsync(CancellationToken ct = default)
    {
        var result = new HashValidationResult { AllPassed = true };
        try
        {
            ct.ThrowIfCancellationRequested();
            ValidateMappings(_tables);
            await using var conn = new NpgsqlConnection(_pgCs);
            await conn.OpenAsync(ct);
            await using var transaction = await conn.BeginTransactionAsync(IsolationLevel.RepeatableRead, ct);
            await using var readOnly = new NpgsqlCommand("SET TRANSACTION READ ONLY", conn, transaction);
            await readOnly.ExecuteNonQueryAsync(ct);

            foreach (var tableDef in _tables)
            {
                if (!await PgTableExistsAsync(conn, transaction, tableDef.SourceName, ct)
                    || !await PgTableExistsAsync(conn, transaction, tableDef.TargetName, ct))
                {
                    result.AllPassed = false;
                    result.Errors.Add($"Required comparison table missing: {tableDef.SourceName} or {tableDef.TargetName}");
                    _logger.LogError("Required ledger comparison table missing: {Source} or {Target}",
                        tableDef.SourceName, tableDef.TargetName);
                    continue;
                }

                var tableHash = await ValidateTableAsync(conn, transaction, tableDef, ct);
                result.TableHashes.Add(tableHash);

                if (!tableHash.Match)
                {
                    result.AllPassed = false;
                    result.Errors.Add($"Column metadata or data mismatch: {tableDef.SourceName} vs {tableDef.TargetName}");
                    _logger.LogError("HASH MISMATCH: {Source} vs {Target}: source={SourceHash}, target={TargetHash}",
                        tableDef.SourceName, tableDef.TargetName, tableHash.SqlServerHash, tableHash.PostgresHash);
                }
                else
                {
                    _logger.LogInformation("Hash MATCH: {Source} == {Target}: {Hash} ({Rows} rows)",
                        tableDef.SourceName, tableDef.TargetName, tableHash.SqlServerHash[..16], tableHash.RowCount);
                }
            }
            await transaction.RollbackAsync(ct);
        }
        catch (OperationCanceledException)
        {
            throw;
        }
        catch (Exception ex)
        {
            result.AllPassed = false;
            result.Errors.Add($"Comparison could not be completed ({ex.GetType().Name}); review diagnostic logs.");
            _logger.LogError(ex, "Ledger verification failed; data parity has not been established");
        }

        result.AllPassed &= _tables.Length > 0 && result.TableHashes.Count == _tables.Length;

        _logger.LogInformation("Ledger hash validation: {Status} ({Count} tables checked)",
            result.AllPassed ? "ALL PASSED" : "FAILED", result.TableHashes.Count);

        return result;
    }

    private async Task<TableHashResult> ValidateTableAsync(NpgsqlConnection conn, NpgsqlTransaction transaction, LedgerTableDef tableDef, CancellationToken ct)
    {
        var sourceHash = await ComputePostgresHashAsync(conn, transaction, tableDef.SourceName, tableDef.OrderByColumn, ct);
        var targetHash = await ComputePostgresHashAsync(conn, transaction, tableDef.TargetName, tableDef.OrderByColumn, ct);

        return new TableHashResult
        {
            TableName = tableDef.SourceName,
            SqlServerHash = sourceHash.Hash,   // reused field: source schema hash
            PostgresHash = targetHash.Hash,    // reused field: target schema hash
            Match = sourceHash.Hash == targetHash.Hash && sourceHash.RowCount == targetHash.RowCount,
            RowCount = sourceHash.RowCount
        };
    }

    private async Task<(string Hash, long RowCount)> ComputePostgresHashAsync(NpgsqlConnection conn, NpgsqlTransaction transaction, string tableName, string orderByColumn, CancellationToken ct)
    {
        var structure = await ReadStructureAsync(conn, transaction, tableName, ct);
        using var identifiers = new NpgsqlCommandBuilder();
        var qualifiedTable = string.Join(".", tableName.Split('.').Select(identifiers.QuoteIdentifier));
        var keyColumn = identifiers.QuoteIdentifier(orderByColumn);
        await using var keyCheck = new NpgsqlCommand(
            $"SELECT EXISTS (SELECT 1 FROM {qualifiedTable} GROUP BY {keyColumn} HAVING COUNT(*) > 1 OR {keyColumn} IS NULL)",
            conn, transaction);
        if (await keyCheck.ExecuteScalarAsync(ct) is true)
            throw new InvalidOperationException($"Comparison key is not unique and non-null: {tableName}");
        var selectSql = $"SELECT * FROM {qualifiedTable} ORDER BY {keyColumn}";
        await using var cmd = new NpgsqlCommand(selectSql, conn, transaction);
        cmd.CommandTimeout = 600;
        await using var reader = await cmd.ExecuteReaderAsync(ct);

        using var hash = HashHelper.CreateIncrementalSha256();
        hash.AppendData(JsonSerializer.SerializeToUtf8Bytes(structure));
        var columns = reader.GetColumnSchema().Select(column => new
        {
            column.ColumnName,
            column.DataTypeName,
            column.NumericPrecision,
            column.NumericScale,
            column.AllowDBNull,
            column.ColumnSize
        }).ToArray();
        hash.AppendData(JsonSerializer.SerializeToUtf8Bytes(columns));
        long count = 0;

        while (await reader.ReadAsync(ct))
        {
            var values = new object?[reader.FieldCount];
            for (int column = 0; column < reader.FieldCount; column++)
            {
                values[column] = reader.IsDBNull(column) ? null : reader.GetValue(column);
            }
            AppendRow(hash, values);
            count++;
        }

        return (HashHelper.FinalizeHash(hash), count);
    }

    private static async Task<string> ReadStructureAsync(NpgsqlConnection conn, NpgsqlTransaction transaction, string tableName, CancellationToken ct)
    {
        var parts = tableName.Split('.');
        await using var command = new NpgsqlCommand("""
            SELECT jsonb_build_object(
                'columns', COALESCE((
                    SELECT jsonb_agg(jsonb_build_object(
                        'name', a.attname,
                        'type', format_type(a.atttypid, a.atttypmod),
                        'not_null', a.attnotnull,
                        'identity', a.attidentity,
                        'generated', a.attgenerated,
                        'collation', a.attcollation::regcollation::text,
                        'default', pg_get_expr(d.adbin, d.adrelid)
                    ) ORDER BY a.attnum)
                    FROM pg_attribute a
                    LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
                    WHERE a.attrelid = t.oid AND a.attnum > 0 AND NOT a.attisdropped
                ), '[]'::jsonb),
                'constraints', COALESCE((
                    SELECT jsonb_agg(definition ORDER BY definition::text)
                    FROM (
                        SELECT jsonb_build_object(
                            'type', c.contype,
                            'definition', pg_get_constraintdef(c.oid),
                            'validated', c.convalidated,
                            'deferrable', c.condeferrable,
                            'deferred', c.condeferred
                        ) AS definition
                        FROM pg_constraint c WHERE c.conrelid = t.oid
                    ) constraints
                ), '[]'::jsonb),
                'indexes', COALESCE((
                    SELECT jsonb_agg(definition ORDER BY definition::text)
                    FROM (
                        SELECT jsonb_build_object(
                            'method', am.amname,
                            'unique', i.indisunique,
                            'primary', i.indisprimary,
                            'exclusion', i.indisexclusion,
                            'valid', i.indisvalid,
                            'ready', i.indisready,
                            'immediate', i.indimmediate,
                            'nulls_not_distinct', i.indnullsnotdistinct,
                            'key_count', i.indnkeyatts,
                            'options', i.indoption::text,
                            'operator_classes', i.indclass::text,
                            'collations', i.indcollation::text,
                            'predicate', pg_get_expr(i.indpred, i.indrelid),
                            'columns', (SELECT jsonb_agg(pg_get_indexdef(i.indexrelid, position, true) ORDER BY position)
                                        FROM generate_series(1, i.indnatts) position)
                        ) AS definition
                        FROM pg_index i
                        JOIN pg_class index_table ON index_table.oid = i.indexrelid
                        JOIN pg_am am ON am.oid = index_table.relam
                        WHERE i.indrelid = t.oid
                    ) indexes
                ), '[]'::jsonb)
            )::text
            FROM pg_class t JOIN pg_namespace n ON n.oid = t.relnamespace
            WHERE n.nspname = @schema AND t.relname = @table AND t.relkind IN ('r', 'p')
            """, conn, transaction);
        command.Parameters.AddWithValue("schema", parts[0]);
        command.Parameters.AddWithValue("table", parts[1]);
        return await command.ExecuteScalarAsync(ct) as string
            ?? throw new InvalidOperationException($"Table structure unavailable: {tableName}");
    }

    internal static void AppendRow(IncrementalHash hash, params object?[] values)
    {
        var normalized = values.Select(value => value is null or DBNull ? null : NormalizeValue(value)).ToArray();
        hash.AppendData(JsonSerializer.SerializeToUtf8Bytes(normalized));
    }

    internal static string NormalizeValue(object value)
    {
        return value switch
        {
            DateTime timestamp when timestamp.Kind == DateTimeKind.Local =>
                throw new InvalidOperationException("Local timestamps require an explicit migration timezone mapping"),
            DateTime timestamp => timestamp.ToString("O", CultureInfo.InvariantCulture),
            DateTimeOffset timestamp => timestamp.UtcDateTime.ToString("O", CultureInfo.InvariantCulture),
            decimal amount => amount.ToString("G29", CultureInfo.InvariantCulture),
            double number => number.ToString("R", CultureInfo.InvariantCulture),
            float number => number.ToString("R", CultureInfo.InvariantCulture),
            Guid identifier => identifier.ToString("D"),
            bool flag => flag ? "true" : "false",
            byte[] bytes => Convert.ToHexStringLower(bytes),
            string text => text,
            IFormattable formatted => formatted.ToString(null, CultureInfo.InvariantCulture),
            _ => throw new NotSupportedException($"No lossless migration encoding for {value.GetType().FullName}")
        };
    }

    private async Task<bool> PgTableExistsAsync(NpgsqlConnection conn, NpgsqlTransaction transaction, string tableName, CancellationToken ct)
    {
        var parts = tableName.Split('.');
        await using var cmd = new NpgsqlCommand(
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = @schema AND table_name = @table",
            conn, transaction);
        cmd.Parameters.AddWithValue("schema", parts[0]);
        cmd.Parameters.AddWithValue("table", parts[1]);
        return Convert.ToInt32(await cmd.ExecuteScalarAsync(ct)) > 0;
    }

    internal static void ValidateMappings(IReadOnlyList<LedgerTableDef> tables)
    {
        if (tables.Count == 0)
            throw new InvalidOperationException("MIGRATION_TABLE_MAPPING_REQUIRED: Supply reviewed source and target table mappings; table names are never inferred.");
        var sources = new HashSet<string>(StringComparer.Ordinal);
        var targets = new HashSet<string>(StringComparer.Ordinal);
        foreach (var table in tables)
        {
            if (table is null || string.IsNullOrWhiteSpace(table.SourceName)
                || string.IsNullOrWhiteSpace(table.TargetName)
                || string.IsNullOrWhiteSpace(table.OrderByColumn)
                || table.OrderByColumn.Contains('\0')
                || !ValidTableName(table.SourceName) || !ValidTableName(table.TargetName))
                throw new InvalidOperationException("MIGRATION_TABLE_MAPPING_INVALID: Schema-qualified tables and a comparison key are required.");
            if (table.SourceName == table.TargetName || !sources.Add(table.SourceName) || !targets.Add(table.TargetName))
                throw new InvalidOperationException("MIGRATION_TABLE_MAPPING_INVALID: Self-comparisons and duplicate source or target mappings are not evidence of migration.");
        }
    }

    private static bool ValidTableName(string name) =>
        name.Split('.') is [var schema, var table]
        && !string.IsNullOrWhiteSpace(schema) && !string.IsNullOrWhiteSpace(table)
        && !name.Contains('\0');
}

public record LedgerTableDef(string SourceName, string TargetName, string OrderByColumn);
