using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 14 — Ledger Merge Precondition Checks. Readiness only; never merges.
/// </summary>
/// <remarks>
/// A merge already ran on 2026-09-04 and recorded itself Completed across all six ledger types.
/// <c>genesis_ledger.ledger_merge_jobs</c> and <c>genesis_ledger.ledger_sync_events</c> hold that
/// record, and the validator asserted eleven hardcoded passes without reading either.
/// </remarks>
public sealed class LedgerMergePreconditionValidator : IReadinessValidator
{
    private const string Schema = "genesis_ledger";
    private const string MergeJobs = "ledger_merge_jobs";
    private const string SyncEvents = "ledger_sync_events";
    private const string Entity = "Ledger/MergePrecondition";

    private readonly IReadinessFactProbe? _probe;
    private readonly ILogger<LedgerMergePreconditionValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.LedgerMergePrecondition;
    public int Order => 12;

    /// <summary>Outbox relations backing the event bus check.</summary>
    private static readonly (string Schema, string Table)[] OutboxRelations =
    {
        ("ops", "notification_outbox"),
        ("payments_sa", "outbox_messages"),
    };

    /// <summary>Policy declarations no relation in this estate records.</summary>
    private static readonly (string Check, bool IsGenesisBlocker)[] UnprobedChecks =
    {
        ("duplicate_handling_policy_defined", true),
        ("canonical_naming_policy_defined", true),
        ("ownership_conflict_resolution_policy", true),
        ("balance_reconciliation_policy_defined", true),
        ("rollback_strategy_defined", true),
        ("cutover_checkpoints_defined", true),
        ("global_ledger_index_available", true),
    };

    public LedgerMergePreconditionValidator(
        ILogger<LedgerMergePreconditionValidator> logger,
        IReadinessFactProbe? probe = null)
    {
        _logger = logger;
        _probe = probe;
    }

    public async Task<DomainValidationResult> ValidateAsync(
        Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing ledger merge precondition checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>();

        if (_probe is null)
        {
            foreach (var name in ProbedCheckNames)
            {
                checks.Add(FailClosed(name, name));
            }
        }
        else
        {
            await EvaluateAsync(checks, ct).ConfigureAwait(false);
        }

        foreach (var (check, blocker) in UnprobedChecks)
        {
            checks.Add(DataBackedCheck.NotYetImplemented(check, Entity, check, blocker));
        }

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation(
            "Ledger merge precondition readiness: {Classification}, Score={Score}, Passed={Passed}, Failed={Failed}, Skipped={Skipped}",
            classification, score,
            checks.Count(c => c.Status == CheckStatus.Passed),
            checks.Count(c => c.Status is CheckStatus.Failed or CheckStatus.Error),
            checks.Count(c => c.Status == CheckStatus.Skipped));

        return new DomainValidationResult(Domain, classification, checks, score);
    }

    private static readonly string[] ProbedCheckNames =
    {
        "merge_jobs_recorded",
        "merge_jobs_completed",
        "merge_strategy_defined",
        "merge_recorded_work",
        "checksum_verification_process_defined",
        "merge_checksums_distinguish_ledgers",
        "sync_event_handlers_configured",
        "cross_node_parity_confirmed",
        "outbox_event_bus_healthy",
    };

