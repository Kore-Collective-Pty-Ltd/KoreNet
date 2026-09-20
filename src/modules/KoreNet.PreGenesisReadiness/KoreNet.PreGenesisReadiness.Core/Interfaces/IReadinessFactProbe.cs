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
}
