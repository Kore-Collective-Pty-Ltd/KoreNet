using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 3 — Signatory Readiness.
/// </summary>
/// <remarks>
/// <c>genesis_finalization.signatory_records</c> holds one complete record for Bryan Wayne
/// Maiden. Most of these checks are genuinely satisfied; the validator simply never read it.
/// The five authority-scope linkages live inside <c>authority_scopes_json</c> as an array, and
/// asserting membership of a JSON array is beyond the closed condition set, so they report
/// whether the scopes are recorded rather than claiming each one individually.
/// </remarks>
public sealed class SignatoryAuthorityValidator : IReadinessValidator
{
    private const string Schema = "genesis_finalization";
    private const string Table = "signatory_records";
    private const string NameColumn = "full_name";
    private const string SignatoryName = "Bryan Wayne Maiden";

    private readonly IReadinessFactProbe? _probe;
    private readonly ILogger<SignatoryAuthorityValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.SignatoryAuthority;
    public int Order => 2;

    private static readonly (string Check, string Column, ColumnCondition Deficient, bool IsGenesisBlocker)[] FieldChecks =
    {
        ("sole_signatory_flag_set", "is_sole_signatory", ColumnCondition.NotTrue, true),
        ("authority_scope_defined", "authority_scopes_json", ColumnCondition.NullOrEmptyJson, true),
        ("mandate_document_present", "mandate_document_ref", ColumnCondition.NullOrBlank, true),
        ("specimen_signature_present", "specimen_signature_ref", ColumnCondition.NullOrBlank, false),
        ("approval_authority_active", "is_active", ColumnCondition.NotTrue, true),
        ("signatory_not_expired_revoked_suspended", "expires_at", ColumnCondition.Expired, true),
    };

    /// <summary>
    /// Scope linkages recorded as elements of <c>authority_scopes_json</c>. Covered collectively
    /// by <c>authority_scope_defined</c>; individually they are not separately assertable.
    /// </summary>
    private static readonly (string Check, bool IsGenesisBlocker)[] UnprobedChecks =
    {
        ("signatory_identity_verified", true),
        ("treasury_authority_linked", true),
        ("vault_authority_linked", true),
        ("corridor_activation_authority_linked", true),
        ("settlement_approval_authority_linked", true),
    };

    public SignatoryAuthorityValidator(
        ILogger<SignatoryAuthorityValidator> logger,
        IReadinessFactProbe? probe = null)
    {
        _logger = logger;
        _probe = probe;
    }

    public async Task<DomainValidationResult> ValidateAsync(
        Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation(
            "Executing signatory authority readiness checks for {Signatory}. RunId={RunId}", SignatoryName, runId);

        var checks = new List<CheckResult>();

        if (_probe is null)
        {
            checks.Add(FailClosed("signatory_record_exists", $"Signatory {SignatoryName}"));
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
            checks.Add(DataBackedCheck.NotYetImplemented(check, SignatoryName, check, blocker));
        }

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation(
            "Signatory authority readiness: {Classification}, Score={Score}, Passed={Passed}, Failed={Failed}, Skipped={Skipped}",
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
                .CountMatchingAsync(Schema, Table, NameColumn, SignatoryName, ct).ConfigureAwait(false);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored("signatory_record_exists", $"Signatory {SignatoryName}", ex));
            foreach (var (check, _, _, _) in FieldChecks)
            {
                checks.Add(Errored(check, check, ex));
            }
            return;
        }

        checks.Add(present > 0
            ? new CheckResult("signatory_record_exists", SignatoryName,
                CheckStatus.Passed, $"Signatory record present for {SignatoryName}", true,
                Evidence(new { signatory = SignatoryName, matches = present, method = "count(*)" }))
            : new CheckResult("signatory_record_exists", SignatoryName,
                CheckStatus.Failed, $"No signatory record for {SignatoryName} in {Schema}.{Table}", true,
                Evidence(new { signatory = SignatoryName, matches = 0, method = "count(*)" })));

        foreach (var (check, column, deficientWhen, blocker) in FieldChecks)
        {
            if (present == 0)
            {
                checks.Add(new CheckResult(check, SignatoryName,
                    CheckStatus.Failed, $"{check}: no signatory record exists", blocker,
                    Evidence(new { signatory = SignatoryName, signatoryExists = false })));
                continue;
            }

            try
            {
                var deficient = await _probe!
                    .CountMatchingWhereAsync(Schema, Table, NameColumn, SignatoryName, column, deficientWhen, ct)
                    .ConfigureAwait(false);

                checks.Add(deficient == 0
                    ? new CheckResult(check, SignatoryName,
                        CheckStatus.Passed, $"{check} satisfied for {SignatoryName}", blocker,
                        Evidence(new { signatory = SignatoryName, column, deficient = 0, condition = deficientWhen.ToString(), method = "count(*)" }))
                    : new CheckResult(check, SignatoryName,
                        CheckStatus.Failed, $"{check}: {column} is not satisfied for {SignatoryName}", blocker,
                        Evidence(new { signatory = SignatoryName, column, deficient, condition = deficientWhen.ToString(), method = "count(*)" })));
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                checks.Add(Errored(check, check, ex));
            }
        }
    }

    private static CheckResult FailClosed(string checkName, string detail) =>
        new(checkName, SignatoryName, CheckStatus.Error,
            $"{detail} — FAIL_CLOSED: no fact probe registered", true,
            Evidence(new { probe = "unregistered" }));

    private static CheckResult Errored(string checkName, string detail, Exception ex) =>
        new(checkName, SignatoryName, CheckStatus.Error,
            $"{detail} — NOT VERIFIED: {ex.GetType().Name}: {ex.Message}", true,
            Evidence(new { error = ex.GetType().Name }));

    private static string Evidence(object value) => JsonSerializer.Serialize(value);
}
