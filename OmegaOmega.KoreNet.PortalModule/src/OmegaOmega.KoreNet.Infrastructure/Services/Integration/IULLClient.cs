using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public interface IULLClient
    {
        Task<ULLDashboard> GetDashboardAsync(CancellationToken ct = default);
        Task<ULLBroadcastResponse> BroadcastAsync(ULLBroadcastPayload payload, CancellationToken ct = default);
        Task<ULLBroadcastStatus> GetBroadcastStatusAsync(string broadcastId, CancellationToken ct = default);
        Task<List<ULLBroadcastRecord>> GetBroadcastHistoryAsync(ULLHistoryQuery query, CancellationToken ct = default);
        Task<List<ULLTarget>> GetTargetSystemsAsync(CancellationToken ct = default);
        Task<ULLTargetStatus> GetTargetStatusAsync(string targetId, CancellationToken ct = default);
        Task<ULLSyncResult> SyncWithTargetAsync(string targetId, CancellationToken ct = default);
        Task<ULLLedgerEntry> GetLedgerEntryAsync(string entryId, CancellationToken ct = default);
        Task<List<ULLLedgerEntry>> QueryLedgerAsync(ULLLedgerQuery query, CancellationToken ct = default);
        Task<ULLReconciliationResult> ReconcileAsync(ULLReconciliationRequest request, CancellationToken ct = default);
    }

    public class ULLDashboard
    {
        public int TotalBroadcastsToday { get; set; }
        public int SuccessfulBroadcasts { get; set; }
        public int FailedBroadcasts { get; set; }
        public int PendingBroadcasts { get; set; }
        public double SuccessRate { get; set; }
        public List<ULLTarget> TargetSystems { get; set; } = new();
        public List<ULLBroadcastRecord> RecentBroadcasts { get; set; } = new();
        public ULLMetrics Metrics { get; set; } = new();
        public DateTime LastUpdated { get; set; }
    }

    public class ULLMetrics
    {
        public long TotalLedgerEntries { get; set; }
        public decimal TotalValueProcessed { get; set; }
        public string Currency { get; set; } = "USD";
        public TimeSpan AverageBroadcastTime { get; set; }
        public int ActiveConnections { get; set; }
        public double ThroughputPerSecond { get; set; }
    }

    public class ULLBroadcastPayload
    {
        public string TransactionId { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public List<string> TargetSystems { get; set; } = new();
        public Dictionary<string, object> Data { get; set; } = new();
        public string InitiatorId { get; set; } = string.Empty;
        public int Priority { get; set; } = 5;
        public bool RequireAcknowledgment { get; set; } = true;
    }

    public class ULLBroadcastResponse
    {
        public bool Success { get; set; }
        public string BroadcastId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public Dictionary<string, string> TargetStatuses { get; set; } = new();
        public DateTime BroadcastedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ULLBroadcastStatus
    {
        public string BroadcastId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public Dictionary<string, TargetDeliveryStatus> TargetStatuses { get; set; } = new();
        public DateTime BroadcastedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public int RetryCount { get; set; }
    }

    public class TargetDeliveryStatus
    {
        public string TargetId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? DeliveredAt { get; set; }
        public DateTime? AcknowledgedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ULLHistoryQuery
    {
        public string TransactionId { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? StartDate { get; set; }
        public DateTime? EndDate { get; set; }
        public int PageSize { get; set; } = 50;
        public int PageNumber { get; set; } = 1;
    }

    public class ULLBroadcastRecord
    {
        public string BroadcastId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public List<string> TargetSystems { get; set; } = new();
        public DateTime BroadcastedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string InitiatorId { get; set; } = string.Empty;
    }

    public class ULLTarget
    {
        public string TargetId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Endpoint { get; set; } = string.Empty;
        public DateTime LastSyncAt { get; set; }
        public double Latency { get; set; }
        public bool IsActive { get; set; }
    }

    public class ULLTargetStatus
    {
        public string TargetId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public bool IsConnected { get; set; }
        public DateTime LastHeartbeat { get; set; }
        public int PendingMessages { get; set; }
        public double Latency { get; set; }
        public ULLTargetMetrics Metrics { get; set; } = new();
    }

    public class ULLTargetMetrics
    {
        public int MessagesDelivered { get; set; }
        public int MessagesFailed { get; set; }
        public double SuccessRate { get; set; }
        public TimeSpan AverageDeliveryTime { get; set; }
    }

    public class ULLSyncResult
    {
        public bool Success { get; set; }
        public string TargetId { get; set; } = string.Empty;
        public int EntriesSynced { get; set; }
        public DateTime SyncedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ULLLedgerEntry
    {
        public string EntryId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string EntryType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string ProofHash { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class ULLLedgerQuery
    {
        public string TransactionId { get; set; } = string.Empty;
        public string EntryType { get; set; } = string.Empty;
        public string Account { get; set; } = string.Empty;
        public DateTime? StartDate { get; set; }
        public DateTime? EndDate { get; set; }
        public int PageSize { get; set; } = 50;
        public int PageNumber { get; set; } = 1;
    }

    public class ULLReconciliationRequest
    {
        public string TargetId { get; set; } = string.Empty;
        public DateTime StartDate { get; set; }
        public DateTime EndDate { get; set; }
        public bool AutoFix { get; set; } = false;
    }

    public class ULLReconciliationResult
    {
        public bool Success { get; set; }
        public string ReconciliationId { get; set; } = string.Empty;
        public int TotalEntries { get; set; }
        public int MatchedEntries { get; set; }
        public int MismatchedEntries { get; set; }
        public int MissingEntries { get; set; }
        public List<ReconciliationDiscrepancy> Discrepancies { get; set; } = new();
        public DateTime ReconciledAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ReconciliationDiscrepancy
    {
        public string EntryId { get; set; } = string.Empty;
        public string DiscrepancyType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string ExpectedValue { get; set; } = string.Empty;
        public string ActualValue { get; set; } = string.Empty;
        public bool WasFixed { get; set; }
    }
}
