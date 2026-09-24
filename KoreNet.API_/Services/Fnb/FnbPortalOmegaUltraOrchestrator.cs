using System.Text;
using System.Text.Json;
using KoreNet.API.Services;
using KoreNet.API.Services.Sovereign;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Http;

namespace KoreNet.API.Services.Fnb;

public interface IFnbPortalOmegaUltraOrchestrator
{
    Task<FnbPortalOmegaUltraResult> RunPortalEcosystemAsync(
        FnbPortalOmegaUltraRequest request,
        HttpContext httpContext,
        CancellationToken ct = default);
}

public sealed class FnbPortalOmegaUltraRequest
{
    public string? CorrelationId { get; set; }
    public string? KoreId { get; set; }
    public string? Uetr { get; set; }
    public string? SwiftCode { get; set; } = "FIRNZAJJ";
    public string? SenderAccount { get; set; } = "62792142095";
    public string? BeneficiaryAccount { get; set; } = "63143136273";
    public decimal? Amount { get; set; } = 10000m;
    public string? Currency { get; set; } = "ZAR";
    public bool IncludeBankRail { get; set; }
    public bool IncludeOmegaUltraEcosystem { get; set; } = true;
}

public sealed class FnbPortalOmegaUltraResult
{
    public bool Success { get; set; }
    public string CorrelationId { get; set; } = string.Empty;
    public string Portal { get; set; } = "https://fnb.korenet.cloud";
    public string ApexGrade { get; set; } = "FNB_PORTAL_OMEGA_ULTRA";
    public List<FnbPortalPhaseResult> Phases { get; set; } = new();
    public List<string> Failures { get; set; } = new();
    public Dictionary<string, object?> Summary { get; set; } = new();
    public SovereignBankBridgeEcosystemResult? OmegaUltraEcosystem { get; set; }
}

public sealed class FnbPortalPhaseResult
{
    public string Phase { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public object? Detail { get; set; }
}

public sealed class FnbPortalOmegaUltraOrchestrator : IFnbPortalOmegaUltraOrchestrator
{
    private readonly ISovereignBankBridgeOmegaUltraOrchestrator _omegaUltra;
    private readonly ISovereignStackOverrideService _sovereignOverride;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<FnbPortalOmegaUltraOrchestrator> _logger;

