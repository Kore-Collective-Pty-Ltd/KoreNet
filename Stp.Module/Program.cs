using KoreNet.Messaging.Extensions;
using Stp.Module.Host;
using Stp.Module.Models;
using Stp.Module.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddKoreNetMessaging(builder.Configuration);
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
builder.Services.AddHealthChecks();

// ─── STP engine (handoff KORE-NO-INTERNAL-HOLDS-STP-FIX-001) ────────────────
// Full fleet bindings: SQL persistence (durable across restarts), certified
// real rail clients in the adapter dispatch seam, real KoreID/ledger/watchlist
// host integrations. No reference implementations, no stubs.
builder.Services.AddStpFleetEngine(builder.Configuration);

// Route registry bootstrap: every route ships DISABLED and UNCERTIFIED.
// productionActivation: unverifiedRoute → ROUTE_DISABLED. Routes are only
// enabled after certification evidence is recorded via the routes API.

var app = builder.Build();

// Correlation middleware — x-correlation-id echoed end-to-end.
app.Use(async (context, next) =>
{
    var incoming = context.Request.Headers["x-correlation-id"].FirstOrDefault();
    var correlationId = !string.IsNullOrWhiteSpace(incoming) ? incoming : Guid.NewGuid().ToString();
    context.TraceIdentifier = correlationId;
    context.Response.Headers["x-correlation-id"] = correlationId;
    await next(context);
});

app.MapHealthChecks("/healthz");
if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

// ─── Execute a canonical transfer straight through ──────────────────────────
app.MapPost("/stp/transfers", async (
    CanonicalTransferRequest request,
    StpOrchestrator orchestrator,
    HttpContext context,
    CancellationToken ct) =>
{
    var transfer = request.ToCanonical(context.TraceIdentifier);
    var result = await orchestrator.ExecuteAsync(transfer, ct);
    return result.Executed ? Results.Ok(result) :
           result.IsDuplicate ? Results.Conflict(result) :
           Results.UnprocessableEntity(result);
}).WithName("ExecuteTransfer").WithTags("STP");

// ─── Transfer status by paymentId ───────────────────────────────────────────
app.MapGet("/stp/transfers/{paymentId}", async (string paymentId, IStpStore store, CancellationToken ct) =>
{
    var record = await store.GetByPaymentIdAsync(paymentId, ct);
    return record is null ? Results.NotFound() : Results.Ok(new
    {
        record.Transfer.PaymentId,
        record.Transfer.CorrelationId,
        record.State,
        record.SelectedRail,
        record.SelectedProvider,
        record.ExternalReference,
        SettlementRecords = record.SettlementRecordIds,
        record.CreatedAtUtc,
        record.UpdatedAtUtc
    });
}).WithName("GetTransfer").WithTags("STP");

// ─── Route certification + enablement (gated operations surface) ────────────
app.MapGet("/stp/routes", (IRouteRegistry registry) =>
    Results.Ok(registry.GetRoutes().Select(r => new
    {
        r.Rail, r.Provider, r.Enabled, Certified = r.Certification.Certified, r.StpPermitted
    }))).WithName("GetRoutes").WithTags("STP");

app.MapPost("/stp/routes/{rail}/{provider}/certify", (
    string rail, string provider, RouteCertification certification, IRouteRegistry registry) =>
{
    var route = registry.Get(rail, provider);
    if (route is null) return Results.NotFound();
    registry.Upsert(new RouteEntry
    {
        Rail = route.Rail,
        Provider = route.Provider,
        Enabled = route.Enabled,
        Certification = certification,
        SupportedCurrencies = route.SupportedCurrencies,
        Priority = route.Priority
    });
    return Results.Ok(new { route.Rail, route.Provider, Certified = certification.Certified });
}).WithName("CertifyRoute").WithTags("STP");

