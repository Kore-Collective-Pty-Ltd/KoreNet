using System.Text.RegularExpressions;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using KoreNet.PreGenesisReadiness.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;
using Npgsql;

namespace KoreNet.PreGenesisReadiness.Infrastructure.Probes;

/// <summary>
/// Reads relation existence and row counts from PostgreSQL using <c>count(*)</c>.
/// </summary>
public sealed partial class NpgsqlReadinessFactProbe : IReadinessFactProbe, IMigrationIntegrityProbe
{
    private readonly ReadinessDbContext _db;

    public NpgsqlReadinessFactProbe(ReadinessDbContext db) => _db = db;

    public async Task PingAsync(CancellationToken ct = default)
    {
        await using var lease = await OpenAsync(ct).ConfigureAwait(false);
        await using var command = new NpgsqlCommand("SELECT 1", lease.Connection);
        _ = await command.ExecuteScalarAsync(ct).ConfigureAwait(false);
    }

    public async Task<SchemaFact> InspectSchemaAsync(string schema, CancellationToken ct = default)
    {
        var safeSchema = RequireIdentifier(schema, nameof(schema));

        await using var lease = await OpenAsync(ct).ConfigureAwait(false);
        await using var command = new NpgsqlCommand(
            """
            SELECT
                EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = @schema),
                (SELECT count(*) FROM information_schema.tables WHERE table_schema = @schema)
            """, lease.Connection);
        command.Parameters.AddWithValue("schema", safeSchema);

        await using var reader = await command.ExecuteReaderAsync(ct).ConfigureAwait(false);
        await reader.ReadAsync(ct).ConfigureAwait(false);

        return new SchemaFact(safeSchema, reader.GetBoolean(0), (int)reader.GetInt64(1));
    }

    /// <summary>EF migration ids are prefixed with a 14-digit timestamp; anything else was stamped by hand.</summary>
    public async Task<IReadOnlyList<string>> GetHandStampedMigrationIdsAsync(CancellationToken ct = default)
    {
        await using var lease = await OpenAsync(ct).ConfigureAwait(false);
        await using var command = new NpgsqlCommand(
            """
            SELECT "MigrationId" FROM public."__EFMigrationsHistory"
            WHERE "MigrationId" !~ '^[0-9]{14}_'
            ORDER BY "MigrationId"
            """, lease.Connection);

        var ids = new List<string>();
        await using var reader = await command.ExecuteReaderAsync(ct).ConfigureAwait(false);
        while (await reader.ReadAsync(ct).ConfigureAwait(false))
        {
            ids.Add(reader.GetString(0));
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
        await using var count = new NpgsqlCommand(
            $"SELECT count(*) FROM {Quote(safeSchema)}.{Quote(safeTable)}", lease.Connection);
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
        await using var command = new NpgsqlCommand(
            $"SELECT count(*) FROM {Quote(safeSchema)}.{Quote(safeTable)} "
            + $"WHERE {Predicate(safeColumn, condition)}", lease.Connection);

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

        await using var command = new NpgsqlCommand(
            $"SELECT count(*) FROM {Quote(safeSchema)}.{Quote(safeTable)} "
            + $"WHERE {Quote(safeMatchColumn)} = @value "
            + $"AND ({Predicate(safeConditionColumn, condition)})", lease.Connection);
        command.Parameters.AddWithValue("value", matchValue);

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

        await using var command = new NpgsqlCommand(
            $"SELECT count(*) FROM {Quote(safeSchema)}.{Quote(safeTable)} "
            + $"WHERE {Quote(safeFirst)} = @first AND {Quote(safeSecond)} = @second", lease.Connection);
        command.Parameters.AddWithValue("first", firstValue);
        command.Parameters.AddWithValue("second", secondValue);

        return Convert.ToInt64(await command.ExecuteScalarAsync(ct).ConfigureAwait(false));
    }

    public async Task<long> CountDistinctAsync(
        string schema, string table, string column, CancellationToken ct = default)    {
        var safeSchema = RequireIdentifier(schema, nameof(schema));
        var safeTable = RequireIdentifier(table, nameof(table));
        var safeColumn = RequireIdentifier(column, nameof(column));

        await using var lease = await OpenAsync(ct).ConfigureAwait(false);

        await using var command = new NpgsqlCommand(
            $"SELECT count(DISTINCT {Quote(safeColumn)}) "
            + $"FROM {Quote(safeSchema)}.{Quote(safeTable)}", lease.Connection);

        return Convert.ToInt64(await command.ExecuteScalarAsync(ct).ConfigureAwait(false));
    }

    private static string Predicate(string validatedColumn, ColumnCondition condition)
    {
        var quoted = Quote(validatedColumn);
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

        await using var command = new NpgsqlCommand(
            $"SELECT count(*) FROM {Quote(safeSchema)}.{Quote(safeTable)} WHERE {Quote(safeColumn)} = @value",
            lease.Connection);
        command.Parameters.AddWithValue("value", value);

        return Convert.ToInt64(await command.ExecuteScalarAsync(ct).ConfigureAwait(false));
    }

    private async Task<ConnectionLease> OpenAsync(CancellationToken ct)
    {
        var connection = (NpgsqlConnection)_db.Database.GetDbConnection();
        if (connection.State == System.Data.ConnectionState.Open)
        {
            return new ConnectionLease(connection, ownsConnection: false);
        }

        await connection.OpenAsync(ct).ConfigureAwait(false);
        return new ConnectionLease(connection, ownsConnection: true);
    }

    /// <summary>Closes the connection only if this probe opened it.</summary>
    private readonly struct ConnectionLease(NpgsqlConnection connection, bool ownsConnection) : IAsyncDisposable
    {
        public NpgsqlConnection Connection { get; } = connection;

        public async ValueTask DisposeAsync()
        {
            if (ownsConnection)
            {
                await Connection.CloseAsync().ConfigureAwait(false);
            }
        }
    }

    private static async Task<bool> RelationExistsAsync(
        NpgsqlConnection connection, string schema, string table, CancellationToken ct)
    {
        await using var command = new NpgsqlCommand(
            """
            SELECT EXISTS (
                SELECT 1 FROM information_schema.tables
                WHERE table_schema = @schema AND table_name = @table
            )
            """, connection);
        command.Parameters.AddWithValue("schema", schema);
        command.Parameters.AddWithValue("table", table);

        return await command.ExecuteScalarAsync(ct).ConfigureAwait(false) is true;
    }

    private static string Quote(string identifier) => $"\"{identifier.Replace("\"", "\"\"")}\"";

    private static string RequireIdentifier(string value, string parameterName)
    {
        if (string.IsNullOrWhiteSpace(value) || !IdentifierPattern().IsMatch(value))
        {
            throw new ArgumentException(
                $"'{value}' is not a valid PostgreSQL identifier for a readiness probe.", parameterName);
        }
        return value;
    }

    [GeneratedRegex("^[A-Za-z_][A-Za-z0-9_]{0,62}$")]
    private static partial Regex IdentifierPattern();
}
