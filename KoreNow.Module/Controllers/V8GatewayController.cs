using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using KoreNow.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace KoreNow.Module.Controllers;

/// <summary>
/// v8 Auto-Gateway surface — the five UniversalAPIs declared in
/// config/korenow/banking-gateway-infrastructure.v8.yaml, wired to the
/// module's real rail services. Every endpoint requires a valid LICK
/// signature over the exact request body; fail-closed throughout.
/// </summary>
[ApiController]
[Route("v8/gateway")]
public sealed class V8GatewayController : ControllerBase
{
    private static readonly JsonSerializerOptions JsonOpts = new() { PropertyNameCaseInsensitive = true };
    private const string InfraSpec = "korenow/banking-gateway-infrastructure.v8";

    private readonly IKoreNowSpecProvider _specs;
    private readonly IKoreNowSwiftUniversalSettlementService _settlement;
    private readonly IV8ComplianceService _compliance;
    private readonly IV8GatewayRailsService _rails;
    private readonly LickRequestAuth _lickAuth;
    private readonly IAuditTrail _audit;

    public V8GatewayController(
        IKoreNowSpecProvider specs,
        IKoreNowSwiftUniversalSettlementService settlement,
        IV8ComplianceService compliance,
        IV8GatewayRailsService rails,
        LickRequestAuth lickAuth,
        IAuditTrail audit)
    {
        _specs = specs;
        _settlement = settlement;
        _compliance = compliance;
        _rails = rails;
        _lickAuth = lickAuth;
        _audit = audit;
    }

    /// <summary>Declared gateway spec — layers, auto-gateway rules, mesh.</summary>
    [HttpGet("spec")]
    public IActionResult GetSpec()
    {
        var node = _specs.GetSpec(InfraSpec);
        if (node == null) return V8Envelope.SpecUnavailable(InfraSpec);
        return Ok(V8Envelope.Ok(node, V8Envelope.SourceDeclared, "BANKING-GATEWAY-INFRASTRUCTURE", Request));
    }

    /// <summary>Declared gateway onboarding registry — onboarded bank descriptors.</summary>
    [HttpGet("onboardings")]
    public IActionResult GetOnboardings()
    {
        var onboardings = _specs.GetSection("korenow/gateway-onboardings.v8", "onboardings");
        if (onboardings == null) return V8Envelope.SpecUnavailable("korenow/gateway-onboardings.v8");
        return Ok(V8Envelope.Ok(new
        {
            attestation = "declared descriptors — live rail enrollment is a separate gated ceremony",
            onboardings
        }, V8Envelope.SourceDeclared, "V8-GATEWAY-ONBOARDINGS-001", Request));
    }

    /// <summary>
    /// Open a new gateway — validates the declared credential shape
    /// (institution + rail references, never raw secrets) and registers an
    /// audited gateway descriptor. No live rail enrollment is performed.
    /// </summary>
    [HttpPost("onboard")]
    public async Task<IActionResult> Onboard(CancellationToken ct)
    {
        var (body, request, err) = await ReadSigned<V8OnboardRequest>("v8.gateway.onboard");
        if (err != null) return err;

        if (string.IsNullOrWhiteSpace(request!.Institution) ||
            string.IsNullOrWhiteSpace(request.Bic))
            return BadRequest(new { error = "institution and bic are required" });

        if (request.Rails == null || request.Rails.Length == 0)
            return BadRequest(new { error = "at least one rail reference is required (e.g. SWIFT, SEPA, Stripe, Wise)" });

        var gatewayId = $"GW-V8-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
        var descriptor = new
        {
            gatewayId,
            institution = request.Institution,
            bic = request.Bic,
            rails = request.Rails,
            enrolledToLiveRails = false,
            note = "Descriptor registered and audited; live rail enrollment is a separate gated ceremony.",
            correlationId = CorrelationId(request.CorrelationId)
        };

        await _audit.LogAsync("KoreNow.V8GatewayOnboard", descriptor);
        return Ok(V8Envelope.Ok(descriptor, V8Envelope.SourceLive, "V8-GATEWAY-ONBOARD", Request));
    }

    /// <summary>
    /// Auto-routing funds transfer — maps to the real SWIFT universal
    /// settlement engine (rail selection, corridor validation, sanctions/AML/
    /// KYC screening, escrow, MT103, ledger sync, blockchain anchor).
    /// </summary>
    [HttpPost("transfer")]
    public async Task<IActionResult> Transfer(CancellationToken ct)
    {
        var (body, request, err) = await ReadSigned<V8TransferRequest>("v8.gateway.transfer");
        if (err != null) return err;

        if (request!.Amount <= 0 ||
            string.IsNullOrWhiteSpace(request.Currency) ||
            string.IsNullOrWhiteSpace(request.SourceAccount) ||
            string.IsNullOrWhiteSpace(request.DestinationAccount))
            return BadRequest(new { error = "amount, currency, sourceAccount and destinationAccount are required" });

        var result = await _settlement.ExecuteSwiftSettlementAsync(
            new KoreNowSwiftSettlementRequest
            {
                Amount = request.Amount,
                Currency = request.Currency,
                SourceAccount = request.SourceAccount,
                DestinationAccount = request.DestinationAccount,
                PreferredRail = request.PreferredRail ?? "SWIFT-GPI",
                UETR = request.Uetr
            }, ct);

        var payload = V8Envelope.Ok(result, V8Envelope.SourceLive, "V8-GATEWAY-TRANSFER", Request);
        return result.Success ? Ok(payload) : UnprocessableEntity(payload);
    }

