using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 5 — Account Number Registration Readiness.
/// </summary>
/// <remarks>
/// The eleven original checks assert that workflows, paths and policies exist; no relation in
/// this estate records any of them, so they report Skipped rather than a hardcoded pass. What
/// the estate does record is the outcome: not one of the 50 accounts carries an account number,
/// and not one is marked registered.
/// </remarks>
public sealed class AccountNumberRegistrationValidator : IReadinessValidator
{
    private const string Schema = "genesis_finalization";
    private const string Table = "account_records";
    private const string Entity = "STANLIB/AccountNumbers";

    private readonly IReadinessFactProbe? _probe;
    private readonly ILogger<AccountNumberRegistrationValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.AccountNumberRegistration;
    public int Order => 4;

    private static readonly (string Check, string Column, ColumnCondition Deficient, string Consequence)[] OutcomeChecks =
    {
        ("account_numbers_issued", "account_number", ColumnCondition.NullOrBlank,
            "no account can be credited or debited"),
        ("account_numbers_registered", "is_account_number_registered", ColumnCondition.NotTrue,
            "no account number has been registered against its account"),
    };

    /// <summary>Workflow and policy assertions no relation in this estate records.</summary>
    private static readonly (string Check, bool IsGenesisBlocker)[] UnprobedChecks =
    {
        ("account_number_request_workflow_exists", true),
        ("validation_rules_configured", true),
        ("secure_entry_path_exists", true),
        ("api_callback_path_exists", false),
        ("file_ingestion_path_exists", false),
        ("operations_confirmation_screen_exists", false),
        ("masking_policy_configured", true),
        ("uniqueness_checks_configured", true),
        ("audit_trail_configured", true),
        ("encryption_protection_configured", true),
        ("evidence_attachment_flow_configured", false),
    };

    public AccountNumberRegistrationValidator(
        ILogger<AccountNumberRegistrationValidator> logger,
        IReadinessFactProbe? probe = null)
    {
        _logger = logger;
        _probe = probe;
    }

    public async Task<DomainValidationResult> ValidateAsync(
        Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing account number registration readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>();

        if (_probe is null)
        {
            foreach (var (check, _, _, _) in OutcomeChecks)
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
            checks.Add(DataBackedCheck.NotYetImplemented(check, Entity, check, blocker));
        }

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation(
            "Account number registration readiness: {Classification}, Score={Score}, Passed={Passed}, Failed={Failed}, Skipped={Skipped}",
            classification, score,
            checks.Count(c => c.Status == CheckStatus.Passed),
            checks.Count(c => c.Status is CheckStatus.Failed or CheckStatus.Error),
            checks.Count(c => c.Status == CheckStatus.Skipped));

        return new DomainValidationResult(Domain, classification, checks, score);
    }

    private async Task EvaluateAsync(List<CheckResult> checks, CancellationToken ct)
    {
        TableFact accounts;
        try
        {
            accounts = await _probe!.InspectTableAsync(Schema, Table, ct).ConfigureAwait(false);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            foreach (var (check, _, _, _) in OutcomeChecks)
            {
                checks.Add(Errored(check, check, ex));
            }
            return;
        }

        foreach (var (check, column, deficientWhen, consequence) in OutcomeChecks)
        {
            if (!accounts.Exists || accounts.RowCount == 0)
            {
                checks.Add(new CheckResult(check, Entity,
                    CheckStatus.Failed, $"{Schema}.{Table} holds no account to carry {column}", true,
                    Evidence(new { relation = $"{Schema}.{Table}", exists = accounts.Exists, rowCount = accounts.RowCount })));
                continue;
            }

            try
            {
                var deficient = await _probe!
                    .CountWhereAsync(Schema, Table, column, deficientWhen, ct).ConfigureAwait(false);

                checks.Add(deficient == 0
                    ? new CheckResult(check, Entity,
                        CheckStatus.Passed, $"All {accounts.RowCount} accounts carry {column}", true,
                        Evidence(new { relation = accounts.QualifiedName, column, deficient = 0, total = accounts.RowCount, method = "count(*)" }))
                    : new CheckResult(check, Entity,
                        CheckStatus.Failed,
                        $"{deficient} of {accounts.RowCount} accounts have no {column}, so {consequence}", true,
                        Evidence(new { relation = accounts.QualifiedName, column, deficient, total = accounts.RowCount, condition = deficientWhen.ToString(), method = "count(*)" })));
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                checks.Add(Errored(check, check, ex));
            }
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
