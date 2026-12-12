using System.Security.Cryptography;
using System.Text;
using KoreNet.Messaging;
using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.ServiceBus;
using Microsoft.AspNetCore.Mvc;
using Stp.Engine.Services;
using Stp.Module;
using Stp.Module.Models;
using Stp.Module.Services;

var builder = WebApplication.CreateBuilder(args);

// ─── module composition ────────────────────────────────────────────────────
builder.Services.AddHealthChecks();
builder.Services.AddHttpClient();
// Registered before AddStpModule so TryAddSingleton keeps the durable store.
builder.Services.AddSingleton<IStpStore, SqlStpStore>();
builder.Services.AddStpModule(builder.Configuration);

// Ports — real durable implementations, no in-memory fallbacks.
builder.Services.AddSingleton<SqlKoreLedger>();
builder.Services.AddSingleton<IKoreLedger>(sp => sp.GetRequiredService<SqlKoreLedger>());
builder.Services.AddSingleton<IKoreLedgerWriter>(sp => sp.GetRequiredService<SqlKoreLedger>());
builder.Services.AddSingleton<IFundsService, SqlFundsService>();
builder.Services.AddSingleton<SqlBeneficiaryRegistry>();
builder.Services.AddSingleton<IBeneficiaryRegistry>(sp => sp.GetRequiredService<SqlBeneficiaryRegistry>());
builder.Services.AddSingleton<SqlComplianceScreener>();
builder.Services.AddSingleton<IComplianceScreener>(sp => sp.GetRequiredService<SqlComplianceScreener>());

// Mandatory controls — pass or deterministic refuse, never a hold.
builder.Services.AddSingleton<IStpControl, CanonicalShapeControl>();
builder.Services.AddSingleton<IStpControl, BeneficiaryControl>();
builder.Services.AddSingleton<IStpControl, DestinationControl>();
builder.Services.AddSingleton<IStpControl, FundsControl>();
builder.Services.AddSingleton<IStpControl, ComplianceControl>();

// Event publishing — real Azure Service Bus.
builder.Services.AddSingleton<IMessageSerializer, JsonMessageSerializer>();
builder.Services.AddSingleton<IMessageEncryptor, DefaultMessageEncryptor>();
builder.Services.AddSingleton<IEventPublisher, ServiceBusEventBus>();

// DLT anchoring — registered only when an anchor endpoint is configured.
if (!string.IsNullOrWhiteSpace(builder.Configuration["DLT_ANCHOR_GATEWAY_URL"]))
    builder.Services.AddSingleton<IDltAnchorService, HttpDltAnchorService>();

var app = builder.Build();

// ─── endpoints ─────────────────────────────────────────────────────────────
app.MapHealthChecks("/health");
app.MapGet("/healthz", ([FromServices] IConfiguration config) => Results.Ok(new
{
    status = "ok",
    service = "stp-engine",
    gatewayUrlsConfigured = config.AsEnumerable()
        .Count(kv => kv.Key.EndsWith("_GATEWAY_URL", StringComparison.Ordinal)
                     && !string.IsNullOrWhiteSpace(kv.Value)),
}));

app.MapPost("/api/v1/transfers", async (
    [FromBody] CanonicalTransfer transfer,
    [FromServices] StpOrchestrator orchestrator,
    CancellationToken ct) =>
{
    try
    {
        var result = await orchestrator.ExecuteAsync(transfer, ct);
        return Results.Json(result, statusCode: result.Executed ? 200 : 202);
    }
    catch (StpException ex)
    {
        return Results.Json(
            new { error = ex.Code, message = ex.Message, field = ex.Field },
            statusCode: StatusCodeFor(ex.Code));
    }
});

app.MapGet("/api/v1/transfers/{paymentId}", async (
    string paymentId, [FromServices] IStpStore store, CancellationToken ct) =>
{
    var record = await store.GetByPaymentIdAsync(paymentId, ct);
    return record is null ? Results.NotFound() : Results.Ok(record);
});

app.MapPost("/api/v1/transfers/{paymentId}/resolve", async (
    string paymentId, [FromServices] StpOrchestrator orchestrator, CancellationToken ct) =>
{
    try
    {
        var result = await orchestrator.ResolveReconcilingAsync(paymentId, ct);
        return Results.Json(result, statusCode: result.State == "RECONCILING" ? 202 : 200);
    }
    catch (StpException ex)
    {
        return Results.Json(
            new { error = ex.Code, message = ex.Message, field = ex.Field },
            statusCode: StatusCodeFor(ex.Code));
    }
});

app.MapPost("/api/v1/transfers/{paymentId}/finality", async (
    string paymentId,
    [FromBody] FinalityEvidenceRequest request,
    [FromServices] StpOrchestrator orchestrator,
    CancellationToken ct) =>
{
    var result = await orchestrator.CompleteExternalFinalityAsync(
        paymentId, request.BankEvidence, request.DltEvidence, ct);
    return Results.Ok(result);
});

