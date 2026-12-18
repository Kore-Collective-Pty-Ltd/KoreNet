using System.Data;
using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Logging;

namespace KoreNet.Data.Migrator.Services;

public class LedgerHashValidator
{
    private readonly string _sqlCs;
    private readonly ILogger<LedgerHashValidator> _logger;
    private readonly LedgerTableDef[] _tables;

    public LedgerHashValidator(string sqlCs, ILogger<LedgerHashValidator> logger, IEnumerable<LedgerTableDef>? tables = null)
    {
        _sqlCs = sqlCs;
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
            await using var conn = new SqlConnection(_sqlCs);
            await conn.OpenAsync(ct);
            await using var transaction = (SqlTransaction)await conn.BeginTransactionAsync(IsolationLevel.RepeatableRead, ct);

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
                        tableDef.SourceName, tableDef.TargetName, tableHash.SqlServerHash, tableHash.TargetSchemaHash);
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

    private async Task<TableHashResult> ValidateTableAsync(SqlConnection conn, SqlTransaction transaction, LedgerTableDef tableDef, CancellationToken ct)
    {
        var sourceHash = await ComputeTableHashAsync(conn, transaction, tableDef.SourceName, tableDef.OrderByColumn, ct);
        var targetHash = await ComputeTableHashAsync(conn, transaction, tableDef.TargetName, tableDef.OrderByColumn, ct);

        return new TableHashResult
        {
            TableName = tableDef.SourceName,
            SqlServerHash = sourceHash.Hash,   // reused field: source schema hash
            TargetSchemaHash = targetHash.Hash,    // reused field: target schema hash
            Match = sourceHash.Hash == targetHash.Hash && sourceHash.RowCount == targetHash.RowCount,
            RowCount = sourceHash.RowCount
        };
    }

    private async Task<(string Hash, long RowCount)> ComputeTableHashAsync(SqlConnection conn, SqlTransaction transaction, string tableName, string orderByColumn, CancellationToken ct)
    {
        var structure = await ReadStructureAsync(conn, transaction, tableName, ct);
        var parts = tableName.Split('.');
        var qualifiedTable = string.Join(".", parts.Select(PreFlightValidator.QuoteIdentifier));
        var keyColumn = PreFlightValidator.QuoteIdentifier(orderByColumn);
        await using var keyCheck = new SqlCommand(
            $"SELECT CASE WHEN EXISTS (SELECT 1 FROM {qualifiedTable} GROUP BY {keyColumn} HAVING COUNT(*) > 1 OR {keyColumn} IS NULL) THEN 1 ELSE 0 END",
            conn, transaction);
        if (Convert.ToInt32(await keyCheck.ExecuteScalarAsync(ct)) == 1)
            throw new InvalidOperationException($"Comparison key is not unique and non-null: {tableName}");
        var selectSql = $"SELECT * FROM {qualifiedTable} ORDER BY {keyColumn}";
        await using var cmd = new SqlCommand(selectSql, conn, transaction);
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

    private static async Task<string> ReadStructureAsync(SqlConnection conn, SqlTransaction transaction, string tableName, CancellationToken ct)
    {
        var parts = tableName.Split('.');
        var schema = parts[0];
        var table = parts[1];
        // Deterministic structural fingerprint from the SQL Server system
        // catalogs: columns (type/nullability/identity/computed/default),
        // constraints and indexes, serialized as JSON.
        await using var command = new SqlCommand("""
            DECLARE @object_id INT = OBJECT_ID(@qualifiedName);
            IF @object_id IS NULL
                SELECT NULL AS structure;
            ELSE
            SELECT
                '{"columns":' + ISNULL((
                    SELECT c.name AS [name],
                           ty.name AS [type],
                           c.max_length AS [max_length],
                           c.precision AS [precision],
                           c.scale AS [scale],
                           c.is_nullable AS [nullable],
                           c.is_identity AS [identity],
                           c.is_computed AS [computed],
                           dc.definition AS [default],
                           COL_LENGTH(@qualifiedName, c.name) AS [column_size]
                    FROM sys.columns c
                    JOIN sys.types ty ON ty.user_type_id = c.user_type_id
                    LEFT JOIN sys.default_constraints dc ON dc.parent_object_id = c.object_id AND dc.parent_column_id = c.column_id
                    WHERE c.object_id = @object_id AND c.column_id > 0
                    ORDER BY c.column_id
                    FOR JSON PATH), '[]')
                + ',"constraints":' + ISNULL((
                    SELECT o.type_desc AS [type],
                           o.name AS [name],
                           o.create_date AS [created],
                           fk.is_not_trusted AS [not_trusted],
                           fk.delete_referential_action_desc AS [on_delete],
                           fk.update_referential_action_desc AS [on_update]
                    FROM sys.objects o
                    LEFT JOIN sys.foreign_keys fk ON fk.object_id = o.object_id
                    WHERE o.parent_object_id = @object_id
                      AND o.type IN ('C','D','F','PK','UQ')
                    ORDER BY o.name
                    FOR JSON PATH), '[]')
                + ',"indexes":' + ISNULL((
                    SELECT i.name AS [name],
                           i.type_desc AS [type],
                           i.is_unique AS [unique],
                           i.is_primary_key AS [primary_key],
                           i.has_filter AS [has_filter],
                           i.filter_definition AS [filter],
                           STUFF((
                               SELECT ',' + QUOTENAME(c.name)
                               FROM sys.index_columns ic
                               JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
                               WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 0
                               ORDER BY ic.key_ordinal
                               FOR XML PATH('')), 1, 1, '') AS [key_columns]
                    FROM sys.indexes i
                    WHERE i.object_id = @object_id AND i.index_id > 0
                    ORDER BY i.name
                    FOR JSON PATH), '[]') + '}' AS structure;
            """, conn, transaction);
        command.Parameters.AddWithValue("qualifiedName", $"{schema}.{table}");
        var value = await command.ExecuteScalarAsync(ct);
        return value as string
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

    private async Task<bool> TableExistsAsync(SqlConnection conn, SqlTransaction transaction, string tableName, CancellationToken ct)
    {
        var parts = tableName.Split('.');
        await using var cmd = new SqlCommand(
            "SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = @schema AND TABLE_NAME = @table",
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
