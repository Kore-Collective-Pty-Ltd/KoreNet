using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreBridge.Module.Services;

public interface ISovereignStackMonitorService
{
    Task<SovereignStackStatus> GetStackStatusAsync(CancellationToken ct = default);
    Task<ComponentProbeResult> ProbeEndpointAsync(string name, string url, CancellationToken ct = default);
}

public sealed class SovereignStackStatus
{
    public string Mode { get; set; } = "sovereign";
    public string OverallHealth { get; set; } = "unknown";
    public List<ComponentProbeResult> Components { get; set; } = new();
    public DateTimeOffset Timestamp { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class ComponentProbeResult
{
    public string Name { get; set; } = string.Empty;
    public string Url { get; set; } = string.Empty;
    public bool Reachable { get; set; }
    public int StatusCode { get; set; }
    public string? Error { get; set; }
}

public sealed class SovereignStackMonitorService : ISovereignStackMonitorService
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<SovereignStackMonitorService> _logger;

    public SovereignStackMonitorService(
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<SovereignStackMonitorService> logger)
    {
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<SovereignStackStatus> GetStackStatusAsync(CancellationToken ct = default)
    {
        var probes = BuildProbeTargets();
        var results = new List<ComponentProbeResult>();
        foreach (var (name, url) in probes)
        {
            results.Add(await ProbeEndpointAsync(name, url, ct));
        }

        var healthy = results.Count > 0 && results.TrueForAll(r => r.Reachable);
        var degraded = results.Exists(r => r.Reachable);

        return new SovereignStackStatus
        {
            Mode = _configuration["SovereignStack:Mode"] ?? "omega-ultra-prime-infinity",
            OverallHealth = healthy ? "healthy" : degraded ? "degraded" : "unhealthy",
            Components = results,
            Timestamp = DateTimeOffset.UtcNow
        };
    }

    public async Task<ComponentProbeResult> ProbeEndpointAsync(string name, string url, CancellationToken ct = default)
    {
        var result = new ComponentProbeResult { Name = name, Url = url };
        if (string.IsNullOrWhiteSpace(url))
        {
            result.Error = "not configured";
            return result;
        }

        try
        {
            var client = _httpClientFactory.CreateClient(nameof(SovereignStackMonitorService));
            client.Timeout = TimeSpan.FromSeconds(8);
            var probeUrl = url.TrimEnd('/') + "/health";
            using var response = await client.GetAsync(probeUrl, ct);
            result.StatusCode = (int)response.StatusCode;
            result.Reachable = response.IsSuccessStatusCode;
            if (!result.Reachable)
            {
                result.Error = $"HTTP {result.StatusCode}";
            }
        }
        catch (Exception ex)
        {
            result.Reachable = false;
            result.Error = ex.Message;
            _logger.LogDebug(ex, "Sovereign stack probe failed for {Name}", name);
        }

        return result;
    }

    private List<(string Name, string Url)> BuildProbeTargets()
    {
        var targets = new List<(string, string)>
        {
            ("koreoracle", _configuration["KoreBridge:OracleEndpoint"] ?? "http://koreoracle.korenet.svc:80"),
            ("korerouter", _configuration["KoreBridge:RouterEndpoint"] ?? "http://korerouter.korenet.svc:80"),
            ("korechain-api", _configuration["KoreChain:Endpoint"] ?? "http://korechain-api.korenet.svc:80"),
            ("omega777", _configuration["Omega777:BaseUrl"] ?? "http://omega777-api:8777"),
            ("koreid", _configuration["KoreBridge:KoreIdEndpoint"] ?? "http://koreid.korenet.svc:80"),
            ("stablecoin", _configuration["KoreBridge:StablecoinEndpoint"] ?? "http://stablecoin.korenet.svc:80"),
            ("atomicswap", _configuration["KoreBridge:AtomicSwapEndpoint"] ?? "http://atomicswap.korenet.svc:80"),
            ("smartcontracts", _configuration["KoreBridge:SmartContractsEndpoint"] ?? "http://smartcontracts.korenet.svc:80"),
            ("korechain-validators", _configuration["KoreBridge:ValidatorEndpoints:korechain"] ?? "http://korechain-validators.korenet.svc:80")
        };

        var rpcSection = _configuration.GetSection("KoreBridge:RpcEndpoints");
        foreach (var child in rpcSection.GetChildren())
        {
            if (!string.IsNullOrWhiteSpace(child.Value) && child.Value.StartsWith("http", StringComparison.OrdinalIgnoreCase))
            {
                targets.Add(($"rpc-{child.Key}", child.Value));
            }
        }

        return targets;
    }
}
