using System.Text.Json.Serialization;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Microsoft.AspNetCore.Mvc;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using RTGSConnector.Module.Services;

var builder = WebApplication.CreateBuilder(args);

// ---------------------------------------------------------------- Azure KV
// Optional: overlay Key Vault secrets when the pod has a working federated/UAMI
// credential. Graceful: the service must still start from envFrom secrets even
// if KV access fails — readiness probes will still fail-closed on signer/ledger.
var keyVaultUri = builder.Configuration["AzureKeyVault:Uri"]
    ?? Environment.GetEnvironmentVariable("AZURE_KEYVAULT_URI");
if (!string.IsNullOrEmpty(keyVaultUri))
{
    try
    {
        builder.Configuration.AddAzureKeyVault(
            new Uri(keyVaultUri), new DefaultAzureCredential());
    }
    catch (Exception ex)
    {
        Console.WriteLine($"[rtgs-connector] WARN: AzureKeyVault load failed ({ex.GetType().Name}: {ex.Message}); continuing with envFrom config.");
    }
}

// ---------------------------------------------------------------- services
builder.Services.Configure<Microsoft.AspNetCore.Http.Json.JsonOptions>(o =>
    o.SerializerOptions.Converters.Add(new JsonStringEnumConverter()));

builder.Services.AddControllers().AddJsonOptions(o =>
    o.JsonSerializerOptions.Converters.Add(new JsonStringEnumConverter()));
builder.Services.AddEndpointsApiExplorer();

builder.Services.AddHttpClient("sarb").ConfigureHttpClient(c =>
    c.Timeout = TimeSpan.FromSeconds(45));
builder.Services.AddHttpClient("pasa").ConfigureHttpClient(c =>
    c.Timeout = TimeSpan.FromSeconds(45));

builder.Services.AddSingleton<ILickSigner, LickSigner>();
builder.Services.AddSingleton<IRtgsLedger, PostgresRtgsLedger>();
builder.Services.AddSingleton<IEventPublisher, ServiceBusEventPublisher>();
builder.Services.AddSingleton<ISarbRtgsClient, SarbRtgsClient>();
builder.Services.AddSingleton<IPasaSettlementClient, PasaSettlementClient>();

// ---------------------------------------------------------------- telemetry
builder.Services.AddOpenTelemetry()
    .WithTracing(t => t
        .SetResourceBuilder(ResourceBuilder.CreateDefault()
            .AddService("rtgs-connector", serviceVersion: "7.7.7"))
        .AddAspNetCoreInstrumentation()
        .AddHttpClientInstrumentation()
        .AddOtlpExporter());

var app = builder.Build();

// -------------------------------------------------------------------- pipeline
app.MapControllers();

// -------------------------------------------------------------------- health
app.MapGet("/", () => Results.Ok(new
{
    service = "rtgs-connector",
    version = "7.7.7",
    description = "Sovereign SARB RTGS + PASA settlement connector",
    mode = "PRODUCTION",
    failClosed = true
}));

app.MapGet("/health",      () => Results.Ok(new { status = "healthy",   ts = DateTime.UtcNow }));
app.MapGet("/health/live", () => Results.Ok(new { status = "alive",     ts = DateTime.UtcNow }));
app.MapGet("/health/ready",async (IRtgsLedger l, ILickSigner s) =>
{
    try
    {
        var ledgerOk = await l.PingAsync();
        var signerOk = s.IsConfigured;
        return (ledgerOk && signerOk)
            ? Results.Ok(new { status = "ready", ledger = ledgerOk, signer = signerOk, ts = DateTime.UtcNow })
            : Results.StatusCode(503);
    }
    catch (Exception ex)
    {
        return Results.StatusCode(503);
    }
});

app.Run();

public partial class Program { }
