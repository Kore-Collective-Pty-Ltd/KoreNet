// SystemicRiskModels.cs
// Version 7.7.7 - Survivable Financial Operating System
// Phase 11: Systemic Risk & Adversarial Mode
// Contagion graphs, Reflexivity models, Panic dynamics, Regulatory intervention scenarios
// Support controlled degradation instead of chaotic collapse

using System;
using System.Collections.Generic;
using System.Security.Cryptography;

namespace Common.Fabric.SystemicRiskAdversarial.Models;

#region Enums

public enum ContagionType { Credit, Liquidity, Operational, Reputational, Market }
public enum PanicLevel { None, Low, Moderate, High, Extreme }
public enum DegradationMode { Normal, Controlled, Emergency, Critical, Survival }
public enum AdversarialScenario { BankRun, MarketFreeze, AssetSeizure, CourtInjunction, RegulatoryIntervention, CyberAttack }
public enum SystemState { Operational, Stressed, Degraded, Critical, ControlledWindDown }

#endregion

#region Contagion Graph Models

public class ContagionGraphState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public int TotalNodes { get; set; }
    public int TotalEdges { get; set; }
    public decimal MaxContagionProbability { get; set; }
    public decimal SystemicRiskScore { get; set; }
    
    public List<ContagionNode> Nodes { get; set; } = new();
    public List<ContagionEdge> Edges { get; set; } = new();
    public List<ContagionPath> CriticalPaths { get; set; } = new();
}

public class ContagionNode
{
    public string NodeId { get; set; } = string.Empty;
    public string NodeName { get; set; } = string.Empty;
    public string NodeType { get; set; } = string.Empty;
    public decimal Exposure { get; set; }
    public decimal Vulnerability { get; set; }
    public decimal Importance { get; set; }
    public bool IsSystemicallyImportant { get; set; }
}

public class ContagionEdge
{
    public string EdgeId { get; set; } = string.Empty;
    public string FromNodeId { get; set; } = string.Empty;
    public string ToNodeId { get; set; } = string.Empty;
    public ContagionType Type { get; set; }
    public decimal Probability { get; set; }
    public decimal ImpactMagnitude { get; set; }
}

public class ContagionPath
{
    public string PathId { get; set; } = string.Empty;
    public List<string> NodeSequence { get; set; } = new();
    public decimal TotalProbability { get; set; }
    public decimal TotalImpact { get; set; }
    public string Description { get; set; } = string.Empty;
}

#endregion

#region Reflexivity Models

public class ReflexivityState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal ReflexivityIndex { get; set; }
    public decimal FeedbackStrength { get; set; }
    public bool PositiveFeedbackActive { get; set; }
    public bool NegativeFeedbackActive { get; set; }
    
    public List<FeedbackLoop> ActiveLoops { get; set; } = new();
    public List<ReflexivityTrigger> Triggers { get; set; } = new();
}

public class FeedbackLoop
{
    public string LoopId { get; set; } = string.Empty;
    public string LoopName { get; set; } = string.Empty;
    public string LoopType { get; set; } = string.Empty;
    public decimal Strength { get; set; }
    public List<string> Components { get; set; } = new();
    public bool IsStabilizing { get; set; }
}

public class ReflexivityTrigger
{
    public string TriggerId { get; set; } = string.Empty;
    public string TriggerName { get; set; } = string.Empty;
    public decimal ThresholdValue { get; set; }
    public decimal CurrentValue { get; set; }
    public bool IsTriggered { get; set; }
    public string Consequence { get; set; } = string.Empty;
}

#endregion

#region Panic Dynamics Models

public class PanicDynamicsState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public PanicLevel CurrentPanicLevel { get; set; }
    public decimal PanicIndex { get; set; }
    public decimal WithdrawalRate { get; set; }
    public decimal ConfidenceIndex { get; set; }
    
    public List<PanicIndicator> Indicators { get; set; } = new();
    public List<PanicMitigation> Mitigations { get; set; } = new();
}

