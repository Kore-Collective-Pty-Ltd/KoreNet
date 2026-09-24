using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 13 (Reconciliation subset) — Reconciliation Readiness.
/// </summary>
/// <remarks>
/// Reconciliation runs daily and reconciles nothing. Every operational relation under
/// <c>reconcile</c> is empty while <c>public.reconciliation_reports</c> has produced a DAILY
/// report since April, each one scanning zero transactions. The validator reported eight
/// hardcoded passes over that.
/// </remarks>
public sealed class ReconciliationReadinessValidator : IReadinessValidator
{
    private const string Schema = "reconcile";
    private const string Config = "reconcile_corridor_configuration";

    private readonly IReadinessFactProbe? _probe;
    private readonly ILogger<ReconciliationReadinessValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.ReconciliationReadiness;
    public int Order => 13;

    /// <summary>Connectors the engine reads through. All four NULL means it reads nothing.</summary>
    private static readonly string[] ConnectorColumns =
    {
        "message_ack_connector", "nostro_connector", "gpi_connector", "inbound_visibility_connector",
    };

    private static readonly string[] EscalationColumns =
    {
        "escalation_email", "escalation_webhook_url", "escalation_teams_channel",
    };

    /// <summary>Checks no relation in this estate records.</summary>
    private static readonly (string Check, string Entity, bool IsGenesisBlocker)[] UnprobedChecks =
    {
        ("recon_match_rules_defined", "Reconciliation/Rules", true),
    };

    private static readonly string[] ProbedCheckNames =
    {
        "recon_engine_registered", "recon_baselines_captured", "recon_workers_available",
        "recon_exception_queues_configured", "recon_tolerance_thresholds_set",
        "recon_reporting_configured", "recon_audit_trail_active",
        "recon_connectors_configured", "recon_escalation_channel_configured",
        "recon_reports_scanned_transactions",
    };

    public ReconciliationReadinessValidator(
        ILogger<ReconciliationReadinessValidator> logger,
        IReadinessFactProbe? probe = null)
    {
        _logger = logger;
        _probe = probe;
    }

    public async Task<DomainValidationResult> ValidateAsync(
        Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing reconciliation readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>();

        if (_probe is null)
        {
            foreach (var name in ProbedCheckNames)
            {
                checks.Add(FailClosed(name, "Reconciliation/Engine", name));
            }
        }
        else
        {
            await EvaluateAsync(checks, ct).ConfigureAwait(false);
        }

        foreach (var (check, entity, blocker) in UnprobedChecks)
        {
            checks.Add(DataBackedCheck.NotYetImplemented(check, entity, check, blocker));
        }

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation(
            "Reconciliation readiness: {Classification}, Score={Score}, Passed={Passed}, Failed={Failed}, Skipped={Skipped}",
            classification, score,
            checks.Count(c => c.Status == CheckStatus.Passed),
            checks.Count(c => c.Status is CheckStatus.Failed or CheckStatus.Error),
            checks.Count(c => c.Status == CheckStatus.Skipped));

        return new DomainValidationResult(Domain, classification, checks, score);
    }

    private async Task EvaluateAsync(List<CheckResult> checks, CancellationToken ct)
    {
        TableFact config;
        try
        {
            config = await _probe!.InspectTableAsync(Schema, Config, ct).ConfigureAwait(false);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            foreach (var name in ProbedCheckNames)
            {
                checks.Add(Errored(name, "Reconciliation/Engine", name, ex));
            }

            return;
        }

        checks.Add(config.Exists && config.RowCount > 0
            ? new CheckResult("recon_engine_registered", "Reconciliation/Engine",
                CheckStatus.Passed, $"{config.RowCount} corridor configurations registered", true,
                Evidence(new { relation = config.QualifiedName, rowCount = config.RowCount, method = "count(*)" }))
            : new CheckResult("recon_engine_registered", "Reconciliation/Engine",
                CheckStatus.Failed, $"{Schema}.{Config} holds no corridor configuration", true,
                Evidence(new { relation = $"{Schema}.{Config}", exists = config.Exists, rowCount = config.RowCount })));

        await PopulatedAsync(checks, "recon_baselines_captured", "Reconciliation/Baselines",
            Schema, "reconcile_transaction",
            "reconciliation has never processed a transaction, so no baseline exists", true, ct)
            .ConfigureAwait(false);

        await PopulatedAsync(checks, "recon_workers_available", "Reconciliation/Workers",
            Schema, "reconcile_poll_run",
            "no reconciliation poll has ever run", true, ct)
            .ConfigureAwait(false);

        await ExistsAsync(checks, "recon_exception_queues_configured", "Reconciliation/Queues",
            Schema, "reconcile_incident", true, ct)
            .ConfigureAwait(false);

        await ThresholdsAsync(checks, config, ct).ConfigureAwait(false);

        await PopulatedAsync(checks, "recon_reporting_configured", "Reconciliation/Reporting",
            "public", "reconciliation_reports",
            "no reconciliation report has ever been produced", false, ct)
            .ConfigureAwait(false);

        await PopulatedAsync(checks, "recon_audit_trail_active", "Reconciliation/Audit",
            Schema, "reconcile_evidence",
            "reconciliation has recorded no evidence", true, ct)
            .ConfigureAwait(false);

        await AllColumnsUnsetAsync(checks, "recon_connectors_configured", "Reconciliation/Connectors",
            config, ConnectorColumns,
            "the engine has no connector to read through", true, ct)
            .ConfigureAwait(false);

        await AllColumnsUnsetAsync(checks, "recon_escalation_channel_configured", "Reconciliation/Escalation",
            config, EscalationColumns,
            "an exception has nowhere to escalate to", false, ct)
            .ConfigureAwait(false);

        await ReportsScannedAsync(checks, ct).ConfigureAwait(false);
    }

