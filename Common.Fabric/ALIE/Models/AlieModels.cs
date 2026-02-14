using System;
using System.Collections.Generic;
using System.Security.Cryptography;

namespace Common.Fabric.ALIE.Models;

#region Enums

public enum AlieEngineMode
{
    Production,
    Simulation,
    DryRun
}

public enum RebalanceFrequency
{
    RealTime,
    Minute,
    Hourly,
    Daily
}

public enum MarketCondition
{
    Normal,
    Volatile,
    Stressed
}

public enum Aggressiveness
{
    Defensive,
    Low,
    Medium,
    High
}

public enum HardLimitAction
{
    TerminateStrategy,
    ImmediateRebalance,
    ReduceExposure
}

public enum FailoverAction
{
    SwitchSource,
    RevertToSafeStrategy,
    HaltEngine
}

public enum ConflictResolutionMethod
{
    WeightedScoring,
    PriorityBased,
    PreserveLiquidity
}

public enum LiquiditySourceType
{
    FundingLine,
    CreditFacility,
    Repo,
    CentralBank
}

public enum AlieDecisionPriority
{
    Solvency,
    Liquidity,
    CapitalPreservation,
    YieldOptimization
}

public enum ConfigChangeType
{
    Create,
    UpdateTargets,
    UpdateConstraints,
    UpdateRiskPolicy,
    UpdateExecution,
    UpdateMonitoring,
    UpdateDataSources,
    FullReplace
}

public enum ApprovalStatus
{
    Pending,
    FirstApproval,
    Approved,
    Rejected
}

#endregion

#region Liquidity Objective Configuration

