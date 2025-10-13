using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    public interface IReconciliationService
    {
        Task<ReconciliationResult> ReconcileTransactionsAsync(ReconciliationRequest request);
        Task<BalanceReconciliationResult> ReconcileBalancesAsync(string vaultId, DateTime asOfDate);
        Task<SettlementReconciliationResult> ReconcileSettlementsAsync(string region, DateTime fromDate, DateTime toDate);
        Task<List<ReconciliationDiscrepancy>> GetUnreconciledItemsAsync(string category);
        Task<bool> MarkAsReconciledAsync(string transactionId, string reconciliationType);
        Task ScheduleReconciliationJobAsync(ReconciliationJobConfig config);
        Task<bool> ReconcileAsync(string paymentId, decimal amount, string currency);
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

    public class ReconciliationResult
    {
        public bool IsReconciled { get; set; }
        public int TotalTransactions { get; set; }
        public int ReconciledTransactions { get; set; }
        public int UnreconciledTransactions { get; set; }
        public List<ReconciliationDiscrepancy> Discrepancies { get; set; } = new();
        public decimal TotalAmount { get; set; }
        public decimal ReconciledAmount { get; set; }
        public DateTime ProcessedAt { get; set; }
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

    public class SettlementReconciliationResult
    {
        public string Region { get; set; } = string.Empty;
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public int PendingSettlements { get; set; }
        public int CompletedSettlements { get; set; }
        public int FailedSettlements { get; set; }
        public List<SettlementDiscrepancy> Discrepancies { get; set; } = new();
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
}
