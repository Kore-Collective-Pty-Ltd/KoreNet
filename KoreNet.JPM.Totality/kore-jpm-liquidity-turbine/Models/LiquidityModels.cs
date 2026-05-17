using System;
using System.Collections.Generic;

namespace KoreNet.JPM.LiquidityTurbine.Models
{
    public enum AllocationStatus
    {
        Active,
        Released,
        Expired,
        Cancelled
    }

    public enum TransferStatus
    {
        Pending,
        Processing,
        Completed,
        Failed,
        Reversed
    }

    public enum NodeStatus
    {
        Active,
        Inactive,
        Maintenance,
        Disconnected
    }

    public enum MessagePriority
    {
        Low,
        Normal,
        High,
        Critical
    }

    public class LiquidityStatus
    {
        public string AccountId { get; set; } = string.Empty;
        public decimal TotalLiquidity { get; set; }
        public decimal AvailableLiquidity { get; set; }
        public decimal ReservedLiquidity { get; set; }
        public decimal PendingInflows { get; set; }
        public decimal PendingOutflows { get; set; }
        public decimal LiquidityRatio { get; set; }
        public Dictionary<string, CurrencyLiquidity> CurrencyBreakdown { get; set; } = new();
        public DateTime LastUpdated { get; set; }
    }

    public class CurrencyLiquidity
    {
        public string Currency { get; set; } = string.Empty;
        public decimal Available { get; set; }
        public decimal Reserved { get; set; }
        public decimal Pending { get; set; }
    }

