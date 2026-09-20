using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 10 — Toggle Control Plane.
/// </summary>
/// <remarks>
/// <c>genesis_finalization.toggle_records</c> holds the nine STANLIB toggles and none of the six
/// GLOBAL ones. The validator passed all fifteen, including six that do not exist.
/// </remarks>
public sealed class ToggleDependencyValidator : IReadinessValidator
{
    private const string Schema = "genesis_finalization";
    private const string Table = "toggle_records";
    private const string NameColumn = "toggle_name";

    private readonly IReadinessFactProbe? _probe;
    private readonly ILogger<ToggleDependencyValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.ToggleDependency;
    public int Order => 10;

    private static readonly string[] StanlibToggles =
    {
        "STANLIB_ONBOARDING_ACTIVE",
        "STANLIB_ACCOUNT_CREATION",
        "STANLIB_TREASURY_ACTIVE",
        "STANLIB_VAULT_ACTIVE",
        "STANLIB_CORRIDORS_ACTIVE",
        "STANLIB_SETTLEMENT_ENABLED",
        "STANLIB_LIQUIDITY_ROUTING",
        "STANLIB_RECON_ENABLED",
        "STANLIB_GO_LIVE"
    };

    private static readonly string[] GlobalToggles =
    {
        "GLOBAL_LEDGER_RECON_ENABLED",
        "GLOBAL_LEDGER_MERGE_ALLOWED",
        "GLOBAL_SYNC_ALLOWED",
        "PAYMENT_REMEDIATION_ENABLED",
        "VAULT_HYDRATION_ALLOWED",
        "CUTOVER_CONTROL_ACTIVE"
    };

    /// <summary>
    /// Each check and the column that answers it. <c>toggle_state_exists</c> deliberately does
    /// NOT assert the toggle is enabled — STANLIB_GO_LIVE being off is the correct state.
    /// </summary>
    private static readonly (string Check, string Column, ColumnCondition Deficient, bool IsGenesisBlocker)[] FieldChecks =
    {
        ("toggle_state_exists", "toggle_type", ColumnCondition.NullOrBlank, true),
        ("dependency_graph_valid", "dependency_graph_json", ColumnCondition.NullOrEmptyJson, true),
        ("approval_path_valid", "approval_path_json", ColumnCondition.NullOrEmptyJson, true),
        ("environment_scope_valid", "environment_scope", ColumnCondition.NullOrBlank, false),
    };

    private static readonly (string Check, bool IsGenesisBlocker)[] UnprobedChecks =
    {
        ("no_conflicting_state", true),
        ("audit_history_present", false),
    };

    public ToggleDependencyValidator(
        ILogger<ToggleDependencyValidator> logger,
        IReadinessFactProbe? probe = null)
    {
        _logger = logger;
        _probe = probe;
    }

    public async Task<DomainValidationResult> ValidateAsync(
        Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing toggle dependency readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>();

        foreach (var toggle in StanlibToggles.Concat(GlobalToggles))
        {
            var entity = $"Toggle/{toggle}";

            if (_probe is null)
            {
                checks.Add(FailClosed($"toggle_definition_exists_{toggle}", entity, $"Toggle {toggle}"));
                foreach (var (check, _, _, _) in FieldChecks)
                {
                    checks.Add(FailClosed($"{check}_{toggle}", entity, $"{check} for {toggle}"));
                }
            }
            else
            {
                await EvaluateToggleAsync(checks, toggle, entity, ct).ConfigureAwait(false);
            }

            foreach (var (check, blocker) in UnprobedChecks)
            {
                checks.Add(DataBackedCheck.NotYetImplemented(
                    $"{check}_{toggle}", entity, $"{check} for {toggle}", blocker));
            }
        }

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation(
            "Toggle dependency readiness: {Classification}, Score={Score}, Passed={Passed}, Failed={Failed}, Skipped={Skipped}",
            classification, score,
            checks.Count(c => c.Status == CheckStatus.Passed),
            checks.Count(c => c.Status is CheckStatus.Failed or CheckStatus.Error),
            checks.Count(c => c.Status == CheckStatus.Skipped));

        return new DomainValidationResult(Domain, classification, checks, score);
    }

    private async Task EvaluateToggleAsync(
        List<CheckResult> checks, string toggle, string entity, CancellationToken ct)
    {
        long present;
        try
        {
            present = await _probe!
                .CountMatchingAsync(Schema, Table, NameColumn, toggle, ct).ConfigureAwait(false);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored($"toggle_definition_exists_{toggle}", entity, $"Toggle {toggle}", ex));
            foreach (var (check, _, _, _) in FieldChecks)
            {
                checks.Add(Errored($"{check}_{toggle}", entity, $"{check} for {toggle}", ex));
            }
            return;
        }

        checks.Add(present > 0
            ? new CheckResult($"toggle_definition_exists_{toggle}", entity,
                CheckStatus.Passed, $"Toggle {toggle} defined", true,
                Evidence(new { toggle, matches = present, method = "count(*)" }))
            : new CheckResult($"toggle_definition_exists_{toggle}", entity,
                CheckStatus.Failed, $"Toggle {toggle} is absent from {Schema}.{Table}", true,
                Evidence(new { toggle, matches = 0, method = "count(*)" })));

        foreach (var (check, column, deficientWhen, blocker) in FieldChecks)
        {
            var checkName = $"{check}_{toggle}";

            if (present == 0)
            {
                checks.Add(new CheckResult(checkName, entity,
                    CheckStatus.Failed, $"{check}: toggle {toggle} does not exist", blocker,
                    Evidence(new { toggle, toggleExists = false })));
                continue;
            }

            try
            {
                var deficient = await _probe!
                    .CountMatchingWhereAsync(Schema, Table, NameColumn, toggle, column, deficientWhen, ct)
                    .ConfigureAwait(false);

                checks.Add(deficient == 0
                    ? new CheckResult(checkName, entity,
                        CheckStatus.Passed, $"{check} satisfied for {toggle}", blocker,
                        Evidence(new { toggle, column, deficient = 0, method = "count(*)" }))
                    : new CheckResult(checkName, entity,
                        CheckStatus.Failed, $"{check}: {column} is not set on {toggle}", blocker,
                        Evidence(new { toggle, column, deficient, condition = deficientWhen.ToString(), method = "count(*)" })));
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                checks.Add(Errored(checkName, entity, $"{check} for {toggle}", ex));
            }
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
