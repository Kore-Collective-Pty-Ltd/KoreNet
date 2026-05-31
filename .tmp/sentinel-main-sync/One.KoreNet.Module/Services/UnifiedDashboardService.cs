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

    private async Task<JsonElement> GetAsync(string path, CancellationToken ct = default)
    {
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{FabricDataEndpoint}{path}", ct);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
    }

    private async Task<JsonElement> PostAsync(string path, object payload, CancellationToken ct = default)
    {
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{FabricDataEndpoint}{path}", payload, ct);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
    }

    public async Task<DashboardOverview> GetDashboardOverviewAsync()
    {
        var body = await GetAsync("/dashboard/overview");
        return body.Deserialize<DashboardOverview>() ?? new DashboardOverview(0, 0, 0, 0, 0, 0, 0, DateTime.UtcNow, "unknown");
    }

    public async Task<IEnumerable<ModuleStatus>> GetAllModuleStatusesAsync()
    {
        var body = await GetAsync("/dashboard/modules");
        return body.Deserialize<List<ModuleStatus>>() ?? [];
    }

    public async Task<IEnumerable<TransactionSummary>> GetRecentTransactionsAsync(int count)
    {
        var body = await GetAsync($"/dashboard/transactions/recent?count={count}");
        return body.Deserialize<List<TransactionSummary>>() ?? [];
    }

    public async Task<SystemMetrics> GetSystemMetricsAsync()
    {
        var body = await GetAsync("/dashboard/metrics");
        return body.Deserialize<SystemMetrics>() ?? new SystemMetrics(0, 0, 0, 0, 0, 0, []);
    }

    public async Task<IEnumerable<AlertNotification>> GetActiveAlertsAsync()
    {
        var body = await GetAsync("/dashboard/alerts");
        return body.Deserialize<List<AlertNotification>>() ?? [];
    }

    public async Task<bool> AcknowledgeAlertAsync(string alertId)
    {
        var body = await PostAsync($"/dashboard/alerts/{alertId}/acknowledge", new { });
        return body.TryGetProperty("success", out var v) && v.GetBoolean();
    }

    public async Task<VaultOverview> GetVaultOverviewAsync()
    {
        var body = await GetAsync("/dashboard/vaults");
        return body.Deserialize<VaultOverview>() ?? new VaultOverview(0, 0, 0, [], 0, 0);
    }

    public async Task<ComplianceOverview> GetComplianceOverviewAsync()
    {
        var body = await GetAsync("/dashboard/compliance");
        return body.Deserialize<ComplianceOverview>() ?? new ComplianceOverview(0, 0, 0, 0, DateTime.UtcNow, []);
    }

    public async Task<BlockchainOverview> GetBlockchainOverviewAsync()
    {
        var body = await GetAsync("/dashboard/blockchain");
        return body.Deserialize<BlockchainOverview>() ?? new BlockchainOverview(0, 0, 0, DateTime.UtcNow, []);
    }

    public async Task<IEnumerable<AuditLogEntry>> GetAuditLogAsync(DateTime from, DateTime to, int limit)
    {
        var body = await GetAsync($"/dashboard/audit?from={from:O}&to={to:O}&limit={limit}");
        return body.Deserialize<List<AuditLogEntry>>() ?? [];
    }

    public async Task<UserActivitySummary> GetUserActivitySummaryAsync(string userId)
    {
        var body = await GetAsync($"/dashboard/users/{userId}/activity");
        return body.Deserialize<UserActivitySummary>() ?? new UserActivitySummary(userId, 0, 0, 0, DateTime.UtcNow, DateTime.UtcNow, []);
    }

    public async Task<IEnumerable<ScheduledTask>> GetScheduledTasksAsync()
    {
        var body = await GetAsync("/dashboard/tasks");
        return body.Deserialize<List<ScheduledTask>>() ?? [];
    }

    public async Task<bool> TriggerManualTaskAsync(string taskId)
    {
        var body = await PostAsync($"/dashboard/tasks/{taskId}/trigger", new { });
        return body.TryGetProperty("success", out var v) && v.GetBoolean();
    }

    public async Task<ReportGenerationResult> GenerateReportAsync(ReportRequest request)
    {
        var body = await PostAsync("/dashboard/reports/generate", request);
        return body.Deserialize<ReportGenerationResult>() ?? new ReportGenerationResult(false, null, null, "Failed to deserialize response", DateTime.UtcNow);
    }

    public async Task<IEnumerable<IntegrationStatus>> GetIntegrationStatusesAsync()
    {
        var body = await GetAsync("/dashboard/integrations");
        return body.Deserialize<List<IntegrationStatus>>() ?? [];
    }
}
