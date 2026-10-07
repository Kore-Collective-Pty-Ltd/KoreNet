using System.Data;
using System.Data.Common;
using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using KoreNet.Common.Persistence;
using Microsoft.Extensions.Logging;

namespace KoreNet.Data.Migrator.Services;

public class LedgerHashValidator
{
    private readonly string _cs;
    private readonly bool _isSql;
    private readonly ILogger<LedgerHashValidator> _logger;
    private readonly LedgerTableDef[] _tables;

    public LedgerHashValidator(string connectionString, ILogger<LedgerHashValidator> logger, IEnumerable<LedgerTableDef>? tables = null)
    {
        _cs = connectionString;
        _isSql = KoreDb.IsSqlServer(KoreDb.Provider());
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
            await using var conn = KoreDb.CreateResolved(_cs);
            await conn.OpenAsync(ct);
            await using var transaction = await conn.BeginTransactionAsync(IsolationLevel.RepeatableRead, ct);
            if (!_isSql)
            {
                // pg-only session flag; SqlServer RepeatableRead + rollback
                // provides the same snapshot guarantee.
                await using var readOnly = conn.CreateCommand();
                readOnly.Transaction = transaction;
                readOnly.CommandText = "SET TRANSACTION READ ONLY";
                await readOnly.ExecuteNonQueryAsync(ct);
            }

            foreach (var tableDef in _tables)
            {
                if (!await TableExistsAsync(conn, transaction, tableDef.SourceName, ct)
                    || !await TableExistsAsync(conn, transaction, tableDef.TargetName, ct))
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

    private async Task<TableHashResult> ValidateTableAsync(DbConnection conn, DbTransaction transaction, LedgerTableDef tableDef, CancellationToken ct)
    {
        var sourceHash = await ComputeTableHashAsync(conn, transaction, tableDef.SourceName, tableDef.OrderByColumn, ct);
        var targetHash = await ComputeTableHashAsync(conn, transaction, tableDef.TargetName, tableDef.OrderByColumn, ct);

        return new TableHashResult
        {
            TableName = tableDef.SourceName,
            SqlServerHash = sourceHash.Hash,   // reused field: source schema hash
            PostgresHash = targetHash.Hash,    // reused field: target schema hash
            Match = sourceHash.Hash == targetHash.Hash && sourceHash.RowCount == targetHash.RowCount,
            RowCount = sourceHash.RowCount
        };
    }

    private async Task<(string Hash, long RowCount)> ComputeTableHashAsync(DbConnection conn, DbTransaction transaction, string tableName, string orderByColumn, CancellationToken ct)
    {
        var structure = await ReadStructureAsync(conn, transaction, tableName, ct);
        var qualifiedTable = KoreDb.QuoteFqn(tableName);
        var keyColumn = KoreDb.QuoteIdent(orderByColumn);
        await using var keyCheck = conn.CreateCommand();
        keyCheck.Transaction = transaction;
        keyCheck.CommandText = _isSql
            ? $"SELECT CASE WHEN EXISTS (SELECT 1 FROM {qualifiedTable} GROUP BY {keyColumn} HAVING COUNT(*) > 1 OR {keyColumn} IS NULL) THEN 1 ELSE 0 END"
            : $"SELECT EXISTS (SELECT 1 FROM {qualifiedTable} GROUP BY {keyColumn} HAVING COUNT(*) > 1 OR {keyColumn} IS NULL)";
        var dupes = await keyCheck.ExecuteScalarAsync(ct);
        if (_isSql ? Convert.ToInt32(dupes) == 1 : dupes is true)
            throw new InvalidOperationException($"Comparison key is not unique and non-null: {tableName}");
        await using var cmd = conn.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = $"SELECT * FROM {qualifiedTable} ORDER BY {keyColumn}";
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

    private async Task<string> ReadStructureAsync(DbConnection conn, DbTransaction transaction, string tableName, CancellationToken ct)
    {
        var parts = tableName.Split('.');
        await using var command = conn.CreateCommand();
        command.Transaction = transaction;
        // Both arms emit a JSON structure descriptor {columns, constraints,
        // indexes} hashed into the parity digest. Shapes are provider-local —
        // comparisons only compare within one provider run.
        command.CommandText = _isSql
            ? """
            SELECT (
                SELECT (SELECT c.name AS [name],
                        ty.name
                            + CASE WHEN ty.name IN ('varchar','char','varbinary') AND c.max_length >= 0 THEN '(' + CAST(c.max_length AS varchar(10)) + ')'
                                   WHEN ty.name IN ('nvarchar','nchar') AND c.max_length >= 0 THEN '(' + CAST(c.max_length / 2 AS varchar(10)) + ')'
                                   WHEN ty.name IN ('varchar','nvarchar','char','nchar','varbinary') AND c.max_length < 0 THEN '(max)'
                                   WHEN ty.name IN ('decimal','numeric') THEN '(' + CAST(c.precision AS varchar(5)) + ',' + CAST(c.scale AS varchar(5)) + ')'
                                   ELSE '' END AS [type],
                        CAST(CASE WHEN c.is_nullable = 0 THEN 1 ELSE 0 END AS bit) AS [not_null],
                        c.is_identity AS [identity],
                        CAST(CASE WHEN c.is_computed = 1 THEN 'x' ELSE '' END AS varchar(1)) AS [generated],
                        c.collation_name AS [collation],
                        dc.definition AS [default]
                        FROM sys.columns c
                        JOIN sys.types ty ON ty.user_type_id = c.user_type_id
                        LEFT JOIN sys.default_constraints dc ON dc.parent_object_id = c.object_id AND dc.parent_column_id = c.column_id
                        WHERE c.object_id = t.object_id
                        ORDER BY c.column_id
                        FOR JSON PATH) AS [columns],
                       (SELECT con.[type] AS [type], con.name AS [definition], 1 AS [validated],
                               CAST(0 AS bit) AS [deferrable], CAST(0 AS bit) AS [deferred]
                        FROM sys.objects con
                        WHERE con.parent_object_id = t.object_id AND con.[type] IN ('C','D','F','PK','UQ')
                        ORDER BY con.name
                        FOR JSON PATH) AS [constraints],
                       (SELECT 'b-tree' AS [method], i.is_unique AS [unique], i.is_primary_key AS [primary],
                               CAST(0 AS bit) AS [exclusion], CAST(1 AS bit) AS [valid], CAST(1 AS bit) AS [ready],
                               CAST(1 AS bit) AS [immediate], CAST(0 AS bit) AS [nulls_not_distinct],
                               i.filter_definition AS [predicate],
                               (SELECT c2.name
                                FROM sys.index_columns ic
                                JOIN sys.columns c2 ON c2.object_id = ic.object_id AND c2.column_id = ic.column_id
                                WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id
                                ORDER BY ic.key_ordinal
                                FOR JSON PATH) AS [columns]
                        FROM sys.indexes i
                        WHERE i.object_id = t.object_id AND i.index_id > 0 AND i.is_hypothetical = 0
                        ORDER BY i.name
                        FOR JSON PATH) AS [indexes]
                FOR JSON PATH, WITHOUT_ARRAY_WRAPPER)
            FROM sys.tables t JOIN sys.schemas n ON n.schema_id = t.schema_id
            WHERE n.name = @schema AND t.name = @table
            """
            : """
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
            """;
        command.AddParam("schema", parts[0]);
        command.AddParam("table", parts[1]);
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

    private async Task<bool> TableExistsAsync(DbConnection conn, DbTransaction transaction, string tableName, CancellationToken ct)
    {
        var parts = tableName.Split('.');
        await using var cmd = conn.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText =
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = @schema AND table_name = @table";
        cmd.AddParam("schema", parts[0]);
        cmd.AddParam("table", parts[1]);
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
