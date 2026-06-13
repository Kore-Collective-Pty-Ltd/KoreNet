using System.Collections.Generic;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Services;

public interface ICryptoWithdrawalReadinessService
{
    Task<CryptoWithdrawalReadinessResult> CheckAsync(CancellationToken cancellationToken = default);
}

public sealed record CryptoWithdrawalReadinessResult(
    bool Ready,
    bool Healthy,
    IReadOnlyDictionary<string, string> Checks);

public sealed class CryptoWithdrawalReadinessService : ICryptoWithdrawalReadinessService
{
    private readonly IProductionOperationalGuard _guard;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;

    public CryptoWithdrawalReadinessService(
        IProductionOperationalGuard guard,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _guard = guard;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
    }

    public async Task<CryptoWithdrawalReadinessResult> CheckAsync(CancellationToken cancellationToken = default)
    {
        var result = await _guard.ReadinessAsync("CryptoWithdrawal", cancellationToken);
        var checks = new Dictionary<string, string>();
        var ready = false;
        var healthy = false;

        if (result is ObjectResult objectResult && objectResult.Value != null)
        {
            var payload = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, System.Text.Json.JsonElement>>(
                System.Text.Json.JsonSerializer.Serialize(objectResult.Value));
            if (payload != null)
            {
                ready = payload.TryGetValue("ready", out var readyEl) && readyEl.GetBoolean();
                healthy = payload.TryGetValue("healthy", out var healthyEl) && healthyEl.GetBoolean();
                if (payload.TryGetValue("checks", out var checksEl) && checksEl.ValueKind == System.Text.Json.JsonValueKind.Object)
                {
                    foreach (var prop in checksEl.EnumerateObject())
                    {
                        checks[prop.Name] = prop.Value.ToString();
                    }
                }
            }
        }
        else
        {
            checks["guard"] = "unexpected_response";
            return new CryptoWithdrawalReadinessResult(false, false, checks);
        }

        var fabricBase = ResolveEnv("FABRIC_GRPC_URL", "Fabric:GrpcUrl")
            ?? "http://fabric-data.default.svc.cluster.local:8080";
        await ProbeHttpAsync(checks, "fabricCryptoRelay", fabricBase, "/api/blockchain/readiness", cancellationToken);

        var bitcoinService = ResolveEnv("BITCOIN_SERVICE_URL") ?? "http://bitcoin-service.korenet.svc:80";
        await ProbeHttpAsync(checks, "bitcoinService", bitcoinService, "/health", cancellationToken, optional: true);

        var ethereumNode = ResolveEnv("ETHEREUM_NODE_URL") ?? "http://ethereum-node.korenet.svc:80";
        await ProbeHttpAsync(checks, "ethereumNode", ethereumNode, "/health", cancellationToken);

        var koreChain = ResolveEnv("KORECHAIN_ENDPOINT", "KoreChain:Endpoint", "KoreChain__Endpoint");
        if (!string.IsNullOrWhiteSpace(koreChain))
        {
            await ProbeHttpAsync(checks, "koreChainApi", koreChain, "/health", cancellationToken, optional: true);
        }

        foreach (var key in new[] { "fabricCryptoRelay", "ethereumNode" })
        {
            if (checks.TryGetValue(key, out var value)
                && (value.StartsWith("http_", StringComparison.Ordinal)
                    || value.StartsWith("unreachable:", StringComparison.Ordinal)
                    || value == "missing"))
            {
                ready = false;
                healthy = false;
            }
        }

        return new CryptoWithdrawalReadinessResult(ready, healthy, checks);
    }

    private string? ResolveEnv(params string[] keys)
    {
        foreach (var key in keys)
        {
            var fromEnv = Environment.GetEnvironmentVariable(key);
            if (!string.IsNullOrWhiteSpace(fromEnv))
            {
                return fromEnv;
            }

            var fromConfig = _configuration[key.Replace("__", ":")];
            if (!string.IsNullOrWhiteSpace(fromConfig))
            {
                return fromConfig;
            }
        }

        return null;
    }

    private async Task ProbeHttpAsync(
        Dictionary<string, string> checks,
        string name,
        string baseUrl,
        string path,
        CancellationToken cancellationToken,
        bool optional = false)
    {
        if (string.IsNullOrWhiteSpace(baseUrl))
        {
            checks[name] = optional ? "not_configured" : "missing";
            return;
        }

        try
        {
            var client = _httpClientFactory.CreateClient();
            client.Timeout = TimeSpan.FromSeconds(10);
            using var response = await client.GetAsync($"{baseUrl.TrimEnd('/')}{path}", cancellationToken);
            checks[name] = response.IsSuccessStatusCode ? "reachable" : $"http_{(int)response.StatusCode}";
        }
        catch (Exception ex)
        {
            checks[name] = optional ? $"optional_unavailable:{ex.Message}" : $"unreachable:{ex.Message}";
        }
    }
}
