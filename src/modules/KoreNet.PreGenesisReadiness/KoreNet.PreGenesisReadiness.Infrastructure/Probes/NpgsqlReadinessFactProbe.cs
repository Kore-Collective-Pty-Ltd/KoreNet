using System.Text.RegularExpressions;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using KoreNet.PreGenesisReadiness.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;
using Npgsql;

namespace KoreNet.PreGenesisReadiness.Infrastructure.Probes;

/// <summary>
/// Reads relation existence and row counts from PostgreSQL using <c>count(*)</c>.
/// </summary>
public sealed partial class NpgsqlReadinessFactProbe : IReadinessFactProbe
{
    private readonly ReadinessDbContext _db;

    public NpgsqlReadinessFactProbe(ReadinessDbContext db) => _db = db;

    public async Task<TableFact> InspectTableAsync(string schema, string table, CancellationToken ct = default)
    {
        var safeSchema = RequireIdentifier(schema, nameof(schema));
        var safeTable = RequireIdentifier(table, nameof(table));

        var connection = (NpgsqlConnection)_db.Database.GetDbConnection();
        var opened = false;
        if (connection.State != System.Data.ConnectionState.Open)
        {
            await connection.OpenAsync(ct).ConfigureAwait(false);
            opened = true;
        }

        try
        {
            if (!await RelationExistsAsync(connection, safeSchema, safeTable, ct).ConfigureAwait(false))
            {
                return new TableFact(safeSchema, safeTable, Exists: false, RowCount: 0);
            }

            // Identifiers are validated above and quoted here; they cannot carry SQL.
            await using var count = new NpgsqlCommand(
                $"SELECT count(*) FROM {Quote(safeSchema)}.{Quote(safeTable)}", connection);
            var scalar = await count.ExecuteScalarAsync(ct).ConfigureAwait(false);

            return new TableFact(safeSchema, safeTable, Exists: true, RowCount: Convert.ToInt64(scalar));
        }
        finally
        {
            if (opened)
            {
                await connection.CloseAsync().ConfigureAwait(false);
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
