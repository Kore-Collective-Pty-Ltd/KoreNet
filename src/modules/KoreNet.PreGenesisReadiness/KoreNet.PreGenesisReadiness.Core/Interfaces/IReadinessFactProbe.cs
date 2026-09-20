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

    /// <summary>JSON column that is NULL or carries no content: <c>null</c>, <c>{}</c> or <c>[]</c>.</summary>
    NullOrEmptyJson,

    /// <summary>Boolean column that is NULL or false.</summary>
    NotTrue,

    /// <summary>Column of any type that is NULL. The only condition safe on uuid and timestamp.</summary>
    Null,

    /// <summary>Timestamp that has passed. NULL means no expiry and is not deficient.</summary>
    Expired,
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

    /// <summary>
    /// Rows where <paramref name="matchColumn"/> equals <paramref name="matchValue"/> AND
    /// <paramref name="conditionColumn"/> satisfies <paramref name="condition"/>. Scopes a field
    /// assertion to one row, so a corridor can be judged on its own record rather than the table.
    /// </summary>
    Task<long> CountMatchingWhereAsync(
        string schema,
        string table,
        string matchColumn,
        string matchValue,
        string conditionColumn,
        ColumnCondition condition,
        CancellationToken ct = default);

    /// <summary>Rows where both columns equal their respective values.</summary>
    Task<long> CountMatchingPairAsync(
        string schema,
        string table,
        string firstColumn,
        string firstValue,
        string secondColumn,
        string secondValue,
        CancellationToken ct = default);

    /// <summary>Distinct non-null values of <paramref name="column"/>.</summary>
    /// <remarks>
    /// Distinguishes a value that discriminates between rows from one that is constant. A checksum
    /// identical across six different ledgers is not a checksum of those ledgers.
    /// </remarks>
    Task<long> CountDistinctAsync(
        string schema, string table, string column, CancellationToken ct = default);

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
