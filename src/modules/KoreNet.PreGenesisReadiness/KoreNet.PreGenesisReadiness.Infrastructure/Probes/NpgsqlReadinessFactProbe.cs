using System.Data.Common;
using System.Text.RegularExpressions;
using KoreNet.Common.Persistence;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using KoreNet.PreGenesisReadiness.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.PreGenesisReadiness.Infrastructure.Probes;

/// <summary>
/// Reads relation existence and row counts using <c>count(*)</c> on the
/// configured provider (SqlServer in production; PostgreSQL arm retained until
/// WO-2026-1005 WS-07).
/// </summary>
public sealed partial class NpgsqlReadinessFactProbe : IReadinessFactProbe, IMigrationIntegrityProbe
{
    private readonly ReadinessDbContext _db;

    public NpgsqlReadinessFactProbe(ReadinessDbContext db) => _db = db;

    private bool IsSql => KoreDb.IsSqlServer(KoreDb.Provider());

    public async Task PingAsync(CancellationToken ct = default)
    {
        await using var lease = await OpenAsync(ct).ConfigureAwait(false);
        await using var command = lease.Connection.CreateCommand();
        command.CommandText = "SELECT 1";
        _ = await command.ExecuteScalarAsync(ct).ConfigureAwait(false);
    }

    public async Task<SchemaFact> InspectSchemaAsync(string schema, CancellationToken ct = default)
    {
        var safeSchema = RequireIdentifier(schema, nameof(schema));

        await using var lease = await OpenAsync(ct).ConfigureAwait(false);
        await using var command = lease.Connection.CreateCommand();
        command.CommandText = IsSql
            ? """
            SELECT
                CASE WHEN EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = @schema) THEN 1 ELSE 0 END,
                (SELECT count(*) FROM information_schema.tables WHERE table_schema = @schema)
            """
            : """
            SELECT
                EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = @schema),
                (SELECT count(*) FROM information_schema.tables WHERE table_schema = @schema)
            """;
        command.AddParam("schema", safeSchema);

        await using var reader = await command.ExecuteReaderAsync(ct).ConfigureAwait(false);
        await reader.ReadAsync(ct).ConfigureAwait(false);

        var exists = IsSql ? reader.GetInt32(0) == 1 : reader.GetBoolean(0);
        return new SchemaFact(safeSchema, exists, (int)reader.GetInt64(1));
    }

    /// <summary>EF migration ids are prefixed with a 14-digit timestamp; anything else was stamped by hand.</summary>
    public async Task<IReadOnlyList<string>> GetHandStampedMigrationIdsAsync(CancellationToken ct = default)
    {
        await using var lease = await OpenAsync(ct).ConfigureAwait(false);
        await using var command = lease.Connection.CreateCommand();
        // readiness history lives in readiness_core; pg lineage kept lowercase.
        command.CommandText = IsSql
            ? """
            SELECT [MigrationId] FROM [readiness_core].[__EFMigrationsHistory]
            WHERE [MigrationId] NOT LIKE '[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][_]%'
            ORDER BY [MigrationId]
            """
            : """
            SELECT "MigrationId" FROM public."__EFMigrationsHistory"
            WHERE "MigrationId" !~ '^[0-9]{14}_'
            ORDER BY "MigrationId"
            """;

        var ids = new List<string>();
        try
        {
            await using var reader = await command.ExecuteReaderAsync(ct).ConfigureAwait(false);
            while (await reader.ReadAsync(ct).ConfigureAwait(false))
            {
                ids.Add(reader.GetString(0));
            }
        }
        catch (Exception ex) when (IsSql ? ex is Microsoft.Data.SqlClient.SqlException { Number: 208 }
                                          : ex is Npgsql.PostgresException { SqlState: "42P01" })
        {
            // history table absent — nothing hand-stamped can exist
        }
        return ids;
    }

    public async Task<TableFact> InspectTableAsync(string schema, string table, CancellationToken ct = default)
    {
        var safeSchema = RequireIdentifier(schema, nameof(schema));
        var safeTable = RequireIdentifier(table, nameof(table));

        await using var lease = await OpenAsync(ct).ConfigureAwait(false);

        if (!await RelationExistsAsync(lease.Connection, safeSchema, safeTable, ct).ConfigureAwait(false))
        {
            return new TableFact(safeSchema, safeTable, Exists: false, RowCount: 0);
        }

        // Identifiers are validated above and quoted here; they cannot carry SQL.
        await using var count = lease.Connection.CreateCommand();
        count.CommandText = $"SELECT count(*) FROM {Quote(safeSchema)}.{Quote(safeTable)}";
        var scalar = await count.ExecuteScalarAsync(ct).ConfigureAwait(false);

        return new TableFact(safeSchema, safeTable, Exists: true, RowCount: Convert.ToInt64(scalar));
    }

