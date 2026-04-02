using System.Diagnostics;
using Microsoft.Extensions.Logging;
using Npgsql;

namespace KoreNet.Data.Migrator.Services;

// PostgreSQL schema drift detector: compares public.* schema vs ledger.* schema
// within the same Azure PostgreSQL Flexible Server instance.
public class DataMigrationService
{
    private readonly string _pgCs;
    private readonly ILogger<DataMigrationService> _logger;

    public DataMigrationService(string pgCs, ILogger<DataMigrationService> logger)
    {
        _pgCs = pgCs;
        _logger = logger;
    }

    public async Task<DataMigrationResult> MigrateDataAsync(CancellationToken ct = default)
    {
        var result = new DataMigrationResult();
        var sw = Stopwatch.StartNew();

        try
        {
            var publicTables = await GetTablesInSchemaAsync("public", ct);
            var ledgerTables = await GetTablesInSchemaAsync("ledger", ct);

            _logger.LogInformation("Drift detection: public={Public} tables, ledger={Ledger} tables",
                publicTables.Count, ledgerTables.Count);

            result.TablesMigrated = ledgerTables.Count;

            foreach (var (tableName, rowCount) in publicTables)
            {
                var ledgerEquivalent = $"ledger.{tableName}";
                var matchedLedger = ledgerTables.FirstOrDefault(t => t.TableName.Equals(tableName, StringComparison.OrdinalIgnoreCase));

                var tableResult = new TableMigrationResult
                {
                    TableName = $"public.{tableName}",
                    RowsMigrated = rowCount,
                };

                if (matchedLedger.TableName is null)
                {
                    tableResult.Status = "LEDGER_TABLE_MISSING";
                    result.Errors.Add($"public.{tableName} has no ledger schema counterpart");
                    _logger.LogWarning("DRIFT: public.{Table} missing from ledger schema", tableName);
                }
                else
                {
                    var diff = matchedLedger.RowCount - rowCount;
                    tableResult.Status = diff == 0 ? "IN_SYNC" : "ROW_COUNT_DRIFT";
                    if (diff != 0)
                    {
                        result.Errors.Add($"public.{tableName}: public={rowCount} rows, ledger={matchedLedger.RowCount} rows (drift={diff:+#;-#;0})");
                        _logger.LogWarning("DRIFT: public.{Table} public={Public} vs ledger={Ledger}", tableName, rowCount, matchedLedger.RowCount);
                    }
                    else
                    {
                        _logger.LogInformation("IN_SYNC: public.{Table} ({Rows} rows)", tableName, rowCount);
                    }
                }

                result.TableResults.Add(tableResult);
                result.TotalRowsMigrated += rowCount;
            }

            result.Success = result.Errors.Count == 0;
            _logger.LogInformation("Schema drift detection {Status} in {Elapsed}: {Tables} tables checked",
                result.Success ? "CLEAN" : "DRIFT_DETECTED", sw.Elapsed, publicTables.Count);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Schema drift detection failed");
            result.Success = false;
            result.Errors.Add(ex.Message);
        }

        return result;
    }

