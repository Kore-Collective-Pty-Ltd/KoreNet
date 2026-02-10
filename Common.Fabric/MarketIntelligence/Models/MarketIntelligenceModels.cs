// MarketIntelligenceModels.cs
// Version 7.7.7 - Survivable Financial Operating System
// Phase 7: Market Intelligence & Foresight
// Real-time exposure analysis, Predictive stress detection, Capital cliff identification, Early warning systems

using System;
using System.Collections.Generic;
using System.Security.Cryptography;

namespace Common.Fabric.MarketIntelligence.Models;

#region Enums

public enum ExposureType { Credit, Market, Liquidity, Operational, Counterparty, Concentration, FX, Interest }
public enum RiskLevel { Low, Medium, High, Critical, Extreme }
public enum WarningType { CapitalCliff, LiquidityDrain, ConcentrationRisk, CounterpartyDefault, MarketStress, RegulatoryBreach }
public enum StressScenarioType { MarketCrash, CounterpartyDefault, LiquidityFreeze, RegulatoryAction, CyberAttack, Pandemic }

#endregion

#region Exposure Analysis Models

public class ExposureAnalysisState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal TotalExposure { get; set; }
    public decimal NetExposure { get; set; }
    public Dictionary<ExposureType, decimal> ExposureByType { get; set; } = new();
    public Dictionary<string, decimal> ExposureByCounterparty { get; set; } = new();
    public Dictionary<string, decimal> ExposureByAssetClass { get; set; } = new();
    public List<ExposureConcentration> Concentrations { get; set; } = new();
    public RiskLevel OverallRiskLevel { get; set; }
}

public class ExposureConcentration
{
    public string ConcentrationId { get; set; } = string.Empty;
    public string ConcentrationType { get; set; } = string.Empty;
    public string Entity { get; set; } = string.Empty;
    public decimal ExposureAmount { get; set; }
    public decimal ConcentrationPercent { get; set; }
    public decimal Limit { get; set; }
    public bool IsBreached { get; set; }
}

#endregion

#region Predictive Stress Models

public class PredictiveStressState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public List<StressScenario> ActiveScenarios { get; set; } = new();
    public List<StressPrediction> Predictions { get; set; } = new();
    public decimal ProbabilityOfStress30Days { get; set; }
    public decimal ProbabilityOfStress90Days { get; set; }
    public string MostLikelyStressEvent { get; set; } = string.Empty;
}

public class StressScenario
{
    public string ScenarioId { get; set; } = string.Empty;
    public string ScenarioName { get; set; } = string.Empty;
    public StressScenarioType Type { get; set; }
    public decimal Probability { get; set; }
    public decimal ImpactSeverity { get; set; }
    public decimal ExpectedLoss { get; set; }
    public List<string> TriggerConditions { get; set; } = new();
    public List<string> MitigationActions { get; set; } = new();
}

public class StressPrediction
{
    public string PredictionId { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public decimal Probability { get; set; }
    public DateTime PredictedDate { get; set; }
    public decimal ConfidenceLevel { get; set; }
    public List<string> LeadingIndicators { get; set; } = new();
}

#endregion

#region Capital Cliff Models

public class CapitalCliffState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public List<CapitalCliff> IdentifiedCliffs { get; set; } = new();
    public decimal NearestCliffDistance { get; set; }
    public DateTime? NearestCliffDate { get; set; }
    public decimal BufferToNearestCliff { get; set; }
    public bool IsApproachingCliff { get; set; }
}

public class CapitalCliff
{
    public string CliffId { get; set; } = string.Empty;
    public string CliffType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public decimal TriggerLevel { get; set; }
    public decimal CurrentLevel { get; set; }
    public decimal DistanceToCliff { get; set; }
    public DateTime? EstimatedTriggerDate { get; set; }
    public List<string> Consequences { get; set; } = new();
    public List<string> PreventiveActions { get; set; } = new();
}

#endregion

#region Early Warning Models

public class EarlyWarningState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public List<EarlyWarning> ActiveWarnings { get; set; } = new();
    public int TotalWarnings { get; set; }
    public int CriticalWarnings { get; set; }
    public int HighWarnings { get; set; }
    public bool SystemUnderStress { get; set; }
}

public class EarlyWarning
{
    public string WarningId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant();
    public WarningType Type { get; set; }
    public RiskLevel Severity { get; set; }
    public string Description { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public decimal CurrentValue { get; set; }
    public decimal ThresholdValue { get; set; }
    public decimal TimeToImpact { get; set; }
    public List<string> RecommendedActions { get; set; } = new();
}

#endregion

#region Market Intelligence State

public class MarketIntelligenceState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public ExposureAnalysisState ExposureState { get; set; } = new();
    public PredictiveStressState StressState { get; set; } = new();
    public CapitalCliffState CliffState { get; set; } = new();
    public EarlyWarningState WarningState { get; set; } = new();
    
    public string WhatBreaksFirst { get; set; } = string.Empty;
    public DateTime? WhenItBreaks { get; set; }
    public decimal ConfidenceLevel { get; set; }
    public List<string> CriticalActions { get; set; } = new();
}

#endregion
