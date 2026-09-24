using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 4 — Account Topology Readiness.
/// </summary>
/// <remarks>
/// <c>genesis_finalization.account_records</c> holds 50 accounts across 10 of the 12 declared
/// account classes, each with a column answering most of these checks. The validator reported
/// 120 hardcoded passes without reading any of it.
/// </remarks>
public sealed class AccountIssuanceValidator : IReadinessValidator
{
    private const string Schema = "genesis_finalization";
    private const string Table = "account_records";
    private const string ClassColumn = "account_class";

    private readonly IReadinessFactProbe? _probe;
    private readonly ILogger<AccountIssuanceValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.AccountIssuance;
    public int Order => 3;

    private static readonly AccountClass[] RequiredAccountClasses = Enum.GetValues<AccountClass>();

    /// <summary>Each check and the account column that answers it.</summary>
    private static readonly (string Check, string Column, ColumnCondition Deficient, bool IsGenesisBlocker)[] FieldChecks =
    {
        ("account_purpose_assigned", "account_label", ColumnCondition.NullOrBlank, false),
        ("currency_mapping_valid", "currency", ColumnCondition.NullOrBlank, true),
        ("ownership_mapped", "institution_id", ColumnCondition.Null, true),
        ("signatory_mapping_assigned", "signatory_id", ColumnCondition.Null, true),
        ("treasury_mapping_assigned", "treasury_profile_id", ColumnCondition.Null, false),
        ("vault_mapping_assigned", "vault_id", ColumnCondition.Null, false),
        ("corridor_mapping_assigned", "corridor_id", ColumnCondition.Null, false),
        ("status_valid", "is_active", ColumnCondition.NotTrue, true),
    };

    /// <summary>Checks no column on this record answers.</summary>
    private static readonly (string Check, bool IsGenesisBlocker)[] UnprobedChecks =
    {
        ("no_duplicate_role", true),
    };

    public AccountIssuanceValidator(
        ILogger<AccountIssuanceValidator> logger,
        IReadinessFactProbe? probe = null)
    {
        _logger = logger;
        _probe = probe;
    }

    public async Task<DomainValidationResult> ValidateAsync(
        Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing account issuance readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>();

        foreach (var accountClass in RequiredAccountClasses)
        {
            var entity = $"STANLIB/{accountClass}";

            if (_probe is null)
            {
                checks.Add(FailClosed($"account_definition_exists_{accountClass}", entity, $"Account {accountClass}"));
                foreach (var (check, _, _, _) in FieldChecks)
                {
                    checks.Add(FailClosed($"{check}_{accountClass}", entity, $"{check} for {accountClass}"));
                }
            }
            else
            {
                await EvaluateClassAsync(checks, accountClass, entity, ct).ConfigureAwait(false);
            }

            foreach (var (check, blocker) in UnprobedChecks)
            {
                checks.Add(DataBackedCheck.NotYetImplemented(
                    $"{check}_{accountClass}", entity, $"{check} for {accountClass}", blocker));
            }
        }

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation(
            "Account issuance readiness: {Classification}, Score={Score}, Passed={Passed}, Failed={Failed}, Skipped={Skipped}",
            classification, score,
            checks.Count(c => c.Status == CheckStatus.Passed),
            checks.Count(c => c.Status is CheckStatus.Failed or CheckStatus.Error),
            checks.Count(c => c.Status == CheckStatus.Skipped));

        return new DomainValidationResult(Domain, classification, checks, score);
    }

    private async Task EvaluateClassAsync(
        List<CheckResult> checks, AccountClass accountClass, string entity, CancellationToken ct)
    {
        var name = accountClass.ToString();
        long present;
        try
        {
            present = await _probe!
                .CountMatchingAsync(Schema, Table, ClassColumn, name, ct).ConfigureAwait(false);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored($"account_definition_exists_{accountClass}", entity, $"Account {name}", ex));
            foreach (var (check, _, _, _) in FieldChecks)
            {
                checks.Add(Errored($"{check}_{accountClass}", entity, $"{check} for {name}", ex));
            }
            return;
        }

        checks.Add(present > 0
            ? new CheckResult($"account_definition_exists_{accountClass}", entity,
                CheckStatus.Passed, $"{present} accounts defined for {name}", true,
                Evidence(new { accountClass = name, accounts = present, method = "count(*)" }))
            : new CheckResult($"account_definition_exists_{accountClass}", entity,
                CheckStatus.Failed, $"No account of class {name} exists in {Schema}.{Table}", true,
                Evidence(new { accountClass = name, accounts = 0, method = "count(*)" })));

        foreach (var (check, column, deficientWhen, blocker) in FieldChecks)
        {
            var checkName = $"{check}_{accountClass}";

            // A field on an account class with no accounts is a failure, not an open question.
            if (present == 0)
            {
                checks.Add(new CheckResult(checkName, entity,
                    CheckStatus.Failed, $"{check}: no account of class {name} exists", blocker,
                    Evidence(new { accountClass = name, accountsExist = false })));
                continue;
            }

            try
            {
                var deficient = await _probe!
                    .CountMatchingWhereAsync(Schema, Table, ClassColumn, name, column, deficientWhen, ct)
                    .ConfigureAwait(false);

                checks.Add(deficient == 0
                    ? new CheckResult(checkName, entity,
                        CheckStatus.Passed, $"{check} satisfied on all {present} {name} accounts", blocker,
                        Evidence(new { accountClass = name, column, deficient = 0, total = present, method = "count(*)" }))
                    : new CheckResult(checkName, entity,
                        CheckStatus.Failed,
                        $"{check}: {column} is unset on {deficient} of {present} {name} accounts", blocker,
                        Evidence(new { accountClass = name, column, deficient, total = present, condition = deficientWhen.ToString(), method = "count(*)" })));
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                checks.Add(Errored(checkName, entity, $"{check} for {name}", ex));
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
