namespace KoreNet.PreGenesisReadiness.Core.Interfaces;

/// <summary>
/// Observed state of a relation. <paramref name="RowCount"/> is meaningful only when
/// <paramref name="Exists"/> is true.
/// </summary>
public sealed record TableFact(string Schema, string Table, bool Exists, long RowCount)
{
    public string QualifiedName => $"{Schema}.{Table}";
}

/// <summary>
/// Observed state of a schema. <paramref name="TableCount"/> is meaningful only when
/// <paramref name="Exists"/> is true.
/// </summary>
public sealed record SchemaFact(string Schema, bool Exists, int TableCount);

/// <summary>
/// A structural condition a probe can evaluate over a single column. Deliberately a closed set:
/// callers cannot supply SQL, so a column name is the only caller-controlled identifier and it is
/// validated and quoted by the implementation.
/// </summary>
public enum ColumnCondition
{
    /// <summary>Text column that is NULL or contains only whitespace.</summary>
    NullOrBlank,

    /// <summary>Array column that is NULL or has no elements.</summary>
    NullOrEmptyArray,

    /// <summary>Numeric column holding a value other than zero.</summary>
    NonZero,
}

/// <summary>
/// Reads observable facts from the operational store so a readiness check can assert a data
/// property rather than assert itself.
/// </summary>
/// <remarks>
/// Implementations MUST derive row counts from <c>count(*)</c>. The <c>pg_stat_*</c> counters are
/// not populated in this estate — the July 2026 migration was a physical restore, which carries
/// data files but not statistics, and leaves <c>stats_reset</c> NULL so the counters look
/// trustworthy. Three false conclusions were drawn from them before this was caught.
/// </remarks>
public interface IReadinessFactProbe
{
    Task<TableFact> InspectTableAsync(string schema, string table, CancellationToken ct = default);

    Task<SchemaFact> InspectSchemaAsync(string schema, CancellationToken ct = default);

    /// <summary>Rows where <paramref name="column"/> satisfies <paramref name="condition"/>.</summary>
    Task<long> CountWhereAsync(
        string schema, string table, string column, ColumnCondition condition, CancellationToken ct = default);

    /// <summary>Rows where <paramref name="column"/> equals <paramref name="value"/>.</summary>
    Task<long> CountMatchingAsync(
        string schema, string table, string column, string value, CancellationToken ct = default);

    /// <summary>Round-trips a trivial query. Throws if the server cannot be reached.</summary>
    Task PingAsync(CancellationToken ct = default);
}

/// <summary>
/// Reports migration-history integrity.
/// </summary>
/// <remarks>
/// EF guards migrations on the history ledger while hand-written SQL guards on object
/// existence, and neither detects the other. A hand-stamped history row — one without EF's
/// 14-digit timestamp prefix — records a migration as applied whose DDL may never have run.
/// Ten such rows exist, which is how the <c>ops</c> schema came to resolve with the wrong
/// columns (§0.8).
/// </remarks>
public interface IMigrationIntegrityProbe
{
    Task<IReadOnlyList<string>> GetHandStampedMigrationIdsAsync(CancellationToken ct = default);
}
