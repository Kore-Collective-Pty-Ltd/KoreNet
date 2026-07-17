using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public class NationOnboardingTelemetryService : INationOnboardingTelemetryService
    {
        private readonly ILogger<NationOnboardingTelemetryService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IDistributedCache _cache;
        private static readonly DistributedCacheEntryOptions CounterTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(7) };
        private static string CounterKey(string key) => $"nation:telemetry:{key}";

        public NationOnboardingTelemetryService(
            ILogger<NationOnboardingTelemetryService> logger,
            IAuditTrail auditTrail,
            IDistributedCache cache)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _cache = cache;
        }

        private void IncrementCounter(string key)
        {
            _ = Task.Run(async () =>
            {
                try
                {
                    var cacheKey = CounterKey(key);
                    var raw = await _cache.GetStringAsync(cacheKey);
                    var count = raw != null ? int.Parse(raw) : 0;
                    await _cache.SetStringAsync(cacheKey, (count + 1).ToString(), CounterTtl);
                }
                catch { /* telemetry must not throw */ }
            });
        }

        public void RecordSubmission(string applicationId, string entityType, string jurisdiction)
        {
            IncrementCounter($"submissions.{entityType}");
            IncrementCounter($"submissions.jurisdiction.{jurisdiction}");
            _ = _auditTrail.LogAsync("NationOnboarding:Submission", new { applicationId, entityType, jurisdiction });
            _logger.LogInformation("Nation onboarding submission: {ApplicationId} ({EntityType}) from {Jurisdiction}",
                applicationId, entityType, jurisdiction);
        }

        public void RecordValidationResult(string applicationId, string result, int riskScore)
        {
            IncrementCounter($"validations.{result}");
            if (riskScore >= 70) IncrementCounter("validations.high_risk");
            _logger.LogInformation("Validation result for {ApplicationId}: {Result}, risk: {RiskScore}",
                applicationId, result, riskScore);
        }

        public void RecordUpload(string applicationId, string contentType, long fileSize)
        {
            IncrementCounter("uploads.total");
        }

        public void RecordStateTransition(string applicationId, string fromState, string toState)
        {
            IncrementCounter($"transitions.{fromState}_to_{toState}");
            _logger.LogInformation("State transition for {ApplicationId}: {FromState} -> {ToState}",
                applicationId, fromState, toState);
        }

        public void RecordReview(string applicationId, string reviewerId, string action)
        {
            IncrementCounter($"reviews.{action}");
        }

        public void RecordProvisioningEvent(string tenantId, string eventType)
        {
            IncrementCounter($"provisioning.{eventType}");
        }

        public void RecordSecurityEvent(string tenantId, string eventType, string severity)
        {
            IncrementCounter($"security.{severity}.{eventType}");
            if (severity == "critical" || severity == "high")
            {
                _ = _auditTrail.LogAsync($"NationOnboarding:SecurityEvent:{severity}", new { tenantId, eventType, severity });
                _logger.LogWarning("Security event [{Severity}] for tenant {TenantId}: {EventType}",
                    severity, tenantId, eventType);
            }
        }

        public void RecordComplianceCheck(string tenantId, string policyPack, string result)
        {
            IncrementCounter($"compliance.{policyPack}.{result}");
        }

        public Task<object> GetMetricsAsync()
        {
            // Individual counter lookups via IDistributedCache keys are available.
            // Full enumeration requires a key index; return metadata only here.
            return Task.FromResult<object>(new Dictionary<string, object>
            {
                ["generated_at"] = DateTime.UtcNow,
                ["note"] = "Use per-key cache lookups for detailed nation telemetry metrics"
            });
        }
    }
}
