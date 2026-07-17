namespace KoreGuard.Module.Services;

public interface IKoreGuardService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Threat Detection
    Task<ThreatAssessment> AssessThreatAsync(ThreatAssessmentRequest request);
    Task<IEnumerable<ThreatAssessment>> GetRecentThreatsAsync(ThreatQuery query);
    Task<ThreatAssessment> GetThreatAssessmentAsync(string assessmentId);
    Task<bool> ReportThreatAsync(ThreatReport report);
    Task<bool> DismissThreatAsync(string assessmentId, string reason);
    
    // Access Control
    Task<AccessDecision> CheckAccessAsync(AccessRequest request);
    Task<bool> GrantAccessAsync(GrantAccessRequest request);
    Task<bool> RevokeAccessAsync(string entityId, string resourceId, string reason);
    Task<IEnumerable<AccessGrant>> GetAccessGrantsAsync(string entityId);
    Task<IEnumerable<AccessGrant>> GetResourceAccessAsync(string resourceId);
    
    // Policy Management
    Task<SecurityPolicy> CreatePolicyAsync(CreatePolicyRequest request);
    Task<SecurityPolicy> GetPolicyAsync(string policyId);
    Task<IEnumerable<SecurityPolicy>> ListPoliciesAsync(PolicyQuery query);
    Task<bool> UpdatePolicyAsync(string policyId, PolicyUpdate update);
    Task<bool> DeletePolicyAsync(string policyId);
    Task<bool> EnablePolicyAsync(string policyId);
    Task<bool> DisablePolicyAsync(string policyId);
    Task<PolicyEvaluation> EvaluatePolicyAsync(string policyId, PolicyEvaluationRequest request);
    
    // Firewall Management
    Task<FirewallRule> CreateFirewallRuleAsync(CreateFirewallRuleRequest request);
    Task<IEnumerable<FirewallRule>> GetFirewallRulesAsync();
    Task<bool> UpdateFirewallRuleAsync(string ruleId, FirewallRuleUpdate update);
    Task<bool> DeleteFirewallRuleAsync(string ruleId);
    Task<bool> EnableFirewallRuleAsync(string ruleId);
    Task<bool> DisableFirewallRuleAsync(string ruleId);
    Task<FirewallStatus> GetFirewallStatusAsync();
    
    // Rate Limiting
    Task<RateLimitConfig> GetRateLimitConfigAsync(string resourceId);
    Task<bool> SetRateLimitAsync(string resourceId, RateLimitConfig config);
    Task<RateLimitStatus> GetRateLimitStatusAsync(string resourceId, string clientId);
    Task<bool> ResetRateLimitAsync(string resourceId, string clientId);
    
    // IP Management
    Task<bool> AddToWhitelistAsync(string ipAddress, string reason);
    Task<bool> RemoveFromWhitelistAsync(string ipAddress);
    Task<bool> AddToBlacklistAsync(string ipAddress, string reason, TimeSpan? duration = null);
    Task<bool> RemoveFromBlacklistAsync(string ipAddress);
    Task<IEnumerable<IPListEntry>> GetWhitelistAsync();
    Task<IEnumerable<IPListEntry>> GetBlacklistAsync();
    Task<IPReputation> GetIPReputationAsync(string ipAddress);
    
    // Audit & Compliance
    Task<IEnumerable<SecurityEvent>> GetSecurityEventsAsync(SecurityEventQuery query);
    Task<SecurityReport> GenerateSecurityReportAsync(SecurityReportRequest request);
    Task<ComplianceStatus> GetComplianceStatusAsync(string standardId);
    Task<IEnumerable<ComplianceStatus>> GetAllComplianceStatusesAsync();
    
    // Encryption & Key Management
    Task<EncryptionKey> GenerateKeyAsync(GenerateKeyRequest request);
    Task<bool> RotateKeyAsync(string keyId);
    Task<bool> RevokeKeyAsync(string keyId, string reason);
    Task<IEnumerable<EncryptionKey>> GetKeysAsync(KeyQuery query);
    Task<EncryptedData> EncryptAsync(EncryptRequest request);
    Task<string> DecryptAsync(DecryptRequest request);
}

