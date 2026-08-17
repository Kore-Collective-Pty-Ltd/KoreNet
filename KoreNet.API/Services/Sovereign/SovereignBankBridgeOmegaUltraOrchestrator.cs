using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.ULL;
using Common.Fabric.Services;
using Fabric.Data.Repositories;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.Sovereign;

public interface ISovereignBankBridgeOmegaUltraOrchestrator
{
    Task<SovereignBankBridgeEcosystemResult> RunEcosystemAsync(
        SovereignBankBridgeEcosystemRequest request,
        HttpContext httpContext,
        CancellationToken ct = default);

    Task<SovereignEcosystemPhaseResult> RunSingleOmniFinalPhaseAsync(
        string phase,
        string koreId,
        string uetr,
        string swiftBic,
        string correlationId,
        CancellationToken ct = default);
}

public sealed class SovereignBankBridgeEcosystemRequest
{
    public string? CorrelationId { get; set; }
    public string? EntityId { get; set; }
    public string? KoreId { get; set; }
    public string? Uetr { get; set; }
    public string? SwiftCode { get; set; }
    public string? AccountNumber { get; set; }
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }
    public string? ApplicationId { get; set; }
    public string? BankApplicationId { get; set; }
    public string? AuditPassportTier { get; set; } = "SOVEREIGN_OMEGA_ULTRA";
    public bool IncludeSovereignStackRunAll { get; set; } = true;
    public bool IncludeUnifyOrchestrateIntegrate { get; set; } = true;
    public bool IncludeBankBridgeFullRetrieve { get; set; } = true;
}

public sealed class SovereignBankBridgeEcosystemResult
{
    public bool Success { get; set; }
    public string CorrelationId { get; set; } = string.Empty;
    public string ApexGrade { get; set; } = "SOVEREIGN_OMEGA_ULTRA";
    public List<SovereignEcosystemPhaseResult> Phases { get; set; } = new();
    public List<string> Failures { get; set; } = new();
    public Dictionary<string, object?> Summary { get; set; } = new();
}

public sealed class SovereignEcosystemPhaseResult
{
    public string Phase { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public int? HttpStatus { get; set; }
    public object? Detail { get; set; }
}

public sealed class SovereignBankBridgeOmegaUltraOrchestrator : ISovereignBankBridgeOmegaUltraOrchestrator
{
    public static readonly string[] OmniFinalPhases =
    {
        "ENHANCE", "ORCHESTRATE", "INTEGRATE", "CROSS_INTEGRATE", "VALIDATE", "MONITOR",
    };

    private readonly ILogger<SovereignBankBridgeOmegaUltraOrchestrator> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ISettlementTransactionRepository _settlementRepo;
    private readonly IUniversalVisibilityService _uvService;
    private readonly IULLComplianceBroadcastService _ullBroadcastService;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly IHostEnvironment _environment;

    public SovereignBankBridgeOmegaUltraOrchestrator(
        ILogger<SovereignBankBridgeOmegaUltraOrchestrator> logger,
        IAuditTrail auditTrail,
        ISettlementTransactionRepository settlementRepo,
        IUniversalVisibilityService uvService,
        IULLComplianceBroadcastService ullBroadcastService,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        IHostEnvironment environment)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _settlementRepo = settlementRepo;
        _uvService = uvService;
        _ullBroadcastService = ullBroadcastService;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _environment = environment;
    }

    public async Task<SovereignEcosystemPhaseResult> RunSingleOmniFinalPhaseAsync(
        string phase, string koreId, string uetr, string swiftBic, string correlationId, CancellationToken ct = default)
    {
        var normalized = phase.Trim().ToUpperInvariant().Replace("-", "_");
        if (!OmniFinalPhases.Contains(normalized, StringComparer.Ordinal))
            return new SovereignEcosystemPhaseResult { Phase = phase, Status = "FAILED", Detail = new { error = "Unknown phase" } };

        var (ok, detail, http) = await RunOmniFinalPhaseAsync(normalized, koreId, uetr, swiftBic, correlationId, ct);
        return new SovereignEcosystemPhaseResult
        {
            Phase = normalized,
            Status = ok ? "COMPLETED" : "FAILED",
            HttpStatus = http,
            Detail = detail,
        };
    }

