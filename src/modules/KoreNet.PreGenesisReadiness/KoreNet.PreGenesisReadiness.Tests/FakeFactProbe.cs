using KoreNet.PreGenesisReadiness.Core.Interfaces;

namespace KoreNet.PreGenesisReadiness.Tests;

/// <summary>
/// In-memory fact probe. Seeded from counts measured against korenet_fabric so the tests
/// exercise the behaviour the real estate produces.
/// </summary>
public sealed class FakeFactProbe : IReadinessFactProbe
{
    private readonly Dictionary<string, long> _tables = new(StringComparer.Ordinal);
    private readonly Dictionary<string, int> _schemas = new(StringComparer.Ordinal);
    private readonly Dictionary<string, long> _conditionCounts = new(StringComparer.Ordinal);
    private readonly Dictionary<string, long> _valueMatches = new(StringComparer.Ordinal);
    private readonly Dictionary<string, long> _scopedConditions = new(StringComparer.Ordinal);

    public Exception? Throws { get; init; }

    public FakeFactProbe WithTable(string schema, string table, long rows)
    {
        _tables[$"{schema}.{table}"] = rows;
        return this;
    }

    public FakeFactProbe WithSchema(string schema, int tableCount)
    {
        _schemas[schema] = tableCount;
        return this;
    }

    public FakeFactProbe WithConditionCount(
        string schema, string table, string column, ColumnCondition condition, long count)
    {
        _conditionCounts[$"{schema}.{table}.{column}.{condition}"] = count;
        return this;
    }

    public FakeFactProbe WithValueMatch(string schema, string table, string column, string value, long count)
    {
        _valueMatches[$"{schema}.{table}.{column}={value}"] = count;
        return this;
    }

    /// <summary>Rows matching <paramref name="matchValue"/> whose <paramref name="conditionColumn"/> is deficient.</summary>
    public FakeFactProbe WithScopedCondition(
        string schema, string table, string matchColumn, string matchValue,
        string conditionColumn, ColumnCondition condition, long count)
    {
        _scopedConditions[$"{schema}.{table}.{matchColumn}={matchValue}.{conditionColumn}.{condition}"] = count;
        return this;
    }

    public Task<TableFact> InspectTableAsync(string schema, string table, CancellationToken ct = default)
    {
        ThrowIfConfigured();
        return Task.FromResult(_tables.TryGetValue($"{schema}.{table}", out var rows)
            ? new TableFact(schema, table, true, rows)
            : new TableFact(schema, table, false, 0));
    }

    public Task<SchemaFact> InspectSchemaAsync(string schema, CancellationToken ct = default)
    {
        ThrowIfConfigured();
        return Task.FromResult(_schemas.TryGetValue(schema, out var count)
            ? new SchemaFact(schema, true, count)
            : new SchemaFact(schema, false, 0));
    }

    public Task<long> CountWhereAsync(
        string schema, string table, string column, ColumnCondition condition, CancellationToken ct = default)
    {
        ThrowIfConfigured();
        return Task.FromResult(
            _conditionCounts.TryGetValue($"{schema}.{table}.{column}.{condition}", out var count) ? count : 0);
    }

    public Task<long> CountMatchingAsync(
        string schema, string table, string column, string value, CancellationToken ct = default)
    {
        ThrowIfConfigured();
        return Task.FromResult(
            _valueMatches.TryGetValue($"{schema}.{table}.{column}={value}", out var count) ? count : 0);
    }

    public Task<long> CountMatchingWhereAsync(
        string schema,
        string table,
        string matchColumn,
        string matchValue,
        string conditionColumn,
        ColumnCondition condition,
        CancellationToken ct = default)
    {
        ThrowIfConfigured();
        var key = $"{schema}.{table}.{matchColumn}={matchValue}.{conditionColumn}.{condition}";
        return Task.FromResult(_scopedConditions.TryGetValue(key, out var count) ? count : 0);
    }

    public Task PingAsync(CancellationToken ct = default)
    {
        ThrowIfConfigured();
        return Task.CompletedTask;
    }

    private void ThrowIfConfigured()
    {
        if (Throws is not null)
        {
            throw Throws;
        }
    }
}
