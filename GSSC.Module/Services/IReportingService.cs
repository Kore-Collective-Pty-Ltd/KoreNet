using GSSC.Module.Models;

namespace GSSC.Module.Services;

public interface IReportingService
{
    Task<StabilityReport> GenerateDailyReportAsync();
    Task<StabilityReport> GenerateWeeklyReportAsync();
    Task<StabilityReport> GenerateReportAsync(string reportType, DateTime? periodStart, DateTime? periodEnd);
    Task<List<StabilityReport>> GetReportHistoryAsync(int limit);
    Task<string> SubscribeAsync(ReportSubscriptionRequest request);
    Task UnsubscribeAsync(string subscriptionId);
}
