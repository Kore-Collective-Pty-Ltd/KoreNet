using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public interface IUniversalVisibilityClient
    {
        Task<SystemDashboardData> GetSystemDashboardAsync(CancellationToken ct = default);
        Task<EscrowVisibilityData> GetEscrowVisibilityAsync(string escrowId, CancellationToken ct = default);
        Task<SettlementTrackingData> TrackSettlementAsync(string settlementId, CancellationToken ct = default);
        Task<List<AlertData>> GetActiveAlertsAsync(AlertSeverity? severity = null, CancellationToken ct = default);
        Task<ComplianceVisibilityData> GetComplianceVisibilityAsync(CancellationToken ct = default);
        Task<TransactionFlowData> TraceTransactionFlowAsync(string transactionId, CancellationToken ct = default);
        Task<SystemHealthData> GetSystemHealthAsync(CancellationToken ct = default);
        Task<GlobalMeshStatus> GetGlobalMeshStatusAsync(CancellationToken ct = default);
        Task<List<ModuleHealthStatus>> GetAllModulesHealthAsync(CancellationToken ct = default);
        Task<VisibilityULLBroadcastStatus> GetULLBroadcastStatusAsync(string broadcastId, CancellationToken ct = default);
    }

    public class SystemDashboardData
    {
        public EscrowMetrics EscrowMetrics { get; set; } = new();
        public SettlementMetrics SettlementMetrics { get; set; } = new();
        public PaymentMetrics PaymentMetrics { get; set; } = new();
        public SystemHealthData SystemHealth { get; set; } = new();
        public List<AlertData> ActiveAlerts { get; set; } = new();
        public GlobalMeshStatus GlobalMeshStatus { get; set; } = new();
        public BlockchainMetrics BlockchainMetrics { get; set; } = new();
        public DateTime RefreshedAt { get; set; }
    }

    public class EscrowMetrics
    {
        public int TotalActiveEscrows { get; set; }
        public decimal TotalEscrowValue { get; set; }
        public int EscrowsAwaitingRelease { get; set; }
        public int EscrowsInDispute { get; set; }
        public TimeSpan AverageEscrowDuration { get; set; }
        public Dictionary<string, int> EscrowsByChain { get; set; } = new();
    }

    public class SettlementMetrics
    {
        public int TotalSettlementsToday { get; set; }
        public decimal TotalSettlementValueToday { get; set; }
        public TimeSpan AverageSettlementTime { get; set; }
        public double SuccessRate { get; set; }
        public int PendingSettlements { get; set; }
        public Dictionary<string, int> SettlementsByPhase { get; set; } = new();
    }

    public class PaymentMetrics
    {
        public int TotalPaymentsToday { get; set; }
        public decimal TotalPaymentValueToday { get; set; }
        public TimeSpan AveragePaymentTime { get; set; }
        public double SuccessRate { get; set; }
        public int PendingPayments { get; set; }
        public Dictionary<string, decimal> PaymentsByCurrency { get; set; } = new();
    }

    public class BlockchainMetrics
    {
        public int TotalTransactionsToday { get; set; }
        public decimal TotalValueBridged { get; set; }
        public Dictionary<string, ChainMetrics> ChainMetrics { get; set; } = new();
        public int ActiveBridges { get; set; }
        public int PendingConfirmations { get; set; }
    }

    public class ChainMetrics
    {
        public string ChainName { get; set; } = string.Empty;
        public int TransactionCount { get; set; }
        public decimal TotalValue { get; set; }
        public double AverageConfirmationTime { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class EscrowVisibilityData
    {
        public string EscrowId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Chain { get; set; } = string.Empty;
        public string Depositor { get; set; } = string.Empty;
        public string Beneficiary { get; set; } = string.Empty;
        public string Agent { get; set; } = string.Empty;
        public string ContractAddress { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public List<VisibilityEscrowConditionStatus> Conditions { get; set; } = new();
        public List<EscrowTimelineEvent> Timeline { get; set; } = new();
        public string ComplianceStatus { get; set; } = string.Empty;
        public List<string> BlockchainAnchors { get; set; } = new();
    }

    public class VisibilityEscrowConditionStatus
    {
        public string ConditionId { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Hash { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? MetAt { get; set; }
    }

    public class EscrowTimelineEvent
    {
        public DateTime Timestamp { get; set; }
        public string Event { get; set; } = string.Empty;
        public string Actor { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
    }

    public class SettlementTrackingData
    {
        public string SettlementId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string CurrentPhase { get; set; } = string.Empty;
        public List<SettlementPhaseStatus> Phases { get; set; } = new();
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public Dictionary<string, string> ULLBroadcastTargets { get; set; } = new();
        public DateTime StartedAt { get; set; }
        public DateTime? EstimatedCompletionAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public class SettlementPhaseStatus
    {
        public string Phase { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string Details { get; set; } = string.Empty;
    }

    public class AlertData
    {
        public string AlertId { get; set; } = string.Empty;
        public AlertSeverity Severity { get; set; }
        public string Title { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string Component { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public bool IsResolved { get; set; }
        public DateTime? ResolvedAt { get; set; }
    }

    public enum AlertSeverity
    {
        Info,
        Warning,
        Error,
        Critical
    }

    public class ComplianceVisibilityData
    {
        public double OverallComplianceScore { get; set; }
        public List<ComplianceCheckStatus> ComplianceChecks { get; set; } = new();
        public List<string> RecentViolations { get; set; } = new();
        public DateTime NextAuditDate { get; set; }
        public string CertificationStatus { get; set; } = string.Empty;
        public List<string> RegulatoryJurisdictions { get; set; } = new();
    }

    public class ComplianceCheckStatus
    {
        public string CheckType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public double Score { get; set; }
        public DateTime LastChecked { get; set; }
    }

    public class TransactionFlowData
    {
        public string TransactionId { get; set; } = string.Empty;
        public List<TransactionFlowStep> FlowSteps { get; set; } = new();
        public TimeSpan TotalDuration { get; set; }
        public string CurrentStatus { get; set; } = string.Empty;
    }

    public class TransactionFlowStep
    {
        public string Step { get; set; } = string.Empty;
        public string Component { get; set; } = string.Empty;
        public DateTime? Timestamp { get; set; }
        public string Status { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
    }

    public class SystemHealthData
    {
        public string OverallHealth { get; set; } = string.Empty;
        public Dictionary<string, ModuleHealthStatus> ComponentHealth { get; set; } = new();
        public int ActiveConnections { get; set; }
        public double ThroughputPerSecond { get; set; }
        public double AverageLatencyMs { get; set; }
        public DateTime LastUpdated { get; set; }
    }

    public class ModuleHealthStatus
    {
        public string ModuleName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public double Uptime { get; set; }
        public DateTime LastChecked { get; set; }
        public string Version { get; set; } = string.Empty;
        public int ActiveInstances { get; set; }
        public Dictionary<string, string> Endpoints { get; set; } = new();
    }

    public class GlobalMeshStatus
    {
        public int TotalNodes { get; set; }
        public int ActiveNodes { get; set; }
        public int PrimaryNodes { get; set; }
        public int SecondaryNodes { get; set; }
        public List<MeshNodeStatus> Nodes { get; set; } = new();
        public List<VisibilityMeshConnection> Connections { get; set; } = new();
        public string CentralHub { get; set; } = string.Empty;
        public DateTime LastSyncAt { get; set; }
    }

    public class MeshNodeStatus
    {
        public string NodeId { get; set; } = string.Empty;
        public string NodeType { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public double Latency { get; set; }
        public DateTime LastHeartbeat { get; set; }
        public List<string> ConnectedNodes { get; set; } = new();
    }

    public class VisibilityMeshConnection
    {
        public string SourceNode { get; set; } = string.Empty;
        public string TargetNode { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public double Latency { get; set; }
        public double Bandwidth { get; set; }
    }

    public class VisibilityULLBroadcastStatus
    {
        public string BroadcastId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public Dictionary<string, string> TargetStatuses { get; set; } = new();
        public DateTime BroadcastedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }
}
