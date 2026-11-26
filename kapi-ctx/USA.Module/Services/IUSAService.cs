namespace USA.Module.Services;

/// <summary>
/// USA (United Sovereign Authority) Service Interface — Version 7.7.7
/// Cross-level sovereign authority operations with full integration
/// </summary>
public interface IUSAService
{
    Task<AuthorityResult> IssueSovereignDirectiveAsync(SovereignDirectiveRequest request, CancellationToken ct = default);
    Task<AuthorityResult> EnforcePolicyAsync(string policyId, string targetModule, string lickSignature, CancellationToken ct = default);
    Task<AuthorityResult> GrantAuthorityAsync(string entityId, string authorityLevel, string grantedBy, string lickSignature, CancellationToken ct = default);
    Task<AuthorityResult> RevokeAuthorityAsync(string entityId, string reason, string revokedBy, string lickSignature, CancellationToken ct = default);
    Task<AuthorityResult> EscalateToSovereignAsync(string incidentId, string escalationType, string escalatedBy, CancellationToken ct = default);
    Task<ComplianceReport> RunComplianceAuditAsync(string scope, CancellationToken ct = default);
    Task<AuthorityResult> FreezeSovereignAssetsAsync(string entityId, string reason, string authorityId, string lickSignature, CancellationToken ct = default);
    Task<AuthorityResult> UnfreezeSovereignAssetsAsync(string entityId, string authorityId, string lickSignature, CancellationToken ct = default);
    Task<List<SovereignDirective>> GetActiveDirectivesAsync(CancellationToken ct = default);
    Task<AuthorityResult> ValidateCrossLevelIntegrationAsync(string sourceLevel, string targetLevel, CancellationToken ct = default);
    Task<SovereignDashboard> GetSovereignDashboardAsync(CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record SovereignDirectiveRequest(string DirectiveType, string Scope, string Authority, string Description, Dictionary<string, object> Parameters, string LickSignature, string IssuedBy);
public record AuthorityResult(bool Success, string OperationId, string Status, string? TransactionHash, string? LickSignature, DateTime Timestamp, string? ErrorMessage);
public record ComplianceReport(string ReportId, string Scope, string Status, int TotalChecks, int PassedChecks, int FailedChecks, List<ComplianceIssue> Issues, DateTime GeneratedAt);
public record ComplianceIssue(string IssueId, string Severity, string Module, string Description, string Recommendation);
public record SovereignDirective(string DirectiveId, string DirectiveType, string Scope, string Authority, string Status, string IssuedBy, DateTime IssuedAt, DateTime? ExpiresAt);
public record SovereignDashboard(string GlobalAutonomyState, Dictionary<string, string> GovernanceSystems, int ActiveDirectives, int ActivePolicies, ComplianceReport LatestCompliance, DateTime AsOf);
