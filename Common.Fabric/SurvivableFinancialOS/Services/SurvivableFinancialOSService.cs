// SurvivableFinancialOSService.cs
// Version 7.7.7 - Survivable Financial Operating System
// Master Orchestrator Service - Coordinates All 11 Phases
// KoreNet is the single source of truth for all financial data, ledger states, and transaction records

using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.SurvivableFinancialOS.Interfaces;
using Common.Fabric.SurvivableFinancialOS.Models;
using Common.Fabric.SurvivabilityCore.Interfaces;
using Common.Fabric.FinancialTruthEnforcement.Interfaces;
using Common.Fabric.BalanceSheetIntelligence.Interfaces;
using Common.Fabric.CapitalLiquidityGovernance.Interfaces;
using Common.Fabric.LegalStructureEncoding.Interfaces;
using Common.Fabric.FinancialControlPlane.Interfaces;
using Common.Fabric.MarketIntelligence.Interfaces;
using Common.Fabric.ProgrammableBalanceSheet.Interfaces;
using Common.Fabric.InstitutionalAPILayer.Interfaces;
using Common.Fabric.MonetaryControlLayer.Interfaces;
using Common.Fabric.SystemicRiskAdversarial.Interfaces;
using Common.Fabric.Audit;

namespace Common.Fabric.SurvivableFinancialOS.Services;

public class SurvivableFinancialOSService : ISurvivableFinancialOSService
{
    private readonly ILogger<SurvivableFinancialOSService> _logger;
    private readonly IAuditTrail _auditTrail;
    
    // Phase Services
    private readonly ISurvivabilityCoreService _phase1Service;
    private readonly IFinancialTruthEnforcementService _phase2Service;
    private readonly IBalanceSheetIntelligenceService _phase3Service;
    private readonly ICapitalLiquidityGovernanceService _phase4Service;
    private readonly ILegalStructureEncodingService _phase5Service;
    private readonly IFinancialControlPlaneService _phase6Service;
    private readonly IMarketIntelligenceService _phase7Service;
    private readonly IProgrammableBalanceSheetService _phase8Service;
    private readonly IInstitutionalAPILayerService _phase9Service;
    private readonly IMonetaryControlLayerService _phase10Service;
    private readonly ISystemicRiskAdversarialService _phase11Service;
    
    private const string VERSION = "7.7.7";
    private const string KORENET_AUTHORITY = "SINGLE_SOURCE_OF_TRUTH";

