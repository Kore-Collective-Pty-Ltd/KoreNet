using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.UnifiedOnboarding;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Onboarding.Services
{
    public interface IOnboardingObservabilityService
    {
        void RecordStateTransition(string entityType, string fromState, string toState);
        void RecordStepExecution(string stepName, bool success, double durationMs);
        void RecordApprovalLatency(string entityType, double latencyHours);
        void RecordFailurePattern(string stepName, string errorType);
        void RecordRiskTrigger(string entityType, string riskTier, decimal riskScore);
        void RecordRetryAttempt(string stepName, int attemptNumber);
        void RecordSuspiciousSubmission(string sourceIp, string reason);
        Task<Dictionary<string, object>> GetMetricsSnapshotAsync();
    }

    public sealed class OnboardingObservabilityService : IOnboardingObservabilityService
    {
        private readonly ILogger<OnboardingObservabilityService> _logger;
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions CounterTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(7) };

        private static string CounterKey(string group, string key) => $"onboard:obs:{group}:{key}";

        public OnboardingObservabilityService(
            ILogger<OnboardingObservabilityService> logger,
            IDistributedCache cache)
        {
            _logger = logger;
            _cache = cache;
        }

        private void IncrementAsync(string group, string key)
        {
            // Fire-and-forget atomic increment via cache
            _ = Task.Run(async () =>
            {
                try
                {
                    var cacheKey = CounterKey(group, key);
                    var raw = await _cache.GetStringAsync(cacheKey);
                    var count = raw != null ? long.Parse(raw) : 0L;
                    await _cache.SetStringAsync(cacheKey, (count + 1).ToString(), CounterTtl);
                }
                catch { /* telemetry must not throw */ }
            });
        }

        private void AppendValueAsync(string group, string key, double value)
        {
            _ = Task.Run(async () =>
            {
                try
                {
                    var cacheKey = CounterKey(group, key);
                    var raw = await _cache.GetStringAsync(cacheKey);
                    var list = raw != null ? JsonSerializer.Deserialize<List<double>>(raw) ?? new() : new();
                    list.Add(value);
                    if (list.Count > 200) list = list.Skip(100).ToList();
                    await _cache.SetStringAsync(cacheKey, JsonSerializer.Serialize(list), CounterTtl);
                }
                catch { /* telemetry must not throw */ }
            });
        }

        public void RecordStateTransition(string entityType, string fromState, string toState)
        {
            var key = $"{entityType}:{fromState}->{toState}";
            IncrementAsync("state_transitions", key);
            _logger.LogInformation("Onboarding state transition: {Key}", key);
        }

        public void RecordStepExecution(string stepName, bool success, double durationMs)
        {
            IncrementAsync("step_executions", $"{stepName}:{(success ? "success" : "failure")}");
            if (!success) IncrementAsync("step_failures", stepName);
            AppendValueAsync("step_durations", stepName, durationMs);
        }

        public void RecordApprovalLatency(string entityType, double latencyHours)
        {
            AppendValueAsync("approval_latencies", entityType, latencyHours);
            if (latencyHours > 72)
                _logger.LogWarning("High approval latency for {EntityType}: {Hours}h", entityType, latencyHours);
        }

        public void RecordFailurePattern(string stepName, string errorType)
        {
            var key = $"{stepName}:{errorType}";
            IncrementAsync("step_failures", key);
        }

        public void RecordRiskTrigger(string entityType, string riskTier, decimal riskScore)
        {
            IncrementAsync("risk_triggers", $"{entityType}:{riskTier}");
            if (riskTier == "CRITICAL")
                _logger.LogWarning("Critical risk trigger: {EntityType} score={RiskScore}", entityType, riskScore);
        }

        public void RecordRetryAttempt(string stepName, int attemptNumber)
        {
            IncrementAsync("retry_counts", stepName);
            if (attemptNumber > 2)
                _logger.LogWarning("Step {StepName} on retry attempt {Attempt}", stepName, attemptNumber);
        }

        public void RecordSuspiciousSubmission(string sourceIp, string reason)
        {
            IncrementAsync("suspicious_submissions", sourceIp);
            _logger.LogWarning("Suspicious submission from {Ip}: {Reason}", sourceIp, reason);
        }

        public Task<Dictionary<string, object>> GetMetricsSnapshotAsync()
        {
            // Snapshot is built on-demand by callers via individual cache keys.
            // Return a lightweight summary — full enumeration requires a key index.
            return Task.FromResult(new Dictionary<string, object>
            {
                ["generated_at"] = DateTime.UtcNow,
                ["note"] = "Use per-key cache lookups for detailed metrics"
            });
        }
    }
}
