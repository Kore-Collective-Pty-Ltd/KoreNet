using System.Diagnostics;
using System.Security.Claims;
using System.Text.Json;
using global::Common.Fabric.Services;
using KoreOrchestrator.Module.Services;
using Microsoft.AspNetCore.Hosting;

namespace KoreNet.API.Services.Ecosystem;

public sealed class EcosystemApexOrchestrationService : IEcosystemApexOrchestrationService
{
    private static readonly JsonSerializerOptions JsonOptions = new() { PropertyNameCaseInsensitive = true };

    private static readonly TimeSpan ModuleProbeTimeout = TimeSpan.FromSeconds(8);

    // Whole-fan-out ceiling. Modules are probed concurrently, so this bounds the
    // health endpoint even when every module is unreachable.
    private static readonly TimeSpan EcosystemProbeBudget = TimeSpan.FromSeconds(12);

    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly IWebHostEnvironment _environment;
    private readonly IUniversalVisibilityService _visibilityService;
    private readonly IOmegaOmegaPrimeInfinityOrchestrationService? _omegaOrchestrator;
    private readonly IHttpContextAccessor _httpContextAccessor;
    private readonly ILogger<EcosystemApexOrchestrationService> _logger;

    private EcosystemRegistryDocument? _cachedRegistry;
    private IReadOnlyList<string>? _targetIds;

    public EcosystemApexOrchestrationService(
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        IWebHostEnvironment environment,
        IUniversalVisibilityService visibilityService,
        IHttpContextAccessor httpContextAccessor,
        ILogger<EcosystemApexOrchestrationService> logger,
        IOmegaOmegaPrimeInfinityOrchestrationService? omegaOrchestrator = null)
    {
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _environment = environment;
        _visibilityService = visibilityService;
        _httpContextAccessor = httpContextAccessor;
        _logger = logger;
        _omegaOrchestrator = omegaOrchestrator;
    }

    public IReadOnlyList<string> GetCrossIntegrationTargetIds() =>
        _targetIds ?? Array.Empty<string>();

    public async Task<EcosystemRegistryDocument> GetRegistryAsync(CancellationToken ct = default)
    {
        if (_cachedRegistry != null)
            return _cachedRegistry;

        var path = Path.Combine(_environment.ContentRootPath, "Ecosystem", "ecosystem-registry.json");
        if (!File.Exists(path))
            throw new FileNotFoundException("Ecosystem registry not found", path);

        await using var stream = File.OpenRead(path);
        var doc = await JsonSerializer.DeserializeAsync<EcosystemRegistryDocument>(stream, JsonOptions, ct)
                  ?? new EcosystemRegistryDocument();

        MergeConfigurationEndpoints(doc);
        _cachedRegistry = doc;
        _targetIds = doc.Modules.Select(m => m.Id).ToList();
        return doc;
    }

    public async Task<EcosystemHealthReport> ProbeEcosystemHealthAsync(string correlationId, CancellationToken ct = default)
    {
        var registry = await GetRegistryAsync(ct);
        var client = _httpClientFactory.CreateClient("EcosystemHealthProbe");
        client.Timeout = ModuleProbeTimeout;

        using var budget = CancellationTokenSource.CreateLinkedTokenSource(ct);
        budget.CancelAfter(EcosystemProbeBudget);

        var results = (await Task.WhenAll(
                registry.Modules.Select(module => ProbeModuleAsync(client, module, budget.Token))))
            .ToList();

        var healthy = results.Count(r => r.Reachable);
        return new EcosystemHealthReport
        {
            CorrelationId = correlationId,
            Version = registry.Version,
            TotalModules = results.Count,
            HealthyCount = healthy,
            UnreachableCount = results.Count - healthy,
            OverallStatus = healthy == results.Count ? "HEALTHY"
                : healthy > 0 ? "DEGRADED" : "UNAVAILABLE",
            Modules = results,
            ReportedAt = DateTime.UtcNow
        };
    }

    public Task<M365AuthContext> GetM365AuthContextAsync(string correlationId, CancellationToken ct = default)
    {
        var user = _httpContextAccessor.HttpContext?.User;
        var authenticated = user?.Identity?.IsAuthenticated == true;

        static string? Claim(ClaimsPrincipal? u, string type) =>
            u?.FindFirst(type)?.Value ?? u?.FindFirst(c => c.Type.EndsWith(type, StringComparison.OrdinalIgnoreCase))?.Value;

        var ctx = new M365AuthContext
        {
            CorrelationId = correlationId,
            Authenticated = authenticated,
            ObjectId = Claim(user, "oid") ?? Claim(user, "http://schemas.microsoft.com/identity/claims/objectidentifier"),
            TenantId = Claim(user, "tid") ?? Claim(user, "http://schemas.microsoft.com/identity/claims/tenantid"),
            UserPrincipalName = Claim(user, "preferred_username") ?? Claim(user, ClaimTypes.Upn),
            DisplayName = Claim(user, ClaimTypes.Name) ?? Claim(user, "name"),
            Roles = user?.FindAll(ClaimTypes.Role).Select(c => c.Value).Distinct().ToList() ?? new List<string>(),
            AuthScheme = user?.Identity?.AuthenticationType ?? "none",
            PassportTier = _configuration["EcosystemApex:DefaultPassportTier"] ?? "OMEGA_ULTRA_INFINITY",
            EnabledAuthLayers = new List<string> { "m365-entra-jwt", "kore-passport", "lick-hmac" }
        };

        if (user?.IsInRole("superadmin") == true || user?.IsInRole("omniversal.full") == true)
            ctx.PassportTier = "SOVEREIGN_OMNIVERSAL";

        return Task.FromResult(ctx);
    }

