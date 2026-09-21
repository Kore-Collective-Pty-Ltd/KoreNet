using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 6 — Treasury Readiness.
/// </summary>
/// <remarks>
/// Previously reported every check as a hardcoded pass, including
/// <c>treasury_root_exists</c> against <c>public."KoreTreasuries"</c>, which holds zero rows.
/// Checks the probe cannot answer are reported as <see cref="CheckStatus.Skipped"/>.
/// </remarks>
public sealed class TreasuryTopologyValidator : IReadinessValidator
{
    private const string Entity = "STANLIB/Treasury";
    private const string Schema = "public";
    private const string RootTable = "KoreTreasuries";
    private const string PolicyLimitsTable = "treasury_policy_limits";
    private const string RecipientsTable = "TreasuryRecipients";

    private readonly IReadinessFactProbe? _probe;
    private readonly ILogger<TreasuryTopologyValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.TreasuryTopology;
    public int Order => 5;

    /// <summary>Checks backed by the treasury policy-limits relation.</summary>
    private static readonly (string Name, bool IsGenesisBlocker)[] PolicyBackedChecks =
    {
        ("liquidity_rules_defined", true),
        ("reserve_thresholds_defined", true),
        ("exposure_caps_defined", false),
    };

    /// <summary>Checks with no evidenced relation in this estate.</summary>
    private static readonly (string Name, bool IsGenesisBlocker)[] UnprobedChecks =
    {
        ("sweep_rules_defined", false),
        ("standing_settlement_rules_defined", true),
        ("jurisdiction_profile_linked", false),
        ("funding_pathways_defined", true),
        ("fallback_routes_defined", false),
        ("policy_checks_configured", false),
    };

    public TreasuryTopologyValidator(
        ILogger<TreasuryTopologyValidator> logger,
        IReadinessFactProbe? probe = null)
    {
        _logger = logger;
        _probe = probe;
    }

    public async Task<DomainValidationResult> ValidateAsync(
        Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing treasury topology readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>();

        if (_probe is null)
        {
            checks.Add(FailClosed("treasury_root_exists", Entity, "Treasury root"));
            foreach (var desk in Enum.GetValues<TreasuryDesk>())
            {
                checks.Add(FailClosed($"treasury_desk_defined_{desk}", $"{Entity}/{desk}", $"Desk {desk}"));
            }
            foreach (var (name, blocker) in PolicyBackedChecks)
            {
                checks.Add(FailClosed(name, Entity, name));
            }
            checks.Add(FailClosed("account_mappings_complete", Entity, "Account mappings"));
        }
        else
        {
            var rootPopulated = await TreasuryRootAsync(checks, ct).ConfigureAwait(false);
            await TreasuryDesksAsync(checks, rootPopulated, ct).ConfigureAwait(false);
            await PolicyLimitsAsync(checks, ct).ConfigureAwait(false);
            await AccountMappingsAsync(checks, ct).ConfigureAwait(false);
        }

        foreach (var (name, blocker) in UnprobedChecks)
        {
            checks.Add(DataBackedCheck.NotYetImplemented(name, Entity, name, blocker));
        }

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation(
            "Treasury topology readiness: {Classification}, Score={Score}, Passed={Passed}, Failed={Failed}, Skipped={Skipped}",
            classification, score,
            checks.Count(c => c.Status == CheckStatus.Passed),
            checks.Count(c => c.Status is CheckStatus.Failed or CheckStatus.Error),
            checks.Count(c => c.Status == CheckStatus.Skipped));

        return new DomainValidationResult(Domain, classification, checks, score);
    }

