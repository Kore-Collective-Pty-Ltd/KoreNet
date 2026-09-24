using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Builds check results that are backed by an observed fact, and records that fact as evidence.
/// </summary>
/// <remarks>
/// A check built here can return <see cref="CheckStatus.Passed"/> only when the probe ran and the
/// asserted property held. A missing relation, an empty relation, or a probe that could not run
/// all resolve downward. This is the control for the defect where 33.2M checks reported 99.81%
/// "Passed" against schemas containing zero rows: the checks asserted nothing and could not fail.
/// </remarks>
public static class DataBackedCheck
{
    /// <summary>
    /// Passes only when <paramref name="table"/> exists and holds at least
    /// <paramref name="minimumRows"/> rows.
    /// </summary>
    public static async Task<CheckResult> RequirePopulatedAsync(
        IReadinessFactProbe probe,
        string checkName,
        string schema,
        string table,
        string detail,
        bool isGenesisBlocker,
        long minimumRows = 1,
        CancellationToken ct = default)
    {
        var entity = $"{schema}.{table}";

        TableFact fact;
        try
        {
            fact = await probe.InspectTableAsync(schema, table, ct).ConfigureAwait(false);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            return new CheckResult(
                checkName, entity, CheckStatus.Error,
                $"{detail} — NOT VERIFIED: probe failed ({ex.GetType().Name}: {ex.Message})",
                isGenesisBlocker,
                Evidence(new { probe = "failed", error = ex.GetType().Name }));
        }

        if (!fact.Exists)
        {
            return new CheckResult(
                checkName, entity, CheckStatus.Failed,
                $"{detail} — FAILED: relation {entity} does not exist",
                isGenesisBlocker,
                Evidence(new { exists = false, method = "count(*)" }));
        }

        if (fact.RowCount < minimumRows)
        {
            return new CheckResult(
                checkName, entity, CheckStatus.Failed,
                $"{detail} — FAILED: {entity} holds {fact.RowCount} rows, requires at least {minimumRows}",
                isGenesisBlocker,
                Evidence(new { exists = true, rowCount = fact.RowCount, minimumRows, method = "count(*)" }));
        }

        return new CheckResult(
            checkName, entity, CheckStatus.Passed,
            $"{detail} — {fact.RowCount} rows observed",
            isGenesisBlocker,
            Evidence(new { exists = true, rowCount = fact.RowCount, minimumRows, method = "count(*)" }));
    }

    /// <summary>
    /// Records a check that has no implementation yet. Never returns
    /// <see cref="CheckStatus.Passed"/> — an unevaluated check is not a passing one.
    /// </summary>
    public static CheckResult NotYetImplemented(
        string checkName, string entity, string detail, bool isGenesisBlocker) =>
        new(checkName, entity, CheckStatus.Skipped,
            $"{detail} — NOT EVALUATED: no data-backed implementation",
            isGenesisBlocker,
            Evidence(new { evaluated = false }));

    private static string Evidence(object value) => JsonSerializer.Serialize(value);
}
