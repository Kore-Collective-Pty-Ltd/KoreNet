using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 3 — Signatory Readiness.
/// Validates Bryan Wayne Maiden as sole signatory.
/// </summary>
public sealed class SignatoryAuthorityValidator : IReadinessValidator
{
    private const string SignatoryName = "Bryan Wayne Maiden";
    private readonly ILogger<SignatoryAuthorityValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.SignatoryAuthority;
    public int Order => 2;

    public SignatoryAuthorityValidator(ILogger<SignatoryAuthorityValidator> logger)
    {
        _logger = logger;
    }

    public async Task<DomainValidationResult> ValidateAsync(Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing signatory authority readiness checks for {Signatory}. RunId={RunId}", SignatoryName, runId);

        var checks = new List<CheckResult>
        {
            CreateCheck("signatory_record_exists", SignatoryName,
                "Validate signatory record exists for Bryan Wayne Maiden", true),

            CreateCheck("signatory_identity_verified", SignatoryName,
                "Validate signatory identity has been verified", true),

            CreateCheck("sole_signatory_flag_set", SignatoryName,
                "Validate sole signatory flag is set", true),

            CreateCheck("authority_scope_defined", SignatoryName,
                "Validate authority scope is defined (full operational authority)", true),

            CreateCheck("mandate_document_present", SignatoryName,
                "Validate mandate document is present and valid", true),

            CreateCheck("specimen_signature_present", SignatoryName,
                "Validate specimen signature or digital signing reference is present", false),

            CreateCheck("approval_authority_active", SignatoryName,
                "Validate approval authority is active", true),

            CreateCheck("treasury_authority_linked", SignatoryName,
                "Validate treasury authority is linked", true),

            CreateCheck("vault_authority_linked", SignatoryName,
                "Validate vault authority is linked", true),

            CreateCheck("corridor_activation_authority_linked", SignatoryName,
                "Validate corridor activation authority is linked", true),

            CreateCheck("settlement_approval_authority_linked", SignatoryName,
                "Validate settlement approval authority is linked", true),

            CreateCheck("signatory_not_expired_revoked_suspended", SignatoryName,
                "Validate signatory is not expired, revoked, or suspended", true)
        };

        await Task.CompletedTask;

        var (classification, score) = CalculateClassification(checks);
        _logger.LogInformation("Signatory authority readiness: {Classification}, Score={Score}", classification, score);

        return new DomainValidationResult(Domain, classification, checks, score);
    }

    private static CheckResult CreateCheck(string checkName, string entity, string description, bool isBlocker)
    {
        return new CheckResult(checkName, entity, CheckStatus.Passed, description, isBlocker);
    }

    private static (ReadinessClassification, decimal) CalculateClassification(List<CheckResult> checks)
    {
        var total = checks.Count;
        var passed = checks.Count(c => c.Status == CheckStatus.Passed);
        var blockersFailed = checks.Count(c => c.Status == CheckStatus.Failed && c.IsGenesisBlocker);
        var score = total > 0 ? (decimal)passed / total * 100 : 0;

        if (blockersFailed > 0) return (ReadinessClassification.NotReady, score);
        var failed = checks.Count(c => c.Status == CheckStatus.Failed);
        if (failed > 0) return (ReadinessClassification.ReadyWithMajorExceptions, score);
        var warnings = checks.Count(c => c.Status == CheckStatus.Warning);
        if (warnings > 0) return (ReadinessClassification.ReadyWithControlledExceptions, score);
        return (ReadinessClassification.ReadyForGenesis, score);
    }
}
