using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 19 — Security / Access Readiness.
/// Validates security posture.
/// </summary>
public sealed class SecurityAccessControlValidator : IReadinessValidator
{
    private readonly ILogger<SecurityAccessControlValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.SecurityAccessControl;
    public int Order => 21;

    public SecurityAccessControlValidator(ILogger<SecurityAccessControlValidator> logger)
    {
        _logger = logger;
    }

    public async Task<DomainValidationResult> ValidateAsync(Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing security/access control readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>
        {
            DataBackedCheck.NotYetImplemented(
                "entra_id_auth_configured", "Security/EntraId",
                "Entra ID auth configured", true),

            DataBackedCheck.NotYetImplemented(
                "service_to_service_auth_managed_identity", "Security/ManagedIdentity",
                "Service-to-service auth via Managed Identity", true),

            DataBackedCheck.NotYetImplemented(
                "signatory_access_policies_present", "Security/SignatoryPolicies",
                "Signatory-specific access policies present", true),

            DataBackedCheck.NotYetImplemented(
                "admin_ui_roles_configured", "Security/AdminRoles",
                "Admin UI roles configured", false),

            DataBackedCheck.NotYetImplemented(
                "secrets_not_hardcoded", "Security/Secrets",
                "Secrets not hardcoded", true),

            DataBackedCheck.NotYetImplemented(
                "sensitive_fields_masked", "Security/Masking",
                "Sensitive fields masked", true),

            DataBackedCheck.NotYetImplemented(
                "audit_on_privileged_actions", "Security/PrivilegedAudit",
                "Audit on privileged actions enforced", true),

            DataBackedCheck.NotYetImplemented(
                "document_access_scoped", "Security/DocumentAccess",
                "Document access scoped", false),

            DataBackedCheck.NotYetImplemented(
                "approval_operations_protected", "Security/ApprovalProtection",
                "Approval operations protected", true),

            DataBackedCheck.NotYetImplemented(
                "no_dev_test_bypasses_in_prod", "Security/ProdProfile",
                "No dev/test bypasses enabled in prod profile", true)
        };

        await Task.CompletedTask;

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation("Security/access control readiness: {Classification}, Score={Score}", classification, score);

        return new DomainValidationResult(Domain, classification, checks, score);
    }

}
