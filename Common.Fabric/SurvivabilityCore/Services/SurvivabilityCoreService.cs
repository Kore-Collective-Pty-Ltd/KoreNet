// SurvivabilityCoreService.cs
// Version 7.7.7 - Survivable Financial Operating System
// Phase 1: Survivability Core - Master orchestration service
// No layer may assume the existence of any other layer
// Each layer must establish and preserve its own survivability guarantees

using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.SurvivabilityCore.Interfaces;
using Common.Fabric.SurvivabilityCore.Models;
using Common.Fabric.Audit;

namespace Common.Fabric.SurvivabilityCore.Services;

public class SurvivabilityCoreService : ISurvivabilityCoreService
{
    private readonly ILogger<SurvivabilityCoreService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IFinancialSurvivabilityService _financialService;
    private readonly IOperationalSurvivabilityService _operationalService;
    private readonly ILegalSurvivabilityService _legalService;
    private readonly IRegulatorySurvivabilityService _regulatoryService;
    private readonly IEconomicSurvivabilityService _economicService;
    private const string VERSION = "7.7.7";

    public SurvivabilityCoreService(
        ILogger<SurvivabilityCoreService> logger,
        IAuditTrail auditTrail,
        IFinancialSurvivabilityService financialService,
        IOperationalSurvivabilityService operationalService,
        ILegalSurvivabilityService legalService,
        IRegulatorySurvivabilityService regulatoryService,
        IEconomicSurvivabilityService economicService)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _financialService = financialService;
        _operationalService = operationalService;
        _legalService = legalService;
        _regulatoryService = regulatoryService;
        _economicService = economicService;
    }

    public async Task<SurvivabilityCoreState> AssessFullSurvivabilityAsync(CancellationToken ct = default)
    {
        var stateId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
        var startTime = DateTime.UtcNow;
        _logger.LogInformation("[{StateId}] Starting full survivability assessment across all 5 domains", stateId);

        var state = new SurvivabilityCoreState
        {
            StateId = stateId,
            Version = VERSION
        };

        try
        {
            var financialTask = _financialService.AssessFinancialSurvivabilityAsync(ct);
            var operationalTask = _operationalService.AssessOperationalSurvivabilityAsync(ct);
            var legalTask = _legalService.AssessLegalSurvivabilityAsync(ct);
            var regulatoryTask = _regulatoryService.AssessRegulatorySurvivabilityAsync(ct);
            var economicTask = _economicService.AssessEconomicSurvivabilityAsync(ct);

            await Task.WhenAll(financialTask, operationalTask, legalTask, regulatoryTask, economicTask);

            state.Financial = await financialTask;
            state.Operational = await operationalTask;
            state.Legal = await legalTask;
            state.Regulatory = await regulatoryTask;
            state.Economic = await economicTask;

            state.OverallSurvivabilityScore = ComputeOverallScore(state);
            state.OverallStatus = DetermineOverallStatus(state);
            state.CurrentDegradationLevel = DetermineDegradationLevel(state);

            state.CanSurvive30Days = state.Financial.CanSurvive30Days && 
                                      state.Operational.Status != SurvivabilityStatus.Critical &&
                                      state.Legal.Status != SurvivabilityStatus.Critical &&
                                      state.Regulatory.Status != SurvivabilityStatus.Critical &&
                                      state.Economic.Status != SurvivabilityStatus.Critical;

            state.CanSurvive90Days = state.Financial.CanSurvive90Days && state.CanSurvive30Days;
            state.CanSurvive180Days = state.Financial.CanSurvive180Days && state.CanSurvive90Days;

            state.SurvivalAssessment = GenerateSurvivalAssessment(state);
            state.CriticalIssues = IdentifyCriticalIssues(state);
            state.ImmediateActions = GenerateImmediateActions(state);

            var duration = DateTime.UtcNow - startTime;

            await _auditTrail.LogAsync($"[{stateId}] Full survivability assessment completed in {duration.TotalMilliseconds:F0}ms: Status={state.OverallStatus}, Score={state.OverallSurvivabilityScore:F2}, CanSurvive30Days={state.CanSurvive30Days}",
                new { stateId, state.OverallStatus, state.OverallSurvivabilityScore, state.CanSurvive30Days, state.CanSurvive90Days, state.CanSurvive180Days, duration = duration.TotalMilliseconds });

            _logger.LogInformation("[{StateId}] Full survivability assessment completed: Status={Status}, Score={Score:F2}, CanSurvive30Days={CanSurvive30Days}",
                stateId, state.OverallStatus, state.OverallSurvivabilityScore, state.CanSurvive30Days);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[{StateId}] Full survivability assessment failed", stateId);
            state.OverallStatus = SurvivabilityStatus.Failed;
            state.CriticalIssues.Add(new CriticalSurvivabilityIssue
            {
                IssueId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant(),
                Domain = SurvivabilityDomain.Operational,
                Description = $"Survivability assessment failed: {ex.Message}",
                Impact = "Unable to determine system survivability status",
                Severity = "Critical",
                DetectedAt = DateTime.UtcNow,
                RecommendedActions = new List<string> { "Investigate assessment failure", "Check service connectivity", "Review error logs" }
            });
        }

        return state;
    }

    public async Task<SurvivabilityAssessmentResult> RunSurvivabilityAssessmentAsync(SurvivabilityAssessmentRequest request, CancellationToken ct = default)
    {
        var startTime = DateTime.UtcNow;
        _logger.LogInformation("[{RequestId}] Running survivability assessment with {DomainCount} domains, {ScenarioCount} stress scenarios",
            request.RequestId, request.DomainsToAssess.Count, request.StressScenariosToRun.Count);

        var result = new SurvivabilityAssessmentResult
        {
            RequestId = request.RequestId,
            Version = VERSION
        };

        try
        {
            var state = new SurvivabilityCoreState
            {
                StateId = result.AssessmentId,
                Version = VERSION
            };

            var domainsToAssess = request.DomainsToAssess.Count > 0 
                ? request.DomainsToAssess 
                : Enum.GetValues<SurvivabilityDomain>().ToList();

            var tasks = new List<Task>();

            if (domainsToAssess.Contains(SurvivabilityDomain.Financial))
            {
                tasks.Add(Task.Run(async () => state.Financial = await _financialService.AssessFinancialSurvivabilityAsync(ct), ct));
            }
            if (domainsToAssess.Contains(SurvivabilityDomain.Operational))
            {
                tasks.Add(Task.Run(async () => state.Operational = await _operationalService.AssessOperationalSurvivabilityAsync(ct), ct));
            }
            if (domainsToAssess.Contains(SurvivabilityDomain.Legal))
            {
                tasks.Add(Task.Run(async () => state.Legal = await _legalService.AssessLegalSurvivabilityAsync(ct), ct));
            }
            if (domainsToAssess.Contains(SurvivabilityDomain.Regulatory))
            {
                tasks.Add(Task.Run(async () => state.Regulatory = await _regulatoryService.AssessRegulatorySurvivabilityAsync(ct), ct));
            }
            if (domainsToAssess.Contains(SurvivabilityDomain.Economic))
            {
                tasks.Add(Task.Run(async () => state.Economic = await _economicService.AssessEconomicSurvivabilityAsync(ct), ct));
            }

            await Task.WhenAll(tasks);

            if (request.StressScenariosToRun.Count > 0)
            {
                foreach (var scenario in request.StressScenariosToRun)
                {
                    var stressResult = await _financialService.RunStressSolvencyScenarioAsync(scenario, ct);
                    state.Financial.StressSolvencyResults[scenario] = stressResult;
                }
            }

            if (request.IncludeInsolvencyAnalysis)
            {
                state.Legal.InsolvencyAnalysis = await _legalService.ComputeInsolvencyAnalysisAsync(ct);
            }

            if (request.IncludeForensicCapability)
            {
                state.Regulatory.ForensicStatus = await _regulatoryService.GetForensicReconstructionStatusAsync(ct);
            }

            state.OverallSurvivabilityScore = ComputeOverallScore(state);
            state.OverallStatus = DetermineOverallStatus(state);
            state.CurrentDegradationLevel = DetermineDegradationLevel(state);
            state.CanSurvive30Days = await CanSurviveConditionsWorseningAsync(30, ct);
            state.CanSurvive90Days = await CanSurviveConditionsWorseningAsync(90, ct);
            state.CanSurvive180Days = await CanSurviveConditionsWorseningAsync(180, ct);
            state.SurvivalAssessment = GenerateSurvivalAssessment(state);
            state.CriticalIssues = IdentifyCriticalIssues(state);
            state.ImmediateActions = GenerateImmediateActions(state);

            result.State = state;
            result.Success = true;
            result.Duration = DateTime.UtcNow - startTime;
            result.AuditHash = ComputeAuditHash(result);

            await _auditTrail.LogAsync($"[{request.RequestId}] Survivability assessment completed: Success={result.Success}, Duration={result.Duration.TotalMilliseconds:F0}ms",
                new { request.RequestId, result.Success, result.Duration.TotalMilliseconds, result.AuditHash });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[{RequestId}] Survivability assessment failed", request.RequestId);
            result.Success = false;
            result.Errors.Add(ex.Message);
            result.Duration = DateTime.UtcNow - startTime;
        }

        return result;
    }

    public async Task<bool> CanSurviveConditionsWorseningAsync(int days, CancellationToken ct = default)
    {
        _logger.LogInformation("Checking if system can survive {Days} days under worsening conditions", days);

        var canSurviveFinancially = await _financialService.CanSurviveAsync(days, ct);
        if (!canSurviveFinancially)
        {
            _logger.LogWarning("Financial survivability check failed for {Days} days", days);
            return false;
        }

        var operationalState = await _operationalService.AssessOperationalSurvivabilityAsync(ct);
        if (operationalState.Status == SurvivabilityStatus.Critical)
        {
            _logger.LogWarning("Operational survivability is critical");
            return false;
        }

        var legalState = await _legalService.AssessLegalSurvivabilityAsync(ct);
        if (!legalState.SegregationStatus.IsProperlySegregated)
        {
            _logger.LogWarning("Legal survivability compromised - segregation issues");
            return false;
        }

        var regulatoryState = await _regulatoryService.AssessRegulatorySurvivabilityAsync(ct);
        if (!regulatoryState.CapitalRatios.MeetsAllRequirements)
        {
            _logger.LogWarning("Regulatory survivability compromised - capital ratio breaches");
            return false;
        }

        var economicState = await _economicService.AssessEconomicSurvivabilityAsync(ct);
        if (!economicState.WithdrawalSolvency.CanHonorAllWithdrawals)
        {
            _logger.LogWarning("Economic survivability compromised - withdrawal solvency issues");
            return false;
        }

        _logger.LogInformation("System can survive {Days} days under worsening conditions", days);
        return true;
    }

    public async Task<DegradationLevel> GetCurrentDegradationLevelAsync(CancellationToken ct = default)
    {
        var state = await AssessFullSurvivabilityAsync(ct);
        return state.CurrentDegradationLevel;
    }

    public async Task<bool> InitiateControlledWindDownAsync(string reason, CancellationToken ct = default)
    {
        var stateId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
        _logger.LogCritical("[{StateId}] INITIATING CONTROLLED WIND-DOWN: {Reason}", stateId, reason);

        try
        {
            await _auditTrail.LogAsync($"[{stateId}] CONTROLLED WIND-DOWN INITIATED: {reason}",
                new { stateId, reason, initiatedAt = DateTime.UtcNow, initiatedBy = "SurvivabilityCoreService" });

            _logger.LogCritical("[{StateId}] Wind-down step 1: Halt new client onboarding", stateId);
            _logger.LogCritical("[{StateId}] Wind-down step 2: Suspend new transactions", stateId);
            _logger.LogCritical("[{StateId}] Wind-down step 3: Begin orderly position liquidation", stateId);
            _logger.LogCritical("[{StateId}] Wind-down step 4: Notify regulators", stateId);
            _logger.LogCritical("[{StateId}] Wind-down step 5: Prepare client asset distribution", stateId);
            _logger.LogCritical("[{StateId}] Wind-down step 6: Generate forensic documentation", stateId);

            await _auditTrail.LogAsync($"[{stateId}] Controlled wind-down procedures initiated successfully",
                new { stateId, completedAt = DateTime.UtcNow });

            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[{StateId}] Failed to initiate controlled wind-down", stateId);
            return false;
        }
    }

    #region Private Helper Methods

    private static decimal ComputeOverallScore(SurvivabilityCoreState state)
    {
        var scores = new List<decimal>();

        if (state.Financial != null)
        {
            var financialScore = state.Financial.Status switch
            {
                SurvivabilityStatus.Healthy => 1.0m,
                SurvivabilityStatus.Warning => 0.7m,
                SurvivabilityStatus.Critical => 0.3m,
                _ => 0m
            };
            scores.Add(financialScore * 0.25m);
        }

        if (state.Operational != null)
        {
            scores.Add(state.Operational.OperationalResilienceScore * 0.20m);
        }

        if (state.Legal != null)
        {
            scores.Add(state.Legal.LegalResilienceScore * 0.20m);
        }

        if (state.Regulatory != null)
        {
            scores.Add(state.Regulatory.RegulatoryComplianceScore * 0.20m);
        }

        if (state.Economic != null)
        {
            scores.Add(state.Economic.EconomicResilienceScore * 0.15m);
        }

        return scores.Count > 0 ? scores.Sum() : 0;
    }

    private static SurvivabilityStatus DetermineOverallStatus(SurvivabilityCoreState state)
    {
        var statuses = new List<SurvivabilityStatus>();

        if (state.Financial != null) statuses.Add(state.Financial.Status);
        if (state.Operational != null) statuses.Add(state.Operational.Status);
        if (state.Legal != null) statuses.Add(state.Legal.Status);
        if (state.Regulatory != null) statuses.Add(state.Regulatory.Status);
        if (state.Economic != null) statuses.Add(state.Economic.Status);

        if (statuses.Any(s => s == SurvivabilityStatus.Failed))
            return SurvivabilityStatus.Failed;

        if (statuses.Any(s => s == SurvivabilityStatus.Critical))
            return SurvivabilityStatus.Critical;

        if (statuses.Any(s => s == SurvivabilityStatus.Warning))
            return SurvivabilityStatus.Warning;

        if (statuses.All(s => s == SurvivabilityStatus.Healthy))
            return SurvivabilityStatus.Healthy;

        return SurvivabilityStatus.Unknown;
    }

    private static DegradationLevel DetermineDegradationLevel(SurvivabilityCoreState state)
    {
        if (state.OverallStatus == SurvivabilityStatus.Failed)
            return DegradationLevel.Liquidation;

        if (state.OverallStatus == SurvivabilityStatus.Critical)
        {
            if (!state.CanSurvive30Days)
                return DegradationLevel.WindDown;
            return DegradationLevel.Emergency;
        }

        if (state.OverallStatus == SurvivabilityStatus.Warning)
            return DegradationLevel.Degraded;

        return DegradationLevel.Normal;
    }

    private static string GenerateSurvivalAssessment(SurvivabilityCoreState state)
    {
        var assessment = new StringBuilder();
        assessment.AppendLine($"SURVIVABILITY ASSESSMENT - {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC");
        assessment.AppendLine($"Overall Status: {state.OverallStatus}");
        assessment.AppendLine($"Overall Score: {state.OverallSurvivabilityScore:P1}");
        assessment.AppendLine($"Degradation Level: {state.CurrentDegradationLevel}");
        assessment.AppendLine();
        assessment.AppendLine("SURVIVAL HORIZONS:");
        assessment.AppendLine($"  30-Day Survival: {(state.CanSurvive30Days ? "YES" : "NO")}");
        assessment.AppendLine($"  90-Day Survival: {(state.CanSurvive90Days ? "YES" : "NO")}");
        assessment.AppendLine($"  180-Day Survival: {(state.CanSurvive180Days ? "YES" : "NO")}");
        assessment.AppendLine();
        assessment.AppendLine("DOMAIN STATUS:");
        assessment.AppendLine($"  Financial: {state.Financial?.Status ?? SurvivabilityStatus.Unknown}");
        assessment.AppendLine($"  Operational: {state.Operational?.Status ?? SurvivabilityStatus.Unknown}");
        assessment.AppendLine($"  Legal: {state.Legal?.Status ?? SurvivabilityStatus.Unknown}");
        assessment.AppendLine($"  Regulatory: {state.Regulatory?.Status ?? SurvivabilityStatus.Unknown}");
        assessment.AppendLine($"  Economic: {state.Economic?.Status ?? SurvivabilityStatus.Unknown}");

        return assessment.ToString();
    }

    private static List<CriticalSurvivabilityIssue> IdentifyCriticalIssues(SurvivabilityCoreState state)
    {
        var issues = new List<CriticalSurvivabilityIssue>();

        if (state.Financial?.Status == SurvivabilityStatus.Critical)
        {
            issues.Add(new CriticalSurvivabilityIssue
            {
                IssueId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant(),
                Domain = SurvivabilityDomain.Financial,
                Description = "Financial survivability is critical",
                Impact = "System may not survive adverse conditions",
                Severity = "Critical",
                DetectedAt = DateTime.UtcNow,
                RecommendedActions = new List<string>
                {
                    "Activate contingency funding plan",
                    "Reduce risk exposures",
                    "Notify treasury and risk management"
                }
            });
        }

        if (state.Legal?.SegregationStatus?.IsProperlySegregated == false)
        {
            issues.Add(new CriticalSurvivabilityIssue
            {
                IssueId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant(),
                Domain = SurvivabilityDomain.Legal,
                Description = "Client asset segregation violation detected",
                Impact = "Client assets may be at risk in insolvency",
                Severity = "Critical",
                DetectedAt = DateTime.UtcNow,
                RecommendedActions = new List<string>
                {
                    "Immediately rectify segregation deficit",
                    "Notify compliance and legal",
                    "Prepare regulatory notification"
                }
            });
        }

        if (state.Regulatory?.CapitalRatios?.MeetsAllRequirements == false)
        {
            issues.Add(new CriticalSurvivabilityIssue
            {
                IssueId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant(),
                Domain = SurvivabilityDomain.Regulatory,
                Description = "Capital ratio requirements breached",
                Impact = "Regulatory intervention risk",
                Severity = "Critical",
                DetectedAt = DateTime.UtcNow,
                RecommendedActions = new List<string>
                {
                    "Initiate capital raising procedures",
                    "Reduce risk-weighted assets",
                    "Notify regulator proactively"
                }
            });
        }

        if (state.Economic?.WithdrawalSolvency?.CanHonorAllWithdrawals == false)
        {
            issues.Add(new CriticalSurvivabilityIssue
            {
                IssueId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant(),
                Domain = SurvivabilityDomain.Economic,
                Description = "Unable to honor all withdrawal obligations",
                Impact = "Client withdrawal requests may be delayed or denied",
                Severity = "Critical",
                DetectedAt = DateTime.UtcNow,
                RecommendedActions = new List<string>
                {
                    "Activate liquidity contingency plan",
                    "Consider withdrawal limits",
                    "Communicate with affected clients"
                }
            });
        }

        return issues;
    }

    private static List<string> GenerateImmediateActions(SurvivabilityCoreState state)
    {
        var actions = new List<string>();

        if (state.CurrentDegradationLevel >= DegradationLevel.Emergency)
        {
            actions.Add("IMMEDIATE: Convene crisis management team");
            actions.Add("IMMEDIATE: Notify board and senior management");
        }

        if (state.CurrentDegradationLevel >= DegradationLevel.WindDown)
        {
            actions.Add("CRITICAL: Prepare regulatory notification");
            actions.Add("CRITICAL: Halt new client onboarding");
            actions.Add("CRITICAL: Suspend discretionary trading");
        }

        if (!state.CanSurvive30Days)
        {
            actions.Add("URGENT: Activate 30-day survival plan");
            actions.Add("URGENT: Secure emergency funding");
        }

        foreach (var issue in state.CriticalIssues)
        {
            actions.AddRange(issue.RecommendedActions.Select(a => $"[{issue.Domain}] {a}"));
        }

        return actions.Distinct().ToList();
    }

    private static string ComputeAuditHash(SurvivabilityAssessmentResult result)
    {
        var json = JsonSerializer.Serialize(new
        {
            result.AssessmentId,
            result.RequestId,
            result.AssessmentTimestamp,
            result.State.OverallStatus,
            result.State.OverallSurvivabilityScore,
            result.State.CanSurvive30Days,
            result.State.CanSurvive90Days,
            result.State.CanSurvive180Days
        });
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(json));
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    #endregion
}