    private async Task EvaluateAsync(List<CheckResult> checks, CancellationToken ct)
    {
        TableFact jobs;
        TableFact sync;
        try
        {
            jobs = await _probe!.InspectTableAsync(Schema, MergeJobs, ct).ConfigureAwait(false);
            sync = await _probe!.InspectTableAsync(Schema, SyncEvents, ct).ConfigureAwait(false);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            foreach (var name in ProbedCheckNames)
            {
                checks.Add(Errored(name, name, ex));
            }

            return;
        }

        checks.Add(jobs.Exists && jobs.RowCount > 0
            ? new CheckResult("merge_jobs_recorded", Entity,
                CheckStatus.Passed, $"{jobs.RowCount} merge jobs recorded", true,
                Evidence(new { relation = jobs.QualifiedName, rowCount = jobs.RowCount, method = "count(*)" }))
            : new CheckResult("merge_jobs_recorded", Entity,
                CheckStatus.Failed, $"{Schema}.{MergeJobs} holds no merge job", true,
                Evidence(new { relation = $"{Schema}.{MergeJobs}", exists = jobs.Exists, rowCount = jobs.RowCount })));

        await CountCheckAsync(checks, "merge_jobs_completed", MergeJobs, "status",
            ColumnCondition.NullOrBlank, jobs,
            deficient => $"{deficient} of {jobs.RowCount} merge jobs carry no status",
            $"all {jobs.RowCount} merge jobs carry a status", true, ct).ConfigureAwait(false);

        await CountCheckAsync(checks, "merge_strategy_defined", MergeJobs, "merge_strategy_json",
            ColumnCondition.NullOrEmptyJson, jobs,
            deficient => $"{deficient} of {jobs.RowCount} merge jobs ran with no merge strategy recorded",
            $"all {jobs.RowCount} merge jobs record a merge strategy", true, ct).ConfigureAwait(false);

        await MergeRecordedWorkAsync(checks, jobs, ct).ConfigureAwait(false);

        await CountCheckAsync(checks, "checksum_verification_process_defined", SyncEvents, "checksum_value",
            ColumnCondition.NullOrBlank, sync,
            deficient => $"{deficient} of {sync.RowCount} sync events carry no checksum",
            $"all {sync.RowCount} sync events carry a checksum", true, ct).ConfigureAwait(false);

        await ChecksumsDistinguishAsync(checks, sync, ct).ConfigureAwait(false);

        checks.Add(sync.Exists && sync.RowCount > 0
            ? new CheckResult("sync_event_handlers_configured", Entity,
                CheckStatus.Passed, $"{sync.RowCount} sync events recorded", false,
                Evidence(new { relation = sync.QualifiedName, rowCount = sync.RowCount, method = "count(*)" }))
            : new CheckResult("sync_event_handlers_configured", Entity,
                CheckStatus.Failed, $"{Schema}.{SyncEvents} holds no sync event", false,
                Evidence(new { relation = $"{Schema}.{SyncEvents}", exists = sync.Exists, rowCount = sync.RowCount })));

        await CountCheckAsync(checks, "cross_node_parity_confirmed", SyncEvents, "cross_node_parity_confirmed",
            ColumnCondition.NotTrue, sync,
            deficient => $"{deficient} of {sync.RowCount} sync events never confirmed cross-node parity",
            $"all {sync.RowCount} sync events confirmed cross-node parity", true, ct).ConfigureAwait(false);

        await OutboxAsync(checks, ct).ConfigureAwait(false);
    }

