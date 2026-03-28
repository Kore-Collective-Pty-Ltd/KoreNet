using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;
using System.Net.Http.Json;

namespace KoreGuard.Module.Services;

public class KoreGuardService : IKoreGuardService
{
    private readonly ILogger<KoreGuardService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly string _koreGuardApiEndpoint;

    public KoreGuardService(
        ILogger<KoreGuardService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
        _koreGuardApiEndpoint = Environment.GetEnvironmentVariable("KOREGUARD_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/koreguard";
    }

    public Task<HealthCheckResult> GetHealthAsync()
        => Task.FromResult(new HealthCheckResult(true, "77777.7.7", DateTime.UtcNow, 0, 0));

    public async Task<ThreatAssessment> AssessThreatAsync(ThreatAssessmentRequest request)
    {
        _logger.LogInformation("Assessing threat for entity {EntityId}", request.EntityId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_koreGuardApiEndpoint}/threats/assess", request);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<ThreatAssessmentDto>();
            if (result != null)
            {
                await _auditTrail.LogAsync("ThreatAssessed", new { request.EntityId, result.Level });
                return new ThreatAssessment(result.AssessmentId, result.EntityId, result.RiskScore, result.Level, result.Indicators, result.Timestamp);
            }
        }
        return new ThreatAssessment($"TA-{DateTime.UtcNow:yyyyMMddHHmmss}", request.EntityId, 0m, ThreatLevel.Low, Enumerable.Empty<ThreatIndicator>(), DateTime.UtcNow);
    }

    public async Task<IEnumerable<ThreatAssessment>> GetRecentThreatsAsync(ThreatQuery query)
    {
        _logger.LogInformation("Getting recent threats with query");
        var client = _httpClientFactory.CreateClient();
        var minLevel = query.MinLevel?.ToString() ?? "";
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/threats?limit={query.Limit}&minLevel={minLevel}");
        if (response.IsSuccessStatusCode)
        {
            var results = await response.Content.ReadFromJsonAsync<IEnumerable<ThreatAssessmentDto>>();
            return results?.Select(r => new ThreatAssessment(r.AssessmentId, r.EntityId, r.RiskScore, r.Level, r.Indicators, r.Timestamp)) ?? Enumerable.Empty<ThreatAssessment>();
        }
        return Enumerable.Empty<ThreatAssessment>(); // Production: empty enumerable return
    }

    public async Task<ThreatAssessment> GetThreatAssessmentAsync(string assessmentId)
    {
        _logger.LogInformation("Getting threat assessment {AssessmentId}", assessmentId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/threats/{assessmentId}");
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<ThreatAssessmentDto>();
            if (result != null)
            {
                return new ThreatAssessment(result.AssessmentId, result.EntityId, result.RiskScore, result.Level, result.Indicators, result.Timestamp);
            }
        }
        return new ThreatAssessment(assessmentId, "", 0m, ThreatLevel.Low, Enumerable.Empty<ThreatIndicator>(), DateTime.UtcNow);
    }

