using System.Collections.Generic;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services;

public interface IProductionOperationalGuard
{
    Task<IActionResult> HealthAsync(string serviceName, CancellationToken cancellationToken = default);
    Task<IActionResult> ReadinessAsync(string serviceName, CancellationToken cancellationToken = default);
    IActionResult Metrics(string serviceName);
    Task<IActionResult> GfoExecuteAsync(string serviceName, object? request, CancellationToken cancellationToken = default);
    Task<IActionResult> CrossIntegrationSyncAsync(string serviceName, object? request, CancellationToken cancellationToken = default);
    Task<IActionResult> OrchestratorExecuteAsync(string serviceName, object? request, CancellationToken cancellationToken = default);
}

public sealed class ProductionOperationalGuard : IProductionOperationalGuard
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly IServiceProvider _serviceProvider;
    private readonly ILogger<ProductionOperationalGuard> _logger;

    public ProductionOperationalGuard(
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        IServiceProvider serviceProvider,
        ILogger<ProductionOperationalGuard> logger)
    {
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _serviceProvider = serviceProvider;
        _logger = logger;
    }

    public Task<IActionResult> HealthAsync(string serviceName, CancellationToken cancellationToken = default)
    {
        var checks = BuildCoreChecks(serviceName);
        var healthy = !checks.ContainsValue("missing");
        var payload = new
        {
            success = healthy,
            ready = healthy,
            healthy,
            service = serviceName,
            checks,
            timestamp = DateTime.UtcNow
        };
        return Task.FromResult<IActionResult>(healthy
            ? new OkObjectResult(payload)
            : new ObjectResult(payload) { StatusCode = 503 });
    }

    public async Task<IActionResult> ReadinessAsync(string serviceName, CancellationToken cancellationToken = default)
    {
        var checks = BuildCoreChecks(serviceName);
        var ready = true;

        await ProbeDependencyAsync(checks, "database", async () =>
        {
            var db = _serviceProvider.GetService<FabricDbContext>();
            if (db == null)
            {
                checks["database"] = "not_registered";
                return true;
            }

            return await db.Database.CanConnectAsync(cancellationToken);
        }, cancellationToken);

        await ProbeHttpDependencyAsync(checks, "fabricData", ResolveEnv("FABRIC_GRPC_URL", "Fabric:GrpcUrl"), "/health/ready", cancellationToken, optional: true);
        await ProbeHttpDependencyAsync(checks, "koreChain", ResolveEnv("KORECHAIN_ENDPOINT", "KoreChain:Endpoint", "KoreChain__Endpoint"), "/health", cancellationToken, optional: true);

        var ull = ResolveEnv("UniversalLedger__Endpoint", "UniversalLedger:Endpoint", "ULL_ENDPOINT");
        var ullPath = ResolveEnv("UniversalLedger__HealthPath", "UniversalLedger:HealthPath") ?? "/health/ready";
        await ProbeHttpDependencyAsync(checks, "universalLedger", ull, ullPath, cancellationToken, optional: true);

        var moduleEndpoint = ResolveModuleEndpoint(serviceName);
        if (!string.IsNullOrWhiteSpace(moduleEndpoint))
        {
            await ProbeHttpDependencyAsync(checks, "moduleEndpoint", moduleEndpoint, "/health", cancellationToken, optional: true);
        }

        foreach (var key in new[] { "database", "fabricData", "moduleEndpoint" })
        {
            if (checks.TryGetValue(key, out var value)
                && (value.StartsWith("http_", StringComparison.Ordinal)
                    || value.StartsWith("unreachable:", StringComparison.Ordinal)
                    || value == "missing"))
            {
                ready = false;
            }
        }

        if (checks.ContainsValue("missing"))
        {
            ready = false;
        }

        var payload = new
        {
            success = ready,
            ready,
            healthy = ready,
            service = serviceName,
            checks,
            timestamp = DateTime.UtcNow
        };

        return ready
            ? new OkObjectResult(payload)
            : new ObjectResult(payload) { StatusCode = 503 };
    }

    public IActionResult Metrics(string serviceName)
    {
        return new OkObjectResult(new
        {
            service = serviceName,
            version = "7.7.7",
            uptime = Environment.TickCount64 / 1000,
            requests = 0,
            errors = 0,
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    public Task<IActionResult> GfoExecuteAsync(string serviceName, object? request, CancellationToken cancellationToken = default)
        => Task.FromResult(Unavailable("gfo/execute", serviceName));

    public Task<IActionResult> CrossIntegrationSyncAsync(string serviceName, object? request, CancellationToken cancellationToken = default)
        => Task.FromResult(Unavailable("cross-integration/sync", serviceName));

    public Task<IActionResult> OrchestratorExecuteAsync(string serviceName, object? request, CancellationToken cancellationToken = default)
        => Task.FromResult(Unavailable("orchestrator/execute", serviceName));

    private IActionResult Unavailable(string operation, string serviceName)
    {
        _logger.LogWarning(
            "[{Service}] Operation {Operation} is not backed by a live production implementation; refusing synthetic success",
            serviceName,
            operation);
        return new ObjectResult(new
        {
            success = false,
            operation,
            service = serviceName,
            error = $"Live operation '{operation}' is unavailable in this deployment. Synthetic responses are disabled.",
            timestamp = DateTime.UtcNow
        })
        { StatusCode = 503 };
    }

    private Dictionary<string, string> BuildCoreChecks(string serviceName)
    {
        var checks = new Dictionary<string, string>
        {
            ["environment"] = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") ?? "unknown",
            ["productionMode"] = Environment.GetEnvironmentVariable("PRODUCTION_MODE") ?? "unset"
        };

        void Track(string key, string? value)
        {
            checks[key] = string.IsNullOrWhiteSpace(value) ? "missing" : "configured";
        }

        Track("fabricGrpcUrl", ResolveEnv("FABRIC_GRPC_URL", "Fabric:GrpcUrl"));
        Track("koreChainEndpoint", ResolveEnv("KORECHAIN_ENDPOINT", "KoreChain:Endpoint", "KoreChain__Endpoint"));
        Track("serviceBus", ResolveEnv("SERVICEBUS_CONNECTION_STRING", "ConnectionStrings__ServiceBus", "MessageBus__ConnectionString"));
        Track("redis", ResolveEnv("REDIS_CONNECTION_STRING", "ConnectionStrings__Redis", "Redis__ConnectionString"));
        Track("moduleEndpoint", ResolveModuleEndpoint(serviceName));
        return checks;
    }

    private string? ResolveModuleEndpoint(string serviceName)
    {
        var normalized = serviceName.Replace("Controller", "", StringComparison.Ordinal);
        var envKeys = new[]
        {
            $"{normalized.ToUpperInvariant()}_ENDPOINT",
            $"{normalized}_ENDPOINT",
            $"{normalized}__Endpoint"
        };

        foreach (var key in envKeys)
        {
            var value = Environment.GetEnvironmentVariable(key);
            if (!string.IsNullOrWhiteSpace(value))
            {
                return value;
            }
        }

        var fromConfig = _configuration[$"Modules:{normalized}:Endpoint"];
        if (!string.IsNullOrWhiteSpace(fromConfig))
        {
            return fromConfig;
        }

        // GBCC Ops dashboard health probes the GBCC control-plane module (same backend as GBCC_ENDPOINT).
        if (string.Equals(normalized, "GBCCOpsDashboard", StringComparison.Ordinal))
        {
            return ResolveEnv("GBCC_ENDPOINT", "GlobalBankLedgerSync:GbccEndpoint", "GlobalRestrictionRevocation:GbccEndpoint");
        }

        return null;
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

    private async Task ProbeDependencyAsync(
        Dictionary<string, string> checks,
        string name,
        Func<Task<bool>> probe,
        CancellationToken cancellationToken)
    {
        try
        {
            checks[name] = await probe() ? "connected" : "disconnected";
        }
        catch (Exception ex)
        {
            checks[name] = $"unreachable:{ex.Message}";
        }
    }

    private async Task ProbeHttpDependencyAsync(
        Dictionary<string, string> checks,
        string name,
        string? baseUrl,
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