    /// <summary>
    /// Trigger a dissolution flow — restricted to the spec's ApprovedUseCases
    /// (Bankruptcy, Asset Liquidation, Escrow Dissolution) and routed through
    /// the real escrow-release rail endpoint.
    /// </summary>
    [HttpPost("dissolve")]
    public async Task<IActionResult> Dissolve(CancellationToken ct)
    {
        var (body, request, err) = await ReadSigned<V8DissolveRequest>("v8.gateway.dissolve");
        if (err != null) return err;

        var approved = _specs.GetSection(InfraSpec,
            "BankingGatewayInfrastructure.GatewayLayers.Tier-1 Core Gateway.DissolutionFlows.ApprovedUseCases");
        var approvedCases = approved is JsonArray arr
            ? arr.Select(n => n?.GetValue<string>()).Where(s => s != null).ToList()
            : null;
        if (approvedCases == null) return V8Envelope.SpecUnavailable(InfraSpec);

        if (string.IsNullOrWhiteSpace(request!.EscrowRef) ||
            string.IsNullOrWhiteSpace(request.UseCase))
            return BadRequest(new { error = "escrowRef and useCase are required" });

        if (!approvedCases.Any(c => string.Equals(c, request.UseCase, StringComparison.OrdinalIgnoreCase)))
            return UnprocessableEntity(new
            {
                error = "useCase not in spec ApprovedUseCases",
                approvedUseCases = approvedCases
            });

        var result = await _rails.EscrowReleaseAsync(
            request.EscrowRef, request.UseCase, CorrelationId(request.CorrelationId), ct);

        var payload = V8Envelope.Ok(result, V8Envelope.SourceLive, "V8-GATEWAY-DISSOLVE", Request);
        return result.Success ? Ok(payload) : UnprocessableEntity(payload);
    }

    /// <summary>
    /// Daily mirror reconciliation to KoreVault — wired to the real
    /// ledger-sync rail endpoint (the same hook the settlement engine uses).
    /// </summary>
    [HttpPost("nostro-sync")]
    public async Task<IActionResult> NostroSync(CancellationToken ct)
    {
        var (body, request, err) = await ReadSigned<V8NostroSyncRequest>("v8.gateway.nostro-sync");
        if (err != null) return err;

        if (string.IsNullOrWhiteSpace(request!.AccountRef))
            return BadRequest(new { error = "accountRef is required" });

        var result = await _rails.LedgerSyncAsync(
            request.AccountRef, CorrelationId(request.CorrelationId), ct);

        var payload = V8Envelope.Ok(result, V8Envelope.SourceLive, "V8-GATEWAY-NOSTRO-SYNC", Request);
        return result.Success ? Ok(payload) : UnprocessableEntity(payload);
    }

    /// <summary>
    /// Auto-run AML/FATF/OFAC sync — the real compliance screening phases.
    /// </summary>
    [HttpPost("compliance-check")]
    public async Task<IActionResult> ComplianceCheck(CancellationToken ct)
    {
        var (body, request, err) = await ReadSigned<V8ComplianceCheckRequest>("v8.gateway.compliance-check");
        if (err != null) return err;

        if (string.IsNullOrWhiteSpace(request!.Subject))
            return BadRequest(new { error = "subject is required" });

        var result = await _compliance.CheckAsync(request, CorrelationId(request.CorrelationId), ct);
        var payload = V8Envelope.Ok(result, V8Envelope.SourceLive, "V8-GATEWAY-COMPLIANCE-CHECK", Request);
        return result.Passed ? Ok(payload) : UnprocessableEntity(payload);
    }

    private async Task<(string Body, T? Request, IActionResult? Error)> ReadSigned<T>(string scope)
    {
        string body;
        using (var reader = new StreamReader(Request.Body, Encoding.UTF8))
            body = await reader.ReadToEndAsync();

        var auth = await _lickAuth.RequireAsync(Request, body, scope);
        if (auth != null) return (body, default, auth);

        T? request;
        try
        {
            request = JsonSerializer.Deserialize<T>(body, JsonOpts);
        }
        catch (JsonException)
        {
            return (body, default, BadRequest(new { error = "invalid JSON body" }));
        }
        return (body, request, null);
    }

    private string? CorrelationId(string? requestCorrelationId) =>
        requestCorrelationId
        ?? Request.Headers["X-Correlation-Id"].FirstOrDefault()
        ?? HttpContext.TraceIdentifier;
}

public sealed class V8OnboardRequest
{
    public string? Institution { get; set; }
    public string? Bic { get; set; }
    public string[]? Rails { get; set; }
    public string? CorrelationId { get; set; }
}

public sealed class V8TransferRequest
{
    public decimal Amount { get; set; }
    public string? Currency { get; set; }
    public string? SourceAccount { get; set; }
    public string? DestinationAccount { get; set; }
    public string? PreferredRail { get; set; }
    public string? Uetr { get; set; }
    public string? CorrelationId { get; set; }
    public string? IdempotencyKey { get; set; }
}

public sealed class V8DissolveRequest
{
    public string? EscrowRef { get; set; }
    public string? UseCase { get; set; }
    public string? CorrelationId { get; set; }
    public string? IdempotencyKey { get; set; }
}

public sealed class V8NostroSyncRequest
{
    public string? AccountRef { get; set; }
    public string? CorrelationId { get; set; }
}