    public async Task<long> CountWhereAsync(
        string schema, string table, string column, ColumnCondition condition, CancellationToken ct = default)
    {
        var safeSchema = RequireIdentifier(schema, nameof(schema));
        var safeTable = RequireIdentifier(table, nameof(table));
        var safeColumn = RequireIdentifier(column, nameof(column));

        await using var lease = await OpenAsync(ct).ConfigureAwait(false);

        // Identifiers are validated and quoted; the predicate comes from a closed enum.
        await using var command = lease.Connection.CreateCommand();
        command.CommandText =
            $"SELECT count(*) FROM {Quote(safeSchema)}.{Quote(safeTable)} "
            + $"WHERE {Predicate(safeColumn, condition)}";

        return Convert.ToInt64(await command.ExecuteScalarAsync(ct).ConfigureAwait(false));
    }

    public async Task<long> CountMatchingWhereAsync(
        string schema,
        string table,
        string matchColumn,
        string matchValue,
        string conditionColumn,
        ColumnCondition condition,
        CancellationToken ct = default)
    {
        var safeSchema = RequireIdentifier(schema, nameof(schema));
        var safeTable = RequireIdentifier(table, nameof(table));
        var safeMatchColumn = RequireIdentifier(matchColumn, nameof(matchColumn));
        var safeConditionColumn = RequireIdentifier(conditionColumn, nameof(conditionColumn));

        await using var lease = await OpenAsync(ct).ConfigureAwait(false);

        await using var command = lease.Connection.CreateCommand();
        command.CommandText =
            $"SELECT count(*) FROM {Quote(safeSchema)}.{Quote(safeTable)} "
            + $"WHERE {Quote(safeMatchColumn)} = @value "
            + $"AND ({Predicate(safeConditionColumn, condition)})";
        command.AddParam("value", matchValue);

        return Convert.ToInt64(await command.ExecuteScalarAsync(ct).ConfigureAwait(false));
    }

    public async Task<long> CountMatchingPairAsync(
        string schema,
        string table,
        string firstColumn,
        string firstValue,
        string secondColumn,
        string secondValue,
        CancellationToken ct = default)
    {
        var safeSchema = RequireIdentifier(schema, nameof(schema));
        var safeTable = RequireIdentifier(table, nameof(table));
        var safeFirst = RequireIdentifier(firstColumn, nameof(firstColumn));
        var safeSecond = RequireIdentifier(secondColumn, nameof(secondColumn));

        await using var lease = await OpenAsync(ct).ConfigureAwait(false);

        await using var command = lease.Connection.CreateCommand();
        command.CommandText =
            $"SELECT count(*) FROM {Quote(safeSchema)}.{Quote(safeTable)} "
            + $"WHERE {Quote(safeFirst)} = @first AND {Quote(safeSecond)} = @second";
        command.AddParam("first", firstValue);
        command.AddParam("second", secondValue);

        return Convert.ToInt64(await command.ExecuteScalarAsync(ct).ConfigureAwait(false));
    }

    public async Task<long> CountDistinctAsync(
        string schema, string table, string column, CancellationToken ct = default)    {
        var safeSchema = RequireIdentifier(schema, nameof(schema));
        var safeTable = RequireIdentifier(table, nameof(table));
        var safeColumn = RequireIdentifier(column, nameof(column));

        await using var lease = await OpenAsync(ct).ConfigureAwait(false);

        await using var command = lease.Connection.CreateCommand();
        command.CommandText =
            $"SELECT count(DISTINCT {Quote(safeColumn)}) "
            + $"FROM {Quote(safeSchema)}.{Quote(safeTable)}";

        return Convert.ToInt64(await command.ExecuteScalarAsync(ct).ConfigureAwait(false));
    }