    /// <summary>
    /// A merge that reconciled nothing and merged nothing has not demonstrated it can merge. The
    /// counters are the job's own account of its work.
    /// </summary>
    private async Task MergeRecordedWorkAsync(List<CheckResult> checks, TableFact jobs, CancellationToken ct)
    {
        const string checkName = "merge_recorded_work";
        if (!jobs.Exists || jobs.RowCount == 0)
        {
            checks.Add(new CheckResult(checkName, Entity,
                CheckStatus.Failed, "No merge job exists to have recorded work", true,
                Evidence(new { relation = $"{Schema}.{MergeJobs}", rowCount = jobs.RowCount })));
            return;
        }

        try
        {
            var merged = await _probe!
                .CountWhereAsync(Schema, MergeJobs, "hierarchies_merged", ColumnCondition.NonZero, ct)
                .ConfigureAwait(false);
            var reconciled = await _probe!
                .CountWhereAsync(Schema, MergeJobs, "balances_reconciled", ColumnCondition.NonZero, ct)
                .ConfigureAwait(false);

            checks.Add(merged > 0 || reconciled > 0
                ? new CheckResult(checkName, Entity,
                    CheckStatus.Passed,
                    $"{merged} jobs merged a hierarchy and {reconciled} reconciled a balance", true,
                    Evidence(new { hierarchiesMergedJobs = merged, balancesReconciledJobs = reconciled, total = jobs.RowCount, method = "count(*)" }))
                : new CheckResult(checkName, Entity,
                    CheckStatus.Failed,
                    $"all {jobs.RowCount} merge jobs completed having merged no hierarchy and reconciled no balance", true,
                    Evidence(new { hierarchiesMergedJobs = 0, balancesReconciledJobs = 0, total = jobs.RowCount, method = "count(*)" })));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored(checkName, checkName, ex));
        }
    }

    /// <summary>
    /// One checksum shared by every ledger type is not a checksum of those ledgers. Compares
    /// distinct checksums against distinct ledger types rather than against the row count, so a
    /// legitimate second sync of the same ledger does not read as a failure.
    /// </summary>
    private async Task ChecksumsDistinguishAsync(List<CheckResult> checks, TableFact sync, CancellationToken ct)
    {
        const string checkName = "merge_checksums_distinguish_ledgers";
        if (!sync.Exists || sync.RowCount == 0)
        {
            checks.Add(new CheckResult(checkName, Entity,
                CheckStatus.Failed, "No sync event exists to carry a checksum", true,
                Evidence(new { relation = $"{Schema}.{SyncEvents}", rowCount = sync.RowCount })));
            return;
        }

        try
        {
            var checksums = await _probe!
                .CountDistinctAsync(Schema, SyncEvents, "checksum_value", ct).ConfigureAwait(false);
            var ledgerTypes = await _probe!
                .CountDistinctAsync(Schema, SyncEvents, "ledger_type", ct).ConfigureAwait(false);

            checks.Add(checksums >= ledgerTypes
                ? new CheckResult(checkName, Entity,
                    CheckStatus.Passed,
                    $"{checksums} distinct checksums across {ledgerTypes} ledger types", true,
                    Evidence(new { distinctChecksums = checksums, distinctLedgerTypes = ledgerTypes, method = "count(DISTINCT)" }))
                : new CheckResult(checkName, Entity,
                    CheckStatus.Failed,
                    $"{ledgerTypes} ledger types share only {checksums} distinct checksum, so the checksum does not identify the ledger it covers", true,
                    Evidence(new { distinctChecksums = checksums, distinctLedgerTypes = ledgerTypes, method = "count(DISTINCT)" })));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored(checkName, checkName, ex));
        }
    }

    private async Task OutboxAsync(List<CheckResult> checks, CancellationToken ct)
    {
        const string checkName = "outbox_event_bus_healthy";
        try
        {
            var present = new List<string>();
            var missing = new List<string>();

            foreach (var (schema, table) in OutboxRelations)
            {
                var fact = await _probe!.InspectTableAsync(schema, table, ct).ConfigureAwait(false);
                (fact.Exists ? present : missing).Add($"{fact.QualifiedName}={fact.RowCount}");
            }

            checks.Add(missing.Count == 0
                ? new CheckResult(checkName, Entity,
                    CheckStatus.Passed, $"Outbox relations present: {string.Join(", ", present)}", true,
                    Evidence(new { present, missing, method = "count(*)" }))
                : new CheckResult(checkName, Entity,
                    CheckStatus.Failed, $"Outbox relations absent: {string.Join(", ", missing)}", true,
                    Evidence(new { present, missing, method = "count(*)" })));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored(checkName, checkName, ex));
        }
    }

    private async Task CountCheckAsync(
        List<CheckResult> checks,
        string checkName,
        string table,
        string column,
        ColumnCondition deficientWhen,
        TableFact relation,
        Func<long, string> onFail,
        string onPass,
        bool isGenesisBlocker,
        CancellationToken ct)
    {
        if (!relation.Exists || relation.RowCount == 0)
        {
            checks.Add(new CheckResult(checkName, Entity,
                CheckStatus.Failed, $"{Schema}.{table} holds no row to evaluate", isGenesisBlocker,
                Evidence(new { relation = $"{Schema}.{table}", exists = relation.Exists, rowCount = relation.RowCount })));
            return;
        }

        try
        {
            var deficient = await _probe!
                .CountWhereAsync(Schema, table, column, deficientWhen, ct).ConfigureAwait(false);

            checks.Add(deficient == 0
                ? new CheckResult(checkName, Entity, CheckStatus.Passed, onPass, isGenesisBlocker,
                    Evidence(new { relation = relation.QualifiedName, column, deficient = 0, total = relation.RowCount, method = "count(*)" }))
                : new CheckResult(checkName, Entity, CheckStatus.Failed, onFail(deficient), isGenesisBlocker,
                    Evidence(new { relation = relation.QualifiedName, column, deficient, total = relation.RowCount, condition = deficientWhen.ToString(), method = "count(*)" })));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored(checkName, checkName, ex));
        }
    }

    private static CheckResult FailClosed(string checkName, string detail) =>
        new(checkName, Entity, CheckStatus.Error,
            $"{detail} — FAIL_CLOSED: no fact probe registered", true,
            Evidence(new { probe = "unregistered" }));

    private static CheckResult Errored(string checkName, string detail, Exception ex) =>
        new(checkName, Entity, CheckStatus.Error,
            $"{detail} — NOT VERIFIED: {ex.GetType().Name}: {ex.Message}", true,
            Evidence(new { error = ex.GetType().Name }));

    private static string Evidence(object value) => JsonSerializer.Serialize(value);
}