    /// <summary>
    /// Reports are produced daily and every one scans nothing. A report that scanned zero
    /// transactions is evidence the engine ran, not evidence anything reconciled.
    /// </summary>
    private async Task ReportsScannedAsync(List<CheckResult> checks, CancellationToken ct)
    {
        const string checkName = "recon_reports_scanned_transactions";
        const string entity = "Reconciliation/Reporting";
        try
        {
            var reports = await _probe!
                .InspectTableAsync("public", "reconciliation_reports", ct).ConfigureAwait(false);

            if (!reports.Exists || reports.RowCount == 0)
            {
                checks.Add(new CheckResult(checkName, entity,
                    CheckStatus.Failed, "No reconciliation report exists to have scanned anything", true,
                    Evidence(new { relation = "public.reconciliation_reports", rowCount = reports.RowCount })));
                return;
            }

            var scanned = await _probe!
                .CountWhereAsync("public", "reconciliation_reports", "total_transactions_scanned",
                    ColumnCondition.NonZero, ct)
                .ConfigureAwait(false);

            checks.Add(scanned > 0
                ? new CheckResult(checkName, entity,
                    CheckStatus.Passed,
                    $"{scanned} of {reports.RowCount} reconciliation reports scanned at least one transaction", true,
                    Evidence(new { reports = reports.RowCount, withScannedTransactions = scanned, method = "count(*)" }))
                : new CheckResult(checkName, entity,
                    CheckStatus.Failed,
                    $"all {reports.RowCount} reconciliation reports scanned zero transactions", true,
                    Evidence(new { reports = reports.RowCount, withScannedTransactions = 0, method = "count(*)" })));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored(checkName, entity, checkName, ex));
        }
    }

    /// <summary>Fails only when EVERY listed column is unset on EVERY row.</summary>
    private async Task AllColumnsUnsetAsync(
        List<CheckResult> checks, string checkName, string entity, TableFact config,
        IReadOnlyList<string> columns, string consequence, bool isGenesisBlocker, CancellationToken ct)
    {
        if (!config.Exists || config.RowCount == 0)
        {
            checks.Add(new CheckResult(checkName, entity,
                CheckStatus.Failed, $"{Schema}.{Config} holds no row to carry {checkName}", isGenesisBlocker,
                Evidence(new { relation = $"{Schema}.{Config}", rowCount = config.RowCount })));
            return;
        }

        try
        {
            var unset = new Dictionary<string, long>(StringComparer.Ordinal);
            foreach (var column in columns)
            {
                unset[column] = await _probe!
                    .CountWhereAsync(Schema, Config, column, ColumnCondition.NullOrBlank, ct)
                    .ConfigureAwait(false);
            }

            var allUnset = unset.Values.All(v => v >= config.RowCount);

            checks.Add(allUnset
                ? new CheckResult(checkName, entity,
                    CheckStatus.Failed,
                    $"every one of {string.Join(", ", columns)} is unset on all {config.RowCount} corridors, so {consequence}",
                    isGenesisBlocker,
                    Evidence(new { relation = config.QualifiedName, total = config.RowCount, unset, method = "count(*)" }))
                : new CheckResult(checkName, entity,
                    CheckStatus.Passed,
                    $"at least one of {string.Join(", ", columns)} is set on a corridor", isGenesisBlocker,
                    Evidence(new { relation = config.QualifiedName, total = config.RowCount, unset, method = "count(*)" })));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored(checkName, entity, checkName, ex));
        }
    }

    private async Task ThresholdsAsync(List<CheckResult> checks, TableFact config, CancellationToken ct)
    {
        const string checkName = "recon_tolerance_thresholds_set";
        const string entity = "Reconciliation/Thresholds";

        if (!config.Exists || config.RowCount == 0)
        {
            checks.Add(new CheckResult(checkName, entity,
                CheckStatus.Failed, $"{Schema}.{Config} holds no row to carry a threshold", false,
                Evidence(new { relation = $"{Schema}.{Config}", rowCount = config.RowCount })));
            return;
        }

        try
        {
            var set = await _probe!
                .CountWhereAsync(Schema, Config, "sla_total_max_minutes", ColumnCondition.NonZero, ct)
                .ConfigureAwait(false);

            checks.Add(set >= config.RowCount
                ? new CheckResult(checkName, entity,
                    CheckStatus.Passed, $"all {config.RowCount} corridors carry an SLA ceiling", false,
                    Evidence(new { relation = config.QualifiedName, column = "sla_total_max_minutes", set, total = config.RowCount, method = "count(*)" }))
                : new CheckResult(checkName, entity,
                    CheckStatus.Failed,
                    $"{config.RowCount - set} of {config.RowCount} corridors carry no SLA ceiling", false,
                    Evidence(new { relation = config.QualifiedName, column = "sla_total_max_minutes", set, total = config.RowCount, method = "count(*)" })));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored(checkName, entity, checkName, ex));
        }
    }

    private async Task PopulatedAsync(
        List<CheckResult> checks, string checkName, string entity,
        string schema, string table, string consequence, bool isGenesisBlocker, CancellationToken ct)
    {
        try
        {
            var fact = await _probe!.InspectTableAsync(schema, table, ct).ConfigureAwait(false);

            checks.Add(fact.Exists && fact.RowCount > 0
                ? new CheckResult(checkName, entity,
                    CheckStatus.Passed, $"{fact.QualifiedName} holds {fact.RowCount} rows", isGenesisBlocker,
                    Evidence(new { relation = fact.QualifiedName, rowCount = fact.RowCount, method = "count(*)" }))
                : new CheckResult(checkName, entity,
                    CheckStatus.Failed,
                    fact.Exists
                        ? $"{fact.QualifiedName} is empty, so {consequence}"
                        : $"{schema}.{table} does not exist, so {consequence}",
                    isGenesisBlocker,
                    Evidence(new { relation = $"{schema}.{table}", exists = fact.Exists, rowCount = fact.RowCount, method = "count(*)" })));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored(checkName, entity, checkName, ex));
        }
    }

    /// <summary>An empty incident queue is correct, so only its absence is a failure.</summary>
    private async Task ExistsAsync(
        List<CheckResult> checks, string checkName, string entity,
        string schema, string table, bool isGenesisBlocker, CancellationToken ct)
    {
        try
        {
            var fact = await _probe!.InspectTableAsync(schema, table, ct).ConfigureAwait(false);

            checks.Add(fact.Exists
                ? new CheckResult(checkName, entity,
                    CheckStatus.Passed,
                    $"{fact.QualifiedName} present, holding {fact.RowCount} rows", isGenesisBlocker,
                    Evidence(new { relation = fact.QualifiedName, exists = true, rowCount = fact.RowCount, method = "count(*)" }))
                : new CheckResult(checkName, entity,
                    CheckStatus.Failed, $"{schema}.{table} does not exist", isGenesisBlocker,
                    Evidence(new { relation = $"{schema}.{table}", exists = false })));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored(checkName, entity, checkName, ex));
        }
    }

    private static CheckResult FailClosed(string checkName, string entity, string detail) =>
        new(checkName, entity, CheckStatus.Error,
            $"{detail} — FAIL_CLOSED: no fact probe registered", true,
            Evidence(new { probe = "unregistered" }));

    private static CheckResult Errored(string checkName, string entity, string detail, Exception ex) =>
        new(checkName, entity, CheckStatus.Error,
            $"{detail} — NOT VERIFIED: {ex.GetType().Name}: {ex.Message}", true,
            Evidence(new { error = ex.GetType().Name }));

    private static string Evidence(object value) => JsonSerializer.Serialize(value);
}