public class LiquidityObjectiveConfig
{
    public string ObjectiveId { get; set; } = string.Empty;
    public string Entity { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
    public LiquidityTargets Targets { get; set; } = new();
    public LiquidityConstraints Constraints { get; set; } = new();
    public RiskPolicy RiskPolicy { get; set; } = new();
    public List<DataSourceConfig> DataSources { get; set; } = new();
    public ExecutionConfig Execution { get; set; } = new();
    public MonitoringConfig Monitoring { get; set; } = new();
    public string? OptimizationStrategy { get; set; }
    public List<LiquiditySource>? LiquiditySources { get; set; }
    public Dictionary<string, RegulatoryProfile>? RegulatoryProfiles { get; set; }
}

public class LiquidityTargets
{
    public decimal MinimumBuffer { get; set; }
    public OptimalRange OptimalRange { get; set; } = new();
    public decimal MaxIdle { get; set; }
}

public class OptimalRange
{
    public decimal Low { get; set; }
    public decimal High { get; set; }
}

public class LiquidityConstraints
{
    public string Jurisdiction { get; set; } = string.Empty;
    public List<LiquidityLockup> LiquidityLockups { get; set; } = new();
    public List<CounterpartyLimit> CounterpartyLimits { get; set; } = new();
}

public class LiquidityLockup
{
    public string Instrument { get; set; } = string.Empty;
    public int DurationDays { get; set; }
}

public class CounterpartyLimit
{
    public string Name { get; set; } = string.Empty;
    public decimal Limit { get; set; }
}

public class RiskPolicy
{
    public decimal MaxVar { get; set; }
    public decimal StressThreshold { get; set; }
    public decimal VolatilityCap { get; set; }
}

public class DataSourceConfig
{
    public string Name { get; set; } = string.Empty;
    public string Type { get; set; } = string.Empty;
    public int LatencyMs { get; set; }
}

public class ExecutionConfig
{
    public List<string> AllowedInstruments { get; set; } = new();
    public RebalanceFrequency RebalanceFrequency { get; set; }
    public decimal TransactionCostLimit { get; set; }
}

public class MonitoringConfig
{
    public AlertThresholds AlertThresholds { get; set; } = new();
    public RebalanceFrequency ReportingInterval { get; set; }
}

public class AlertThresholds
{
    public decimal LiquidityDropPct { get; set; }
    public bool RiskBreach { get; set; }
}

public class LiquiditySource
{
    public string Name { get; set; } = string.Empty;
    public LiquiditySourceType Type { get; set; }
    public decimal Capacity { get; set; }
    public string Currency { get; set; } = string.Empty;
}

public class RegulatoryProfile
{
    public string Jurisdiction { get; set; } = string.Empty;
    public string Framework { get; set; } = string.Empty;
    public bool LcrRequired { get; set; }
    public bool NsfrRequired { get; set; }
    public string ReportingFrequency { get; set; } = string.Empty;
}

#endregion

#region Policy Ruleset

public class AliePolicyRuleset
{
    public string Version { get; set; } = "1.0";
    public string Engine { get; set; } = "ALIE";
    public string Mode { get; set; } = "production";
    public PolicyPermissions Permissions { get; set; } = new();
    public List<string> Prohibitions { get; set; } = new();
    public PolicyRiskControls RiskControls { get; set; } = new();
    public PolicyDecisionLogic DecisionLogic { get; set; } = new();
    public PolicyExecutionRules ExecutionRules { get; set; } = new();
    public Dictionary<string, MarketConditionPolicy> MarketConditions { get; set; } = new();
    public PolicyFailover Failover { get; set; } = new();
    public PolicyAudit Audit { get; set; } = new();
    public PolicyGovernance Governance { get; set; } = new();
    public PolicySecurity Security { get; set; } = new();
    public PolicyLearning Learning { get; set; } = new();
    public List<string> ShutdownConditions { get; set; } = new();
}

public class PolicyPermissions
{
    public bool AutonomousExecution { get; set; }
    public bool ExternalApiCalls { get; set; }
    public bool SelfRebalancing { get; set; }
    public bool StrategySwitching { get; set; }
}

public class PolicyRiskControls
{
    public PolicyHardLimits HardLimits { get; set; } = new();
    public PolicySoftLimits SoftLimits { get; set; } = new();
}

public class PolicyHardLimits
{
    public string MaxVarBreach { get; set; } = "terminate_strategy";
    public string LiquidityFloorBreach { get; set; } = "immediate_rebalance";
    public string VolatilityCapBreach { get; set; } = "reduce_exposure";
}

public class PolicySoftLimits
{
    public decimal DrawdownWarningPct { get; set; } = 5m;
    public decimal ConcentrationWarningPct { get; set; } = 25m;
}

public class PolicyDecisionLogic
{
    public List<string> PriorityOrder { get; set; } = new();
    public PolicyConflictResolution ConflictResolution { get; set; } = new();
}

public class PolicyConflictResolution
{
    public string Method { get; set; } = "weighted_scoring";
    public string Fallback { get; set; } = "preserve_liquidity";
}

public class PolicyExecutionRules
{
    public bool TradeBatching { get; set; } = true;
    public int MaxTradesPerCycle { get; set; } = 20;
    public decimal SlippageTolerancePct { get; set; } = 0.5m;
    public int ExecutionTimeoutMs { get; set; } = 3000;
}

public class MarketConditionPolicy
{
    public string Aggressiveness { get; set; } = "medium";
    public decimal RebalanceThresholdPct { get; set; } = 3m;
    public List<string>? AllowedActions { get; set; }
}

public class PolicyFailover
{
    public DataSourceFailoverPolicy DataSourceFailure { get; set; } = new();
    public ModelConfidencePolicy ModelConfidenceDrop { get; set; } = new();
}

public class DataSourceFailoverPolicy
{
    public string Action { get; set; } = "switch_source";
    public int MaxFailures { get; set; } = 3;
}

public class ModelConfidencePolicy
{
    public decimal Threshold { get; set; } = 0.6m;
    public string Action { get; set; } = "revert_to_safe_strategy";
}

public class PolicyAudit
{
    public string Logging { get; set; } = "full";
    public int RetainDays { get; set; } = 3650;
    public string Explainability { get; set; } = "required";
    public bool DecisionTrace { get; set; } = true;
}

public class PolicyGovernance
{
    public bool HumanOverride { get; set; } = true;
    public List<string> OverrideRoles { get; set; } = new();
}

public class PolicySecurity
{
    public string Authentication { get; set; } = "multi_factor";
    public string Encryption { get; set; } = "required";
    public int KeyRotationDays { get; set; } = 30;
}

public class PolicyLearning
{
    public bool AdaptiveModels { get; set; } = true;
    public int RetrainIntervalHours { get; set; } = 12;
    public string DriftDetection { get; set; } = "enabled";
}

#endregion

#region Config Registry

public class AlieConfigVersion
{
    public string VersionId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public string ObjectiveId { get; set; } = string.Empty;
    public int VersionNumber { get; set; }
    public ConfigChangeType ChangeType { get; set; }
    public string ChangedBy { get; set; } = string.Empty;
    public string ChangeReason { get; set; } = string.Empty;
    public LiquidityObjectiveConfig Config { get; set; } = new();
    public AliePolicyRuleset Policy { get; set; } = new();
    public string ConfigHash { get; set; } = string.Empty;
    public ApprovalStatus ApprovalStatus { get; set; } = ApprovalStatus.Pending;
    public string? FirstApprover { get; set; }
    public DateTime? FirstApprovalTime { get; set; }
    public string? SecondApprover { get; set; }
    public DateTime? SecondApprovalTime { get; set; }
    public bool IsActive { get; set; }
}

#endregion

#region Validation

public class AlieValidationResult
{
    public string ValidationId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public bool IsValid { get; set; }
    public bool SchemaValid { get; set; }
    public bool PolicyValid { get; set; }
    public bool CrossValidationPassed { get; set; }
    public List<AlieValidationError> Errors { get; set; } = new();
    public List<AlieValidationWarning> Warnings { get; set; } = new();
}

public class AlieValidationError
{
    public string Code { get; set; } = string.Empty;
    public string Field { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public string Severity { get; set; } = "error";
}

public class AlieValidationWarning
{
    public string Code { get; set; } = string.Empty;
    public string Field { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
}

#endregion

#region Engine State

public class AlieEngineState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    public AlieEngineMode Mode { get; set; }
    public bool IsRunning { get; set; }
    public string ActiveObjectiveId { get; set; } = string.Empty;
    public int ActiveConfigVersion { get; set; }
    public MarketCondition CurrentMarketCondition { get; set; }
    public decimal CurrentLiquidity { get; set; }
    public decimal CurrentVar { get; set; }
    public decimal CurrentVolatility { get; set; }
    public int TradesExecutedThisCycle { get; set; }
    public int DataSourceFailureCount { get; set; }
    public decimal ModelConfidence { get; set; } = 1.0m;
    public List<string> ActiveAlerts { get; set; } = new();
    public List<AlieDecisionRecord> RecentDecisions { get; set; } = new();
    public bool ShutdownTriggered { get; set; }
    public string? ShutdownReason { get; set; }
}

public class AlieDecisionRecord
{
    public string DecisionId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string DecisionType { get; set; } = string.Empty;
    public string Rationale { get; set; } = string.Empty;
    public string Outcome { get; set; } = string.Empty;
    public Dictionary<string, object> Parameters { get; set; } = new();
    public List<string> TriggeredRules { get; set; } = new();
    public AlieDecisionPriority Priority { get; set; }
}

#endregion
