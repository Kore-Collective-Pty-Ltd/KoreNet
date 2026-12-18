using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 2 — STANLIB Institution Readiness.
/// </summary>
/// <remarks>
/// <c>genesis_finalization.institution_records</c> carries a boolean per subsystem linkage, so
/// the seven <c>linked_kore_*</c> checks each have a column that answers them directly. The
/// validator reported all fifteen as hardcoded passes.
/// </remarks>
public sealed class InstitutionOnboardingValidator : IReadinessValidator
{
    private const string Schema = "genesis_finalization";
    private const string Table = "institution_records";
    private const string NameColumn = "institution_name";
    private const string Institution = "STANLIB";

    private readonly IReadinessFactProbe? _probe;
    private readonly ILogger<InstitutionOnboardingValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.InstitutionOnboarding;
    public int Order => 1;

    private static readonly (string Check, string Column, ColumnCondition Deficient, bool IsGenesisBlocker)[] FieldChecks =
    {
        ("jurisdiction_assigned", "country", ColumnCondition.NullOrBlank, true),
        ("institution_profile_complete", "type", ColumnCondition.NullOrBlank, true),
        ("institution_not_suspended", "is_active", ColumnCondition.NotTrue, true),
        ("linked_kore_governance", "registered_in_governance", ColumnCondition.NotTrue, true),
        ("linked_kore_treasury", "registered_in_treasury", ColumnCondition.NotTrue, true),
        ("linked_kore_vault", "registered_in_vault", ColumnCondition.NotTrue, true),
        ("linked_kore_ledger", "registered_in_ledger", ColumnCondition.NotTrue, true),
        ("linked_kore_router", "registered_in_router", ColumnCondition.NotTrue, true),
        ("linked_kore_compliance", "registered_in_compliance", ColumnCondition.NotTrue, true),
        ("linked_kore_pulse", "registered_in_pulse", ColumnCondition.NotTrue, true),
    };

    /// <summary>Onboarding workflow and document assertions no relation records.</summary>
    private static readonly (string Check, bool IsGenesisBlocker)[] UnprobedChecks =
    {
        ("regulatory_profile_complete", true),
        ("onboarding_case_exists", true),
        ("onboarding_workflow_state_valid", true),
        ("mandatory_documents_registered", true),
    };

    public InstitutionOnboardingValidator(
        ILogger<InstitutionOnboardingValidator> logger,
        IReadinessFactProbe? probe = null)
    {
        _logger = logger;
        _probe = probe;
    }

    public async Task<DomainValidationResult> ValidateAsync(
        Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing institution onboarding readiness checks for STANLIB. RunId={RunId}", runId);

        var checks = new List<CheckResult>();

        if (_probe is null)
        {
            checks.Add(FailClosed("institution_record_exists", $"Institution {Institution}"));
            foreach (var (check, _, _, _) in FieldChecks)
            {
                checks.Add(FailClosed(check, check));
            }
        }
        else
        {
            await EvaluateAsync(checks, ct).ConfigureAwait(false);
        }

        foreach (var (check, blocker) in UnprobedChecks)
        {
            checks.Add(DataBackedCheck.NotYetImplemented(check, Institution, check, blocker));
        }

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation(
            "Institution onboarding readiness: {Classification}, Score={Score}, Passed={Passed}, Failed={Failed}, Skipped={Skipped}",
            classification, score,
            checks.Count(c => c.Status == CheckStatus.Passed),
            checks.Count(c => c.Status is CheckStatus.Failed or CheckStatus.Error),
            checks.Count(c => c.Status == CheckStatus.Skipped));

        return new DomainValidationResult(Domain, classification, checks, score);
    }

    private async Task EvaluateAsync(List<CheckResult> checks, CancellationToken ct)
    {
        long present;
        try
        {
            present = await _probe!
                .CountMatchingAsync(Schema, Table, NameColumn, Institution, ct).ConfigureAwait(false);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored("institution_record_exists", $"Institution {Institution}", ex));
            foreach (var (check, _, _, _) in FieldChecks)
            {
                checks.Add(Errored(check, check, ex));
            }
            return;
        }

        checks.Add(present > 0
            ? new CheckResult("institution_record_exists", Institution,
                CheckStatus.Passed, $"{Institution} institution record present", true,
                Evidence(new { institution = Institution, matches = present, method = "count(*)" }))
            : new CheckResult("institution_record_exists", Institution,
                CheckStatus.Failed, $"{Institution} is absent from {Schema}.{Table}", true,
                Evidence(new { institution = Institution, matches = 0, method = "count(*)" })));

        foreach (var (check, column, deficientWhen, blocker) in FieldChecks)
        {
            if (present == 0)
            {
                checks.Add(new CheckResult(check, Institution,
                    CheckStatus.Failed, $"{check}: {Institution} does not exist", blocker,
                    Evidence(new { institution = Institution, institutionExists = false })));
                continue;
            }

            try
            {
                var deficient = await _probe!
                    .CountMatchingWhereAsync(Schema, Table, NameColumn, Institution, column, deficientWhen, ct)
                    .ConfigureAwait(false);

                checks.Add(deficient == 0
                    ? new CheckResult(check, Institution,
                        CheckStatus.Passed, $"{check} satisfied for {Institution}", blocker,
                        Evidence(new { institution = Institution, column, deficient = 0, method = "count(*)" }))
                    : new CheckResult(check, Institution,
                        CheckStatus.Failed, $"{check}: {column} is not set on {Institution}", blocker,
                        Evidence(new { institution = Institution, column, deficient, condition = deficientWhen.ToString(), method = "count(*)" })));
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                checks.Add(Errored(check, check, ex));
            }
        }
    }

    private static CheckResult FailClosed(string checkName, string detail) =>
        new(checkName, Institution, CheckStatus.Error,
            $"{detail} — FAIL_CLOSED: no fact probe registered", true,
            Evidence(new { probe = "unregistered" }));

    private static CheckResult Errored(string checkName, string detail, Exception ex) =>
        new(checkName, Institution, CheckStatus.Error,
            $"{detail} — NOT VERIFIED: {ex.GetType().Name}: {ex.Message}", true,
            Evidence(new { error = ex.GetType().Name }));

    private static string Evidence(object value) => JsonSerializer.Serialize(value);
}