// Threat Types
public record ThreatAssessmentRequest(string EntityId, string EntityType, string Action, Dictionary<string, object>? Context = null);
public record ThreatAssessment(string AssessmentId, string EntityId, decimal RiskScore, ThreatLevel Level, IEnumerable<ThreatIndicator> Indicators, DateTime Timestamp);
public record ThreatQuery(ThreatLevel? MinLevel = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record ThreatReport(string Type, string Description, string Source, Dictionary<string, object>? Evidence = null);
public record ThreatIndicator(string IndicatorId, string Type, string Value, decimal Confidence);
public enum ThreatLevel { Low, Medium, High, Critical }

// Access Types
public record AccessRequest(string EntityId, string ResourceId, string Action, Dictionary<string, object>? Context = null);
public record AccessDecision(bool Allowed, string? Reason, DateTime? ExpiresAt);
public record GrantAccessRequest(string EntityId, string ResourceId, IEnumerable<string> Permissions, DateTime? ExpiresAt = null);
public record AccessGrant(string GrantId, string EntityId, string ResourceId, IEnumerable<string> Permissions, DateTime GrantedAt, DateTime? ExpiresAt);

// Policy Types
public record CreatePolicyRequest(string Name, string Description, IEnumerable<PolicyRule> Rules, int Priority = 0);
public record SecurityPolicy(string PolicyId, string Name, string Description, IEnumerable<PolicyRule> Rules, int Priority, bool IsEnabled, DateTime CreatedAt);
public record PolicyQuery(bool? IsEnabled = null, string? NameContains = null, int Limit = 100);
public record PolicyUpdate(string? Name = null, string? Description = null, IEnumerable<PolicyRule>? Rules = null, int? Priority = null);
public record PolicyRule(string Condition, string Action, string Effect);
public record PolicyEvaluationRequest(string EntityId, string ResourceId, string Action, Dictionary<string, object>? Context = null);
public record PolicyEvaluation(string PolicyId, bool Allowed, IEnumerable<RuleResult> RuleResults, DateTime EvaluatedAt);
public record RuleResult(string RuleId, bool Matched, string Effect);

// Firewall Types
public record CreateFirewallRuleRequest(string Name, FirewallAction Action, string Source, string Destination, string Protocol, int? Port, int Priority);
public record FirewallRule(string RuleId, string Name, FirewallAction Action, string Source, string Destination, string Protocol, int? Port, int Priority, bool IsEnabled, DateTime CreatedAt);
public record FirewallRuleUpdate(string? Name = null, FirewallAction? Action = null, string? Source = null, string? Destination = null, int? Priority = null);
public record FirewallStatus(bool IsEnabled, int TotalRules, int BlockedRequests, int AllowedRequests, DateTime LastUpdated);
public enum FirewallAction { Allow, Deny, Log }

// Rate Limit Types
public record RateLimitConfig(string ResourceId, int MaxRequests, TimeSpan Window, RateLimitAction Action, bool IsEnabled);
public record RateLimitStatus(string ResourceId, string ClientId, int CurrentRequests, int MaxRequests, DateTime WindowResets);
public enum RateLimitAction { Block, Throttle, Log }

// IP Types
public record IPListEntry(string IPAddress, string Reason, string AddedBy, DateTime AddedAt, DateTime? ExpiresAt);
public record IPReputation(string IPAddress, decimal Score, string Category, IEnumerable<string> Flags, DateTime LastChecked);

// Audit Types
public record SecurityEvent(string EventId, string Type, string Severity, string Source, string Description, DateTime Timestamp, Dictionary<string, object>? Details = null);
public record SecurityEventQuery(string? Type = null, string? Severity = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record SecurityReportRequest(DateTime From, DateTime To, IEnumerable<string>? Standards = null);
public record SecurityReport(string ReportId, DateTime From, DateTime To, int TotalEvents, int CriticalEvents, int HighEvents, IEnumerable<ThreatSummary> ThreatSummaries, DateTime GeneratedAt);
public record ThreatSummary(string Type, int Count, ThreatLevel MaxLevel);
public record ComplianceStatus(string StandardId, string StandardName, bool IsCompliant, decimal ComplianceScore, IEnumerable<ComplianceIssue> Issues, DateTime LastChecked);
public record ComplianceIssue(string IssueId, string Description, string Severity, string Remediation);

// Encryption Types
public record GenerateKeyRequest(string Algorithm, int KeySize, string Purpose, DateTime? ExpiresAt = null);
public record EncryptionKey(string KeyId, string Algorithm, int KeySize, DateTime CreatedAt, DateTime? ExpiresAt, bool IsActive);
public record KeyQuery(string? Algorithm = null, string? Purpose = null, bool? IsActive = null);
public record EncryptRequest(string KeyId, string Data, string? Algorithm = null);
public record EncryptedData(string KeyId, string CipherText, string IV, string Tag);
public record DecryptRequest(string KeyId, string CipherText, string IV, string Tag);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActivePolicies, int BlockedThreats);