app.MapPost("/stp/routes/{rail}/{provider}/enable", (string rail, string provider, IRouteRegistry registry) =>
{
    var route = registry.Get(rail, provider);
    if (route is null) return Results.NotFound();
    if (!route.Certification.Certified)
        return Results.UnprocessableEntity(new { error = "ROUTE_UNCERTIFIED", detail = "certification must pass before STP enablement" });
    registry.Upsert(new RouteEntry
    {
        Rail = route.Rail,
        Provider = route.Provider,
        Enabled = true,
        Certification = route.Certification,
        SupportedCurrencies = route.SupportedCurrencies,
        Priority = route.Priority
    });
    return Results.Ok(new { route.Rail, route.Provider, Enabled = true, route.StpPermitted });
}).WithName("EnableRoute").WithTags("STP");

app.MapPost("/stp/routes/{rail}/{provider}/disable", (string rail, string provider, IRouteRegistry registry) =>
{
    registry.Disable(rail, provider);
    return Results.Ok(new { rail, provider, enabled = false });
}).WithName("DisableRoute").WithTags("STP");


// Seed absent routes fail-closed: all rails present, all disabled, all
// uncertified. Existing registry rows are NEVER overwritten — certification
// and enablement evidence is durable across restarts (SQL-persisted).
{
    var registry = app.Services.GetRequiredService<IRouteRegistry>();
    foreach (var rail in StpRails.All)
    {
        var provider = rail switch
        {
            StpRails.SAMOS_RTGS => "SAMOS",
            StpRails.SWIFT_CBPR_PLUS => "SWIFT",
            StpRails.BANK_BOOK_TRANSFER => "KOREBOOK",
            StpRails.APPROVED_PARTNER_BANK => "PARTNER",
            _ => rail
        };
        if (registry.Get(rail, provider) is not null) continue;
        registry.Upsert(new RouteEntry
        {
            Rail = rail,
            Provider = provider,
            Enabled = false,
            Certification = new RouteCertification()
        });
    }
}

app.Run();


/// <summary>API request shape for a canonical transfer.</summary>
public sealed class CanonicalTransferRequest
{
    public required string PaymentId { get; init; }
    public string? CorrelationId { get; init; }
    public required string IdempotencyKey { get; init; }
    public required string BeneficialHolderKoreId { get; init; }
    public required string BeneficiaryId { get; init; }
    public required string BeneficiaryLegalName { get; init; }
    public string? BeneficiaryKoreId { get; init; }
    public required string DestinationKind { get; init; }
    public required string DestinationAddress { get; init; }
    public Dictionary<string, string> BankIdentifiers { get; init; } = new();
    public string? DltNetwork { get; init; }
    public string? DltAsset { get; init; }
    public required decimal Amount { get; init; }
    public required string Currency { get; init; }
    public required string FundingAccountId { get; init; }
    public string FundingKind { get; init; } = "VAULT";
    public string? PreferredRail { get; init; }
    public string? SourceOfFundsEvidenceRef { get; init; }
    public Dictionary<string, string> RoutingAttributes { get; init; } = new();

    public CanonicalTransfer ToCanonical(string correlationId) => new()
    {
        PaymentId = PaymentId,
        CorrelationId = CorrelationId ?? correlationId,
        IdempotencyKey = IdempotencyKey,
        BeneficialHolderKoreId = BeneficialHolderKoreId,
        Beneficiary = new LegalBeneficiary
        {
            BeneficiaryId = BeneficiaryId,
            LegalName = BeneficiaryLegalName,
            KoreId = BeneficiaryKoreId
        },
        Destination = new ApprovedDestination
        {
            Kind = DestinationKind,
            Address = DestinationAddress,
            BankIdentifiers = BankIdentifiers,
            DltNetwork = DltNetwork,
            DltAsset = DltAsset,
            IsApproved = true // approval verified against the registry by DestinationControl
        },
        Amount = Amount,
        Currency = Currency,
        Funding = new FundingSource { SourceAccountId = FundingAccountId, Kind = FundingKind },
        PreferredRail = PreferredRail,
        SourceOfFundsEvidenceRef = SourceOfFundsEvidenceRef,
        RoutingAttributes = RoutingAttributes
    };
}
