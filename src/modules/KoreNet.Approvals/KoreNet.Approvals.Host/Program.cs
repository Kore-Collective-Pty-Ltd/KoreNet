using KoreNet.Approvals.Application;
using KoreNet.Approvals.Infrastructure;
using KoreNet.Approvals.Host.Services;
using KoreNet.Approvals.Infrastructure.Persistence;
using KoreNet.Common.Eventing;
using KoreNet.Persistence.SqlServer.Extensions;
using Common.Fabric.Auth;
using Common.Fabric.RetroOps.Idempotency;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.AspNetCore.Diagnostics.HealthChecks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Options;
using OpenTelemetry.Trace;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddApprovalsInfrastructure(builder.Configuration);
builder.Services.AddApprovalsApplication();
builder.Services.AddKoreNetSqlServerHealthCheck<ApprovalsDbContext>();
builder.Services.AddSingleton<ApprovalsConsumerHealthState>();
builder.Services.AddHealthChecks()
    .AddCheck<ApprovalsConsumerHealthCheck>("graph-events-consumer", tags: ["ready"]);

// Inbound LICK-signature verification (AGENTS.md: LICK signature verified on inbound).
// Registered only when an HMAC key is configured. The required-dependency check keeps the
// canonical consumer unready when the signer cannot be constructed.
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
var approvalsSbConnection =
    builder.Configuration[$"{ApprovalsConsumerOptions.SectionName}:ConnectionString"]
    ?? Environment.GetEnvironmentVariable("APPROVALS_SERVICEBUS_CONNECTION_STRING");

builder.Services.AddOptions<ApprovalsConsumerOptions>()
    .Bind(builder.Configuration.GetSection(ApprovalsConsumerOptions.SectionName))
    .PostConfigure(o => o.ConnectionString ??= approvalsSbConnection)
    .Validate(o => !string.IsNullOrWhiteSpace(o.ConnectionString), "Canonical Service Bus connection string is required.")
    .Validate(o => string.Equals(o.TopicName, "korenet-graph-events", StringComparison.Ordinal),
        "Canonical Service Bus topic must be korenet-graph-events.")
    .Validate(o => !string.IsNullOrWhiteSpace(o.SubscriptionName), "Canonical Service Bus subscription is required.")
    .Validate(o => o.RequireLickSignature, "LICK signature verification is required for the canonical consumer.")
    .Validate(_ => !string.IsNullOrWhiteSpace(lickHmacKey), "LICK signer key is required for the canonical consumer.")
    .ValidateOnStart();

if (!string.IsNullOrWhiteSpace(approvalsSbConnection))
{
    builder.Services.AddKoreNetEventing(approvalsSbConnection);
}

var postgresConnection =
    builder.Configuration.GetConnectionString("PostgresConnection")
    ?? builder.Configuration["Persistence:Postgres:PostgresConnection"]
    ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING");
if (!string.IsNullOrWhiteSpace(postgresConnection))
{
    builder.Services.AddSingleton<IIdempotencyStore>(sp =>
    {
        var store = new SqlIdempotencyStore(
            postgresConnection,
            sp.GetRequiredService<ILogger<SqlIdempotencyStore>>());
        store.EnsureTablesExistAsync().GetAwaiter().GetResult();
        return store;
    });
}

builder.Services.AddHostedService<ServiceBusApprovalConsumer>();

// Event Hub ingestor: consumes Microsoft Graph change notifications from the
// graph-change-notifications hub and republishes approval requests onto the
// korenet-approvals topic. Requires the Service Bus connection (for publishing via
// IEventPublisher), the Event Hub connection (KORENET-APPROVALS-EH-CONNECTION /
// APPROVALS_EVENTHUB_CONNECTION_STRING) and a blob checkpoint store. Dormant otherwise.
builder.Services.Configure<EventHubIngestorOptions>(
    builder.Configuration.GetSection(EventHubIngestorOptions.SectionName));
builder.Services.AddSingleton(sp =>
    new GraphApprovalMapper(sp.GetRequiredService<IOptions<EventHubIngestorOptions>>().Value));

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
app.MapHealthChecks("/health/ready", new HealthCheckOptions
{
    Predicate = check => check.Tags.Contains("ready") || check.Tags.Contains("db")
});
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "approvals", version = "7.7.7" }));

Console.WriteLine("KoreNet v7.7.7 approvals service starting...");

app.Run();