    private async Task<List<(string TableName, long RowCount)>> GetTablesInSchemaAsync(string schema, CancellationToken ct)
    {
        var tables = new List<(string, long)>();

        await using var conn = new NpgsqlConnection(_pgCs);
        await conn.OpenAsync(ct);

        await using var cmd = new NpgsqlCommand(@"
            SELECT t.table_name,
                   (xpath('/row/cnt/text()', query_to_xml(format('SELECT COUNT(*) AS cnt FROM %I.%I', t.table_schema, t.table_name), false, true, '')))[1]::text::bigint AS row_count
            FROM information_schema.tables t
            WHERE t.table_schema = @schema
              AND t.table_type = 'BASE TABLE'
            ORDER BY t.table_name", conn);

        cmd.Parameters.AddWithValue("schema", schema);

        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
            tables.Add((reader.GetString(0), reader.GetInt64(1)));

        return tables;
    }

    private async Task<long> GetPgRowCountAsync(NpgsqlConnection conn, string tableName, CancellationToken ct)
    {
        try
        {
            await using var cmd = new NpgsqlCommand($"SELECT COUNT(*) FROM {tableName}", conn);
            var result = await cmd.ExecuteScalarAsync(ct);
            return Convert.ToInt64(result);
        }
        catch
        {
            return 0;
        }
    }

    private static string ToSnakeCase(string name)
    {
        return System.Text.RegularExpressions.Regex.Replace(name, "([a-z0-9])([A-Z])", "$1_$2").ToLower();
    }
}

internal class TableInfo
{
    public string SqlName { get; set; } = "";
    public string PgName { get; set; } = "";
    public long RowCount { get; set; }
    public bool IsLedgerTable { get; set; }
}

internal class ColumnInfo
{
    public string Name { get; set; } = "";
    public string SqlType { get; set; } = "";
}

            await using var pgConn = new NpgsqlConnection(_pgCs);
            await pgConn.OpenAsync(ct);

            await DisableForeignKeyChecksAsync(pgConn, ct);

            foreach (var table in tables)
            {
                var tableResult = await MigrateTableAsync(table, pgConn, ct);
                result.TableResults.Add(tableResult);

                if (tableResult.Status == "ERROR")
                {
                    result.Errors.Add($"{table.SqlName}: {tableResult.Error}");
                    _logger.LogError("Table {Table} migration failed: {Error}", table.SqlName, tableResult.Error);
                }
                else
                {
                    result.TablesMigrated++;
                    result.TotalRowsMigrated += tableResult.RowsMigrated;
                }
            }

            await EnableForeignKeyChecksAsync(pgConn, ct);

