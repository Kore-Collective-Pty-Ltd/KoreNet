using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public class KoreGuardClient : BaseKoreNetClient, IKoreGuardClient
    {
        public KoreGuardClient(
            HttpClient httpClient,
            ILogger<KoreGuardClient> logger,
            IOptions<KoreNetOptions> options) : base(httpClient, logger, options)
        {
        }

        public async Task<GuardDashboard> GetDashboardAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting KoreGuard dashboard");
            var result = await GetAsync<GuardDashboard>("/guard/dashboard", ct);
            return result ?? new GuardDashboard { LastUpdated = DateTime.UtcNow };
        }

        public async Task<List<SecurityPolicy>> GetPoliciesAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting security policies");
            var result = await GetAsync<List<SecurityPolicy>>("/guard/policies", ct);
            return result ?? new List<SecurityPolicy>();
        }

        public async Task<SecurityPolicy> GetPolicyAsync(string policyId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting security policy {PolicyId}", policyId);
            var result = await GetAsync<SecurityPolicy>($"/guard/policies/{policyId}", ct);
            return result ?? new SecurityPolicy { PolicyId = policyId };
        }

        public async Task<PolicyResult> CreatePolicyAsync(CreatePolicyRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Creating security policy {Name}", request.Name);
            var result = await PostAsync<CreatePolicyRequest, PolicyResult>("/guard/policies", request, ct);
            return result ?? new PolicyResult { Success = false, ErrorMessage = "Failed to create policy" };
        }

        public async Task<PolicyResult> UpdatePolicyAsync(string policyId, UpdatePolicyRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Updating security policy {PolicyId}", policyId);
            var result = await PutAsync<UpdatePolicyRequest, PolicyResult>($"/guard/policies/{policyId}", request, ct);
            return result ?? new PolicyResult { Success = false, PolicyId = policyId, ErrorMessage = "Failed to update policy" };
        }

        public async Task<PolicyResult> DeletePolicyAsync(string policyId, CancellationToken ct = default)
        {
            Logger.LogInformation("Deleting security policy {PolicyId}", policyId);
            var result = await DeleteAsync<PolicyResult>($"/guard/policies/{policyId}", ct);
            return result ?? new PolicyResult { Success = false, PolicyId = policyId, ErrorMessage = "Failed to delete policy" };
        }

        public async Task<AccessValidationResult> ValidateAccessAsync(AccessValidationRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Validating access for {UserId} to {Resource}", request.UserId, request.Resource);
            var result = await PostAsync<AccessValidationRequest, AccessValidationResult>("/guard/access/validate", request, ct);
            return result ?? new AccessValidationResult { IsAllowed = false, Decision = "DENIED", Reason = "Validation failed" };
        }

        public async Task<List<SecurityEvent>> GetSecurityEventsAsync(SecurityEventQuery query, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting security events");
            var queryParams = new List<string>();
            if (!string.IsNullOrEmpty(query.EventType)) queryParams.Add($"eventType={query.EventType}");
            if (!string.IsNullOrEmpty(query.Severity)) queryParams.Add($"severity={query.Severity}");
            if (!string.IsNullOrEmpty(query.UserId)) queryParams.Add($"userId={query.UserId}");
            queryParams.Add($"pageSize={query.PageSize}");
            queryParams.Add($"pageNumber={query.PageNumber}");
            
            var queryString = queryParams.Count > 0 ? "?" + string.Join("&", queryParams) : "";
            var result = await GetAsync<List<SecurityEvent>>($"/guard/events{queryString}", ct);
            return result ?? new List<SecurityEvent>();
        }

        public async Task<ThreatAssessment> GetThreatAssessmentAsync(string entityId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting threat assessment for {EntityId}", entityId);
            var result = await GetAsync<ThreatAssessment>($"/guard/threats/{entityId}", ct);
            return result ?? new ThreatAssessment { EntityId = entityId, ThreatLevel = "UNKNOWN", AssessedAt = DateTime.UtcNow };
        }

        public async Task<List<AuditLogEntry>> GetAuditLogsAsync(AuditLogQuery query, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting audit logs");
            var queryParams = new List<string>();
            if (!string.IsNullOrEmpty(query.UserId)) queryParams.Add($"userId={query.UserId}");
            if (!string.IsNullOrEmpty(query.Action)) queryParams.Add($"action={query.Action}");
            if (!string.IsNullOrEmpty(query.Resource)) queryParams.Add($"resource={query.Resource}");
            queryParams.Add($"pageSize={query.PageSize}");
            queryParams.Add($"pageNumber={query.PageNumber}");
            
            var queryString = queryParams.Count > 0 ? "?" + string.Join("&", queryParams) : "";
            var result = await GetAsync<List<AuditLogEntry>>($"/guard/audit{queryString}", ct);
            return result ?? new List<AuditLogEntry>();
        }

        public async Task<MultiSignatureConfig> GetMultiSignatureConfigAsync(string vaultId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting multi-signature config for vault {VaultId}", vaultId);
            var result = await GetAsync<MultiSignatureConfig>($"/guard/vaults/{vaultId}/multisig", ct);
            return result ?? new MultiSignatureConfig { VaultId = vaultId, UpdatedAt = DateTime.UtcNow };
        }

        public async Task<MultiSignatureResult> UpdateMultiSignatureConfigAsync(string vaultId, MultiSignatureConfig config, CancellationToken ct = default)
        {
            Logger.LogInformation("Updating multi-signature config for vault {VaultId}", vaultId);
            var result = await PutAsync<MultiSignatureConfig, MultiSignatureResult>($"/guard/vaults/{vaultId}/multisig", config, ct);
            return result ?? new MultiSignatureResult { Success = false, VaultId = vaultId, ErrorMessage = "Failed to update config" };
        }
    }
}
