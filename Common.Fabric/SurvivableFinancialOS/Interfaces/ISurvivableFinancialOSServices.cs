// ISurvivableFinancialOSServices.cs
// Version 77777.7.7 - Survivable Financial Operating System
// Master Orchestrator Interfaces

using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.SurvivableFinancialOS.Models;

namespace Common.Fabric.SurvivableFinancialOS.Interfaces;

public interface ISurvivableFinancialOSService
{
    /// <summary>
    /// Performs a comprehensive assessment of all 11 phases of the Financial Operating System.
    /// KoreNet is the single source of truth for all financial data.
    /// </summary>
    Task<SurvivableFinancialOSState> AssessSystemStateAsync(CancellationToken ct = default);
    
    /// <summary>
    /// Evaluates the final success criteria from the Master Prompt.
    /// The system is complete when it can lose major counterparties, infrastructure providers,
    /// regulatory goodwill, market liquidity, executive leadership and still preserve
    /// client assets, financial truth, legal truth, and systemic coherence.
    /// </summary>
    Task<SurvivabilityAssessment> EvaluateSurvivabilityAsync(CancellationToken ct = default);
    
    /// <summary>
    /// Gets the current operational state of the system.
    /// </summary>
    Task<SystemOperationalState> GetOperationalStateAsync(CancellationToken ct = default);
    
    /// <summary>
    /// Gets the overall health score (0.0 to 1.0) across all phases.
    /// </summary>
    Task<decimal> GetOverallHealthScoreAsync(CancellationToken ct = default);
    
    /// <summary>
    /// Gets health summaries for each of the 11 phases.
    /// </summary>
    Task<List<PhaseHealthSummary>> GetPhaseHealthSummariesAsync(CancellationToken ct = default);
    
    /// <summary>
    /// Gets all active alerts across all phases.
    /// </summary>
    Task<List<UnifiedAlert>> GetActiveAlertsAsync(CancellationToken ct = default);
    
    /// <summary>
    /// Generates a comprehensive survivability report suitable for regulatory submission.
    /// </summary>
    Task<SurvivabilityReport> GenerateSurvivabilityReportAsync(CancellationToken ct = default);
    
    /// <summary>
    /// Checks if the system can survive a specific stress scenario.
    /// </summary>
    Task<bool> CanSurviveScenarioAsync(string scenarioType, CancellationToken ct = default);
    
    /// <summary>
    /// Initiates controlled degradation if system health falls below threshold.
    /// </summary>
    Task<bool> InitiateControlledDegradationAsync(string reason, CancellationToken ct = default);
    
    /// <summary>
    /// Answers the core survivability question: "Can we survive the next N days if conditions worsen?"
    /// </summary>
    Task<(bool CanSurvive, string Assessment)> CanSurviveNextDaysAsync(int days, CancellationToken ct = default);
}