    public class LiquidityStatusResult
    {
        public bool Success { get; set; }
        public string AccountId { get; set; } = string.Empty;
        public LiquidityStatus? Status { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class LiquidityAllocationRequest
    {
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Purpose { get; set; } = string.Empty;
        public string? TransactionId { get; set; }
        public DateTime? ExpiresAt { get; set; }
    }

    public class LiquidityAllocation
    {
        public string AllocationId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Purpose { get; set; } = string.Empty;
        public string? TransactionId { get; set; }
        public DateTime AllocatedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public AllocationStatus Status { get; set; }
    }

    public class LiquidityAllocationResult
    {
        public bool Success { get; set; }
        public string AllocationId { get; set; } = string.Empty;
        public LiquidityAllocation? Allocation { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class LiquidityTransferRequest
    {
        public string SourceAccountId { get; set; } = string.Empty;
        public string TargetAccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? Reason { get; set; }
    }

    public class LiquidityTransfer
    {
        public string TransferId { get; set; } = string.Empty;
        public string SourceAccountId { get; set; } = string.Empty;
        public string TargetAccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? Reason { get; set; }
        public DateTime TransferredAt { get; set; }
        public TransferStatus Status { get; set; }
    }

    public class LiquidityTransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public LiquidityTransfer? Transfer { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class LiquidityForecastRequest
    {
        public string AccountId { get; set; } = string.Empty;
        public int ForecastDays { get; set; } = 30;
        public string? Currency { get; set; }
    }

    public class LiquidityForecast
    {
        public string ForecastId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
        public int ForecastDays { get; set; }
        public List<DailyForecast> DailyForecasts { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
        public decimal Confidence { get; set; }
    }

    public class DailyForecast
    {
        public DateTime Date { get; set; }
        public decimal OpeningBalance { get; set; }
        public decimal ExpectedInflows { get; set; }
        public decimal ExpectedOutflows { get; set; }
        public decimal ProjectedBalance { get; set; }
        public decimal MinimumRequired { get; set; }
        public decimal Surplus { get; set; }
    }

    public class LiquidityForecastResult
    {
        public bool Success { get; set; }
        public string ForecastId { get; set; } = string.Empty;
        public LiquidityForecast? Forecast { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class StressTestRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string Scenario { get; set; } = "STANDARD";
    }

    public class StressScenario
    {
        public string Name { get; set; } = string.Empty;
        public decimal WithdrawalRate { get; set; }
        public TimeSpan Duration { get; set; }
    }

    public class ScenarioResult
    {
        public string ScenarioName { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public decimal InitialLiquidity { get; set; }
        public decimal StressedLiquidity { get; set; }
        public decimal MinimumRequired { get; set; }
        public decimal Shortfall { get; set; }
        public decimal LiquidityRatio { get; set; }
        public string RiskLevel { get; set; } = string.Empty;
        public bool Passed { get; set; }
        public DateTime ExecutedAt { get; set; }
    }

    public class LiquidityStressTest
    {
        public string TestId { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public string Scenario { get; set; } = string.Empty;
        public List<ScenarioResult> ScenarioResults { get; set; } = new();
        public string OverallResult { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public List<string> Recommendations { get; set; } = new();
    }

    public class LiquidityStressTestResult
    {
        public bool Success { get; set; }
        public string TestId { get; set; } = string.Empty;
        public LiquidityStressTest? StressTest { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class LiquidityMetrics
    {
        public string AccountId { get; set; } = string.Empty;
        public decimal TotalLiquidity { get; set; }
        public decimal AvailableLiquidity { get; set; }
        public decimal UtilizationRate { get; set; }
        public decimal TurnoverRate { get; set; }
        public TimeSpan AverageHoldingPeriod { get; set; }
        public decimal LiquidityRatio { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    public class LiquidityMetricsResult
    {
        public bool Success { get; set; }
        public string AccountId { get; set; } = string.Empty;
        public LiquidityMetrics? Metrics { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class LCRResult
    {
        public bool Success { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public decimal HQLA { get; set; }
        public decimal NetCashOutflows { get; set; }
        public decimal LCR { get; set; }
        public decimal MinimumRequired { get; set; }
        public bool IsCompliant { get; set; }
        public DateTime CalculatedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class NSFRResult
    {
        public bool Success { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public decimal AvailableStableFunding { get; set; }
        public decimal RequiredStableFunding { get; set; }
        public decimal NSFR { get; set; }
        public decimal MinimumRequired { get; set; }
        public bool IsCompliant { get; set; }
        public DateTime CalculatedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class LiquidityEvent
    {
        public string EventType { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string? TargetAccountId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? AllocationId { get; set; }
        public string? TransferId { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class ULLMessage
    {
        public string? MessageId { get; set; }
        public string MessageType { get; set; } = string.Empty;
        public object? Payload { get; set; }
        public string Source { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public MessagePriority Priority { get; set; }
        public TimeSpan TTL { get; set; }
    }

    public class ULLBroadcastResult
    {
        public bool Success { get; set; }
        public string BroadcastId { get; set; } = string.Empty;
        public int ChannelCount { get; set; }
        public int SuccessfulBroadcasts { get; set; }
        public DateTime Timestamp { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ULLSyncResult
    {
        public bool Success { get; set; }
        public string SyncId { get; set; } = string.Empty;
        public string NodeId { get; set; } = string.Empty;
        public DateTime LastSync { get; set; }
        public int MessagesSynced { get; set; }
        public DateTime SyncedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ULLStatusResult
    {
        public bool Success { get; set; }
        public bool IsOperational { get; set; }
        public int ActiveNodes { get; set; }
        public int TotalBroadcasts { get; set; }
        public Dictionary<string, bool> ChannelStatus { get; set; } = new();
        public DateTime LastChecked { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ULLNodeRegistration
    {
        public string? NodeId { get; set; }
        public string NodeName { get; set; } = string.Empty;
        public string NodeType { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public string Endpoint { get; set; } = string.Empty;
        public List<string>? Capabilities { get; set; }
    }

    public class ULLNode
    {
        public string NodeId { get; set; } = string.Empty;
        public string NodeName { get; set; } = string.Empty;
        public string NodeType { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public string Endpoint { get; set; } = string.Empty;
        public DateTime RegisteredAt { get; set; }
        public DateTime LastHeartbeat { get; set; }
        public NodeStatus Status { get; set; }
        public List<string> Capabilities { get; set; } = new();
    }

    public class ULLNodeResult
    {
        public bool Success { get; set; }
        public string NodeId { get; set; } = string.Empty;
        public ULLNode? Node { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