    public async Task<EcosystemCrossIntegrateResult> ExecuteCrossIntegrationAsync(
        EcosystemCrossIntegrateRequest request,
        CancellationToken ct = default)
    {
        var entityId = request.EntityId ?? "ecosystem-global";
        var registry = await GetRegistryAsync(ct);
        var integrations = new List<EcosystemIntegrationItem>();

        foreach (var module in registry.Modules)
        {
            var ok = false;
            try
            {
                await _visibilityService.BroadcastOperationAsync(
                    "ecosystem-apex-cross-integrate",
                    new Dictionary<string, object>
                    {
                        ["correlationId"] = request.CorrelationId,
                        ["entityId"] = entityId,
                        ["target"] = module.Id,
                        ["auditPassportTier"] = request.AuditPassportTier ?? "OMEGA_ULTRA_INFINITY",
                        ["category"] = module.Category,
                        ["timestamp"] = DateTime.UtcNow
                    });
                ok = true;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "[EcosystemApex] Cross-integration broadcast failed for {Target} correlationId={CorrelationId}",
                    module.Id, request.CorrelationId);
            }

            integrations.Add(new EcosystemIntegrationItem
            {
                Target = module.Id,
                Success = ok,
                Status = ok ? "broadcast-completed" : "broadcast-failed"
            });
        }

        var health = await ProbeEcosystemHealthAsync(request.CorrelationId, ct);
        object? omegaResult = null;

        if (request.IncludeOmegaOrchestration && _omegaOrchestrator != null)
        {
            try
            {
                var omega = await _omegaOrchestrator.GetEcosystemHealthAsync(ct);
                omegaResult = omega;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "[EcosystemApex] Omega orchestration health probe failed correlationId={CorrelationId}",
                    request.CorrelationId);
                omegaResult = new { error = ex.Message };
            }
        }

        var succeeded = integrations.Count(i => i.Success);
        return new EcosystemCrossIntegrateResult
        {
            CorrelationId = request.CorrelationId,
            EntityId = entityId,
            Success = succeeded == integrations.Count,
            TargetsProcessed = integrations.Count,
            TargetsSucceeded = succeeded,
            Integrations = integrations,
            Health = health,
            OmegaResult = omegaResult,
            CompletedAt = DateTime.UtcNow
        };
    }

    private void MergeConfigurationEndpoints(EcosystemRegistryDocument doc)
    {
        foreach (var module in doc.Modules)
        {
            var url = _configuration.GetValue<string>($"EcosystemServices:{module.Id}:Url");
            if (!string.IsNullOrWhiteSpace(url))
                module.ExternalUrl = url.TrimEnd('/');
        }
    }

    private static async Task<EcosystemModuleHealth> ProbeModuleAsync(
        HttpClient client,
        EcosystemModuleEntry module,
        CancellationToken ct)
    {
        var baseUrl = !string.IsNullOrWhiteSpace(module.ExternalUrl)
            ? module.ExternalUrl
            : $"http://{module.ClusterHost}:{module.Port}";
        var endpoint = $"{baseUrl.TrimEnd('/')}{module.HealthPath}";
        var sw = Stopwatch.StartNew();

        try
        {
            using var response = await client.GetAsync(endpoint, ct);
            sw.Stop();
            var reachable = response.IsSuccessStatusCode
                || response.StatusCode == System.Net.HttpStatusCode.Unauthorized
                || response.StatusCode == System.Net.HttpStatusCode.Forbidden;

            return new EcosystemModuleHealth
            {
                Id = module.Id,
                Category = module.Category,
                Status = reachable ? "REACHABLE" : "UNHEALTHY",
                Reachable = reachable,
                HttpStatusCode = (int)response.StatusCode,
                LatencyMs = sw.ElapsedMilliseconds,
                Endpoint = endpoint,
                AuthLayers = module.Auth,
                Capabilities = module.Capabilities
            };
        }
        catch (Exception ex)
        {
            sw.Stop();
            return new EcosystemModuleHealth
            {
                Id = module.Id,
                Category = module.Category,
                Status = "UNREACHABLE",
                Reachable = false,
                LatencyMs = sw.ElapsedMilliseconds,
                Endpoint = endpoint,
                AuthLayers = module.Auth,
                Capabilities = module.Capabilities,
                Error = ex.Message
            };
        }
    }
}