    public async Task<SovereignBankBridgeEcosystemResult> RunEcosystemAsync(
        SovereignBankBridgeEcosystemRequest request,
        HttpContext httpContext,
        CancellationToken ct = default)
    {
        var correlationId = request.CorrelationId
            ?? httpContext.Request.Headers["X-Correlation-Id"].FirstOrDefault()
            ?? $"SOV-BB-OMEGA-{Guid.NewGuid():N}"[..24].ToUpperInvariant();
        var koreId = request.KoreId ?? request.EntityId ?? "SOVEREIGN-ECOSYSTEM";
        var uetr = global::Common.Fabric.Validation.UetrContract.RequireCanonical(request.Uetr, nameof(request.Uetr));
        var swift = (request.SwiftCode ?? "FIRNZAJJ").Trim().ToUpperInvariant();

        var result = new SovereignBankBridgeEcosystemResult { CorrelationId = correlationId };

        async Task Track(string name, Func<Task<(bool ok, object? detail, int? http)>> action)
        {
            try
            {
                var (ok, detail, http) = await action();
                result.Phases.Add(new SovereignEcosystemPhaseResult
                {
                    Phase = name,
                    Status = ok ? "COMPLETED" : "FAILED",
                    HttpStatus = http,
                    Detail = detail,
                });
                if (!ok) result.Failures.Add(name);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[OmegaUltra] {Phase} failed", name);
                result.Phases.Add(new SovereignEcosystemPhaseResult { Phase = name, Status = "FAILED", Detail = new { error = ex.Message } });
                result.Failures.Add(name);
            }
        }

        foreach (var phase in OmniFinalPhases)
            await Track($"OMNIFINAL_{phase}", () => RunOmniFinalPhaseAsync(phase, koreId, uetr, swift, correlationId, ct));

        if (request.IncludeSovereignStackRunAll)
            await Track("SOVEREIGN_STACK_ORCHESTRATE_ALL", () => PostInternalAsync(httpContext, "/api/v1/sovereign/stack/orchestrate-all", BuildStackBody(request, correlationId, koreId, uetr, swift), ct));

        if (request.IncludeUnifyOrchestrateIntegrate)
            await Track("UNIFY_ORCHESTRATE_INTEGRATE_ALL", () => PostInternalAsync(httpContext, "/api/Unify/orchestrate-integrate-all", new
            {
                correlationId,
                entityId = request.EntityId ?? koreId,
                accountId = request.AccountNumber ?? "62792142095",
                swiftCode = swift,
            }, ct));

        if (request.IncludeBankBridgeFullRetrieve)
            await Track("BANKBRIDGE_FULL_RETRIEVE", () => PostInternalAsync(httpContext, "/api/v1/BankBridge/sovereign-stack/full-retrieve", new
            {
                koreId,
                uetr,
                amount = request.Amount ?? 10000m,
                currency = request.Currency ?? "ZAR",
                senderBic = swift,
                senderAccount = request.AccountNumber ?? "62792142095",
                reference = correlationId,
            }, ct));

        await Track("ECOSYSTEM_HEALTH", () => GetInternalAsync(httpContext, "/health", ct));

        result.Success = result.Failures.Count == 0;
        result.Summary = new Dictionary<string, object?>
        {
            ["phasesCompleted"] = result.Phases.Count(p => p.Status == "COMPLETED"),
            ["phasesTotal"] = result.Phases.Count,
            ["tier"] = request.AuditPassportTier ?? "SOVEREIGN_OMEGA_ULTRA",
            ["koreId"] = koreId,
            ["uetr"] = uetr,
        };

        await _auditTrail.LogAsync("SovereignBankBridge.OmegaUltra.Ecosystem", new { correlationId, result.Success, result.Failures });
        return result;
    }