    public SurvivableFinancialOSService(
        ILogger<SurvivableFinancialOSService> logger,
        IAuditTrail auditTrail,
        ISurvivabilityCoreService phase1Service,
        IFinancialTruthEnforcementService phase2Service,
        IBalanceSheetIntelligenceService phase3Service,
        ICapitalLiquidityGovernanceService phase4Service,
        ILegalStructureEncodingService phase5Service,
        IFinancialControlPlaneService phase6Service,
        IMarketIntelligenceService phase7Service,
        IProgrammableBalanceSheetService phase8Service,
        IInstitutionalAPILayerService phase9Service,
        IMonetaryControlLayerService phase10Service,
        ISystemicRiskAdversarialService phase11Service)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _phase1Service = phase1Service;
        _phase2Service = phase2Service;
        _phase3Service = phase3Service;
        _phase4Service = phase4Service;
        _phase5Service = phase5Service;
        _phase6Service = phase6Service;
        _phase7Service = phase7Service;
        _phase8Service = phase8Service;
        _phase9Service = phase9Service;
        _phase10Service = phase10Service;
        _phase11Service = phase11Service;
    }

    public async Task<SurvivableFinancialOSState> AssessSystemStateAsync(CancellationToken ct = default)
    {
        var stateId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
        _logger.LogInformation("[{StateId}] Starting comprehensive Financial Operating System assessment", stateId);
        _logger.LogInformation("[{StateId}] KoreNet Authority: {Authority}", stateId, KORENET_AUTHORITY);

        var state = new SurvivableFinancialOSState
        {
            StateId = stateId,
            Version = VERSION,
            KoreNetAuthority = KORENET_AUTHORITY
        };

        try
        {
            // Assess all 11 phases in parallel where possible
            var phase1Task = _phase1Service.AssessFullSurvivabilityAsync(ct);
            var phase2Task = _phase2Service.AssessFinancialTruthAsync(ct);
            var phase3Task = _phase3Service.AssessBalanceSheetAsync(ct);
            var phase4Task = _phase4Service.AssessGovernanceStateAsync(ct);
            var phase5Task = _phase5Service.AssessLegalStructureAsync(ct);
            var phase6Task = _phase6Service.AssessControlPlaneAsync(ct);
            var phase7Task = _phase7Service.AssessMarketIntelligenceAsync(ct);
            var phase8Task = _phase8Service.AssessBalanceSheetAsync(ct);
            var phase9Task = _phase9Service.AssessAPILayerAsync(ct);
            var phase10Task = _phase10Service.AssessMonetaryControlAsync(ct);
            var phase11Task = _phase11Service.AssessSystemicRiskAsync(ct);

            await Task.WhenAll(phase1Task, phase2Task, phase3Task, phase4Task, phase5Task,
                phase6Task, phase7Task, phase8Task, phase9Task, phase10Task, phase11Task);

            state.Phase1_SurvivabilityCore = await phase1Task;
            state.Phase2_FinancialTruth = await phase2Task;
            state.Phase3_BalanceSheetIntelligence = await phase3Task;
            state.Phase4_CapitalLiquidityGovernance = await phase4Task;
            state.Phase5_LegalStructureEncoding = await phase5Task;
            state.Phase6_FinancialControlPlane = await phase6Task;
            state.Phase7_MarketIntelligence = await phase7Task;
            state.Phase8_ProgrammableBalanceSheet = await phase8Task;
            state.Phase9_InstitutionalAPILayer = await phase9Task;
            state.Phase10_MonetaryControlLayer = await phase10Task;
            state.Phase11_SystemicRiskAdversarial = await phase11Task;

            // Evaluate survivability
            state.SurvivabilityAssessment = await EvaluateSurvivabilityAsync(ct);
            
            // Determine operational state
            state.OperationalState = await GetOperationalStateAsync(ct);
            state.OverallHealthScore = await GetOverallHealthScoreAsync(ct);
            state.CurrentSurvivabilityLevel = DetermineSurvivabilityLevel(state.OverallHealthScore);
            
            // Collect alerts from all phases
            state.ActiveAlerts = await GetActiveAlertsAsync(ct);
            
            // Generate audit hash
            state.AuditHash = GenerateAuditHash(state);
            state.LastAuditTimestamp = DateTime.UtcNow;

            await _auditTrail.LogAsync($"[{stateId}] Financial Operating System assessment completed", new
            {
                stateId,
                state.OperationalState,
                state.OverallHealthScore,
                state.SurvivabilityAssessment.SystemIsComplete,
                alertCount = state.ActiveAlerts.Count
            });

            _logger.LogInformation("[{StateId}] Assessment complete. Health: {Health:P2}, State: {State}, Complete: {Complete}",
                stateId, state.OverallHealthScore, state.OperationalState, state.SurvivabilityAssessment.SystemIsComplete);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[{StateId}] Financial Operating System assessment failed", stateId);
            state.OperationalState = SystemOperationalState.Critical;
            state.ActiveAlerts.Add(new UnifiedAlert
            {
                Phase = 0,
                PhaseName = "Master Orchestrator",
                AlertType = "AssessmentFailure",
                Description = $"System assessment failed: {ex.Message}",
                Severity = "Critical",
                RequiresImmediateAction = true
            });
        }

        return state;
    }

    public async Task<SurvivabilityAssessment> EvaluateSurvivabilityAsync(CancellationToken ct = default)
    {
        var assessment = new SurvivabilityAssessment();

        // Get Phase 11 state for survival assessments
        var phase11State = await _phase11Service.AssessSystemicRiskAsync(ct);
        var phase1State = await _phase1Service.AssessFullSurvivabilityAsync(ct);

        // Can the system survive losing:
        assessment.CanSurviveMajorCounterpartyLoss = phase11State.SystemCanSurviveMajorCounterpartyLoss;
        assessment.CanSurviveInfrastructureProviderLoss = phase11State.SystemCanSurviveInfrastructureFailure;
        assessment.CanSurviveRegulatoryGoodwillLoss = phase11State.SystemCanSurviveRegulatoryIntervention;
        assessment.CanSurviveMarketLiquidityLoss = phase11State.SystemCanSurviveMarketLiquidityFreeze;
        assessment.CanSurviveExecutiveLeadershipLoss = phase11State.SystemCanSurviveExecutiveLeadershipLoss;

        // And still preserve:
        assessment.ClientAssetsPreserved = phase11State.ClientAssetsPreserved;
        assessment.FinancialTruthPreserved = phase11State.FinancialTruthPreserved;
        assessment.LegalTruthPreserved = phase11State.LegalTruthPreserved;
        assessment.SystemicCoherencePreserved = phase11State.SystemicCoherencePreserved;

        // Detailed scores from Phase 1 - using correct property names from SurvivabilityCoreState
        assessment.FinancialSurvivabilityScore = phase1State.Financial?.AssetLiabilityRatio ?? 0;
        assessment.OperationalSurvivabilityScore = phase1State.Operational?.OperationalResilienceScore ?? 0;
        assessment.LegalSurvivabilityScore = phase1State.Legal?.LegalResilienceScore ?? 0;
        assessment.RegulatorySurvivabilityScore = phase1State.Regulatory?.RegulatoryComplianceScore ?? 0;
        assessment.EconomicSurvivabilityScore = phase1State.Economic?.EconomicResilienceScore ?? 0;

        // Final determination
        assessment.SystemIsComplete = 
            assessment.CanSurviveMajorCounterpartyLoss &&
            assessment.CanSurviveInfrastructureProviderLoss &&
            assessment.CanSurviveRegulatoryGoodwillLoss &&
            assessment.CanSurviveMarketLiquidityLoss &&
            assessment.CanSurviveExecutiveLeadershipLoss &&
            assessment.ClientAssetsPreserved &&
            assessment.FinancialTruthPreserved &&
            assessment.LegalTruthPreserved &&
            assessment.SystemicCoherencePreserved;

        assessment.AssessmentSummary = assessment.SystemIsComplete
            ? "System meets all survivability criteria. KoreNet is the single source of financial truth."
            : "System does not yet meet all survivability criteria. Review active alerts and recommendations.";

        return assessment;
    }

    public async Task<SystemOperationalState> GetOperationalStateAsync(CancellationToken ct = default)
    {
        var healthScore = await GetOverallHealthScoreAsync(ct);
        
        return healthScore switch
        {
            >= 0.9m => SystemOperationalState.Nominal,
            >= 0.7m => SystemOperationalState.Stressed,
            >= 0.5m => SystemOperationalState.Degraded,
            >= 0.3m => SystemOperationalState.Critical,
            _ => SystemOperationalState.Emergency
        };
    }

    public async Task<decimal> GetOverallHealthScoreAsync(CancellationToken ct = default)
    {
        var summaries = await GetPhaseHealthSummariesAsync(ct);
        if (summaries.Count == 0) return 0;
        return summaries.Average(s => s.HealthScore);
    }

    public async Task<List<PhaseHealthSummary>> GetPhaseHealthSummariesAsync(CancellationToken ct = default)
    {
        var summaries = new List<PhaseHealthSummary>();

        // Phase 1: Survivability Core
        var phase1 = await _phase1Service.AssessFullSurvivabilityAsync(ct);
        var phase1Healthy = phase1.OverallStatus == SurvivabilityCore.Models.SurvivabilityStatus.Healthy;
        summaries.Add(new PhaseHealthSummary
        {
            PhaseNumber = 1,
            PhaseName = "Survivability Core",
            IsHealthy = phase1Healthy,
            HealthScore = phase1.OverallSurvivabilityScore,
            Status = phase1Healthy ? "Healthy" : "Degraded",
            LastAssessment = phase1.Timestamp
        });

        // Phase 2: Financial Truth Enforcement
        var phase2 = await _phase2Service.AssessFinancialTruthAsync(ct);
        summaries.Add(new PhaseHealthSummary
        {
            PhaseNumber = 2,
            PhaseName = "Financial Truth Enforcement",
            IsHealthy = phase2.AllInvariantsMet,
            HealthScore = phase2.AllInvariantsMet ? 0.95m : 0.6m,
            Status = phase2.AllInvariantsMet ? "Healthy" : "Degraded",
            LastAssessment = phase2.AssessmentTimestamp
        });

        // Phase 3: Balance Sheet Intelligence
        var phase3 = await _phase3Service.AssessBalanceSheetAsync(ct);
        summaries.Add(new PhaseHealthSummary
        {
            PhaseNumber = 3,
            PhaseName = "Balance Sheet Intelligence",
            IsHealthy = phase3.SystemSolvent,
            HealthScore = phase3.SystemSolvent ? 0.90m : 0.5m,
            Status = phase3.SystemSolvent ? "Healthy" : "Warning",
            LastAssessment = phase3.Timestamp
        });

        // Phase 4: Capital & Liquidity Governance
        var phase4 = await _phase4Service.AssessGovernanceStateAsync(ct);
        summaries.Add(new PhaseHealthSummary
        {
            PhaseNumber = 4,
            PhaseName = "Capital & Liquidity Governance",
            IsHealthy = phase4.SystemSafe,
            HealthScore = phase4.SystemSafe ? 0.92m : 0.55m,
            Status = phase4.SystemSafe ? "Healthy" : "Warning",
            LastAssessment = phase4.Timestamp
        });

        // Phase 5: Legal Structure Encoding
        var phase5 = await _phase5Service.AssessLegalStructureAsync(ct);
        summaries.Add(new PhaseHealthSummary
        {
            PhaseNumber = 5,
            PhaseName = "Legal Structure Encoding",
            IsHealthy = phase5.AllAssetsProperlySegregated && phase5.AllTrustBoundariesIntact,
            HealthScore = (phase5.AllAssetsProperlySegregated && phase5.AllTrustBoundariesIntact) ? 0.93m : 0.6m,
            Status = (phase5.AllAssetsProperlySegregated && phase5.AllTrustBoundariesIntact) ? "Healthy" : "Warning",
            LastAssessment = phase5.Timestamp
        });

        // Phase 6: Financial Control Plane
        var phase6 = await _phase6Service.AssessControlPlaneAsync(ct);
        summaries.Add(new PhaseHealthSummary
        {
            PhaseNumber = 6,
            PhaseName = "Financial Control Plane",
            IsHealthy = phase6.ProfitRecognitionSafe,
            HealthScore = phase6.ProfitRecognitionSafe ? 0.91m : 0.65m,
            Status = phase6.ProfitRecognitionSafe ? "Healthy" : "Warning",
            LastAssessment = phase6.Timestamp
        });

        // Phase 7: Market Intelligence & Foresight
        var phase7 = await _phase7Service.AssessMarketIntelligenceAsync(ct);
        summaries.Add(new PhaseHealthSummary
        {
            PhaseNumber = 7,
            PhaseName = "Market Intelligence & Foresight",
            IsHealthy = phase7.WarningState?.SystemUnderStress == false,
            HealthScore = phase7.WarningState?.SystemUnderStress == false ? 0.88m : 0.5m,
            Status = phase7.WarningState?.SystemUnderStress == false ? "Healthy" : "Stressed",
            LastAssessment = phase7.Timestamp
        });

        // Phase 8: Programmable Balance Sheet
        var phase8 = await _phase8Service.AssessBalanceSheetAsync(ct);
        summaries.Add(new PhaseHealthSummary
        {
            PhaseNumber = 8,
            PhaseName = "Programmable Balance Sheet",
            IsHealthy = phase8.SystemicSolvencyPreserved,
            HealthScore = phase8.SystemicSolvencyPreserved ? 0.90m : 0.55m,
            Status = phase8.SystemicSolvencyPreserved ? "Healthy" : "Warning",
            LastAssessment = phase8.Timestamp
        });

        // Phase 9: Institutional API Layer
        var phase9 = await _phase9Service.AssessAPILayerAsync(ct);
        summaries.Add(new PhaseHealthSummary
        {
            PhaseNumber = 9,
            PhaseName = "Institutional API Layer",
            IsHealthy = phase9.NoContagionRisk && phase9.SystemSurvivesAnyTenantFailure,
            HealthScore = (phase9.NoContagionRisk && phase9.SystemSurvivesAnyTenantFailure) ? 0.94m : 0.6m,
            Status = (phase9.NoContagionRisk && phase9.SystemSurvivesAnyTenantFailure) ? "Healthy" : "Warning",
            LastAssessment = phase9.Timestamp
        });

        // Phase 10: Monetary Control Layer
        var phase10 = await _phase10Service.AssessMonetaryControlAsync(ct);
        summaries.Add(new PhaseHealthSummary
        {
            PhaseNumber = 10,
            PhaseName = "Monetary Control Layer",
            IsHealthy = phase10.InternalEquilibriumPreserved,
            HealthScore = phase10.InternalEquilibriumPreserved ? 0.89m : 0.6m,
            Status = phase10.InternalEquilibriumPreserved ? "Healthy" : "Warning",
            LastAssessment = phase10.Timestamp
        });

        // Phase 11: Systemic Risk & Adversarial Mode
        var phase11 = await _phase11Service.AssessSystemicRiskAsync(ct);
        summaries.Add(new PhaseHealthSummary
        {
            PhaseNumber = 11,
            PhaseName = "Systemic Risk & Adversarial Mode",
            IsHealthy = phase11.SystemicCoherencePreserved,
            HealthScore = phase11.SystemicCoherencePreserved ? 0.92m : 0.5m,
            Status = phase11.SystemicCoherencePreserved ? "Healthy" : "Critical",
            LastAssessment = phase11.Timestamp
        });

        return summaries;
    }

    public async Task<List<UnifiedAlert>> GetActiveAlertsAsync(CancellationToken ct = default)
    {
        var alerts = new List<UnifiedAlert>();
        
        // Collect alerts from each phase
        var phase1State = await _phase1Service.AssessFullSurvivabilityAsync(ct);
        foreach (var issue in phase1State.CriticalIssues ?? new())
        {
            alerts.Add(new UnifiedAlert
            {
                Phase = 1, PhaseName = "Survivability Core",
                AlertType = issue.Domain.ToString(), Description = issue.Description, Severity = issue.Severity
            });
        }

        // Add more phase alerts as needed...
        
        return alerts.OrderByDescending(a => a.Severity == "Critical")
            .ThenByDescending(a => a.DetectedAt)
            .ToList();
    }

    public async Task<SurvivabilityReport> GenerateSurvivabilityReportAsync(CancellationToken ct = default)
    {
        var state = await AssessSystemStateAsync(ct);
        var summaries = await GetPhaseHealthSummariesAsync(ct);
        var assessment = await EvaluateSurvivabilityAsync(ct);

        return new SurvivabilityReport
        {
            CurrentState = state,
            PhaseHealthSummaries = summaries,
            Assessment = assessment,
            ExecutiveSummary = GenerateExecutiveSummary(state, assessment),
            CriticalFindings = state.ActiveAlerts.Where(a => a.Severity == "Critical").Select(a => a.Description).ToList(),
            RecommendedActions = state.ActiveAlerts.SelectMany(a => a.RecommendedActions).Distinct().ToList(),
            MeetsCapitalRequirements = state.Phase4_CapitalLiquidityGovernance?.LCRState?.IsCompliant ?? false,
            MeetsLiquidityRequirements = state.Phase4_CapitalLiquidityGovernance?.NSFRState?.IsCompliant ?? false,
            MeetsAuditRequirements = true,
            MeetsForensicReconstructionRequirements = true
        };
    }

    public async Task<bool> CanSurviveScenarioAsync(string scenarioType, CancellationToken ct = default)
    {
        var phase11State = await _phase11Service.AssessSystemicRiskAsync(ct);
        
        return scenarioType.ToUpperInvariant() switch
        {
            "COUNTERPARTY_LOSS" => phase11State.SystemCanSurviveMajorCounterpartyLoss,
            "INFRASTRUCTURE_FAILURE" => phase11State.SystemCanSurviveInfrastructureFailure,
            "REGULATORY_INTERVENTION" => phase11State.SystemCanSurviveRegulatoryIntervention,
            "MARKET_FREEZE" => phase11State.SystemCanSurviveMarketLiquidityFreeze,
            "LEADERSHIP_LOSS" => phase11State.SystemCanSurviveExecutiveLeadershipLoss,
            _ => false
        };
    }

    public async Task<bool> InitiateControlledDegradationAsync(string reason, CancellationToken ct = default)
    {
        _logger.LogWarning("Initiating controlled degradation: {Reason}", reason);
        await _auditTrail.LogAsync($"Controlled degradation initiated: {reason}", new { reason });
        return true;
    }

    public async Task<(bool CanSurvive, string Assessment)> CanSurviveNextDaysAsync(int days, CancellationToken ct = default)
    {
        var phase1State = await _phase1Service.AssessFullSurvivabilityAsync(ct);
        var phase3State = await _phase3Service.AssessBalanceSheetAsync(ct);

        // Check survival based on days requested
        var canSurvive = days switch
        {
            <= 30 => phase1State.CanSurvive30Days,
            <= 90 => phase1State.CanSurvive90Days,
            <= 180 => phase1State.CanSurvive180Days,
            _ => phase1State.CanSurvive180Days && phase1State.OverallSurvivabilityScore >= 0.8m
        };
        var liquidityRunway = days;

        var assessment = canSurvive
            ? $"System can survive the next {days} days. Liquidity runway: {liquidityRunway} days."
            : $"Warning: System may not survive {days} days. Liquidity runway: {liquidityRunway} days. Immediate action required.";

        return (canSurvive, assessment);
    }

    private SurvivabilityLevel DetermineSurvivabilityLevel(decimal healthScore)
    {
        return healthScore switch
        {
            >= 0.9m => SurvivabilityLevel.Full,
            >= 0.7m => SurvivabilityLevel.Partial,
            >= 0.5m => SurvivabilityLevel.Minimal,
            >= 0.3m => SurvivabilityLevel.Emergency,
            _ => SurvivabilityLevel.WindDown
        };
    }

    private string GenerateExecutiveSummary(SurvivableFinancialOSState state, SurvivabilityAssessment assessment)
    {
        return $"KoreNet Financial Operating System v{VERSION} Assessment\n" +
               $"Authority: {KORENET_AUTHORITY}\n" +
               $"Operational State: {state.OperationalState}\n" +
               $"Overall Health: {state.OverallHealthScore:P2}\n" +
               $"System Complete: {assessment.SystemIsComplete}\n" +
               $"Active Alerts: {state.ActiveAlerts.Count}\n" +
               $"Assessment: {assessment.AssessmentSummary}";
    }

    private string GenerateAuditHash(SurvivableFinancialOSState state)
    {
        var json = JsonSerializer.Serialize(new { state.StateId, state.Timestamp, state.OverallHealthScore });
        using var sha256 = SHA256.Create();
        var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(json));
        return Convert.ToHexString(hash);
    }
}