    /// <returns>True when the treasury root holds at least one row.</returns>
    private async Task<bool> TreasuryRootAsync(List<CheckResult> checks, CancellationToken ct)
    {
        try
        {
            var fact = await _probe!.InspectTableAsync(Schema, RootTable, ct).ConfigureAwait(false);
            if (!fact.Exists)
            {
                checks.Add(new CheckResult("treasury_root_exists", Entity,
                    CheckStatus.Failed, $"{Schema}.{RootTable} does not exist", true,
                    Evidence(new { exists = false })));
                return false;
            }

            checks.Add(fact.RowCount > 0
                ? new CheckResult("treasury_root_exists", Entity,
                    CheckStatus.Passed, $"Treasury root holds {fact.RowCount} rows", true,
                    Evidence(new { rowCount = fact.RowCount, method = "count(*)" }))
                : new CheckResult("treasury_root_exists", Entity,
                    CheckStatus.Failed, $"{Schema}.{RootTable} holds no rows — no treasury is defined", true,
                    Evidence(new { rowCount = 0, method = "count(*)" })));

            return fact.RowCount > 0;
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored("treasury_root_exists", Entity, "Treasury root", ex));
            return false;
        }
    }

    /// <summary>
    /// A desk defined on a treasury root that holds no rows is not an open question.
    /// </summary>
    private async Task TreasuryDesksAsync(List<CheckResult> checks, bool rootPopulated, CancellationToken ct)
    {
        foreach (var desk in Enum.GetValues<TreasuryDesk>())
        {
            var entity = $"{Entity}/{desk}";
            var checkName = $"treasury_desk_defined_{desk}";

            if (!rootPopulated)
            {
                checks.Add(new CheckResult(checkName, entity,
                    CheckStatus.Failed,
                    $"Desk {desk} cannot be defined: {Schema}.{RootTable} holds no treasury", true,
                    Evidence(new { rootPopulated = false, desk = desk.ToString() })));
                continue;
            }

            checks.Add(DataBackedCheck.NotYetImplemented(checkName, entity, $"Desk {desk}", true));
        }

        await Task.CompletedTask;
    }

    private async Task PolicyLimitsAsync(List<CheckResult> checks, CancellationToken ct)
    {
        TableFact fact;
        try
        {
            fact = await _probe!.InspectTableAsync(Schema, PolicyLimitsTable, ct).ConfigureAwait(false);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            foreach (var (name, _) in PolicyBackedChecks)
            {
                checks.Add(Errored(name, Entity, name, ex));
            }
            return;
        }

        foreach (var (name, blocker) in PolicyBackedChecks)
        {
            checks.Add(fact.Exists && fact.RowCount > 0
                ? new CheckResult(name, Entity,
                    CheckStatus.Passed, $"{name} backed by {fact.RowCount} policy limit rows", blocker,
                    Evidence(new { relation = $"{Schema}.{PolicyLimitsTable}", rowCount = fact.RowCount, method = "count(*)" }))
                : new CheckResult(name, Entity,
                    CheckStatus.Failed,
                    $"{name}: {Schema}.{PolicyLimitsTable} holds {(fact.Exists ? fact.RowCount : 0)} rows", blocker,
                    Evidence(new { relation = $"{Schema}.{PolicyLimitsTable}", exists = fact.Exists, rowCount = fact.Exists ? fact.RowCount : 0, method = "count(*)" })));
        }
    }

    private async Task AccountMappingsAsync(List<CheckResult> checks, CancellationToken ct)
    {
        try
        {
            var fact = await _probe!.InspectTableAsync(Schema, RecipientsTable, ct).ConfigureAwait(false);

            checks.Add(fact.Exists && fact.RowCount > 0
                ? new CheckResult("account_mappings_complete", Entity,
                    CheckStatus.Passed, $"Treasury recipients mapped: {fact.RowCount}", true,
                    Evidence(new { relation = $"{Schema}.{RecipientsTable}", rowCount = fact.RowCount, method = "count(*)" }))
                : new CheckResult("account_mappings_complete", Entity,
                    CheckStatus.Failed,
                    $"{Schema}.{RecipientsTable} holds no treasury recipients", true,
                    Evidence(new { relation = $"{Schema}.{RecipientsTable}", exists = fact.Exists, rowCount = fact.Exists ? fact.RowCount : 0, method = "count(*)" })));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored("account_mappings_complete", Entity, "Account mappings", ex));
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