    private static object BuildStackBody(SovereignBankBridgeEcosystemRequest request, string correlationId, string koreId, string uetr, string swift) => new
    {
        correlationId,
        entityId = request.EntityId ?? koreId,
        koreId,
        uetr,
        swiftCode = swift,
        bic = swift,
        applicationId = request.ApplicationId ?? "SOVEREIGN-BANKBRIDGE-OMEGA",
        bankApplicationId = request.BankApplicationId ?? request.ApplicationId ?? "SOVEREIGN-BANKBRIDGE-OMEGA",
        amount = request.Amount,
        currency = request.Currency ?? "ZAR",
    };

    private async Task<(bool ok, object? detail, int? http)> RunOmniFinalPhaseAsync(
        string phase, string koreId, string uetr, string swift, string correlationId, CancellationToken ct)
    {
        switch (phase)
        {
            case "ENHANCE":
            {
                await _auditTrail.LogAsync("OmniFinal.ENHANCE", new { koreId, uetr, swift, correlationId });
                // FAIL-CLOSED: a well-formed SWIFT/BIC code is not settlement evidence; require the
                // same verified settlement standard as every other phase in this switch.
                var enhanceSettlement = await _settlementRepo.GetByPaymentIdAsync(koreId);
                var enhanceVerified = IsSettlementVerified(enhanceSettlement);
                return (enhanceVerified, new
                {
                    enhanced = enhanceVerified,
                    glPosted = enhanceSettlement?.GlPosted,
                    settlementStatus = enhanceSettlement?.Status,
                    swift,
                }, enhanceVerified ? 200 : 422);
            }
            case "ORCHESTRATE":
            {
                var existing = await _settlementRepo.GetByPaymentIdAsync(koreId);
                await _uvService.BroadcastOperationAsync("OMNIFINAL_ORCHESTRATE", new Dictionary<string, object>
                {
                    ["koreId"] = koreId, ["uetr"] = uetr,
                });
                // FAIL-CLOSED: an audit/broadcast is not settlement. Only mark complete when the
                // settlement actually exists, is GL-posted, has a reference, and is SETTLED.
                var orchestrateVerified = IsSettlementVerified(existing);
                return (orchestrateVerified, new
                {
                    settlementPresent = existing != null,
                    glPosted = existing?.GlPosted,
                    settlementStatus = existing?.Status,
                    status = orchestrateVerified ? "OMNIFINAL_ORCHESTRATE_COMPLETE" : "OMNIFINAL_ORCHESTRATE_UNVERIFIED",
                }, orchestrateVerified ? 200 : 422);
            }
            case "INTEGRATE":
            {
                await _uvService.BroadcastOperationAsync("OMNIFINAL_INTEGRATE", new Dictionary<string, object>
                {
                    ["koreId"] = koreId, ["uetr"] = uetr, ["module"] = "BankBridge",
                });
                // FAIL-CLOSED: require verified settlement/GL state before reporting integrated.
                var integrateSettlement = await _settlementRepo.GetByPaymentIdAsync(koreId);
                var integrateVerified = IsSettlementVerified(integrateSettlement);
                return (integrateVerified, new
                {
                    integrated = integrateVerified,
                    glPosted = integrateSettlement?.GlPosted,
                    settlementStatus = integrateSettlement?.Status,
                }, integrateVerified ? 200 : 422);
            }
            case "CROSS_INTEGRATE":
            {
                await _auditTrail.LogAsync("OmniFinal.CROSS_INTEGRATE", new { koreId, uetr, swift, correlationId });
                // FAIL-CLOSED: require verified settlement/GL state before reporting cross-integrated.
                var crossSettlement = await _settlementRepo.GetByPaymentIdAsync(koreId);
                var crossVerified = IsSettlementVerified(crossSettlement);
                return (crossVerified, new
                {
                    crossIntegrated = crossVerified,
                    glPosted = crossSettlement?.GlPosted,
                    settlementStatus = crossSettlement?.Status,
                }, crossVerified ? 200 : 422);
            }
            case "VALIDATE":
            {
                var settlement = await _settlementRepo.GetByPaymentIdAsync(koreId);
                var valid = IsSettlementVerified(settlement);
                return (valid, new
                {
                    settlementFound = settlement != null,
                    glPosted = settlement?.GlPosted,
                    settlementReference = settlement?.SettlementReference,
                    settlementStatus = settlement?.Status,
                }, valid ? 200 : 422);
            }
            case "MONITOR":
            {
                var broadcast = await _ullBroadcastService.BroadcastComplianceStatusAsync(koreId, ct);
                var compliance = await _uvService.GetComplianceVisibilityAsync(ct);
                // FAIL-CLOSED: monitoring an unsettled payment is not completion; require verified state.
                var monitorSettlement = await _settlementRepo.GetByPaymentIdAsync(koreId);
                var monitorVerified = IsSettlementVerified(monitorSettlement);
                return (monitorVerified, new
                {
                    broadcastId = broadcast?.BroadcastId.ToString(),
                    complianceScore = compliance.OverallComplianceScore,
                    glPosted = monitorSettlement?.GlPosted,
                    settlementStatus = monitorSettlement?.Status,
                }, monitorVerified ? 200 : 422);
            }
            default:
                return (false, new { error = "Unknown phase" }, 400);
        }
    }

