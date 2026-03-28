using System;
using System.Threading;
using Common.Fabric.Models;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Reconciliation Service - Version 77777.7.7
    /// Handles continuous reconciliation loops for coherence activation.
    /// Ensures acknowledged value converges to posted state.
    /// Part of Phase 3: Coherence Activation in the Omega Prompt.
    /// </summary>
    public interface IReconciliationService
    {
        Task<Models.ReconciliationResult> ReconcileTransactionsAsync(ReconciliationRequest request);
        Task<BalanceReconciliationResult> ReconcileBalancesAsync(string vaultId, DateTime asOfDate);
        Task<SettlementReconciliationResult> ReconcileSettlementsAsync(string region, DateTime fromDate, DateTime toDate);
        Task<List<ReconciliationDiscrepancy>> GetUnreconciledItemsAsync(string category);
        Task<bool> MarkAsReconciledAsync(string transactionId, string reconciliationType);
        Task ScheduleReconciliationJobAsync(ReconciliationJobConfig config);
        Task<bool> ReconcileAsync(string paymentId, decimal amount, string currency);
        
        /// <summary>
        /// Force reconciliation for a specific KoreID - used by Sentinel Live-Fire Trigger B.
        /// </summary>
        Task<ForcedReconciliationResult> ForceReconciliationAsync(ForcedReconciliationRequest request, CancellationToken ct = default);
        
        /// <summary>
        /// Start continuous reconciliation loop for Phase 3 coherence activation.
        /// </summary>
        Task<ContinuousReconciliationLoopResult> StartContinuousReconciliationLoopAsync(ContinuousReconciliationLoopRequest request, CancellationToken ct = default);
        
        /// <summary>
        /// Stop a running continuous reconciliation loop.
        /// </summary>
        Task<bool> StopContinuousReconciliationLoopAsync(string loopId, CancellationToken ct = default);
        
        /// <summary>
        /// Get status of all running reconciliation loops.
        /// </summary>
        Task<List<ContinuousReconciliationLoopResult>> GetActiveReconciliationLoopsAsync(CancellationToken ct = default);
    }

    public class ReconciliationRequest
    {
        public string Category { get; set; } = string.Empty;
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public List<string> TransactionTypes { get; set; } = new();
    }


    public class BalanceReconciliationResult
    {
        public string VaultId { get; set; } = string.Empty;
        public DateTime AsOfDate { get; set; }
        public decimal BookBalance { get; set; }
        public decimal ActualBalance { get; set; }
        public decimal Variance { get; set; }
        public bool IsReconciled { get; set; }
        public List<BalanceDiscrepancy> Discrepancies { get; set; } = new();
    }


    public class ReconciliationDiscrepancy
    {
        public string Id { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime DiscoveredAt { get; set; }
        public string Status { get; set; } = string.Empty;
        public Dictionary<string, object> Details { get; set; } = new();
    }

    public class BalanceDiscrepancy
    {
        public string Currency { get; set; } = string.Empty;
        public decimal ExpectedBalance { get; set; }
        public decimal ActualBalance { get; set; }
        public decimal Difference { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class SettlementDiscrepancy
    {
        public string SettlementId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ExpectedStatus { get; set; } = string.Empty;
        public DateTime ExpectedSettlementDate { get; set; }
        public DateTime? ActualSettlementDate { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class ReconciliationJobConfig
    {
        public string JobId { get; set; } = string.Empty;
        public string JobType { get; set; } = string.Empty;
        public string CronExpression { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
        public bool IsEnabled { get; set; }
        public DateTime NextRunTime { get; set; }
    }

    /// <summary>
    /// Request for forced reconciliation - used by Sentinel Live-Fire Trigger B.
    /// </summary>
    public class ForcedReconciliationRequest
    {
        public Guid KoreId { get; set; }
        public string? VaultId { get; set; }
        public decimal InternalLedgerAmount { get; set; }
        public decimal AcknowledgedAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public string ReconciliationType { get; set; } = "FORCED";
        public string? TriggerId { get; set; }
        public string? CorrelationId { get; set; }
    }

    /// <summary>
    /// Result of forced reconciliation.
    /// </summary>
    public class ForcedReconciliationResult
    {
        public string ReconciliationId { get; set; } = string.Empty;
        public Guid KoreId { get; set; }
        public string? VaultId { get; set; }
        public decimal InternalAmount { get; set; }
        public decimal AcknowledgedAmount { get; set; }
        public decimal Discrepancy { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool IsReconciled { get; set; }
        public string? ReconciliationMethod { get; set; }
        public List<string> ActionsTaken { get; set; } = new();
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    /// <summary>
    /// Request for continuous reconciliation loop - Phase 3 coherence activation.
    /// </summary>
    public class ContinuousReconciliationLoopRequest
    {
        public int IntervalMs { get; set; } = 60000;
        public List<Guid>? TargetKoreIds { get; set; }
        public List<string>? TargetVaultIds { get; set; }
        public bool AutoCorrectIncoherence { get; set; } = true;
        public int MaxRetries { get; set; } = 3;
    }

    /// <summary>
    /// Result of continuous reconciliation loop.
    /// </summary>
    public class ContinuousReconciliationLoopResult
    {
        public string LoopId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? StoppedAt { get; set; }
        public int IntervalMs { get; set; }
        public bool IsRunning { get; set; }
        public int ReconciliationsProcessed { get; set; }
        public int DiscrepanciesFound { get; set; }
        public int AutoCorrectionsApplied { get; set; }
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }
}
