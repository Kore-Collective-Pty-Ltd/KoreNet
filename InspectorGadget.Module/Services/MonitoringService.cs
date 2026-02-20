using InspectorGadget.Module.Models;

namespace InspectorGadget.Module.Services;

public class MonitoringService : IMonitoringService
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<MonitoringService> _logger;
    private readonly IConfiguration _configuration;

    private static readonly (string Name, string Path)[] MonitoredServices = new[]
    {
        ("InspectorGadget", "/health"),
        ("KoreRouter", "/api/v1/korerouter/health"),
        ("KoreOracle", "/api/v1/koreoracle/health"),
        ("KoreID", "/api/v1/koreid/health"),
        ("PayLockX", "/api/v1/paylockx/health"),
        ("PayBlockX", "/api/v1/payblockx/health"),
        ("KoreNation", "/api/v1/korenation/health"),
        ("KoreNow", "/api/v1/korenow/health"),
        ("KoreVault", "/api/v1/korevault/health"),
        ("AccountsOrchestrator", "/api/v1/accountsorchestrator/health"),
        ("CryptoHostService", "/api/v1/crypto/health"),
        ("Escrow", "/api/v1/escrow/health"),
        ("LICK", "/health/lick"),
        ("Sentinel", "/api/v1/sentinel/health")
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

        var services = await CheckAllServicesHealthAsync();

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
                OverallStatus = downCount == 0 && degradedCount == 0 ? "HEALTHY" :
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
            result.APOPipeline = await GetAPOPipelineStatusAsync();

        if (request.IncludeLICK)
            result.LICKStatus = await GetLICKStatusAsync();

        if (request.IncludeLedger)
            result.LedgerStatus = await GetLedgerStatusAsync();

        if (request.IncludeUETR)
            result.UETRStatus = await GetUETRStatusAsync();

        return result;
    }

    public async Task<List<ServiceHealthStatus>> CheckAllServicesHealthAsync()
    {
        var baseUrl = _configuration["Sentinel:KoreNetApiEndpoint"] ?? "https://api.korenet.cloud";
        var results = new List<ServiceHealthStatus>();

        var tasks = MonitoredServices.Select(async service =>
        {
            var sw = System.Diagnostics.Stopwatch.StartNew();
            try
            {
                var endpoint = $"{baseUrl}{service.Path}";
                var response = await _httpClient.GetAsync(endpoint);
                sw.Stop();

                return new ServiceHealthStatus
                {
                    ServiceName = service.Name,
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
                _logger.LogWarning(ex, "Health check failed for: {ServiceName}", service.Name);
                return new ServiceHealthStatus
                {
                    ServiceName = service.Name,
                    Endpoint = $"{baseUrl}{service.Path}",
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
            var response = await _httpClient.GetAsync(endpoint);

            if (response.IsSuccessStatusCode)
            {
                var pipelineData = await response.Content.ReadFromJsonAsync<APOPipelineStatus>();
                if (pipelineData != null)
                {
                    pipelineData.PipelineHealthy = true;
                    return pipelineData;
                }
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
            var response = await _httpClient.GetAsync(endpoint);

            if (response.IsSuccessStatusCode)
            {
                var ledgerData = await response.Content.ReadFromJsonAsync<LedgerMonitoringStatus>();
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
            var response = await _httpClient.GetAsync(endpoint);

            if (response.IsSuccessStatusCode)
            {
                var uetrData = await response.Content.ReadFromJsonAsync<UETRMonitoringStatus>();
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
            var response = await _httpClient.GetAsync(endpoint);

            if (response.IsSuccessStatusCode)
            {
                return new LICKMonitoringStatus
                {
                    Authenticated = true,
                    ActiveVariant = "omniversal",
                    StandardLick = new LICKVariantStatus { Enabled = true, Status = "ACTIVE" },
                    UVLick = new LICKVariantStatus { Enabled = true, Status = "ACTIVE" },
                    OmniViewLick = new LICKVariantStatus { Enabled = true, Status = "ACTIVE" },
                    OmegaCelestialLick = new LICKVariantStatus { Enabled = true, Status = "ACTIVE" },
                    SovereignLick = new LICKVariantStatus { Enabled = true, Status = "ACTIVE" },
                    LiquidityLick = new LICKVariantStatus { Enabled = true, Status = "ACTIVE" },
                    SettlementLick = new LICKVariantStatus { Enabled = true, Status = "ACTIVE" }
                };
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
