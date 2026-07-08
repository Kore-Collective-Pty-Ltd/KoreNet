using KoreNet.Approvals.Application;
using KoreNet.Approvals.Infrastructure;
using KoreNet.Approvals.Host.Services;
using KoreNet.Common.Eventing;
using Common.Fabric.Auth;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Options;
using OpenTelemetry.Trace;

var builder = WebApplication.CreateBuilder(args);

// A failing background worker (Service Bus consumer / Event Hub ingestor) must never
// stop the host — the same process also serves the approvals HTTP API.
builder.Services.Configure<HostOptions>(o =>
    o.BackgroundServiceExceptionBehavior = BackgroundServiceExceptionBehavior.Ignore);

builder.Services.AddApprovalsInfrastructure(builder.Configuration);
builder.Services.AddApprovalsApplication();

// Inbound LICK-signature verification (AGENTS.md: LICK signature verified on inbound).
// Registered ONLY when an HMAC key is configured — with no key the signer would reject
// validly-signed traffic, so we leave it unregistered and the consumer treats messages as
// unsigned per the progressive-enforcement rules in ApprovalsConsumerOptions.RequireLickSignature.
var lickHmacKey =
    builder.Configuration["LICK:HmacKey"]
    ?? builder.Configuration["KORE_LICK_HMAC_KEY"]
    ?? builder.Configuration["Lick:HmacKey"];
if (!string.IsNullOrWhiteSpace(lickHmacKey))
{
    builder.Services.AddSingleton<ILickSigner>(
        sp => new LickSigner(sp.GetRequiredService<IConfiguration>()));
}

// Service Bus approval consumer: drains the korenet-approvals topic (approval-service
// subscription) and dispatches to IApprovalsService. Connection string is sourced from
// Key Vault secret KORENET-APPROVALS-SB-CONNECTION (env APPROVALS_SERVICEBUS_CONNECTION_STRING).
// The consumer stays dormant if no connection string is configured.
builder.Services.Configure<ApprovalsConsumerOptions>(
    builder.Configuration.GetSection(ApprovalsConsumerOptions.SectionName));

var approvalsSbConnection =
    builder.Configuration[$"{ApprovalsConsumerOptions.SectionName}:ConnectionString"]
    ?? Environment.GetEnvironmentVariable("APPROVALS_SERVICEBUS_CONNECTION_STRING");

if (!string.IsNullOrWhiteSpace(approvalsSbConnection))
{
    builder.Services.PostConfigure<ApprovalsConsumerOptions>(
        o => o.ConnectionString ??= approvalsSbConnection);
    builder.Services.AddKoreNetEventing(approvalsSbConnection);
    builder.Services.AddHostedService<ServiceBusApprovalConsumer>();
}

// Event Hub ingestor: consumes Microsoft Graph change notifications from the
// graph-change-notifications hub and republishes approval requests onto the
// korenet-approvals topic. Requires the Service Bus connection (for publishing via
// IEventPublisher), the Event Hub connection (KORENET-APPROVALS-EH-CONNECTION /
// APPROVALS_EVENTHUB_CONNECTION_STRING) and a blob checkpoint store. Dormant otherwise.
builder.Services.Configure<EventHubIngestorOptions>(
    builder.Configuration.GetSection(EventHubIngestorOptions.SectionName));

var approvalsEhConnection =
    builder.Configuration[$"{EventHubIngestorOptions.SectionName}:ConnectionString"]
    ?? Environment.GetEnvironmentVariable("APPROVALS_EVENTHUB_CONNECTION_STRING");

var approvalsBlobConnection =
    builder.Configuration[$"{EventHubIngestorOptions.SectionName}:BlobConnectionString"]
    ?? Environment.GetEnvironmentVariable("AZURE_BLOB_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("Azure__Storage__ConnectionString")
    ?? builder.Configuration["Azure:Storage:ConnectionString"];

var graphClientState =
    builder.Configuration[$"{EventHubIngestorOptions.SectionName}:ClientState"]
    ?? Environment.GetEnvironmentVariable("GRAPH_WEBHOOK_CLIENT_STATE");

if (!string.IsNullOrWhiteSpace(approvalsSbConnection)
    && !string.IsNullOrWhiteSpace(approvalsEhConnection)
    && !string.IsNullOrWhiteSpace(approvalsBlobConnection))
{
    builder.Services.PostConfigure<EventHubIngestorOptions>(o =>
    {
        o.ConnectionString ??= approvalsEhConnection;
        o.BlobConnectionString ??= approvalsBlobConnection;
        o.ClientState ??= graphClientState;
    });
    builder.Services.AddSingleton(sp =>
        new GraphApprovalMapper(sp.GetRequiredService<IOptions<EventHubIngestorOptions>>().Value));
    builder.Services.AddHostedService<EventHubApprovalIngestor>();
}

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.Configure<SearchabilityOptions>(builder.Configuration.GetSection("Searchability"));
builder.Services.AddHttpClient<IInstrumentSearchabilityService, InstrumentSearchabilityService>(client =>
{
    client.Timeout = TimeSpan.FromSeconds(8);
});

builder.Services.Configure<JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var jwtSection = builder.Configuration.GetSection("JwtValidation");
        var jwtOpts = jwtSection.Get<JwtValidationOptions>() ?? new JwtValidationOptions();
        options.RequireHttpsMetadata = false;
        options.SaveToken = true;
        options.TokenValidationParameters = JwtValidationOptions.CreateTokenValidationParameters(jwtOpts);
    });

builder.Services.AddAuthorization();

var otlpEndpoint = builder.Configuration["OTEL_EXPORTER_OTLP_ENDPOINT"]
    ?? Environment.GetEnvironmentVariable("OTEL_EXPORTER_OTLP_ENDPOINT");

builder.Services.AddOpenTelemetry()
    .WithTracing(tracing =>
    {
        tracing
            .AddAspNetCoreInstrumentation()
            .AddHttpClientInstrumentation();

        if (!string.IsNullOrEmpty(otlpEndpoint))
        {
            tracing.AddOtlpExporter();
        }
    });

var app = builder.Build();

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "approvals", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "approvals", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "approvals", version = "7.7.7" }));

Console.WriteLine("KoreNet v7.7.7 approvals service starting...");

app.Run();