            result.Success = result.Errors.Count == 0;
            _logger.LogInformation("Data migration {Status}: {Tables} tables, {Rows} rows",
                result.Success ? "COMPLETED" : "COMPLETED_WITH_ERRORS",
                result.TablesMigrated, result.TotalRowsMigrated);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Data migration failed");
            result.Success = false;
            result.Errors.Add(ex.Message);
        }

        return result;
    }

    private async Task<List<TableInfo>> GetOrderedTablesAsync(CancellationToken ct)
    {
        var tables = new List<TableInfo>();

        await using var conn = new SqlConnection(_sqlCs);
        await conn.OpenAsync(ct);

        await using var cmd = new SqlCommand(@"
            WITH fk_deps AS (
                SELECT DISTINCT
                    OBJECT_SCHEMA_NAME(fk.parent_object_id) + '.' + OBJECT_NAME(fk.parent_object_id) AS child_table,
                    OBJECT_SCHEMA_NAME(fk.referenced_object_id) + '.' + OBJECT_NAME(fk.referenced_object_id) AS parent_table
                FROM sys.foreign_keys fk
            )
            SELECT
                s.name + '.' + t.name AS table_name,
                p.rows AS row_count,
                CASE WHEN EXISTS (SELECT 1 FROM fk_deps WHERE child_table = s.name + '.' + t.name) THEN 1 ELSE 0 END AS has_parent
            FROM sys.tables t
            INNER JOIN sys.schemas s ON t.schema_id = s.schema_id
            INNER JOIN sys.partitions p ON t.object_id = p.object_id AND p.index_id IN (0, 1)
            WHERE t.type = 'U'
            ORDER BY has_parent ASC, s.name, t.name", conn);

        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            var sqlName = reader.GetString(0);
            tables.Add(new TableInfo
            {
                SqlName = sqlName,
                PgName = ConvertTableName(sqlName),
                RowCount = reader.GetInt64(1),
                IsLedgerTable = LedgerTables.Contains(sqlName)
            });
        }

        return tables;
    }

    private async Task<TableMigrationResult> MigrateTableAsync(TableInfo table, NpgsqlConnection pgConn, CancellationToken ct)
    {
        var sw = Stopwatch.StartNew();
        var tableResult = new TableMigrationResult { TableName = table.SqlName };

        try
        {
            if (table.RowCount == 0)
            {
                tableResult.Status = "SKIPPED_EMPTY";
                tableResult.Duration = sw.Elapsed;
                _logger.LogInformation("Skipping empty table: {Table}", table.SqlName);
                return tableResult;
            }

            var existingCount = await GetPgRowCountAsync(pgConn, table.PgName, ct);
            if (existingCount >= table.RowCount)
            {
                tableResult.Status = "SKIPPED_ALREADY_MIGRATED";
                tableResult.RowsMigrated = existingCount;
                tableResult.Duration = sw.Elapsed;
                _logger.LogInformation("Table already migrated: {Table} ({Rows} rows)", table.SqlName, existingCount);
                return tableResult;
            }

            if (existingCount > 0)
            {
                await TruncatePgTableAsync(pgConn, table.PgName, ct);
                _logger.LogInformation("Truncated partially migrated table: {Table}", table.PgName);
            }

            var columns = await GetColumnsAsync(table.SqlName, ct);
            var pgColumns = columns.Select(c => ToSnakeCase(c.Name)).ToList();

            await using var sqlConn = new SqlConnection(_sqlCs);
            await sqlConn.OpenAsync(ct);

            var selectSql = $"SELECT * FROM [{table.SqlName.Split('.')[0]}].[{table.SqlName.Split('.')[1]}] WITH (NOLOCK)";
            await using var sqlCmd = new SqlCommand(selectSql, sqlConn);
            sqlCmd.CommandTimeout = 600;
            await using var sqlReader = await sqlCmd.ExecuteReaderAsync(ct);

            long rowCount = 0;
            const int batchSize = 5000;
            var batch = new List<object?[]>();

            while (await sqlReader.ReadAsync(ct))
            {
                var values = new object?[sqlReader.FieldCount];
                for (int i = 0; i < sqlReader.FieldCount; i++)
                {
                    if (sqlReader.IsDBNull(i))
                    {
                        values[i] = DBNull.Value;
                        continue;
                    }

                    values[i] = TransformValue(sqlReader.GetValue(i), columns[i].SqlType);
                }

                batch.Add(values);
                rowCount++;

                if (batch.Count >= batchSize)
                {
                    await BulkInsertAsync(pgConn, table.PgName, pgColumns, batch, ct);
                    batch.Clear();

                    if (rowCount % 50000 == 0)
                        _logger.LogInformation("  {Table}: {Rows:N0} rows migrated...", table.SqlName, rowCount);
                }
            }

            if (batch.Count > 0)
                await BulkInsertAsync(pgConn, table.PgName, pgColumns, batch, ct);

            var verifyCount = await GetPgRowCountAsync(pgConn, table.PgName, ct);
            if (verifyCount != rowCount)
            {
                tableResult.Status = "ERROR";
                tableResult.Error = $"Row count mismatch: SQL={rowCount}, PG={verifyCount}";
                tableResult.Duration = sw.Elapsed;
                return tableResult;
            }

            tableResult.RowsMigrated = rowCount;
            tableResult.Status = "SUCCESS";
            tableResult.Duration = sw.Elapsed;
            _logger.LogInformation("Table {Table}: {Rows:N0} rows migrated in {Duration}",
                table.SqlName, rowCount, sw.Elapsed);
        }
        catch (Exception ex)
        {
            tableResult.Status = "ERROR";
            tableResult.Error = ex.Message;
            tableResult.Duration = sw.Elapsed;
            _logger.LogError(ex, "Error migrating table {Table}", table.SqlName);
        }

        return tableResult;
    }

    private static object? TransformValue(object value, string sqlType)
    {
        return value switch
        {
            Guid g => g,
            decimal d when sqlType.Contains("money", StringComparison.OrdinalIgnoreCase) => d,
            bool b => b,
            DateTimeOffset dto => dto,
            DateTime dt => new DateTimeOffset(dt, TimeSpan.Zero),
            byte[] bytes => bytes,
            _ => value
        };
    }

    private async Task BulkInsertAsync(NpgsqlConnection pgConn, string tableName, List<string> columns, List<object?[]> rows, CancellationToken ct)
    {
        var colList = string.Join(", ", columns.Select(c => $"\"{c}\""));
        var paramPlaceholders = new StringBuilder();

        await using var transaction = await pgConn.BeginTransactionAsync(ct);
        try
        {
            foreach (var row in rows)
            {
                paramPlaceholders.Clear();
                var paramNames = new List<string>();
                for (int i = 0; i < row.Length; i++)
                {
                    paramNames.Add($"@p{i}");
                }

                var sql = $"INSERT INTO {tableName} ({colList}) VALUES ({string.Join(", ", paramNames)}) ON CONFLICT DO NOTHING";
                await using var cmd = new NpgsqlCommand(sql, pgConn, transaction);

                for (int i = 0; i < row.Length; i++)
                {
                    cmd.Parameters.AddWithValue($"p{i}", row[i] ?? DBNull.Value);
                }

                await cmd.ExecuteNonQueryAsync(ct);
            }

            await transaction.CommitAsync(ct);
        }
        catch
        {
            await transaction.RollbackAsync(ct);
            throw;
        }
    }

    private async Task<List<ColumnInfo>> GetColumnsAsync(string tableName, CancellationToken ct)
    {
        var parts = tableName.Split('.');
        var schema = parts[0];
        var table = parts[1];

        await using var conn = new SqlConnection(_sqlCs);
        await conn.OpenAsync(ct);

        await using var cmd = new SqlCommand(@"
            SELECT c.name, t.name AS type_name
            FROM sys.columns c
            INNER JOIN sys.types t ON c.user_type_id = t.user_type_id
            WHERE c.object_id = OBJECT_ID(@TableName)
            ORDER BY c.column_id", conn);

        cmd.Parameters.AddWithValue("@TableName", $"{schema}.{table}");
        await using var reader = await cmd.ExecuteReaderAsync(ct);

        var columns = new List<ColumnInfo>();
        while (await reader.ReadAsync(ct))
        {
            columns.Add(new ColumnInfo
            {
                Name = reader.GetString(0),
                SqlType = reader.GetString(1)
            });
        }

        return columns;
    }

    private async Task<long> GetPgRowCountAsync(NpgsqlConnection conn, string tableName, CancellationToken ct)
    {
        try
        {
            await using var cmd = new NpgsqlCommand($"SELECT COUNT(*) FROM {tableName}", conn);
            var result = await cmd.ExecuteScalarAsync(ct);
            return Convert.ToInt64(result);
        }
        catch
        {
            return 0;
        }
    }

    private async Task TruncatePgTableAsync(NpgsqlConnection conn, string tableName, CancellationToken ct)
    {
        await using var cmd = new NpgsqlCommand($"TRUNCATE TABLE {tableName} CASCADE", conn);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    private async Task DisableForeignKeyChecksAsync(NpgsqlConnection conn, CancellationToken ct)
    {
        await using var cmd = new NpgsqlCommand("SET session_replication_role = 'replica'", conn);
        await cmd.ExecuteNonQueryAsync(ct);
        _logger.LogInformation("Foreign key checks disabled for migration session");
    }

    private async Task EnableForeignKeyChecksAsync(NpgsqlConnection conn, CancellationToken ct)
    {
        await using var cmd = new NpgsqlCommand("SET session_replication_role = 'origin'", conn);
        await cmd.ExecuteNonQueryAsync(ct);
        _logger.LogInformation("Foreign key checks re-enabled");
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

internal class TableInfo
{
    public string SqlName { get; set; } = "";
    public string PgName { get; set; } = "";
    public long RowCount { get; set; }
    public bool IsLedgerTable { get; set; }
}

internal class ColumnInfo
{
    public string Name { get; set; } = "";
    public string SqlType { get; set; } = "";
}