    private string Predicate(string validatedColumn, ColumnCondition condition)
    {
        var quoted = Quote(validatedColumn);
        if (IsSql)
        {
            // JSON columns store arrays/objects as nvarchar on SqlServer —
            // empty-array and empty-json conditions collapse to literal checks.
            return condition switch
            {
                ColumnCondition.NullOrBlank => $"{quoted} IS NULL OR LTRIM(RTRIM({quoted})) = ''",
                ColumnCondition.NullOrEmptyArray => $"{quoted} IS NULL OR {quoted} IN ('[]', '')",
                ColumnCondition.NonZero => $"{quoted} <> 0",
                ColumnCondition.NullOrEmptyJson =>
                    $"{quoted} IS NULL OR LTRIM(RTRIM({quoted})) IN ('null', '{{}}', '[]', '')",
                ColumnCondition.NotTrue => $"{quoted} IS NULL OR {quoted} <> 1",
                ColumnCondition.Null => $"{quoted} IS NULL",
                ColumnCondition.Expired => $"{quoted} IS NOT NULL AND {quoted} < SYSUTCDATETIME()",
                _ => throw new ArgumentOutOfRangeException(
                    nameof(condition), condition, "Unsupported column condition."),
            };
        }
        return condition switch
        {
            ColumnCondition.NullOrBlank => $"{quoted} IS NULL OR btrim({quoted}) = ''",
            ColumnCondition.NullOrEmptyArray => $"{quoted} IS NULL OR cardinality({quoted}) = 0",
            ColumnCondition.NonZero => $"{quoted} <> 0",
            ColumnCondition.NullOrEmptyJson =>
                $"{quoted} IS NULL OR btrim({quoted}::text) IN ('null', '{{}}', '[]', '')",
            ColumnCondition.NotTrue => $"{quoted} IS NOT TRUE",
            ColumnCondition.Null => $"{quoted} IS NULL",
            ColumnCondition.Expired => $"{quoted} IS NOT NULL AND {quoted} < now()",
            _ => throw new ArgumentOutOfRangeException(
                nameof(condition), condition, "Unsupported column condition."),
        };
    }

    public async Task<long> CountMatchingAsync(
        string schema, string table, string column, string value, CancellationToken ct = default)
    {
        var safeSchema = RequireIdentifier(schema, nameof(schema));
        var safeTable = RequireIdentifier(table, nameof(table));
        var safeColumn = RequireIdentifier(column, nameof(column));

        await using var lease = await OpenAsync(ct).ConfigureAwait(false);

        await using var command = lease.Connection.CreateCommand();
        command.CommandText =
            $"SELECT count(*) FROM {Quote(safeSchema)}.{Quote(safeTable)} WHERE {Quote(safeColumn)} = @value";
        command.AddParam("value", value);

        return Convert.ToInt64(await command.ExecuteScalarAsync(ct).ConfigureAwait(false));
    }

    private async Task<ConnectionLease> OpenAsync(CancellationToken ct)
    {
        var connection = _db.Database.GetDbConnection();
        if (connection.State == System.Data.ConnectionState.Open)
        {
            return new ConnectionLease(connection, ownsConnection: false);
        }

        await connection.OpenAsync(ct).ConfigureAwait(false);
        return new ConnectionLease(connection, ownsConnection: true);
    }

    /// <summary>Closes the connection only if this probe opened it.</summary>
    private readonly struct ConnectionLease(DbConnection connection, bool ownsConnection) : IAsyncDisposable
    {
        public DbConnection Connection { get; } = connection;

        public async ValueTask DisposeAsync()
        {
            if (ownsConnection)
            {
                await Connection.CloseAsync().ConfigureAwait(false);
            }
        }
    }

    private async Task<bool> RelationExistsAsync(
        DbConnection connection, string schema, string table, CancellationToken ct)
    {
        await using var command = connection.CreateCommand();
        command.CommandText = IsSql
            ? """
            SELECT CASE WHEN EXISTS (
                SELECT 1 FROM information_schema.tables
                WHERE table_schema = @schema AND table_name = @table
            ) THEN 1 ELSE 0 END
            """
            : """
            SELECT EXISTS (
                SELECT 1 FROM information_schema.tables
                WHERE table_schema = @schema AND table_name = @table
            )
            """;
        command.AddParam("schema", schema);
        command.AddParam("table", table);

        var result = await command.ExecuteScalarAsync(ct).ConfigureAwait(false);
        return IsSql ? Convert.ToInt32(result) == 1 : result is true;
    }

    private string Quote(string identifier) => KoreDb.QuoteIdent(identifier);

    private static string RequireIdentifier(string value, string parameterName)
    {
        if (string.IsNullOrWhiteSpace(value) || !IdentifierPattern().IsMatch(value))
        {
            throw new ArgumentException(
                $"'{value}' is not a valid SQL identifier for a readiness probe.", parameterName);
        }
        return value;
    }

    [GeneratedRegex("^[A-Za-z_][A-Za-z0-9_]{0,62}$")]
    private static partial Regex IdentifierPattern();
}