    public FnbPortalOmegaUltraOrchestrator(
        ISovereignBankBridgeOmegaUltraOrchestrator omegaUltra,
        ISovereignStackOverrideService sovereignOverride,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<FnbPortalOmegaUltraOrchestrator> logger)
    {
        _omegaUltra = omegaUltra;
        _sovereignOverride = sovereignOverride;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<FnbPortalOmegaUltraResult> RunPortalEcosystemAsync(
        FnbPortalOmegaUltraRequest request,
        HttpContext httpContext,
        CancellationToken ct = default)
    {
        var correlationId = request.CorrelationId
            ?? httpContext.Request.Headers["X-Correlation-Id"].FirstOrDefault()
            ?? $"FNB-PORTAL-OMEGA-{Guid.NewGuid():N}"[..28].ToUpperInvariant();
        var koreId = request.KoreId ?? "KORE-FNB-PORTAL";
        var uetr = global::Common.Fabric.Validation.UetrContract.RequireCanonical(request.Uetr, nameof(request.Uetr));
        var swift = (request.SwiftCode ?? "FIRNZAJJ").Trim().ToUpperInvariant();

        var result = new FnbPortalOmegaUltraResult { CorrelationId = correlationId };

        async Task Track(string phase, Func<Task<(bool ok, object? detail)>> action)
        {
            try
            {
                var (ok, detail) = await action();
                result.Phases.Add(new FnbPortalPhaseResult
                {
                    Phase = phase,
                    Status = ok ? "COMPLETED" : "FAILED",
                    Detail = detail,
                });
                if (!ok) result.Failures.Add(phase);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[FnbPortalOmegaUltra] {Phase} failed", phase);
                result.Phases.Add(new FnbPortalPhaseResult
                {
                    Phase = phase,
                    Status = "FAILED",
                    Detail = new { error = ex.Message },
                });
                result.Failures.Add(phase);
            }
        }

        await Track("FNB_PORTAL_ENHANCE", async () =>
        {
            var overrideStatus = _sovereignOverride.Evaluate(httpContext);
            var credsOk = !string.IsNullOrWhiteSpace(FnbApiCredentialResolver.ResolveClientId(_configuration))
                && !string.IsNullOrWhiteSpace(FnbApiCredentialResolver.ResolveClientSecret(_configuration));
            var ok = overrideStatus.Active;
            return (ok, new
            {
                portal = result.Portal,
                sovereignOverrideActive = overrideStatus.Active,
                sovereignReason = overrideStatus.Reason,
                fnbOAuthConfigured = credsOk,
                edgeBaseUrl = FnbApiCredentialResolver.ResolveBaseUrl(_configuration),
            });
        });

        await Track("FNB_PORTAL_INTEGRATE", async () =>
        {
            var pack = new
            {
                portal = result.Portal,
                apiBase = "https://api.korenet.cloud",
                omegaUltra = new
                {
                    ecosystem = "https://api.korenet.cloud/api/v1/fnb/portal/omega-ultra/ecosystem",
                    bankBridge = "https://api.korenet.cloud/api/v1/sovereign/bankbridge/omega-ultra/ecosystem",
                    dashboard = "https://api.korenet.cloud/api/omega-ultra/dashboard",
                },
                swift,
                koreId,
                uetr,
            };
            await Task.CompletedTask;
            return (true, (object?)pack);
        });

        await Track("FNB_PORTAL_CROSS_INTEGRATE", async () =>
        {
            var health = await GetInternalAsync(httpContext, "/api/v1/fnb/portal/health", ct);
            var omegaHealth = await GetInternalAsync(httpContext, "/api/v1/sovereign/bankbridge/omega-ultra/health", ct);
            var ok = health.ok && omegaHealth.ok;
            return (ok, new
            {
                fnbPortalHealth = health.detail,
                omegaUltraHealth = omegaHealth.detail,
                linkedHosts = new[] { "fnb.korenet.cloud", "api.korenet.cloud", "fnb.edge.korenet.cloud" },
            });
        });

        await Track("FNB_PORTAL_ORCHESTRATE", async () =>
        {
            if (!request.IncludeOmegaUltraEcosystem)
                return (true, new { skipped = true, reason = "IncludeOmegaUltraEcosystem=false" });

            var ecosystemRequest = new SovereignBankBridgeEcosystemRequest
            {
                CorrelationId = correlationId,
                KoreId = koreId,
                Uetr = uetr,
                SwiftCode = swift,
                AccountNumber = request.SenderAccount,
                Amount = request.Amount,
                Currency = request.Currency,
                ApplicationId = "FNB-PORTAL-OMEGA-ULTRA",
                BankApplicationId = "FNB-PORTAL-OMEGA-ULTRA",
                AuditPassportTier = "FNB_PORTAL_OMEGA_ULTRA",
                IncludeSovereignStackRunAll = true,
                IncludeUnifyOrchestrateIntegrate = true,
                IncludeBankBridgeFullRetrieve = true,
            };

            result.OmegaUltraEcosystem = await _omegaUltra.RunEcosystemAsync(ecosystemRequest, httpContext, ct);
            var ok = result.OmegaUltraEcosystem.Success;
            return (ok, new
            {
                apexGrade = result.OmegaUltraEcosystem.ApexGrade,
                phases = result.OmegaUltraEcosystem.Phases,
                failures = result.OmegaUltraEcosystem.Failures,
                summary = result.OmegaUltraEcosystem.Summary,
            });
        });

        if (request.IncludeBankRail)
        {
            await Track("FNB_BANK_RAIL_ISO20022", async () =>
            {
                var body = new
                {
                    uetr,
                    koreId,
                    amount = request.Amount,
                    currency = request.Currency,
                    senderAccount = request.SenderAccount,
                    beneficiaryAccount = request.BeneficiaryAccount,
                    beneficiaryBic = swift,
                    runbookId = "RB-FNB-PORTAL-OMEGA-ULTRA",
                };
                var rail = await PostInternalAsync(httpContext, "/api/v1/fnb/iso20022/initiate", body, ct);
                return (rail.ok, rail.detail);
            });
        }

        result.Success = result.Failures.Count == 0;
        result.Summary = new Dictionary<string, object?>
        {
            ["phasesCompleted"] = result.Phases.Count(p => p.Status == "COMPLETED"),
            ["phasesTotal"] = result.Phases.Count,
            ["koreId"] = koreId,
            ["uetr"] = uetr,
            ["swift"] = swift,
            ["omegaUltraIncluded"] = request.IncludeOmegaUltraEcosystem,
            ["bankRailIncluded"] = request.IncludeBankRail,
        };

        return result;
    }

    private string ResolveInternalApiBase()
    {
        var configured = _configuration["KORENET_INTERNAL_API_URL"]
            ?? Environment.GetEnvironmentVariable("KORENET_INTERNAL_API_URL");
        if (!string.IsNullOrWhiteSpace(configured)) return configured.TrimEnd('/');
        return "http://korenet-akskoreneet-korenet-api.korenet.svc.cluster.local:8080";
    }

    private async Task<(bool ok, object? detail)> PostInternalAsync(
        HttpContext ctx, string path, object body, CancellationToken ct)
    {
        var client = _httpClientFactory.CreateClient("KoreNetInternal");
        var json = JsonSerializer.Serialize(body);
        using var req = new HttpRequestMessage(HttpMethod.Post, $"{ResolveInternalApiBase()}{path}")
        {
            Content = new StringContent(json, Encoding.UTF8, "application/json"),
        };
        ForwardAuth(ctx, req);
        var resp = await client.SendAsync(req, ct);
        var text = await resp.Content.ReadAsStringAsync(ct);
        object? detail;
        try { detail = JsonSerializer.Deserialize<JsonElement>(text); }
        catch { detail = text.Length > 800 ? text[..800] : text; }
        return (resp.IsSuccessStatusCode, detail);
    }

    private async Task<(bool ok, object? detail)> GetInternalAsync(
        HttpContext ctx, string path, CancellationToken ct)
    {
        var client = _httpClientFactory.CreateClient("KoreNetInternal");
        using var req = new HttpRequestMessage(HttpMethod.Get, $"{ResolveInternalApiBase()}{path}");
        ForwardAuth(ctx, req);
        var resp = await client.SendAsync(req, ct);
        var text = await resp.Content.ReadAsStringAsync(ct);
        object? detail;
        try { detail = JsonSerializer.Deserialize<JsonElement>(text); }
        catch { detail = text; }
        return (resp.IsSuccessStatusCode, detail);
    }

    private static void ForwardAuth(HttpContext ctx, HttpRequestMessage req)
    {
        if (ctx.Request.Headers.TryGetValue("Authorization", out var auth))
            req.Headers.TryAddWithoutValidation("Authorization", auth.ToString());
        if (ctx.Request.Headers.TryGetValue("X-Correlation-Id", out var cid))
            req.Headers.TryAddWithoutValidation("X-Correlation-Id", cid.ToString());
    }
}
