using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using System.Security.Cryptography;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Reflexive Layer (Layer 5) - Self-Modeling - Version 1.0.0
    /// Enables KoreNet to model and adapt itself without human tuning.
    /// 
    /// Core Capabilities:
    /// 1. System telemetry layer - observe rule firings, escalation clusters, failure modes
    /// 2. Internal model - identify bottlenecks, detect recurring behavior, classify failures
    /// 3. Adaptive control - tune SLAs, escalation thresholds, routing strategies
    /// 
    /// The system improves itself without human tuning.
    /// </summary>
    public interface IReflexiveLayerService
    {
        /// <summary>
        /// Observe and record a rule firing event.
        /// </summary>
        Task<TelemetryResult> ObserveRuleFiringAsync(RuleFiringEvent ruleEvent, CancellationToken ct = default);

        /// <summary>
        /// Observe and record an escalation event.
        /// </summary>
        Task<TelemetryResult> ObserveEscalationAsync(EscalationEvent escalationEvent, CancellationToken ct = default);

        /// <summary>
        /// Observe and record a failure event.
        /// </summary>
        Task<TelemetryResult> ObserveFailureAsync(FailureEvent failureEvent, CancellationToken ct = default);

        /// <summary>
        /// Build internal model of system behavior.
        /// </summary>
        Task<InternalModelResult> BuildInternalModelAsync(CancellationToken ct = default);

        /// <summary>
        /// Identify structural bottlenecks in the system.
        /// </summary>
        Task<BottleneckAnalysisResult> IdentifyBottlenecksAsync(CancellationToken ct = default);

        /// <summary>
        /// Detect recurring counterparty behavior patterns.
        /// </summary>
        Task<BehaviorPatternResult> DetectRecurringBehaviorAsync(CancellationToken ct = default);

        /// <summary>
        /// Classify failures as systemic vs accidental.
        /// </summary>
        Task<FailureClassificationResult> ClassifyFailuresAsync(CancellationToken ct = default);

        /// <summary>
        /// Apply adaptive control adjustments.
        /// </summary>
        Task<AdaptiveControlResult> ApplyAdaptiveControlAsync(AdaptiveControlRequest request, CancellationToken ct = default);

        /// <summary>
        /// Get current system self-model.
        /// </summary>
        Task<SystemSelfModelResult> GetSystemSelfModelAsync(CancellationToken ct = default);

        /// <summary>
        /// Run full reflexive analysis cycle.
        /// </summary>
        Task<ReflexiveAnalysisCycleResult> RunReflexiveAnalysisCycleAsync(CancellationToken ct = default);
    }

    public class ReflexiveLayerService : IReflexiveLayerService
    {
        private readonly ILogger<ReflexiveLayerService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ITeleologicalLayerService _teleologicalService;

        // Telemetry storage
        private readonly ConcurrentQueue<RuleFiringRecord> _ruleFirings;
        private readonly ConcurrentQueue<EscalationRecord> _escalations;
        private readonly ConcurrentQueue<FailureRecord> _failures;

        // Internal model state
        private readonly ConcurrentDictionary<string, BottleneckInfo> _identifiedBottlenecks;
        private readonly ConcurrentDictionary<string, BehaviorPattern> _behaviorPatterns;
        private readonly ConcurrentDictionary<string, FailureClassification> _failureClassifications;

        // Adaptive control state
        private readonly ConcurrentDictionary<string, AdaptiveParameter> _adaptiveParameters;

        // Configuration
        private const int MAX_TELEMETRY_RECORDS = 10000;
        private const double SYSTEMIC_FAILURE_THRESHOLD = 0.15; // 15% failure rate indicates systemic issue
        private const int PATTERN_DETECTION_MIN_OCCURRENCES = 5;

        public ReflexiveLayerService(
            ILogger<ReflexiveLayerService> logger,
            IAuditTrail auditTrail,
            ITeleologicalLayerService teleologicalService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _teleologicalService = teleologicalService;

            _ruleFirings = new ConcurrentQueue<RuleFiringRecord>();
            _escalations = new ConcurrentQueue<EscalationRecord>();
            _failures = new ConcurrentQueue<FailureRecord>();

            _identifiedBottlenecks = new ConcurrentDictionary<string, BottleneckInfo>();
            _behaviorPatterns = new ConcurrentDictionary<string, BehaviorPattern>();
            _failureClassifications = new ConcurrentDictionary<string, FailureClassification>();

            _adaptiveParameters = new ConcurrentDictionary<string, AdaptiveParameter>();
            InitializeAdaptiveParameters();

            _logger.LogInformation("REFLEXIVE LAYER: Initialized - Self-Modeling active");
        }

        private void InitializeAdaptiveParameters()
        {
            // Initialize default adaptive parameters
            _adaptiveParameters["DEFAULT_SLA_SECONDS"] = new AdaptiveParameter
            {
                ParameterName = "DEFAULT_SLA_SECONDS",
                CurrentValue = 3600,
                MinValue = 60,
                MaxValue = 86400,
                AdaptationRate = 0.1,
                LastAdaptedAt = DateTime.UtcNow
            };

            _adaptiveParameters["ESCALATION_THRESHOLD_SECONDS"] = new AdaptiveParameter
            {
                ParameterName = "ESCALATION_THRESHOLD_SECONDS",
                CurrentValue = 1800,
                MinValue = 300,
                MaxValue = 7200,
                AdaptationRate = 0.15,
                LastAdaptedAt = DateTime.UtcNow
            };

            _adaptiveParameters["RETRY_LIMIT"] = new AdaptiveParameter
            {
                ParameterName = "RETRY_LIMIT",
                CurrentValue = 3,
                MinValue = 1,
                MaxValue = 10,
                AdaptationRate = 0.05,
                LastAdaptedAt = DateTime.UtcNow
            };

            _adaptiveParameters["ROUTE_DIVERSITY_FACTOR"] = new AdaptiveParameter
            {
                ParameterName = "ROUTE_DIVERSITY_FACTOR",
                CurrentValue = 0.3,
                MinValue = 0.1,
                MaxValue = 0.9,
                AdaptationRate = 0.1,
                LastAdaptedAt = DateTime.UtcNow
            };
        }

        public async Task<TelemetryResult> ObserveRuleFiringAsync(
            RuleFiringEvent ruleEvent,
            CancellationToken ct = default)
        {
            var result = new TelemetryResult
            {
                TelemetryId = $"REFL-RULE-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                RecordedAt = DateTime.UtcNow,
                EventType = "RULE_FIRING"
            };

            try
            {
                var record = new RuleFiringRecord
                {
                    RuleId = ruleEvent.RuleId,
                    RuleName = ruleEvent.RuleName,
                    RuleCategory = ruleEvent.RuleCategory,
                    TriggerContext = ruleEvent.TriggerContext,
                    Outcome = ruleEvent.Outcome,
                    ExecutionTimeMs = ruleEvent.ExecutionTimeMs,
                    FiredAt = DateTime.UtcNow
                };

                _ruleFirings.Enqueue(record);
                TrimTelemetryQueue(_ruleFirings);

                result.Success = true;
                _logger.LogDebug("REFLEXIVE: Rule firing observed - {RuleId}: {Outcome}", ruleEvent.RuleId, ruleEvent.Outcome);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "REFLEXIVE: Failed to observe rule firing");
                result.Success = false;
                result.Errors.Add($"Observation failed: {ex.Message}");
                return result;
            }
        }

        public async Task<TelemetryResult> ObserveEscalationAsync(
            EscalationEvent escalationEvent,
            CancellationToken ct = default)
        {
            var result = new TelemetryResult
            {
                TelemetryId = $"REFL-ESC-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                RecordedAt = DateTime.UtcNow,
                EventType = "ESCALATION"
            };

            try
            {
                var record = new EscalationRecord
                {
                    EscalationId = escalationEvent.EscalationId,
                    KoreId = escalationEvent.KoreId,
                    EscalationType = escalationEvent.EscalationType,
                    Severity = escalationEvent.Severity,
                    TriggerReason = escalationEvent.TriggerReason,
                    Counterparty = escalationEvent.Counterparty,
                    Route = escalationEvent.Route,
                    EscalatedAt = DateTime.UtcNow
                };

                _escalations.Enqueue(record);
                TrimTelemetryQueue(_escalations);

                // Check for escalation clusters
                await DetectEscalationClusterAsync(record);

                result.Success = true;
                _logger.LogDebug("REFLEXIVE: Escalation observed - {EscalationId}: {Type}", 
                    escalationEvent.EscalationId, escalationEvent.EscalationType);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "REFLEXIVE: Failed to observe escalation");
                result.Success = false;
                result.Errors.Add($"Observation failed: {ex.Message}");
                return result;
            }
        }

        public async Task<TelemetryResult> ObserveFailureAsync(
            FailureEvent failureEvent,
            CancellationToken ct = default)
        {
            var result = new TelemetryResult
            {
                TelemetryId = $"REFL-FAIL-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                RecordedAt = DateTime.UtcNow,
                EventType = "FAILURE"
            };

            try
            {
                var record = new FailureRecord
                {
                    FailureId = failureEvent.FailureId,
                    KoreId = failureEvent.KoreId,
                    FailureType = failureEvent.FailureType,
                    FailureCategory = failureEvent.FailureCategory,
                    ErrorCode = failureEvent.ErrorCode,
                    ErrorMessage = failureEvent.ErrorMessage,
                    Component = failureEvent.Component,
                    Counterparty = failureEvent.Counterparty,
                    IsRecoverable = failureEvent.IsRecoverable,
                    FailedAt = DateTime.UtcNow
                };

                _failures.Enqueue(record);
                TrimTelemetryQueue(_failures);

                result.Success = true;
                _logger.LogDebug("REFLEXIVE: Failure observed - {FailureId}: {Type}", 
                    failureEvent.FailureId, failureEvent.FailureType);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "REFLEXIVE: Failed to observe failure");
                result.Success = false;
                result.Errors.Add($"Observation failed: {ex.Message}");
                return result;
            }
        }

        public async Task<InternalModelResult> BuildInternalModelAsync(CancellationToken ct = default)
        {
            var result = new InternalModelResult
            {
                ModelId = $"REFL-MODEL-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                BuiltAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("REFLEXIVE: Building internal system model");

                // Analyze rule firings
                var ruleFiringsList = _ruleFirings.ToList();
                result.RuleFiringAnalysis = new RuleFiringAnalysis
                {
                    TotalRuleFirings = ruleFiringsList.Count,
                    UniqueRules = ruleFiringsList.Select(r => r.RuleId).Distinct().Count(),
                    MostFrequentRules = ruleFiringsList
                        .GroupBy(r => r.RuleId)
                        .OrderByDescending(g => g.Count())
                        .Take(10)
                        .Select(g => new RuleFrequency { RuleId = g.Key, Count = g.Count() })
                        .ToList(),
                    AverageExecutionTimeMs = ruleFiringsList.Any() ? ruleFiringsList.Average(r => r.ExecutionTimeMs) : 0,
                    FailedRuleFirings = ruleFiringsList.Count(r => r.Outcome == "FAILED")
                };

                // Analyze escalations
                var escalationsList = _escalations.ToList();
                result.EscalationAnalysis = new EscalationAnalysis
                {
                    TotalEscalations = escalationsList.Count,
                    EscalationsByType = escalationsList
                        .GroupBy(e => e.EscalationType)
                        .ToDictionary(g => g.Key, g => g.Count()),
                    EscalationsBySeverity = escalationsList
                        .GroupBy(e => e.Severity)
                        .ToDictionary(g => g.Key, g => g.Count()),
                    TopEscalationCounterparties = escalationsList
                        .GroupBy(e => e.Counterparty)
                        .OrderByDescending(g => g.Count())
                        .Take(5)
                        .Select(g => new CounterpartyEscalations { Counterparty = g.Key, Count = g.Count() })
                        .ToList()
                };

                // Analyze failures
                var failuresList = _failures.ToList();
                result.FailureAnalysis = new FailureAnalysis
                {
                    TotalFailures = failuresList.Count,
                    FailuresByType = failuresList
                        .GroupBy(f => f.FailureType)
                        .ToDictionary(g => g.Key, g => g.Count()),
                    FailuresByComponent = failuresList
                        .GroupBy(f => f.Component)
                        .ToDictionary(g => g.Key, g => g.Count()),
                    RecoverableFailures = failuresList.Count(f => f.IsRecoverable),
                    NonRecoverableFailures = failuresList.Count(f => !f.IsRecoverable)
                };

                // Build system health indicators
                var totalEvents = ruleFiringsList.Count + escalationsList.Count + failuresList.Count;
                result.SystemHealthIndicators = new SystemHealthIndicators
                {
                    OverallHealthScore = CalculateOverallHealthScore(result),
                    RuleEfficiency = ruleFiringsList.Any() 
                        ? 1.0 - ((double)result.RuleFiringAnalysis.FailedRuleFirings / ruleFiringsList.Count) 
                        : 1.0,
                    EscalationRate = totalEvents > 0 ? (double)escalationsList.Count / totalEvents : 0,
                    FailureRate = totalEvents > 0 ? (double)failuresList.Count / totalEvents : 0,
                    SystemStability = CalculateSystemStability(result)
                };

                result.Success = true;
                _logger.LogInformation("REFLEXIVE: Internal model built - Health Score: {Score:F4}", 
                    result.SystemHealthIndicators.OverallHealthScore);

                await _auditTrail.LogAsync("InternalModelBuilt", result);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "REFLEXIVE: Failed to build internal model");
                result.Success = false;
                result.Errors.Add($"Model building failed: {ex.Message}");
                return result;
            }
        }

        public async Task<BottleneckAnalysisResult> IdentifyBottlenecksAsync(CancellationToken ct = default)
        {
            var result = new BottleneckAnalysisResult
            {
                AnalysisId = $"REFL-BOTTLE-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                AnalyzedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("REFLEXIVE: Identifying structural bottlenecks");

                var bottlenecks = new List<BottleneckInfo>();

                // Analyze rule execution bottlenecks
                var ruleFiringsList = _ruleFirings.ToList();
                var slowRules = ruleFiringsList
                    .GroupBy(r => r.RuleId)
                    .Where(g => g.Average(r => r.ExecutionTimeMs) > 1000) // Rules taking > 1 second
                    .Select(g => new BottleneckInfo
                    {
                        BottleneckId = $"RULE-{g.Key}",
                        BottleneckType = "SLOW_RULE_EXECUTION",
                        Component = g.Key,
                        Severity = g.Average(r => r.ExecutionTimeMs) > 5000 ? "HIGH" : "MEDIUM",
                        AverageLatencyMs = g.Average(r => r.ExecutionTimeMs),
                        OccurrenceCount = g.Count(),
                        RecommendedAction = "Optimize rule logic or add caching",
                        IdentifiedAt = DateTime.UtcNow
                    });
                bottlenecks.AddRange(slowRules);

                // Analyze escalation bottlenecks (high escalation rates for specific counterparties)
                var escalationsList = _escalations.ToList();
                var escalationBottlenecks = escalationsList
                    .GroupBy(e => e.Counterparty)
                    .Where(g => g.Count() >= PATTERN_DETECTION_MIN_OCCURRENCES)
                    .Select(g => new BottleneckInfo
                    {
                        BottleneckId = $"ESC-{g.Key}",
                        BottleneckType = "HIGH_ESCALATION_RATE",
                        Component = g.Key,
                        Severity = g.Count() > 20 ? "HIGH" : "MEDIUM",
                        OccurrenceCount = g.Count(),
                        RecommendedAction = "Review counterparty integration or adjust SLAs",
                        IdentifiedAt = DateTime.UtcNow
                    });
                bottlenecks.AddRange(escalationBottlenecks);

                // Analyze failure bottlenecks
                var failuresList = _failures.ToList();
                var failureBottlenecks = failuresList
                    .GroupBy(f => f.Component)
                    .Where(g => g.Count() >= PATTERN_DETECTION_MIN_OCCURRENCES)
                    .Select(g => new BottleneckInfo
                    {
                        BottleneckId = $"FAIL-{g.Key}",
                        BottleneckType = "COMPONENT_FAILURE_CLUSTER",
                        Component = g.Key,
                        Severity = g.Count() > 15 ? "HIGH" : "MEDIUM",
                        OccurrenceCount = g.Count(),
                        RecommendedAction = "Investigate component reliability and add redundancy",
                        IdentifiedAt = DateTime.UtcNow
                    });
                bottlenecks.AddRange(failureBottlenecks);

                // Update internal state
                foreach (var bottleneck in bottlenecks)
                {
                    _identifiedBottlenecks[bottleneck.BottleneckId] = bottleneck;
                }

                result.Bottlenecks = bottlenecks.OrderByDescending(b => b.Severity == "HIGH" ? 2 : b.Severity == "MEDIUM" ? 1 : 0)
                    .ThenByDescending(b => b.OccurrenceCount)
                    .ToList();
                result.TotalBottlenecks = bottlenecks.Count;
                result.HighSeverityCount = bottlenecks.Count(b => b.Severity == "HIGH");
                result.MediumSeverityCount = bottlenecks.Count(b => b.Severity == "MEDIUM");
                result.Success = true;

                _logger.LogInformation("REFLEXIVE: Identified {Count} bottlenecks ({High} high severity)", 
                    result.TotalBottlenecks, result.HighSeverityCount);

                await _auditTrail.LogAsync("BottleneckAnalysis", result);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "REFLEXIVE: Bottleneck identification failed");
                result.Success = false;
                result.Errors.Add($"Analysis failed: {ex.Message}");
                return result;
            }
        }

        public async Task<BehaviorPatternResult> DetectRecurringBehaviorAsync(CancellationToken ct = default)
        {
            var result = new BehaviorPatternResult
            {
                DetectionId = $"REFL-BEHAV-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                DetectedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("REFLEXIVE: Detecting recurring counterparty behavior patterns");

                var patterns = new List<BehaviorPattern>();

                // Analyze escalation patterns by counterparty
                var escalationsList = _escalations.ToList();
                var counterpartyEscalationPatterns = escalationsList
                    .GroupBy(e => e.Counterparty)
                    .Where(g => g.Count() >= PATTERN_DETECTION_MIN_OCCURRENCES)
                    .Select(g =>
                    {
                        var escalationTypes = g.GroupBy(e => e.EscalationType)
                            .OrderByDescending(t => t.Count())
                            .First();

                        return new BehaviorPattern
                        {
                            PatternId = $"CP-ESC-{g.Key}",
                            PatternType = "RECURRING_ESCALATION",
                            Counterparty = g.Key,
                            Description = $"Recurring {escalationTypes.Key} escalations",
                            OccurrenceCount = g.Count(),
                            FirstOccurrence = g.Min(e => e.EscalatedAt),
                            LastOccurrence = g.Max(e => e.EscalatedAt),
                            Frequency = CalculateFrequency(g.Min(e => e.EscalatedAt), g.Max(e => e.EscalatedAt), g.Count()),
                            IsSystemic = g.Count() > 10,
                            RecommendedAction = g.Count() > 10 
                                ? "Consider de-prioritizing this counterparty" 
                                : "Monitor closely for pattern continuation"
                        };
                    });
                patterns.AddRange(counterpartyEscalationPatterns);

                // Analyze failure patterns by counterparty
                var failuresList = _failures.ToList();
                var counterpartyFailurePatterns = failuresList
                    .GroupBy(f => f.Counterparty)
                    .Where(g => !string.IsNullOrEmpty(g.Key) && g.Count() >= PATTERN_DETECTION_MIN_OCCURRENCES)
                    .Select(g =>
                    {
                        var failureTypes = g.GroupBy(f => f.FailureType)
                            .OrderByDescending(t => t.Count())
                            .First();

                        return new BehaviorPattern
                        {
                            PatternId = $"CP-FAIL-{g.Key}",
                            PatternType = "RECURRING_FAILURE",
                            Counterparty = g.Key,
                            Description = $"Recurring {failureTypes.Key} failures",
                            OccurrenceCount = g.Count(),
                            FirstOccurrence = g.Min(f => f.FailedAt),
                            LastOccurrence = g.Max(f => f.FailedAt),
                            Frequency = CalculateFrequency(g.Min(f => f.FailedAt), g.Max(f => f.FailedAt), g.Count()),
                            IsSystemic = g.Count() > 10,
                            RecommendedAction = g.Count() > 10 
                                ? "Investigate root cause and consider alternative routes" 
                                : "Add enhanced monitoring"
                        };
                    });
                patterns.AddRange(counterpartyFailurePatterns);

                // Update internal state
                foreach (var pattern in patterns)
                {
                    _behaviorPatterns[pattern.PatternId] = pattern;
                }

                result.Patterns = patterns.OrderByDescending(p => p.IsSystemic)
                    .ThenByDescending(p => p.OccurrenceCount)
                    .ToList();
                result.TotalPatterns = patterns.Count;
                result.SystemicPatterns = patterns.Count(p => p.IsSystemic);
                result.Success = true;

                _logger.LogInformation("REFLEXIVE: Detected {Count} behavior patterns ({Systemic} systemic)", 
                    result.TotalPatterns, result.SystemicPatterns);

                await _auditTrail.LogAsync("BehaviorPatternDetection", result);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "REFLEXIVE: Behavior pattern detection failed");
                result.Success = false;
                result.Errors.Add($"Detection failed: {ex.Message}");
                return result;
            }
        }

        public async Task<FailureClassificationResult> ClassifyFailuresAsync(CancellationToken ct = default)
        {
            var result = new FailureClassificationResult
            {
                ClassificationId = $"REFL-CLASS-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                ClassifiedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("REFLEXIVE: Classifying failures as systemic vs accidental");

                var failuresList = _failures.ToList();
                var classifications = new List<FailureClassification>();

                // Group failures by type and analyze
                var failureGroups = failuresList.GroupBy(f => f.FailureType);

                foreach (var group in failureGroups)
                {
                    var totalFailures = group.Count();
                    var uniqueCounterparties = group.Select(f => f.Counterparty).Distinct().Count();
                    var uniqueComponents = group.Select(f => f.Component).Distinct().Count();
                    var recoverableRate = totalFailures > 0 ? (double)group.Count(f => f.IsRecoverable) / totalFailures : 0;

                    // Determine if systemic based on multiple criteria
                    var isSystemic = 
                        totalFailures >= 10 && // Significant number of failures
                        (uniqueCounterparties > 3 || uniqueComponents > 2) && // Affects multiple entities
                        recoverableRate < 0.5; // Low recovery rate

                    var classification = new FailureClassification
                    {
                        FailureType = group.Key,
                        Classification = isSystemic ? "SYSTEMIC" : "ACCIDENTAL",
                        TotalOccurrences = totalFailures,
                        AffectedCounterparties = uniqueCounterparties,
                        AffectedComponents = uniqueComponents,
                        RecoverableRate = recoverableRate,
                        Confidence = CalculateClassificationConfidence(totalFailures, uniqueCounterparties, uniqueComponents),
                        RootCauseHypothesis = isSystemic 
                            ? "Likely infrastructure or protocol issue affecting multiple parties"
                            : "Likely isolated incidents or transient errors",
                        RecommendedAction = isSystemic
                            ? "Investigate infrastructure, review protocol implementation, consider circuit breaker"
                            : "Monitor for pattern emergence, implement retry logic"
                    };

                    classifications.Add(classification);
                    _failureClassifications[group.Key] = classification;
                }

                result.Classifications = classifications.OrderByDescending(c => c.Classification == "SYSTEMIC")
                    .ThenByDescending(c => c.TotalOccurrences)
                    .ToList();
                result.TotalClassified = classifications.Count;
                result.SystemicFailures = classifications.Count(c => c.Classification == "SYSTEMIC");
                result.AccidentalFailures = classifications.Count(c => c.Classification == "ACCIDENTAL");
                result.Success = true;

                _logger.LogInformation("REFLEXIVE: Classified {Count} failure types ({Systemic} systemic, {Accidental} accidental)", 
                    result.TotalClassified, result.SystemicFailures, result.AccidentalFailures);

                await _auditTrail.LogAsync("FailureClassification", result);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "REFLEXIVE: Failure classification failed");
                result.Success = false;
                result.Errors.Add($"Classification failed: {ex.Message}");
                return result;
            }
        }

        public async Task<AdaptiveControlResult> ApplyAdaptiveControlAsync(
            AdaptiveControlRequest request,
            CancellationToken ct = default)
        {
            var result = new AdaptiveControlResult
            {
                ControlId = $"REFL-CTRL-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                AppliedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("REFLEXIVE: Applying adaptive control adjustments");

                var adjustments = new List<ParameterAdjustment>();

                // Build internal model to inform adjustments
                var model = await BuildInternalModelAsync(ct);

                // Adjust SLAs based on escalation rate
                if (model.SystemHealthIndicators.EscalationRate > 0.1)
                {
                    var slaParam = _adaptiveParameters["DEFAULT_SLA_SECONDS"];
                    var oldValue = slaParam.CurrentValue;
                    var newValue = Math.Min(slaParam.MaxValue, oldValue * (1 + slaParam.AdaptationRate));
                    
                    slaParam.CurrentValue = newValue;
                    slaParam.LastAdaptedAt = DateTime.UtcNow;
                    _adaptiveParameters["DEFAULT_SLA_SECONDS"] = slaParam;

                    adjustments.Add(new ParameterAdjustment
                    {
                        ParameterName = "DEFAULT_SLA_SECONDS",
                        OldValue = oldValue,
                        NewValue = newValue,
                        Reason = $"High escalation rate ({model.SystemHealthIndicators.EscalationRate:P2}) - loosening SLAs",
                        IsAutomatic = true
                    });
                }

                // Adjust escalation threshold based on failure rate
                if (model.SystemHealthIndicators.FailureRate > SYSTEMIC_FAILURE_THRESHOLD)
                {
                    var escParam = _adaptiveParameters["ESCALATION_THRESHOLD_SECONDS"];
                    var oldValue = escParam.CurrentValue;
                    var newValue = Math.Max(escParam.MinValue, oldValue * (1 - escParam.AdaptationRate));
                    
                    escParam.CurrentValue = newValue;
                    escParam.LastAdaptedAt = DateTime.UtcNow;
                    _adaptiveParameters["ESCALATION_THRESHOLD_SECONDS"] = escParam;

                    adjustments.Add(new ParameterAdjustment
                    {
                        ParameterName = "ESCALATION_THRESHOLD_SECONDS",
                        OldValue = oldValue,
                        NewValue = newValue,
                        Reason = $"High failure rate ({model.SystemHealthIndicators.FailureRate:P2}) - tightening escalation threshold",
                        IsAutomatic = true
                    });
                }

                // Adjust retry limit based on rule efficiency
                if (model.SystemHealthIndicators.RuleEfficiency < 0.9)
                {
                    var retryParam = _adaptiveParameters["RETRY_LIMIT"];
                    var oldValue = retryParam.CurrentValue;
                    var newValue = Math.Min(retryParam.MaxValue, oldValue + 1);
                    
                    retryParam.CurrentValue = newValue;
                    retryParam.LastAdaptedAt = DateTime.UtcNow;
                    _adaptiveParameters["RETRY_LIMIT"] = retryParam;

                    adjustments.Add(new ParameterAdjustment
                    {
                        ParameterName = "RETRY_LIMIT",
                        OldValue = oldValue,
                        NewValue = newValue,
                        Reason = $"Low rule efficiency ({model.SystemHealthIndicators.RuleEfficiency:P2}) - increasing retry limit",
                        IsAutomatic = true
                    });
                }

                // Adjust route diversity based on bottlenecks
                var bottlenecks = await IdentifyBottlenecksAsync(ct);
                if (bottlenecks.HighSeverityCount > 0)
                {
                    var diversityParam = _adaptiveParameters["ROUTE_DIVERSITY_FACTOR"];
                    var oldValue = diversityParam.CurrentValue;
                    var newValue = Math.Min(diversityParam.MaxValue, oldValue + diversityParam.AdaptationRate);
                    
                    diversityParam.CurrentValue = newValue;
                    diversityParam.LastAdaptedAt = DateTime.UtcNow;
                    _adaptiveParameters["ROUTE_DIVERSITY_FACTOR"] = diversityParam;

                    adjustments.Add(new ParameterAdjustment
                    {
                        ParameterName = "ROUTE_DIVERSITY_FACTOR",
                        OldValue = oldValue,
                        NewValue = newValue,
                        Reason = $"{bottlenecks.HighSeverityCount} high severity bottlenecks - increasing route diversity",
                        IsAutomatic = true
                    });
                }

                result.Adjustments = adjustments;
                result.TotalAdjustments = adjustments.Count;
                result.CurrentParameters = _adaptiveParameters.ToDictionary(
                    kvp => kvp.Key, 
                    kvp => kvp.Value.CurrentValue);
                result.Success = true;

                _logger.LogInformation("REFLEXIVE: Applied {Count} adaptive control adjustments", adjustments.Count);

                await _auditTrail.LogAsync("AdaptiveControl", result);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "REFLEXIVE: Adaptive control failed");
                result.Success = false;
                result.Errors.Add($"Control failed: {ex.Message}");
                return result;
            }
        }

        public async Task<SystemSelfModelResult> GetSystemSelfModelAsync(CancellationToken ct = default)
        {
            var result = new SystemSelfModelResult
            {
                ModelId = $"REFL-SELF-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                GeneratedAt = DateTime.UtcNow
            };

            try
            {
                // Build comprehensive self-model
                var internalModel = await BuildInternalModelAsync(ct);
                var bottlenecks = await IdentifyBottlenecksAsync(ct);
                var behaviors = await DetectRecurringBehaviorAsync(ct);
                var failures = await ClassifyFailuresAsync(ct);

                result.InternalModel = internalModel;
                result.Bottlenecks = bottlenecks.Bottlenecks;
                result.BehaviorPatterns = behaviors.Patterns;
                result.FailureClassifications = failures.Classifications;
                result.AdaptiveParameters = _adaptiveParameters.ToDictionary(
                    kvp => kvp.Key,
                    kvp => new AdaptiveParameterInfo
                    {
                        ParameterName = kvp.Value.ParameterName,
                        CurrentValue = kvp.Value.CurrentValue,
                        MinValue = kvp.Value.MinValue,
                        MaxValue = kvp.Value.MaxValue,
                        AdaptationRate = kvp.Value.AdaptationRate,
                        LastAdaptedAt = kvp.Value.LastAdaptedAt
                    });

                result.SelfAssessment = new SelfAssessment
                {
                    OverallHealth = internalModel.SystemHealthIndicators.OverallHealthScore,
                    Stability = internalModel.SystemHealthIndicators.SystemStability,
                    AdaptationCapability = CalculateAdaptationCapability(),
                    LearningRate = CalculateLearningRate(),
                    Recommendations = GenerateSelfRecommendations(internalModel, bottlenecks, behaviors, failures)
                };

                result.Success = true;
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "REFLEXIVE: Self-model generation failed");
                result.Success = false;
                result.Errors.Add($"Generation failed: {ex.Message}");
                return result;
            }
        }

        public async Task<ReflexiveAnalysisCycleResult> RunReflexiveAnalysisCycleAsync(CancellationToken ct = default)
        {
            var result = new ReflexiveAnalysisCycleResult
            {
                CycleId = $"REFL-CYCLE-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("REFLEXIVE: Running full reflexive analysis cycle");

                // Step 1: Build internal model
                result.InternalModel = await BuildInternalModelAsync(ct);

                // Step 2: Identify bottlenecks
                result.BottleneckAnalysis = await IdentifyBottlenecksAsync(ct);

                // Step 3: Detect behavior patterns
                result.BehaviorPatterns = await DetectRecurringBehaviorAsync(ct);

                // Step 4: Classify failures
                result.FailureClassification = await ClassifyFailuresAsync(ct);

                // Step 5: Apply adaptive control
                result.AdaptiveControl = await ApplyAdaptiveControlAsync(new AdaptiveControlRequest(), ct);

                // Step 6: Generate self-model
                result.SelfModel = await GetSystemSelfModelAsync(ct);

                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;
                result.Success = true;

                _logger.LogInformation("REFLEXIVE: Analysis cycle complete in {Duration}ms - Health: {Health:F4}", 
                    result.Duration.TotalMilliseconds, result.SelfModel.SelfAssessment.OverallHealth);

                await _auditTrail.LogAsync("ReflexiveAnalysisCycle", new
                {
                    result.CycleId,
                    result.Duration,
                    OverallHealth = result.SelfModel.SelfAssessment.OverallHealth,
                    Adjustments = result.AdaptiveControl.TotalAdjustments
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "REFLEXIVE: Analysis cycle failed");
                result.Success = false;
                result.Errors.Add($"Cycle failed: {ex.Message}");
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;
                return result;
            }
        }

        #region Private Helper Methods

        private void TrimTelemetryQueue<T>(ConcurrentQueue<T> queue)
        {
            while (queue.Count > MAX_TELEMETRY_RECORDS)
            {
                queue.TryDequeue(out _);
            }
        }

        private async Task DetectEscalationClusterAsync(EscalationRecord record)
        {
            // Check for escalation clusters (multiple escalations in short time window)
            var recentEscalations = _escalations.ToList()
                .Where(e => e.EscalatedAt > DateTime.UtcNow.AddMinutes(-15))
                .ToList();

            if (recentEscalations.Count >= 5)
            {
                _logger.LogWarning("REFLEXIVE: Escalation cluster detected - {Count} escalations in last 15 minutes", 
                    recentEscalations.Count);
            }
        }

        private double CalculateOverallHealthScore(InternalModelResult model)
        {
            var ruleHealth = model.RuleFiringAnalysis.TotalRuleFirings > 0
                ? 1.0 - ((double)model.RuleFiringAnalysis.FailedRuleFirings / model.RuleFiringAnalysis.TotalRuleFirings)
                : 1.0;

            var escalationHealth = 1.0 - Math.Min(model.EscalationAnalysis.TotalEscalations / 100.0, 1.0);
            var failureHealth = 1.0 - Math.Min(model.FailureAnalysis.TotalFailures / 50.0, 1.0);

            return (ruleHealth * 0.4 + escalationHealth * 0.3 + failureHealth * 0.3);
        }

        private double CalculateSystemStability(InternalModelResult model)
        {
            // Stability based on variance in metrics
            var totalEvents = model.RuleFiringAnalysis.TotalRuleFirings + 
                             model.EscalationAnalysis.TotalEscalations + 
                             model.FailureAnalysis.TotalFailures;

            if (totalEvents == 0) return 1.0;

            var failureRatio = (double)model.FailureAnalysis.TotalFailures / totalEvents;
            var escalationRatio = (double)model.EscalationAnalysis.TotalEscalations / totalEvents;

            return Math.Max(0, 1.0 - (failureRatio * 2 + escalationRatio));
        }

        private string CalculateFrequency(DateTime first, DateTime last, int count)
        {
            var duration = last - first;
            if (duration.TotalDays < 1) return $"{count} per day";
            var perDay = count / duration.TotalDays;
            return $"{perDay:F1} per day";
        }

        private double CalculateClassificationConfidence(int totalOccurrences, int uniqueCounterparties, int uniqueComponents)
        {
            // Higher confidence with more data points and clearer patterns
            var dataConfidence = Math.Min(totalOccurrences / 20.0, 1.0);
            var patternClarity = 1.0 - (Math.Min(uniqueCounterparties, 10) / 10.0 * 0.5);
            return (dataConfidence + patternClarity) / 2;
        }

        private double CalculateAdaptationCapability()
        {
            // Based on how many parameters have been adapted
            var adaptedCount = _adaptiveParameters.Values.Count(p => p.LastAdaptedAt > DateTime.UtcNow.AddHours(-24));
            return Math.Min(adaptedCount / (double)_adaptiveParameters.Count, 1.0);
        }

        private double CalculateLearningRate()
        {
            // Based on telemetry data volume and pattern detection
            var totalTelemetry = _ruleFirings.Count + _escalations.Count + _failures.Count;
            var patternsDetected = _behaviorPatterns.Count;
            
            if (totalTelemetry == 0) return 0;
            return Math.Min(patternsDetected / (totalTelemetry / 100.0), 1.0);
        }

        private List<string> GenerateSelfRecommendations(
            InternalModelResult model,
            BottleneckAnalysisResult bottlenecks,
            BehaviorPatternResult behaviors,
            FailureClassificationResult failures)
        {
            var recommendations = new List<string>();

            if (model.SystemHealthIndicators.OverallHealthScore < 0.7)
                recommendations.Add("System health is below optimal - review high-impact bottlenecks");

            if (bottlenecks.HighSeverityCount > 0)
                recommendations.Add($"Address {bottlenecks.HighSeverityCount} high-severity bottlenecks immediately");

            if (behaviors.SystemicPatterns > 0)
                recommendations.Add($"Investigate {behaviors.SystemicPatterns} systemic behavior patterns");

            if (failures.SystemicFailures > 0)
                recommendations.Add($"Root cause analysis needed for {failures.SystemicFailures} systemic failure types");

            if (recommendations.Count == 0)
                recommendations.Add("System is operating within normal parameters - continue monitoring");

            return recommendations;
        }

        #endregion
    }

    #region Request/Response Models

    public class RuleFiringEvent
    {
        public string RuleId { get; set; } = string.Empty;
        public string RuleName { get; set; } = string.Empty;
        public string RuleCategory { get; set; } = string.Empty;
        public string TriggerContext { get; set; } = string.Empty;
        public string Outcome { get; set; } = string.Empty;
        public double ExecutionTimeMs { get; set; }
    }

    public class EscalationEvent
    {
        public string EscalationId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string EscalationType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string TriggerReason { get; set; } = string.Empty;
        public string Counterparty { get; set; } = string.Empty;
        public string Route { get; set; } = string.Empty;
    }

    public class FailureEvent
    {
        public string FailureId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string FailureType { get; set; } = string.Empty;
        public string FailureCategory { get; set; } = string.Empty;
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public string Component { get; set; } = string.Empty;
        public string Counterparty { get; set; } = string.Empty;
        public bool IsRecoverable { get; set; }
    }

    public class TelemetryResult
    {
        public string TelemetryId { get; set; } = string.Empty;
        public DateTime RecordedAt { get; set; }
        public string EventType { get; set; } = string.Empty;
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class InternalModelResult
    {
        public string ModelId { get; set; } = string.Empty;
        public DateTime BuiltAt { get; set; }
        public RuleFiringAnalysis RuleFiringAnalysis { get; set; } = new();
        public EscalationAnalysis EscalationAnalysis { get; set; } = new();
        public FailureAnalysis FailureAnalysis { get; set; } = new();
        public SystemHealthIndicators SystemHealthIndicators { get; set; } = new();
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class RuleFiringAnalysis
    {
        public int TotalRuleFirings { get; set; }
        public int UniqueRules { get; set; }
        public List<RuleFrequency> MostFrequentRules { get; set; } = new();
        public double AverageExecutionTimeMs { get; set; }
        public int FailedRuleFirings { get; set; }
    }

    public class RuleFrequency
    {
        public string RuleId { get; set; } = string.Empty;
        public int Count { get; set; }
    }

    public class EscalationAnalysis
    {
        public int TotalEscalations { get; set; }
        public Dictionary<string, int> EscalationsByType { get; set; } = new();
        public Dictionary<string, int> EscalationsBySeverity { get; set; } = new();
        public List<CounterpartyEscalations> TopEscalationCounterparties { get; set; } = new();
    }

    public class CounterpartyEscalations
    {
        public string Counterparty { get; set; } = string.Empty;
        public int Count { get; set; }
    }

    public class FailureAnalysis
    {
        public int TotalFailures { get; set; }
        public Dictionary<string, int> FailuresByType { get; set; } = new();
        public Dictionary<string, int> FailuresByComponent { get; set; } = new();
        public int RecoverableFailures { get; set; }
        public int NonRecoverableFailures { get; set; }
    }

    public class SystemHealthIndicators
    {
        public double OverallHealthScore { get; set; }
        public double RuleEfficiency { get; set; }
        public double EscalationRate { get; set; }
        public double FailureRate { get; set; }
        public double SystemStability { get; set; }
    }

    public class BottleneckAnalysisResult
    {
        public string AnalysisId { get; set; } = string.Empty;
        public DateTime AnalyzedAt { get; set; }
        public List<BottleneckInfo> Bottlenecks { get; set; } = new();
        public int TotalBottlenecks { get; set; }
        public int HighSeverityCount { get; set; }
        public int MediumSeverityCount { get; set; }
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class BottleneckInfo
    {
        public string BottleneckId { get; set; } = string.Empty;
        public string BottleneckType { get; set; } = string.Empty;
        public string Component { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public double AverageLatencyMs { get; set; }
        public int OccurrenceCount { get; set; }
        public string RecommendedAction { get; set; } = string.Empty;
        public DateTime IdentifiedAt { get; set; }
    }

    public class BehaviorPatternResult
    {
        public string DetectionId { get; set; } = string.Empty;
        public DateTime DetectedAt { get; set; }
        public List<BehaviorPattern> Patterns { get; set; } = new();
        public int TotalPatterns { get; set; }
        public int SystemicPatterns { get; set; }
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class BehaviorPattern
    {
        public string PatternId { get; set; } = string.Empty;
        public string PatternType { get; set; } = string.Empty;
        public string Counterparty { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public int OccurrenceCount { get; set; }
        public DateTime FirstOccurrence { get; set; }
        public DateTime LastOccurrence { get; set; }
        public string Frequency { get; set; } = string.Empty;
        public bool IsSystemic { get; set; }
        public string RecommendedAction { get; set; } = string.Empty;
    }

    public class FailureClassificationResult
    {
        public string ClassificationId { get; set; } = string.Empty;
        public DateTime ClassifiedAt { get; set; }
        public List<FailureClassification> Classifications { get; set; } = new();
        public int TotalClassified { get; set; }
        public int SystemicFailures { get; set; }
        public int AccidentalFailures { get; set; }
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class FailureClassification
    {
        public string FailureType { get; set; } = string.Empty;
        public string Classification { get; set; } = string.Empty;
        public int TotalOccurrences { get; set; }
        public int AffectedCounterparties { get; set; }
        public int AffectedComponents { get; set; }
        public double RecoverableRate { get; set; }
        public double Confidence { get; set; }
        public string RootCauseHypothesis { get; set; } = string.Empty;
        public string RecommendedAction { get; set; } = string.Empty;
    }

    public class AdaptiveControlRequest
    {
        public bool ForceAdaptation { get; set; }
        public Dictionary<string, double> OverrideValues { get; set; } = new();
    }

    public class AdaptiveControlResult
    {
        public string ControlId { get; set; } = string.Empty;
        public DateTime AppliedAt { get; set; }
        public List<ParameterAdjustment> Adjustments { get; set; } = new();
        public int TotalAdjustments { get; set; }
        public Dictionary<string, double> CurrentParameters { get; set; } = new();
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class ParameterAdjustment
    {
        public string ParameterName { get; set; } = string.Empty;
        public double OldValue { get; set; }
        public double NewValue { get; set; }
        public string Reason { get; set; } = string.Empty;
        public bool IsAutomatic { get; set; }
    }

    public class SystemSelfModelResult
    {
        public string ModelId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public InternalModelResult InternalModel { get; set; } = new();
        public List<BottleneckInfo> Bottlenecks { get; set; } = new();
        public List<BehaviorPattern> BehaviorPatterns { get; set; } = new();
        public List<FailureClassification> FailureClassifications { get; set; } = new();
        public Dictionary<string, AdaptiveParameterInfo> AdaptiveParameters { get; set; } = new();
        public SelfAssessment SelfAssessment { get; set; } = new();
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class AdaptiveParameterInfo
    {
        public string ParameterName { get; set; } = string.Empty;
        public double CurrentValue { get; set; }
        public double MinValue { get; set; }
        public double MaxValue { get; set; }
        public double AdaptationRate { get; set; }
        public DateTime LastAdaptedAt { get; set; }
    }

    public class SelfAssessment
    {
        public double OverallHealth { get; set; }
        public double Stability { get; set; }
        public double AdaptationCapability { get; set; }
        public double LearningRate { get; set; }
        public List<string> Recommendations { get; set; } = new();
    }

    public class ReflexiveAnalysisCycleResult
    {
        public string CycleId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public InternalModelResult InternalModel { get; set; } = new();
        public BottleneckAnalysisResult BottleneckAnalysis { get; set; } = new();
        public BehaviorPatternResult BehaviorPatterns { get; set; } = new();
        public FailureClassificationResult FailureClassification { get; set; } = new();
        public AdaptiveControlResult AdaptiveControl { get; set; } = new();
        public SystemSelfModelResult SelfModel { get; set; } = new();
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    #endregion

    #region Internal Record Classes

    internal class RuleFiringRecord
    {
        public string RuleId { get; set; } = string.Empty;
        public string RuleName { get; set; } = string.Empty;
        public string RuleCategory { get; set; } = string.Empty;
        public string TriggerContext { get; set; } = string.Empty;
        public string Outcome { get; set; } = string.Empty;
        public double ExecutionTimeMs { get; set; }
        public DateTime FiredAt { get; set; }
    }

    internal class EscalationRecord
    {
        public string EscalationId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string EscalationType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string TriggerReason { get; set; } = string.Empty;
        public string Counterparty { get; set; } = string.Empty;
        public string Route { get; set; } = string.Empty;
        public DateTime EscalatedAt { get; set; }
    }

    internal class FailureRecord
    {
        public string FailureId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string FailureType { get; set; } = string.Empty;
        public string FailureCategory { get; set; } = string.Empty;
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public string Component { get; set; } = string.Empty;
        public string Counterparty { get; set; } = string.Empty;
        public bool IsRecoverable { get; set; }
        public DateTime FailedAt { get; set; }
    }

    internal class AdaptiveParameter
    {
        public string ParameterName { get; set; } = string.Empty;
        public double CurrentValue { get; set; }
        public double MinValue { get; set; }
        public double MaxValue { get; set; }
        public double AdaptationRate { get; set; }
        public DateTime LastAdaptedAt { get; set; }
    }

    #endregion
}