// USETTLE settlement-event ingest — the rail-side finality entry point.
app.MapPost("/api/v1/usettle/events", async (
    [FromBody] NormalizedSettlementEvent evt,
    [FromServices] USettleFinalityController usettle,
    CancellationToken ct) =>
{
    try
    {
        var receipt = await usettle.IngestSettlementEventAsync(evt, ct);
        return Results.Ok(receipt);
    }
    catch (StpException ex)
    {
        return Results.Json(
            new { error = ex.Code, message = ex.Message, field = ex.Field },
            statusCode: StatusCodeFor(ex.Code));
    }
});

// ─── admin surface — registry/accounts/screening data the controls read ─────
// Gated on X-Admin-Key. Fails closed when STP_ADMIN_KEY is not configured.
var admin = app.MapGroup("/api/v1/admin").AddEndpointFilter(async (ctx, next) =>
{
    var config = ctx.HttpContext.RequestServices.GetRequiredService<IConfiguration>();
    var expected = config["STP_ADMIN_KEY"];
    if (string.IsNullOrWhiteSpace(expected))
        return Results.Json(new
        {
            error = "ADMIN_DISABLED",
            message = "Admin surface is disabled: STP_ADMIN_KEY is not configured."
        }, statusCode: 503);
    var provided = ctx.HttpContext.Request.Headers["X-Admin-Key"].FirstOrDefault();
    if (provided is null || !CryptographicOperations.FixedTimeEquals(
            Encoding.UTF8.GetBytes(provided), Encoding.UTF8.GetBytes(expected)))
        return Results.Json(new { error = "UNAUTHORIZED" }, statusCode: 401);
    return await next(ctx);
});

admin.MapPut("/beneficiaries", async (
    [FromBody] BeneficiaryUpsert req, [FromServices] SqlBeneficiaryRegistry registry, CancellationToken ct) =>
{
    await registry.UpsertBeneficiaryAsync(
        req.BeneficiaryId, req.KoreId, req.LegalName, req.Verified, ct);
    return Results.Ok(new { req.BeneficiaryId, req.Verified });
});

admin.MapPut("/destinations", async (
    [FromBody] DestinationUpsert req, [FromServices] SqlBeneficiaryRegistry registry, CancellationToken ct) =>
{
    await registry.UpsertDestinationAsync(
        req.BeneficiaryId, req.Kind, req.Address, req.Approved, ct);
    return Results.Ok(new { req.BeneficiaryId, req.Address, req.Approved });
});

admin.MapPut("/screening", async (
    [FromBody] ScreeningEntryUpsert req, [FromServices] SqlComplianceScreener screener, CancellationToken ct) =>
{
    await screener.AddEntryAsync(req.ListName, req.EntryName, ct);
    return Results.Ok(new { req.ListName, req.EntryName });
});

admin.MapDelete("/screening/{listName}/{entryName}", async (
    string listName, string entryName,
    [FromServices] SqlComplianceScreener screener, CancellationToken ct) =>
{
    await screener.RemoveEntryAsync(listName, entryName, ct);
    return Results.Ok(new { listName, entryName, active = false });
});

admin.MapPut("/accounts/{accountId}/{currency}/balance", async (
    string accountId, string currency, decimal amount,
    [FromServices] IConfiguration config, CancellationToken ct) =>
{
    await using var conn = new Microsoft.Data.SqlClient.SqlConnection(
        config.GetConnectionString("FabricSqlDb") ?? config["DATABASE_CONNECTION_STRING"]!);
    await conn.OpenAsync(ct);
    await using var cmd = conn.CreateCommand();
    cmd.CommandText = """
        MERGE stp_accounts AS t
        USING (SELECT @AccountId AS AccountId, @Currency AS Currency) AS s
        ON t.AccountId = s.AccountId AND t.Currency = s.Currency
        WHEN MATCHED THEN UPDATE SET PostedBalance = @Balance, UpdatedAtUtc = SYSUTCDATETIME()
        WHEN NOT MATCHED THEN
            INSERT (AccountId, Currency, PostedBalance, UpdatedAtUtc)
            VALUES (@AccountId, @Currency, @Balance, SYSUTCDATETIME());
        """;
    cmd.Parameters.AddWithValue("@AccountId", accountId);
    cmd.Parameters.AddWithValue("@Currency", currency);
    cmd.Parameters.AddWithValue("@Balance", amount);
    await cmd.ExecuteNonQueryAsync(ct);
    return Results.Ok(new { accountId, currency, postedBalance = amount });
});

app.Run();

static int StatusCodeFor(string code) => code switch
{
    "REJECT_DUPLICATE" => 409,
    "REJECT_INSUFFICIENT_FUNDS" => 422,
    "REJECT_BENEFICIARY" or "REJECT_DESTINATION" or "REJECT_ROUTING_DATA" or "REJECT_NO_ROUTE" => 400,
    "COMPLIANCE_EXCEPTION" => 403,
    "FAILED_NETWORK" => 504,
    "FAILED_EXTERNAL" => 502,
    "RECONCILING" => 202,
    _ => 500,
};

public sealed record FinalityEvidenceRequest(
    BankFinalityEvidence? BankEvidence = null,
    DltFinalityEvidence? DltEvidence = null);

public sealed record BeneficiaryUpsert(
    string BeneficiaryId, string KoreId, string LegalName, bool Verified);

public sealed record DestinationUpsert(
    string BeneficiaryId, string Kind, string Address, bool Approved);

public sealed record ScreeningEntryUpsert(string ListName, string EntryName);