public class PanicIndicator
{
    public string IndicatorId { get; set; } = string.Empty;
    public string IndicatorName { get; set; } = string.Empty;
    public decimal Value { get; set; }
    public decimal Threshold { get; set; }
    public decimal Weight { get; set; }
    public bool IsAlarming { get; set; }
}

public class PanicMitigation
{
    public string MitigationId { get; set; } = string.Empty;
    public string MitigationName { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public PanicLevel TriggerLevel { get; set; }
    public bool IsActive { get; set; }
    public decimal Effectiveness { get; set; }
}

#endregion

#region Adversarial Scenario Models

public class AdversarialScenarioState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public List<AdversarialScenarioDefinition> Scenarios { get; set; } = new();
    public List<ScenarioSimulation> RecentSimulations { get; set; } = new();
    public string MostLikelyScenario { get; set; } = string.Empty;
    public decimal WorstCaseLoss { get; set; }
}

public class AdversarialScenarioDefinition
{
    public string ScenarioId { get; set; } = string.Empty;
    public string ScenarioName { get; set; } = string.Empty;
    public AdversarialScenario Type { get; set; }
    public decimal Probability { get; set; }
    public decimal ImpactSeverity { get; set; }
    public decimal ExpectedLoss { get; set; }
    public List<string> TriggerConditions { get; set; } = new();
    public List<string> ResponseActions { get; set; } = new();
}

public class ScenarioSimulation
{
    public string SimulationId { get; set; } = string.Empty;
    public string ScenarioId { get; set; } = string.Empty;
    public DateTime SimulationDate { get; set; }
    public decimal SimulatedLoss { get; set; }
    public bool SystemSurvived { get; set; }
    public List<string> LessonsLearned { get; set; } = new();
}

#endregion

#region Controlled Degradation Models

public class ControlledDegradationState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public DegradationMode CurrentMode { get; set; }
    public SystemState SystemState { get; set; }
    public decimal SystemHealthScore { get; set; }
    public bool ControlledWindDownActive { get; set; }
    
    public List<DegradationLevel> Levels { get; set; } = new();
    public List<DegradationAction> ActiveActions { get; set; } = new();
    public List<string> PreservedCapabilities { get; set; } = new();
}

public class DegradationLevel
{
    public string LevelId { get; set; } = string.Empty;
    public DegradationMode Mode { get; set; }
    public decimal TriggerThreshold { get; set; }
    public List<string> DisabledCapabilities { get; set; } = new();
    public List<string> PreservedCapabilities { get; set; } = new();
    public string Description { get; set; } = string.Empty;
}

public class DegradationAction
{
    public string ActionId { get; set; } = string.Empty;
    public string ActionName { get; set; } = string.Empty;
    public DegradationMode RequiredMode { get; set; }
    public string Description { get; set; } = string.Empty;
    public bool IsExecuted { get; set; }
    public DateTime? ExecutedAt { get; set; }
}

#endregion

#region Systemic Risk & Adversarial State

public class SystemicRiskAdversarialState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public ContagionGraphState ContagionState { get; set; } = new();
    public ReflexivityState ReflexivityState { get; set; } = new();
    public PanicDynamicsState PanicState { get; set; } = new();
    public AdversarialScenarioState ScenarioState { get; set; } = new();
    public ControlledDegradationState DegradationState { get; set; } = new();
    
    public bool SystemCanSurviveMajorCounterpartyLoss { get; set; }
    public bool SystemCanSurviveInfrastructureFailure { get; set; }
    public bool SystemCanSurviveRegulatoryIntervention { get; set; }
    public bool SystemCanSurviveMarketLiquidityFreeze { get; set; }
    public bool SystemCanSurviveExecutiveLeadershipLoss { get; set; }
    
    public bool ClientAssetsPreserved { get; set; }
    public bool FinancialTruthPreserved { get; set; }
    public bool LegalTruthPreserved { get; set; }
    public bool SystemicCoherencePreserved { get; set; }
    
    public List<SystemicRiskAlert> Alerts { get; set; } = new();
}

public class SystemicRiskAlert
{
    public string AlertId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant();
    public string AlertType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public List<string> RecommendedActions { get; set; } = new();
}

#endregion
