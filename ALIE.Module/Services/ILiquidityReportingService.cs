using ALIE.Module.Models;
using Fabric.Data.Data.Models;

namespace ALIE.Module.Services;

public interface ILiquidityReportingService
{
    Task<LiquidityReport> GenerateReportAsync(ReportType type, DateTime? periodStart = null, DateTime? periodEnd = null, CancellationToken ct = default);
    Task<DashboardSnapshot> GetDashboardSnapshotAsync(CancellationToken ct = default);
    Task<ReportSubscription> SubscribeAsync(ReportSubscription subscription, CancellationToken ct = default);
    Task UnsubscribeAsync(string subscriptionId, CancellationToken ct = default);
    Task<IReadOnlyList<ReportSubscription>> GetSubscriptionsAsync(string subscriberId, CancellationToken ct = default);
    Task<IReadOnlyList<LiquidityReport>> GetReportHistoryAsync(ReportType? type, int limit = 20, CancellationToken ct = default);
}
