using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public class NationOnboardingTelemetryService : INationOnboardingTelemetryService
    {
        private readonly ILogger<NationOnboardingTelemetryService> _logger;
        private static readonly ConcurrentDictionary<string, int> MetricsCounters = new();
        private static readonly ConcurrentBag<TelemetryEvent> RecentEvents = new();

        public NationOnboardingTelemetryService(ILogger<NationOnboardingTelemetryService> logger)
        {
            _logger = logger;
        }

        public void RecordSubmission(string applicationId, string entityType, string jurisdiction)
        {
            IncrementCounter($"submissions.{entityType}");
            IncrementCounter($"submissions.jurisdiction.{jurisdiction}");
            RecentEvents.Add(new TelemetryEvent
            {
                EventType = "submission",
                ApplicationId = applicationId,
                EntityType = entityType,
                Detail = $"New {entityType} application from {jurisdiction}",
                OccurredAt = DateTime.UtcNow
            });
            _logger.LogInformation("Nation onboarding submission: {ApplicationId} ({EntityType}) from {Jurisdiction}",
                applicationId, entityType, jurisdiction);
        }

        public void RecordValidationResult(string applicationId, string result, int riskScore)
        {
            IncrementCounter($"validations.{result}");
            if (riskScore >= 70) IncrementCounter("validations.high_risk");
            RecentEvents.Add(new TelemetryEvent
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
            RecentEvents.Add(new TelemetryEvent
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
            RecentEvents.Add(new TelemetryEvent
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
            RecentEvents.Add(new TelemetryEvent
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
            RecentEvents.Add(new TelemetryEvent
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
            RecentEvents.Add(new TelemetryEvent
            {
                EventType = "security",
                ApplicationId = tenantId,
                Detail = $"Security event [{severity}]: {eventType}",
                OccurredAt = DateTime.UtcNow
            });
            if (severity == "critical" || severity == "high")
            {
                _logger.LogWarning("Security event [{Severity}] for tenant {TenantId}: {EventType}",
                    severity, tenantId, eventType);
            }
        }

        public void RecordComplianceCheck(string tenantId, string policyPack, string result)
        {
            IncrementCounter($"compliance.{policyPack}.{result}");
            RecentEvents.Add(new TelemetryEvent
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
            foreach (var kvp in MetricsCounters)
            {
                metrics[kvp.Key] = kvp.Value;
            }
            metrics["recent_events_count"] = RecentEvents.Count;
            return Task.FromResult<object>(metrics);
        }

        private static void IncrementCounter(string key)
        {
            MetricsCounters.AddOrUpdate(key, 1, (_, v) => v + 1);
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
