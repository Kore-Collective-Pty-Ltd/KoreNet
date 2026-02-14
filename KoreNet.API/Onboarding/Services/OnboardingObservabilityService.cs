using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics.Metrics;
using System.Linq;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.UnifiedOnboarding;
using Microsoft.EntityFrameworkCore;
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
        private readonly ConcurrentDictionary<string, long> _stateTransitionCounts = new();
        private readonly ConcurrentDictionary<string, long> _stepExecutionCounts = new();
        private readonly ConcurrentDictionary<string, long> _stepFailureCounts = new();
        private readonly ConcurrentDictionary<string, long> _retryCounts = new();
        private readonly ConcurrentDictionary<string, long> _riskTriggerCounts = new();
        private readonly ConcurrentDictionary<string, long> _suspiciousSubmissions = new();
        private readonly ConcurrentDictionary<string, List<double>> _approvalLatencies = new();
        private readonly ConcurrentDictionary<string, List<double>> _stepDurations = new();

        public OnboardingObservabilityService(ILogger<OnboardingObservabilityService> logger)
        {
            _logger = logger;
        }

        public void RecordStateTransition(string entityType, string fromState, string toState)
        {
            var key = $"{entityType}:{fromState}->{toState}";
            _stateTransitionCounts.AddOrUpdate(key, 1, (_, c) => c + 1);
            _logger.LogInformation("Onboarding state transition: {Key}", key);
        }

        public void RecordStepExecution(string stepName, bool success, double durationMs)
        {
            var key = $"{stepName}:{(success ? "success" : "failure")}";
            _stepExecutionCounts.AddOrUpdate(key, 1, (_, c) => c + 1);

            if (!success)
                _stepFailureCounts.AddOrUpdate(stepName, 1, (_, c) => c + 1);

            _stepDurations.AddOrUpdate(stepName,
                new List<double> { durationMs },
                (_, list) => { list.Add(durationMs); return list; });
        }

        public void RecordApprovalLatency(string entityType, double latencyHours)
        {
            _approvalLatencies.AddOrUpdate(entityType,
                new List<double> { latencyHours },
                (_, list) => { list.Add(latencyHours); return list; });

            if (latencyHours > 72)
                _logger.LogWarning("High approval latency for {EntityType}: {Hours}h", entityType, latencyHours);
        }

        public void RecordFailurePattern(string stepName, string errorType)
        {
            var key = $"{stepName}:{errorType}";
            _stepFailureCounts.AddOrUpdate(key, 1, (_, c) => c + 1);

            var count = _stepFailureCounts.GetValueOrDefault(key, 0);
            if (count > 5)
                _logger.LogWarning("Repeated failures detected: {StepName} - {ErrorType} ({Count} times)",
                    stepName, errorType, count);
        }

        public void RecordRiskTrigger(string entityType, string riskTier, decimal riskScore)
        {
            var key = $"{entityType}:{riskTier}";
            _riskTriggerCounts.AddOrUpdate(key, 1, (_, c) => c + 1);

            if (riskTier == "CRITICAL")
                _logger.LogWarning("Critical risk trigger: {EntityType} score={RiskScore}", entityType, riskScore);
        }

        public void RecordRetryAttempt(string stepName, int attemptNumber)
        {
            _retryCounts.AddOrUpdate(stepName, 1, (_, c) => c + 1);

            if (attemptNumber > 2)
                _logger.LogWarning("Step {StepName} on retry attempt {Attempt}", stepName, attemptNumber);
        }

        public void RecordSuspiciousSubmission(string sourceIp, string reason)
        {
            _suspiciousSubmissions.AddOrUpdate(sourceIp, 1, (_, c) => c + 1);
            _logger.LogWarning("Suspicious submission from {Ip}: {Reason}", sourceIp, reason);

            var count = _suspiciousSubmissions.GetValueOrDefault(sourceIp, 0);
            if (count > 10)
                _logger.LogError("Potential abuse from {Ip}: {Count} suspicious submissions", sourceIp, count);
        }

        public Task<Dictionary<string, object>> GetMetricsSnapshotAsync()
        {
            var snapshot = new Dictionary<string, object>
            {
                ["state_transitions"] = _stateTransitionCounts.ToDictionary(kv => kv.Key, kv => kv.Value),
                ["step_executions"] = _stepExecutionCounts.ToDictionary(kv => kv.Key, kv => kv.Value),
                ["step_failures"] = _stepFailureCounts.ToDictionary(kv => kv.Key, kv => kv.Value),
                ["retry_counts"] = _retryCounts.ToDictionary(kv => kv.Key, kv => kv.Value),
                ["risk_triggers"] = _riskTriggerCounts.ToDictionary(kv => kv.Key, kv => kv.Value),
                ["suspicious_submissions"] = _suspiciousSubmissions.ToDictionary(kv => kv.Key, kv => kv.Value),
                ["approval_latency_averages"] = _approvalLatencies.ToDictionary(
                    kv => kv.Key,
                    kv => kv.Value.Count > 0 ? kv.Value.Average() : 0),
                ["step_duration_averages"] = _stepDurations.ToDictionary(
                    kv => kv.Key,
                    kv => kv.Value.Count > 0 ? kv.Value.Average() : 0),
                ["generated_at"] = DateTime.UtcNow
            };

            return Task.FromResult(snapshot);
        }
    }
}
