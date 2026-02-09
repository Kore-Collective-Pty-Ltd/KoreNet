// SurvivableFinancialOSModels.cs
// Version 7.7.7 - Survivable Financial Operating System
// Master Orchestrator Models - Unified State Across All 11 Phases
// KoreNet is the single source of truth for all financial data, ledger states, and transaction records

using System;
using System.Collections.Generic;
using Common.Fabric.SurvivabilityCore.Models;
using Common.Fabric.FinancialTruthEnforcement.Models;
using Common.Fabric.BalanceSheetIntelligence.Models;
using Common.Fabric.CapitalLiquidityGovernance.Models;
using Common.Fabric.LegalStructureEncoding.Models;
using Common.Fabric.FinancialControlPlane.Models;
using Common.Fabric.MarketIntelligence.Models;
using Common.Fabric.ProgrammableBalanceSheet.Models;
using Common.Fabric.InstitutionalAPILayer.Models;
using Common.Fabric.MonetaryControlLayer.Models;
using Common.Fabric.SystemicRiskAdversarial.Models;
using System.Security.Cryptography;

namespace Common.Fabric.SurvivableFinancialOS.Models;

#region Enums

public enum SystemOperationalState
{
    Nominal,
    Stressed,
    Degraded,
    Critical,
    ControlledWindDown,
    Emergency
}

public enum SurvivabilityLevel
{
    Full,
    Partial,
    Minimal,
    Emergency,
    WindDown
}

#endregion

#region Master State Model

public class SurvivableFinancialOSState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    public string KoreNetAuthority { get; set; } = "SINGLE_SOURCE_OF_TRUTH";
    
    // Phase States
    public SurvivabilityCoreState Phase1_SurvivabilityCore { get; set; } = new();
    public FinancialTruthState Phase2_FinancialTruth { get; set; } = new();
    public BalanceSheetIntelligenceState Phase3_BalanceSheetIntelligence { get; set; } = new();
    public CapitalLiquidityGovernanceState Phase4_CapitalLiquidityGovernance { get; set; } = new();
    public LegalStructureState Phase5_LegalStructureEncoding { get; set; } = new();
    public FinancialControlPlaneState Phase6_FinancialControlPlane { get; set; } = new();
    public MarketIntelligenceState Phase7_MarketIntelligence { get; set; } = new();
    public ProgrammableBalanceSheetState Phase8_ProgrammableBalanceSheet { get; set; } = new();
    public InstitutionalAPILayerState Phase9_InstitutionalAPILayer { get; set; } = new();
    public MonetaryControlLayerState Phase10_MonetaryControlLayer { get; set; } = new();
    public SystemicRiskAdversarialState Phase11_SystemicRiskAdversarial { get; set; } = new();
    
    // Unified Survivability Assessment
    public SystemOperationalState OperationalState { get; set; }
    public SurvivabilityLevel CurrentSurvivabilityLevel { get; set; }
    public decimal OverallHealthScore { get; set; }
    
    // Final Success Criteria (from Master Prompt)
    public SurvivabilityAssessment SurvivabilityAssessment { get; set; } = new();
    
    // Active Alerts Across All Phases
    public List<UnifiedAlert> ActiveAlerts { get; set; } = new();
    
    // Audit Trail
    public string AuditHash { get; set; } = string.Empty;
    public DateTime LastAuditTimestamp { get; set; } = DateTime.UtcNow;
}

#endregion

#region Survivability Assessment

public class SurvivabilityAssessment
{
    public string AssessmentId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime AssessmentTimestamp { get; set; } = DateTime.UtcNow;
    
    // Can the system survive losing:
    public bool CanSurviveMajorCounterpartyLoss { get; set; }
    public bool CanSurviveInfrastructureProviderLoss { get; set; }
    public bool CanSurviveRegulatoryGoodwillLoss { get; set; }
    public bool CanSurviveMarketLiquidityLoss { get; set; }
    public bool CanSurviveExecutiveLeadershipLoss { get; set; }
    
    // And still preserve:
    public bool ClientAssetsPreserved { get; set; }
    public bool FinancialTruthPreserved { get; set; }
    public bool LegalTruthPreserved { get; set; }
    public bool SystemicCoherencePreserved { get; set; }
    
    // Overall Assessment
    public bool SystemIsComplete { get; set; }
    public string AssessmentSummary { get; set; } = string.Empty;
    
    // Detailed Scores
    public decimal FinancialSurvivabilityScore { get; set; }
    public decimal OperationalSurvivabilityScore { get; set; }
    public decimal LegalSurvivabilityScore { get; set; }
    public decimal RegulatorySurvivabilityScore { get; set; }
    public decimal EconomicSurvivabilityScore { get; set; }
}

#endregion

#region Unified Alert

public class UnifiedAlert
{
    public string AlertId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant();
    public int Phase { get; set; }
    public string PhaseName { get; set; } = string.Empty;
    public string AlertType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public List<string> RecommendedActions { get; set; } = new();
    public bool RequiresImmediateAction { get; set; }
}

#endregion

#region Phase Health Summary

public class PhaseHealthSummary
{
    public int PhaseNumber { get; set; }
    public string PhaseName { get; set; } = string.Empty;
    public bool IsHealthy { get; set; }
    public decimal HealthScore { get; set; }
    public int AlertCount { get; set; }
    public int CriticalAlertCount { get; set; }
    public string Status { get; set; } = string.Empty;
    public DateTime LastAssessment { get; set; }
}

#endregion

#region Survivability Report

public class SurvivabilityReport
{
    public string ReportId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public SurvivableFinancialOSState CurrentState { get; set; } = new();
    public List<PhaseHealthSummary> PhaseHealthSummaries { get; set; } = new();
    public SurvivabilityAssessment Assessment { get; set; } = new();
    
    public string ExecutiveSummary { get; set; } = string.Empty;
    public List<string> CriticalFindings { get; set; } = new();
    public List<string> RecommendedActions { get; set; } = new();
    
    // Regulatory Compliance
    public bool MeetsCapitalRequirements { get; set; }
    public bool MeetsLiquidityRequirements { get; set; }
    public bool MeetsAuditRequirements { get; set; }
    public bool MeetsForensicReconstructionRequirements { get; set; }
}

#endregion