    // FAIL-CLOSED verification: a phase is only "complete" when the settlement is real, GL-posted,
    // has a settlement reference, and is in SETTLED status.
    private static bool IsSettlementVerified(Fabric.Data.Entities.SettlementTransactionEntity? settlement) =>
        settlement != null
        && settlement.GlPosted
        && !string.IsNullOrWhiteSpace(settlement.SettlementReference)
        && string.Equals(settlement.Status, "SETTLED", StringComparison.OrdinalIgnoreCase);

    private string ResolveInternalApiBase()
    {
        var configured = _configuration["KORENET_INTERNAL_API_URL"] ?? Environment.GetEnvironmentVariable("KORENET_INTERNAL_API_URL");
        if (!string.IsNullOrWhiteSpace(configured)) return configured.TrimEnd('/');
        return _environment.IsProduction()
            ? "http://korenet-akskoreneet-korenet-api.korenet.svc.cluster.local:8080"
            : "http://127.0.0.1:8080";
    }

    private async Task<(bool ok, object? detail, int? http)> PostInternalAsync(HttpContext ctx, string path, object body, CancellationToken ct)
    {
        var client = _httpClientFactory.CreateClient("KoreNetInternal");
        var json = JsonSerializer.Serialize(body);
        using var req = new HttpRequestMessage(HttpMethod.Post, $"{ResolveInternalApiBase()}{path}")
        {
            Content = new StringContent(json, Encoding.UTF8, "application/json"),
        };
        ForwardAuthHeaders(ctx, req);
        var resp = await client.SendAsync(req, ct);
        var text = await resp.Content.ReadAsStringAsync(ct);
        object? detail;
        try { detail = JsonSerializer.Deserialize<JsonElement>(text); }
        catch { detail = text.Length > 500 ? text[..500] : text; }
        return (resp.IsSuccessStatusCode, detail, (int)resp.StatusCode);
    }

    private async Task<(bool ok, object? detail, int? http)> GetInternalAsync(HttpContext ctx, string path, CancellationToken ct)
    {
        var client = _httpClientFactory.CreateClient("KoreNetInternal");
        using var req = new HttpRequestMessage(HttpMethod.Get, $"{ResolveInternalApiBase()}{path}");
        ForwardAuthHeaders(ctx, req);
        var resp = await client.SendAsync(req, ct);
        return (resp.IsSuccessStatusCode, await resp.Content.ReadAsStringAsync(ct), (int)resp.StatusCode);
    }

    private static void ForwardAuthHeaders(HttpContext ctx, HttpRequestMessage req)
    {
        if (ctx.Request.Headers.TryGetValue("Authorization", out var auth))
            req.Headers.TryAddWithoutValidation("Authorization", auth.ToString());
        if (ctx.Request.Headers.TryGetValue("X-Correlation-Id", out var cid))
            req.Headers.TryAddWithoutValidation("X-Correlation-Id", cid.ToString());
    }
}