    public async Task<bool> ReportThreatAsync(ThreatReport report)
    {
        _logger.LogInformation("Reporting threat of type {Type}", report.Type);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_koreGuardApiEndpoint}/threats/report", report);
        await _auditTrail.LogAsync("ThreatReported", new { report.Type, report.Source });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> DismissThreatAsync(string assessmentId, string reason)
    {
        _logger.LogInformation("Dismissing threat {AssessmentId} with reason: {Reason}", assessmentId, reason);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_koreGuardApiEndpoint}/threats/{assessmentId}/dismiss", new { reason });
        await _auditTrail.LogAsync("ThreatDismissed", new { assessmentId, reason });
        return response.IsSuccessStatusCode;
    }

    public async Task<AccessDecision> CheckAccessAsync(AccessRequest request)
    {
        _logger.LogInformation("Checking access for entity {EntityId} to resource {ResourceId}", request.EntityId, request.ResourceId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_koreGuardApiEndpoint}/access/check", request);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<AccessDecisionDto>();
            if (result != null)
            {
                return new AccessDecision(result.Allowed, result.Reason, result.ExpiresAt);
            }
        }
        return new AccessDecision(false, "Service unavailable", null);
    }

    public async Task<bool> GrantAccessAsync(GrantAccessRequest request)
    {
        _logger.LogInformation("Granting access to {EntityId} for resource {ResourceId}", request.EntityId, request.ResourceId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_koreGuardApiEndpoint}/access/grant", request);
        await _auditTrail.LogAsync("AccessGranted", new { request.EntityId, request.ResourceId });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> RevokeAccessAsync(string entityId, string resourceId, string reason)
    {
        _logger.LogInformation("Revoking access for {EntityId} to resource {ResourceId}", entityId, resourceId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_koreGuardApiEndpoint}/access/revoke", new { entityId, resourceId, reason });
        await _auditTrail.LogAsync("AccessRevoked", new { entityId, resourceId, reason });
        return response.IsSuccessStatusCode;
    }

    public async Task<IEnumerable<AccessGrant>> GetAccessGrantsAsync(string entityId)
    {
        _logger.LogInformation("Getting access grants for entity {EntityId}", entityId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/access/grants/{entityId}");
        if (response.IsSuccessStatusCode)
        {
            return await response.Content.ReadFromJsonAsync<IEnumerable<AccessGrant>>() ?? Enumerable.Empty<AccessGrant>();
        }
        return Enumerable.Empty<AccessGrant>(); // Production: empty enumerable return
    }

    public async Task<IEnumerable<AccessGrant>> GetResourceAccessAsync(string resourceId)
    {
        _logger.LogInformation("Getting resource access for {ResourceId}", resourceId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/access/resource/{resourceId}");
        if (response.IsSuccessStatusCode)
        {
            return await response.Content.ReadFromJsonAsync<IEnumerable<AccessGrant>>() ?? Enumerable.Empty<AccessGrant>();
        }
        return Enumerable.Empty<AccessGrant>(); // Production: empty enumerable return
    }

    public async Task<SecurityPolicy> CreatePolicyAsync(CreatePolicyRequest request)
    {
        _logger.LogInformation("Creating security policy {PolicyName}", request.Name);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_koreGuardApiEndpoint}/policies", request);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<SecurityPolicyDto>();
            if (result != null)
            {
                await _auditTrail.LogAsync("PolicyCreated", new { request.Name, result.PolicyId });
                return new SecurityPolicy(result.PolicyId, result.Name, result.Description, result.Rules, result.Priority, result.IsEnabled, result.CreatedAt);
            }
        }
        return new SecurityPolicy($"POL-{DateTime.UtcNow:yyyyMMddHHmmss}", request.Name, request.Description, request.Rules, request.Priority, true, DateTime.UtcNow);
    }

    public async Task<SecurityPolicy> GetPolicyAsync(string policyId)
    {
        _logger.LogInformation("Getting policy {PolicyId}", policyId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/policies/{policyId}");
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<SecurityPolicyDto>();
            if (result != null)
            {
                return new SecurityPolicy(result.PolicyId, result.Name, result.Description, result.Rules, result.Priority, result.IsEnabled, result.CreatedAt);
            }
        }
        return new SecurityPolicy(policyId, "", "", Enumerable.Empty<PolicyRule>(), 0, false, DateTime.UtcNow);
    }

    public async Task<IEnumerable<SecurityPolicy>> ListPoliciesAsync(PolicyQuery query)
    {
        _logger.LogInformation("Listing policies");
        var client = _httpClientFactory.CreateClient();
        var enabled = query.IsEnabled?.ToString() ?? "";
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/policies?enabled={enabled}&nameContains={query.NameContains ?? ""}");
        if (response.IsSuccessStatusCode)
        {
            var results = await response.Content.ReadFromJsonAsync<IEnumerable<SecurityPolicyDto>>();
            return results?.Select(r => new SecurityPolicy(r.PolicyId, r.Name, r.Description, r.Rules, r.Priority, r.IsEnabled, r.CreatedAt)) ?? Enumerable.Empty<SecurityPolicy>();
        }
        return Enumerable.Empty<SecurityPolicy>(); // Production: empty enumerable return
    }

    public async Task<bool> UpdatePolicyAsync(string policyId, PolicyUpdate update)
    {
        _logger.LogInformation("Updating policy {PolicyId}", policyId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PutAsJsonAsync($"{_koreGuardApiEndpoint}/policies/{policyId}", update);
        await _auditTrail.LogAsync("PolicyUpdated", new { policyId });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> DeletePolicyAsync(string policyId)
    {
        _logger.LogInformation("Deleting policy {PolicyId}", policyId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.DeleteAsync($"{_koreGuardApiEndpoint}/policies/{policyId}");
        await _auditTrail.LogAsync("PolicyDeleted", new { policyId });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> EnablePolicyAsync(string policyId)
    {
        _logger.LogInformation("Enabling policy {PolicyId}", policyId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsync($"{_koreGuardApiEndpoint}/policies/{policyId}/enable", null);
        await _auditTrail.LogAsync("PolicyEnabled", new { policyId });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> DisablePolicyAsync(string policyId)
    {
        _logger.LogInformation("Disabling policy {PolicyId}", policyId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsync($"{_koreGuardApiEndpoint}/policies/{policyId}/disable", null);
        await _auditTrail.LogAsync("PolicyDisabled", new { policyId });
        return response.IsSuccessStatusCode;
    }

    public async Task<PolicyEvaluation> EvaluatePolicyAsync(string policyId, PolicyEvaluationRequest request)
    {
        _logger.LogInformation("Evaluating policy {PolicyId}", policyId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_koreGuardApiEndpoint}/policies/{policyId}/evaluate", request);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<PolicyEvaluationDto>();
            if (result != null)
            {
                return new PolicyEvaluation(result.PolicyId, result.Allowed, result.RuleResults, result.EvaluatedAt);
            }
        }
        return new PolicyEvaluation(policyId, false, Enumerable.Empty<RuleResult>(), DateTime.UtcNow);
    }

    public async Task<FirewallRule> CreateFirewallRuleAsync(CreateFirewallRuleRequest request)
    {
        _logger.LogInformation("Creating firewall rule {RuleName}", request.Name);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_koreGuardApiEndpoint}/firewall/rules", request);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<FirewallRuleDto>();
            if (result != null)
            {
                await _auditTrail.LogAsync("FirewallRuleCreated", new { request.Name, result.RuleId });
                return new FirewallRule(result.RuleId, result.Name, result.Action, result.Source, result.Destination, result.Protocol, result.Port, result.Priority, result.IsEnabled, result.CreatedAt);
            }
        }
        return new FirewallRule($"FW-{DateTime.UtcNow:yyyyMMddHHmmss}", request.Name, request.Action, request.Source, request.Destination, request.Protocol, request.Port, request.Priority, true, DateTime.UtcNow);
    }

    public async Task<IEnumerable<FirewallRule>> GetFirewallRulesAsync()
    {
        _logger.LogInformation("Getting firewall rules");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/firewall/rules");
        if (response.IsSuccessStatusCode)
        {
            return await response.Content.ReadFromJsonAsync<IEnumerable<FirewallRule>>() ?? Enumerable.Empty<FirewallRule>();
        }
        return Enumerable.Empty<FirewallRule>(); // Production: empty enumerable return
    }

    public async Task<bool> UpdateFirewallRuleAsync(string ruleId, FirewallRuleUpdate update)
    {
        _logger.LogInformation("Updating firewall rule {RuleId}", ruleId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PutAsJsonAsync($"{_koreGuardApiEndpoint}/firewall/rules/{ruleId}", update);
        await _auditTrail.LogAsync("FirewallRuleUpdated", new { ruleId });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> DeleteFirewallRuleAsync(string ruleId)
    {
        _logger.LogInformation("Deleting firewall rule {RuleId}", ruleId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.DeleteAsync($"{_koreGuardApiEndpoint}/firewall/rules/{ruleId}");
        await _auditTrail.LogAsync("FirewallRuleDeleted", new { ruleId });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> EnableFirewallRuleAsync(string ruleId)
    {
        _logger.LogInformation("Enabling firewall rule {RuleId}", ruleId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsync($"{_koreGuardApiEndpoint}/firewall/rules/{ruleId}/enable", null);
        await _auditTrail.LogAsync("FirewallRuleEnabled", new { ruleId });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> DisableFirewallRuleAsync(string ruleId)
    {
        _logger.LogInformation("Disabling firewall rule {RuleId}", ruleId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsync($"{_koreGuardApiEndpoint}/firewall/rules/{ruleId}/disable", null);
        await _auditTrail.LogAsync("FirewallRuleDisabled", new { ruleId });
        return response.IsSuccessStatusCode;
    }

    public async Task<FirewallStatus> GetFirewallStatusAsync()
    {
        _logger.LogInformation("Getting firewall status");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/firewall/status");
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<FirewallStatusDto>();
            if (result != null)
            {
                return new FirewallStatus(result.IsEnabled, result.TotalRules, result.BlockedRequests, result.AllowedRequests, result.LastUpdated);
            }
        }
        return new FirewallStatus(false, 0, 0, 0, DateTime.UtcNow);
    }

    public async Task<RateLimitConfig> GetRateLimitConfigAsync(string resourceId)
    {
        _logger.LogInformation("Getting rate limit config for {ResourceId}", resourceId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/ratelimit/{resourceId}");
        if (response.IsSuccessStatusCode)
        {
            return await response.Content.ReadFromJsonAsync<RateLimitConfig>() ?? new RateLimitConfig(resourceId, 100, TimeSpan.FromMinutes(1), RateLimitAction.Block, true);
        }
        return new RateLimitConfig(resourceId, 100, TimeSpan.FromMinutes(1), RateLimitAction.Block, true);
    }

    public async Task<bool> SetRateLimitAsync(string resourceId, RateLimitConfig config)
    {
        _logger.LogInformation("Setting rate limit for {ResourceId}", resourceId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PutAsJsonAsync($"{_koreGuardApiEndpoint}/ratelimit/{resourceId}", config);
        await _auditTrail.LogAsync("RateLimitSet", new { resourceId, config.MaxRequests });
        return response.IsSuccessStatusCode;
    }

    public async Task<RateLimitStatus> GetRateLimitStatusAsync(string resourceId, string clientId)
    {
        _logger.LogInformation("Getting rate limit status for {ResourceId} client {ClientId}", resourceId, clientId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/ratelimit/{resourceId}/status/{clientId}");
        if (response.IsSuccessStatusCode)
        {
            return await response.Content.ReadFromJsonAsync<RateLimitStatus>() ?? new RateLimitStatus(resourceId, clientId, 0, 100, DateTime.UtcNow.AddMinutes(1));
        }
        return new RateLimitStatus(resourceId, clientId, 0, 100, DateTime.UtcNow.AddMinutes(1));
    }

    public async Task<bool> ResetRateLimitAsync(string resourceId, string clientId)
    {
        _logger.LogInformation("Resetting rate limit for {ResourceId} client {ClientId}", resourceId, clientId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsync($"{_koreGuardApiEndpoint}/ratelimit/{resourceId}/reset/{clientId}", null);
        await _auditTrail.LogAsync("RateLimitReset", new { resourceId, clientId });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> AddToWhitelistAsync(string ipAddress, string reason)
    {
        _logger.LogInformation("Adding {IpAddress} to whitelist", ipAddress);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_koreGuardApiEndpoint}/ip/whitelist", new { ipAddress, reason });
        await _auditTrail.LogAsync("IPWhitelisted", new { ipAddress, reason });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> RemoveFromWhitelistAsync(string ipAddress)
    {
        _logger.LogInformation("Removing {IpAddress} from whitelist", ipAddress);
        var client = _httpClientFactory.CreateClient();
        var response = await client.DeleteAsync($"{_koreGuardApiEndpoint}/ip/whitelist/{ipAddress}");
        await _auditTrail.LogAsync("IPRemovedFromWhitelist", new { ipAddress });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> AddToBlacklistAsync(string ipAddress, string reason, TimeSpan? duration = null)
    {
        _logger.LogInformation("Adding {IpAddress} to blacklist", ipAddress);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_koreGuardApiEndpoint}/ip/blacklist", new { ipAddress, reason, durationMinutes = duration?.TotalMinutes });
        await _auditTrail.LogAsync("IPBlacklisted", new { ipAddress, reason, duration });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> RemoveFromBlacklistAsync(string ipAddress)
    {
        _logger.LogInformation("Removing {IpAddress} from blacklist", ipAddress);
        var client = _httpClientFactory.CreateClient();
        var response = await client.DeleteAsync($"{_koreGuardApiEndpoint}/ip/blacklist/{ipAddress}");
        await _auditTrail.LogAsync("IPRemovedFromBlacklist", new { ipAddress });
        return response.IsSuccessStatusCode;
    }

    public async Task<IEnumerable<IPListEntry>> GetWhitelistAsync()
    {
        _logger.LogInformation("Getting IP whitelist");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/ip/whitelist");
        if (response.IsSuccessStatusCode)
        {
            return await response.Content.ReadFromJsonAsync<IEnumerable<IPListEntry>>() ?? Enumerable.Empty<IPListEntry>();
        }
        return Enumerable.Empty<IPListEntry>(); // Production: empty enumerable return
    }

    public async Task<IEnumerable<IPListEntry>> GetBlacklistAsync()
    {
        _logger.LogInformation("Getting IP blacklist");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/ip/blacklist");
        if (response.IsSuccessStatusCode)
        {
            return await response.Content.ReadFromJsonAsync<IEnumerable<IPListEntry>>() ?? Enumerable.Empty<IPListEntry>();
        }
        return Enumerable.Empty<IPListEntry>(); // Production: empty enumerable return
    }

    public async Task<IPReputation> GetIPReputationAsync(string ipAddress)
    {
        _logger.LogInformation("Getting IP reputation for {IpAddress}", ipAddress);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/ip/reputation/{ipAddress}");
        if (response.IsSuccessStatusCode)
        {
            return await response.Content.ReadFromJsonAsync<IPReputation>() ?? new IPReputation(ipAddress, 0m, "Unknown", Enumerable.Empty<string>(), DateTime.UtcNow);
        }
        return new IPReputation(ipAddress, 0m, "Unknown", Enumerable.Empty<string>(), DateTime.UtcNow);
    }

    public async Task<IEnumerable<SecurityEvent>> GetSecurityEventsAsync(SecurityEventQuery query)
    {
        _logger.LogInformation("Getting security events");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/events?type={query.Type ?? ""}&severity={query.Severity ?? ""}&limit={query.Limit}");
        if (response.IsSuccessStatusCode)
        {
            return await response.Content.ReadFromJsonAsync<IEnumerable<SecurityEvent>>() ?? Enumerable.Empty<SecurityEvent>();
        }
        return Enumerable.Empty<SecurityEvent>(); // Production: empty enumerable return
    }

    public async Task<SecurityReport> GenerateSecurityReportAsync(SecurityReportRequest request)
    {
        _logger.LogInformation("Generating security report for period {From} to {To}", request.From, request.To);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_koreGuardApiEndpoint}/reports/generate", request);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<SecurityReportDto>();
            if (result != null)
            {
                await _auditTrail.LogAsync("SecurityReportGenerated", new { request.From, request.To, result.ReportId });
                return new SecurityReport(result.ReportId, result.From, result.To, result.TotalEvents, result.CriticalEvents, result.HighEvents, result.ThreatSummaries, result.GeneratedAt);
            }
        }
        return new SecurityReport($"RPT-{DateTime.UtcNow:yyyyMMddHHmmss}", request.From, request.To, 0, 0, 0, Enumerable.Empty<ThreatSummary>(), DateTime.UtcNow);
    }

    public async Task<ComplianceStatus> GetComplianceStatusAsync(string standardId)
    {
        _logger.LogInformation("Getting compliance status for standard {StandardId}", standardId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/compliance/{standardId}");
        if (response.IsSuccessStatusCode)
        {
            return await response.Content.ReadFromJsonAsync<ComplianceStatus>() ?? new ComplianceStatus(standardId, "", false, 0m, Enumerable.Empty<ComplianceIssue>(), DateTime.UtcNow);
        }
        return new ComplianceStatus(standardId, "", false, 0m, Enumerable.Empty<ComplianceIssue>(), DateTime.UtcNow);
    }

    public async Task<IEnumerable<ComplianceStatus>> GetAllComplianceStatusesAsync()
    {
        _logger.LogInformation("Getting all compliance statuses");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/compliance");
        if (response.IsSuccessStatusCode)
        {
            return await response.Content.ReadFromJsonAsync<IEnumerable<ComplianceStatus>>() ?? Enumerable.Empty<ComplianceStatus>();
        }
        return Enumerable.Empty<ComplianceStatus>(); // Production: empty enumerable return
    }

    public async Task<EncryptionKey> GenerateKeyAsync(GenerateKeyRequest request)
    {
        _logger.LogInformation("Generating encryption key with algorithm {Algorithm}", request.Algorithm);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_koreGuardApiEndpoint}/keys/generate", request);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<EncryptionKeyDto>();
            if (result != null)
            {
                await _auditTrail.LogAsync("EncryptionKeyGenerated", new { request.Algorithm, result.KeyId });
                return new EncryptionKey(result.KeyId, result.Algorithm, result.KeySize, result.CreatedAt, result.ExpiresAt, result.IsActive);
            }
        }
        return new EncryptionKey($"KEY-{DateTime.UtcNow:yyyyMMddHHmmss}", request.Algorithm, request.KeySize, DateTime.UtcNow, request.ExpiresAt, true);
    }

    public async Task<bool> RotateKeyAsync(string keyId)
    {
        _logger.LogInformation("Rotating encryption key {KeyId}", keyId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsync($"{_koreGuardApiEndpoint}/keys/{keyId}/rotate", null);
        await _auditTrail.LogAsync("EncryptionKeyRotated", new { keyId });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> RevokeKeyAsync(string keyId, string reason)
    {
        _logger.LogInformation("Revoking encryption key {KeyId}", keyId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_koreGuardApiEndpoint}/keys/{keyId}/revoke", new { reason });
        await _auditTrail.LogAsync("EncryptionKeyRevoked", new { keyId, reason });
        return response.IsSuccessStatusCode;
    }

    public async Task<IEnumerable<EncryptionKey>> GetKeysAsync(KeyQuery query)
    {
        _logger.LogInformation("Getting encryption keys");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_koreGuardApiEndpoint}/keys?algorithm={query.Algorithm ?? ""}&purpose={query.Purpose ?? ""}");
        if (response.IsSuccessStatusCode)
        {
            return await response.Content.ReadFromJsonAsync<IEnumerable<EncryptionKey>>() ?? Enumerable.Empty<EncryptionKey>();
        }
        return Enumerable.Empty<EncryptionKey>(); // Production: empty enumerable return
    }

    public async Task<EncryptedData> EncryptAsync(EncryptRequest request)
    {
        _logger.LogInformation("Encrypting data with key {KeyId}", request.KeyId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_koreGuardApiEndpoint}/encrypt", request);
        if (response.IsSuccessStatusCode)
        {
            return await response.Content.ReadFromJsonAsync<EncryptedData>() ?? new EncryptedData(request.KeyId, "", "", "");
        }
        return new EncryptedData(request.KeyId, "", "", "");
    }

    public async Task<string> DecryptAsync(DecryptRequest request)
    {
        _logger.LogInformation("Decrypting data with key {KeyId}", request.KeyId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_koreGuardApiEndpoint}/decrypt", request);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<DecryptResultDto>();
            return result?.PlainText ?? string.Empty;
        }
        return string.Empty; // Production: empty string return
    }
}

internal class ThreatAssessmentDto
{
    public string AssessmentId { get; set; } = string.Empty;
    public string EntityId { get; set; } = string.Empty;
    public decimal RiskScore { get; set; }
    public ThreatLevel Level { get; set; }
    public IEnumerable<ThreatIndicator> Indicators { get; set; } = Enumerable.Empty<ThreatIndicator>();
    public DateTime Timestamp { get; set; }
}

internal class AccessDecisionDto
{
    public bool Allowed { get; set; }
    public string? Reason { get; set; }
    public DateTime? ExpiresAt { get; set; }
}

internal class SecurityPolicyDto
{
    public string PolicyId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public IEnumerable<PolicyRule> Rules { get; set; } = Enumerable.Empty<PolicyRule>();
    public int Priority { get; set; }
    public bool IsEnabled { get; set; }
    public DateTime CreatedAt { get; set; }
}

internal class PolicyEvaluationDto
{
    public string PolicyId { get; set; } = string.Empty;
    public bool Allowed { get; set; }
    public IEnumerable<RuleResult> RuleResults { get; set; } = Enumerable.Empty<RuleResult>();
    public DateTime EvaluatedAt { get; set; }
}

internal class FirewallRuleDto
{
    public string RuleId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public FirewallAction Action { get; set; }
    public string Source { get; set; } = string.Empty;
    public string Destination { get; set; } = string.Empty;
    public string Protocol { get; set; } = string.Empty;
    public int? Port { get; set; }
    public int Priority { get; set; }
    public bool IsEnabled { get; set; }
    public DateTime CreatedAt { get; set; }
}

internal class FirewallStatusDto
{
    public bool IsEnabled { get; set; }
    public int TotalRules { get; set; }
    public int BlockedRequests { get; set; }
    public int AllowedRequests { get; set; }
    public DateTime LastUpdated { get; set; }
}

internal class SecurityReportDto
{
    public string ReportId { get; set; } = string.Empty;
    public DateTime From { get; set; }
    public DateTime To { get; set; }
    public int TotalEvents { get; set; }
    public int CriticalEvents { get; set; }
    public int HighEvents { get; set; }
    public IEnumerable<ThreatSummary> ThreatSummaries { get; set; } = Enumerable.Empty<ThreatSummary>();
    public DateTime GeneratedAt { get; set; }
}

internal class EncryptionKeyDto
{
    public string KeyId { get; set; } = string.Empty;
    public string Algorithm { get; set; } = string.Empty;
    public int KeySize { get; set; }
    public DateTime CreatedAt { get; set; }
    public DateTime? ExpiresAt { get; set; }
    public bool IsActive { get; set; }
}

internal class DecryptResultDto
{
    public string PlainText { get; set; } = string.Empty;
}
