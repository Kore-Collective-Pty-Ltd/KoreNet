using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Models;

namespace Common.Fabric.Services
{
    /// <summary>
    /// In-process visibility metrics store (Fabric DB). Used by KoreNet.API instead of HTTP loopback.
    /// </summary>
    public interface IVisibilityMetricsDataService
    {
        Task<EscrowMetrics> GetEscrowMetricsAsync(CancellationToken ct = default);
        Task<SettlementMetrics> GetSettlementMetricsAsync(CancellationToken ct = default);
        Task<PaymentMetrics> GetPaymentMetricsAsync(CancellationToken ct = default);
        Task<SystemHealthData> GetSystemHealthAsync(CancellationToken ct = default);
        Task<List<AlertData>> GetActiveAlertsAsync(AlertSeverity? severity = null, CancellationToken ct = default);
        Task<EscrowVisibilityData> GetEscrowVisibilityAsync(string escrowId, CancellationToken ct = default);
        Task<SettlementTrackingData> TrackSettlementAsync(string settlementId, CancellationToken ct = default);
        Task<TransactionFlowData> TraceTransactionFlowAsync(string transactionId, CancellationToken ct = default);
        Task<string> GetPasaRailStatusAsync(string transactionId, CancellationToken ct = default);
        Task<bool> ValidateNodeDeskAsync(string transactionId, CancellationToken ct = default);
        Task<ComplianceVisibilityData> GetComplianceVisibilitySummaryAsync(CancellationToken ct = default);
    }
}
