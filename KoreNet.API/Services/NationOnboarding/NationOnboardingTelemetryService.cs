using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public class NationOnboardingTelemetryService : INationOnboardingTelemetryService
    {
        private readonly ILogger<NationOnboardingTelemetryService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ConcurrentDictionary<string, int> _metricsCounters = new();
        private readonly ConcurrentBag<TelemetryEvent> _recentEvents = new();
        private const int MaxRecentEvents = 500;

        public NationOnboardingTelemetryService(ILogger<NationOnboardingTelemetryService> logger, IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public void RecordSubmission(string applicationId, string entityType, string jurisdiction)
        {
            IncrementCounter($"submissions.{entityType}");
            IncrementCounter($"submissions.jurisdiction.{jurisdiction}");
            _recentEvents.Add(new TelemetryEvent
            {
                EventType = "submission",
                ApplicationId = applicationId,
                EntityType = entityType,
                Detail = $"New {entityType} application from {jurisdiction}",
                OccurredAt = DateTime.UtcNow
            });
            _ = _auditTrail.LogAsync("NationOnboarding:Submission", new { applicationId, entityType, jurisdiction });
            _logger.LogInformation("Nation onboarding submission: {ApplicationId} ({EntityType}) from {Jurisdiction}",
                applicationId, entityType, jurisdiction);
        }

        public void RecordValidationResult(string applicationId, string result, int riskScore)
        {
            IncrementCounter($"validations.{result}");
            if (riskScore >= 70) IncrementCounter("validations.high_risk");
            _recentEvents.Add(new TelemetryEvent
            {
                EventType = "validation",
                ApplicationId = applicationId,
                Detail = $"Validation result: {result}, risk score: {riskScore}",
                OccurredAt = DateTime.UtcNow
            });
            _logger.LogInformation("Validation result for {ApplicationId}: {Result}, risk: {RiskScore}",
                applicationId, result, riskScore);
        }

        public void RecordUpload(string applicationId, string contentType, long fileSize)
        {
            IncrementCounter("uploads.total");
            _recentEvents.Add(new TelemetryEvent
            {
                EventType = "upload",
                ApplicationId = applicationId,
                Detail = $"Document uploaded: {contentType}, {fileSize} bytes",
                OccurredAt = DateTime.UtcNow
            });
        }

        public void RecordStateTransition(string applicationId, string fromState, string toState)
        {
            IncrementCounter($"transitions.{fromState}_to_{toState}");
            _recentEvents.Add(new TelemetryEvent
            {
                EventType = "state_transition",
                ApplicationId = applicationId,
                Detail = $"State transition: {fromState} -> {toState}",
                OccurredAt = DateTime.UtcNow
            });
            _logger.LogInformation("State transition for {ApplicationId}: {FromState} -> {ToState}",
                applicationId, fromState, toState);
        }

        public void RecordReview(string applicationId, string reviewerId, string action)
        {
            IncrementCounter($"reviews.{action}");
            _recentEvents.Add(new TelemetryEvent
            {
                EventType = "review",
                ApplicationId = applicationId,
                Detail = $"Review by {reviewerId}: {action}",
                OccurredAt = DateTime.UtcNow
            });
        }

        public void RecordProvisioningEvent(string tenantId, string eventType)
        {
            IncrementCounter($"provisioning.{eventType}");
            _recentEvents.Add(new TelemetryEvent
            {
                EventType = "provisioning",
                ApplicationId = tenantId,
                Detail = $"Provisioning event: {eventType}",
                OccurredAt = DateTime.UtcNow
            });
        }

        public void RecordSecurityEvent(string tenantId, string eventType, string severity)
        {
            IncrementCounter($"security.{severity}.{eventType}");
            _recentEvents.Add(new TelemetryEvent
            {
                EventType = "security",
                ApplicationId = tenantId,
                Detail = $"Security event [{severity}]: {eventType}",
                OccurredAt = DateTime.UtcNow
            });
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
            _recentEvents.Add(new TelemetryEvent
            {
                EventType = "compliance",
                ApplicationId = tenantId,
                Detail = $"Compliance check [{policyPack}]: {result}",
                OccurredAt = DateTime.UtcNow
            });
        }

        public Task<object> GetMetricsAsync()
        {
            var metrics = new Dictionary<string, object>();
            foreach (var kvp in _metricsCounters)
            {
                metrics[kvp.Key] = kvp.Value;
            }
            metrics["recent_events_count"] = _recentEvents.Count;
            return Task.FromResult<object>(metrics);
        }

        private void IncrementCounter(string key)
        {
            _metricsCounters.AddOrUpdate(key, 1, (_, v) => v + 1);
        }

        private class TelemetryEvent
        {
            public string EventType { get; set; } = string.Empty;
            public string ApplicationId { get; set; } = string.Empty;
            public string EntityType { get; set; } = string.Empty;
            public string Detail { get; set; } = string.Empty;
            public DateTime OccurredAt { get; set; }
        }
    }
}
