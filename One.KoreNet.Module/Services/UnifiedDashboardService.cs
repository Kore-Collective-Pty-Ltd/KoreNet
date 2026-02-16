using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace One.KoreNet.Module.Services;

public class UnifiedDashboardService : IUnifiedDashboardService
{
    private readonly ILogger<UnifiedDashboardService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;

    private static string FabricDataEndpoint =>
        Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT")
        ?? "https://api.korenet.cloud/api/v1/fabric-data";

    public UnifiedDashboardService(ILogger<UnifiedDashboardService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    private async Task<JsonElement> GetAsync(string path, CancellationToken ct)
    {
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{FabricDataEndpoint}{path}", ct);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
    }

    private async Task<JsonElement> PostAsync(string path, object payload, CancellationToken ct)
    {
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{FabricDataEndpoint}{path}", payload, ct);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
    }

    public async Task<DashboardSummaryResult> GetDashboardSummaryAsync(string userId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/dashboard/{userId}/summary", ct);
        return body.Deserialize<DashboardSummaryResult>() ?? new DashboardSummaryResult();
    }

    public async Task<PortfolioResult> GetPortfolioOverviewAsync(string userId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/dashboard/{userId}/portfolio", ct);
        return body.Deserialize<PortfolioResult>() ?? new PortfolioResult();
    }

    public async Task<TransactionListResult> GetRecentTransactionsAsync(string userId, int count, CancellationToken ct = default)
    {
        var body = await GetAsync($"/dashboard/{userId}/transactions/recent?count={count}", ct);
        return body.Deserialize<TransactionListResult>() ?? new TransactionListResult();
    }

    public async Task<NotificationListResult> GetNotificationsAsync(string userId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/dashboard/{userId}/notifications", ct);
        return body.Deserialize<NotificationListResult>() ?? new NotificationListResult();
    }

    public async Task<AnalyticsResult> GetAnalyticsAsync(string userId, string period, CancellationToken ct = default)
    {
        var body = await GetAsync($"/dashboard/{userId}/analytics?period={period}", ct);
        return body.Deserialize<AnalyticsResult>() ?? new AnalyticsResult();
    }

    public async Task<BalanceResult> GetBalanceSummaryAsync(string userId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/dashboard/{userId}/balances", ct);
        return body.Deserialize<BalanceResult>() ?? new BalanceResult();
    }

    public async Task<ComplianceStatusResult> GetComplianceStatusAsync(string userId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/dashboard/{userId}/compliance", ct);
        return body.Deserialize<ComplianceStatusResult>() ?? new ComplianceStatusResult();
    }

    public async Task<ActivityFeedResult> GetActivityFeedAsync(string userId, int page, int pageSize, CancellationToken ct = default)
    {
        var body = await GetAsync($"/dashboard/{userId}/activity?page={page}&pageSize={pageSize}", ct);
        return body.Deserialize<ActivityFeedResult>() ?? new ActivityFeedResult();
    }

    public async Task<WidgetDataResult> GetWidgetDataAsync(string userId, string widgetId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/dashboard/{userId}/widgets/{widgetId}", ct);
        return body.Deserialize<WidgetDataResult>() ?? new WidgetDataResult();
    }

    public async Task<DashboardPreferencesResult> GetDashboardPreferencesAsync(string userId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/dashboard/{userId}/preferences", ct);
        return body.Deserialize<DashboardPreferencesResult>() ?? new DashboardPreferencesResult();
    }

    public async Task<DashboardPreferencesResult> UpdateDashboardPreferencesAsync(string userId, UpdatePreferencesRequest request, CancellationToken ct = default)
    {
        var body = await PostAsync($"/dashboard/{userId}/preferences", request, ct);
        return body.Deserialize<DashboardPreferencesResult>() ?? new DashboardPreferencesResult();
    }

    public async Task<AlertListResult> GetAlertsAsync(string userId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/dashboard/{userId}/alerts", ct);
        return body.Deserialize<AlertListResult>() ?? new AlertListResult();
    }

    public async Task<DashboardResult> DismissAlertAsync(string userId, string alertId, CancellationToken ct = default)
    {
        var body = await PostAsync($"/dashboard/{userId}/alerts/{alertId}/dismiss", new { }, ct);
        return body.Deserialize<DashboardResult>() ?? new DashboardResult();
    }

    public async Task<QuickActionResult> ExecuteQuickActionAsync(string userId, string actionId, QuickActionRequest request, CancellationToken ct = default)
    {
        var body = await PostAsync($"/dashboard/{userId}/quick-actions/{actionId}", request, ct);
        return body.Deserialize<QuickActionResult>() ?? new QuickActionResult();
    }

    public async Task<SearchResult> SearchDashboardAsync(string userId, string query, CancellationToken ct = default)
    {
        var body = await GetAsync($"/dashboard/{userId}/search?q={Uri.EscapeDataString(query)}", ct);
        return body.Deserialize<SearchResult>() ?? new SearchResult();
    }
}
