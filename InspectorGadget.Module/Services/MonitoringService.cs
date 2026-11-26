using InspectorGadget.Module.Models;

namespace InspectorGadget.Module.Services;

public class MonitoringService : IMonitoringService
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<MonitoringService> _logger;
    private readonly IConfiguration _configuration;

    // Per-target timeouts. Health checks run in parallel via Task.WhenAll so a
    // single dead host can never stall the endpoint; upstream polls are also
    // issued concurrently and bounded by UpstreamTimeout.
    private static readonly TimeSpan HealthCheckTimeout = TimeSpan.FromSeconds(5);
    private static readonly TimeSpan UpstreamTimeout = TimeSpan.FromSeconds(8);

    private static readonly string[] MonitoredServiceNames = new[]
    {
        "InspectorGadget", "KoreRouter", "KoreOracle", "KoreID",
        "PayLockX", "PayBlockX", "KoreNation", "KoreNow",
        "KoreVault", "AccountsOrchestrator", "CryptoHostService",
        "Escrow", "LICK", "Sentinel", "KMA",
        "GlobalMesh", "KoreMesh", "CardPortal", "AdminPortal",
        "Wise", "KoreChain", "Treasury", "Quest", "Watchdog"
    };

    public MonitoringService(
        HttpClient httpClient,
        ILogger<MonitoringService> logger,
        IConfiguration configuration)
    {
        _httpClient = httpClient;
        _logger = logger;
        _configuration = configuration;
    }

    public async Task<SystemMonitoringResult> GetSystemMonitoringAsync(MonitoringQueryRequest request)
    {
        var monitoringId = $"MON-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("System monitoring scan: {MonitoringId}", monitoringId);

        // Fan out health checks AND upstream polls concurrently so total
        // latency is bounded by the slowest single call, not the sum.
        var servicesTask = CheckAllServicesHealthAsync();
        var apoTask = request.IncludeAPO
            ? GetAPOPipelineStatusAsync()
            : Task.FromResult<APOPipelineStatus?>(null);
        var lickTask = request.IncludeLICK
            ? GetLICKStatusAsync()
            : Task.FromResult<LICKMonitoringStatus?>(null);
        var ledgerTask = request.IncludeLedger
            ? GetLedgerStatusAsync()
            : Task.FromResult<LedgerMonitoringStatus?>(null);
        var uetrTask = request.IncludeUETR
            ? GetUETRStatusAsync()
            : Task.FromResult<UETRMonitoringStatus?>(null);

        var services = await servicesTask;

        var filteredServices = request.ServiceFilter.Length > 0
            ? services.Where(s => request.ServiceFilter.Contains(s.ServiceName, StringComparer.OrdinalIgnoreCase)).ToList()
            : services;

        var healthyCount = filteredServices.Count(s => s.Healthy);
        var degradedCount = filteredServices.Count(s => !s.Healthy && s.Status != "UNREACHABLE");
        var downCount = filteredServices.Count(s => s.Status == "UNREACHABLE");

        var result = new SystemMonitoringResult
        {
            Success = true,
            MonitoringId = monitoringId,
            HealthSummary = new SystemHealthSummary
            {
                OverallStatus = filteredServices.Count == 0 ? "NO_SERVICES_MATCHED" :
                    downCount == 0 && degradedCount == 0 ? "HEALTHY" :
                    downCount > filteredServices.Count / 2 ? "CRITICAL" : "DEGRADED",
                TotalServices = filteredServices.Count,
                HealthyServices = healthyCount,
                DegradedServices = degradedCount,
                DownServices = downCount,
                UptimePercentage = filteredServices.Count > 0
                    ? (double)healthyCount / filteredServices.Count * 100
                    : 0
            },
            Services = filteredServices
        };

        if (request.IncludeAPO)
            result.APOPipeline = (await apoTask) ?? new APOPipelineStatus();

        if (request.IncludeLICK)
            result.LICKStatus = (await lickTask) ?? new LICKMonitoringStatus();

        if (request.IncludeLedger)
            result.LedgerStatus = (await ledgerTask) ?? new LedgerMonitoringStatus();

        if (request.IncludeUETR)
            result.UETRStatus = (await uetrTask) ?? new UETRMonitoringStatus();

        return result;
    }

    private string GetServiceHealthEndpoint(string serviceName)
    {
        var configuredUrl = _configuration[$"ModuleEndpoints:{serviceName}"];
        var healthPath = _configuration[$"ModuleHealthPaths:{serviceName}"] ?? "/health";

        if (!string.IsNullOrEmpty(configuredUrl))
            return $"{configuredUrl}{healthPath}";

        var fallbackBase = _configuration["Sentinel:KoreNetApiEndpoint"] ?? "https://api.korenet.cloud";
        return serviceName == "InspectorGadget"
            ? $"{fallbackBase}/health"
            : $"{fallbackBase}/api/v1/{serviceName.ToLowerInvariant()}/health";
    }

    public async Task<List<ServiceHealthStatus>> CheckAllServicesHealthAsync()
    {
        var results = new List<ServiceHealthStatus>();

        var tasks = MonitoredServiceNames.Select(async serviceName =>
        {
            var sw = System.Diagnostics.Stopwatch.StartNew();
            var endpoint = GetServiceHealthEndpoint(serviceName);
            try
            {
                using var timeoutCts = new CancellationTokenSource(HealthCheckTimeout);
                var response = await _httpClient.GetAsync(endpoint, timeoutCts.Token);
                sw.Stop();

                return new ServiceHealthStatus
                {
                    ServiceName = serviceName,
                    Endpoint = endpoint,
                    Status = response.IsSuccessStatusCode ? "HEALTHY" : $"HTTP_{(int)response.StatusCode}",
                    ResponseTimeMs = sw.Elapsed.TotalMilliseconds,
                    Healthy = response.IsSuccessStatusCode,
                    Version = "7.7.7"
                };
            }
            catch (Exception ex)
            {
                sw.Stop();
                _logger.LogWarning(ex, "Health check failed for: {ServiceName}", serviceName);
                return new ServiceHealthStatus
                {
                    ServiceName = serviceName,
                    Endpoint = endpoint,
                    Status = "UNREACHABLE",
                    ResponseTimeMs = sw.Elapsed.TotalMilliseconds,
                    Healthy = false,
                    Version = "unknown"
                };
            }
        });

        var completedTasks = await Task.WhenAll(tasks);
        results.AddRange(completedTasks);

        return results;
    }

    public async Task<APOPipelineStatus> GetAPOPipelineStatusAsync()
    {
        var baseUrl = _configuration["Sentinel:KoreNetApiEndpoint"] ?? "https://api.korenet.cloud";
        try
        {
            var endpoint = $"{baseUrl}/api/v1/ledger/apo-pipeline";
            using var timeoutCts = new CancellationTokenSource(UpstreamTimeout);
            var response = await _httpClient.GetAsync(endpoint, timeoutCts.Token);

            if (response.IsSuccessStatusCode)
            {
                var pipelineData = await response.Content.ReadFromJsonAsync<APOPipelineStatus>(timeoutCts.Token);
                if (pipelineData != null)
                    return pipelineData;
            }

            return new APOPipelineStatus
            {
                PipelineHealthy = false,
                RecentTransitions = new List<APOTransitionMetric>()
            };
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to fetch APO pipeline status");
            return new APOPipelineStatus
            {
                PipelineHealthy = false,
                RecentTransitions = new List<APOTransitionMetric>()
            };
        }
    }

    public async Task<LedgerMonitoringStatus> GetLedgerStatusAsync()
    {
        var baseUrl = _configuration["Sentinel:KoreNetApiEndpoint"] ?? "https://api.korenet.cloud";
        try
        {
            var endpoint = $"{baseUrl}/api/v1/ledger/monitoring";
            using var timeoutCts = new CancellationTokenSource(UpstreamTimeout);
            var response = await _httpClient.GetAsync(endpoint, timeoutCts.Token);

            if (response.IsSuccessStatusCode)
            {
                var ledgerData = await response.Content.ReadFromJsonAsync<LedgerMonitoringStatus>(timeoutCts.Token);
                if (ledgerData != null)
                    return ledgerData;
            }

            return new LedgerMonitoringStatus { LedgerHealthy = false };
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to fetch ledger status");
            return new LedgerMonitoringStatus { LedgerHealthy = false };
        }
    }

    public async Task<UETRMonitoringStatus> GetUETRStatusAsync()
    {
        var baseUrl = _configuration["Sentinel:KoreNetApiEndpoint"] ?? "https://api.korenet.cloud";
        try
        {
            var endpoint = $"{baseUrl}/api/v1/uetr/monitoring";
            using var timeoutCts = new CancellationTokenSource(UpstreamTimeout);
            var response = await _httpClient.GetAsync(endpoint, timeoutCts.Token);

            if (response.IsSuccessStatusCode)
            {
                var uetrData = await response.Content.ReadFromJsonAsync<UETRMonitoringStatus>(timeoutCts.Token);
                if (uetrData != null)
                    return uetrData;
            }

            return new UETRMonitoringStatus { HubNodeConnected = false, HubNodeStatus = "UNKNOWN" };
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to fetch UETR status");
            return new UETRMonitoringStatus { HubNodeConnected = false, HubNodeStatus = "UNREACHABLE" };
        }
    }

    private async Task<LICKMonitoringStatus> GetLICKStatusAsync()
    {
        var baseUrl = _configuration["Sentinel:KoreNetApiEndpoint"] ?? "https://api.korenet.cloud";
        try
        {
            var endpoint = $"{baseUrl}/health/lick";
            using var timeoutCts = new CancellationTokenSource(UpstreamTimeout);
            var response = await _httpClient.GetAsync(endpoint, timeoutCts.Token);

            if (response.IsSuccessStatusCode)
            {
                var lickData = await response.Content.ReadFromJsonAsync<LICKMonitoringStatus>(timeoutCts.Token);
                if (lickData != null)
                    return lickData;
            }

            return new LICKMonitoringStatus { Authenticated = false, ActiveVariant = "none" };
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to fetch LICK status");
            return new LICKMonitoringStatus { Authenticated = false, ActiveVariant = "unreachable" };
        }
    }
}
