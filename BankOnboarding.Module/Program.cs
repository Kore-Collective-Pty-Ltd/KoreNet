using Common.Fabric;
using Common.Fabric.Auth;
using Fabric.Data.Data;
using KoreNet.API.Services.BankOnboarding;
using KoreNet.API.Services.Sovereign;
using Microsoft.EntityFrameworkCore;
using OpenTelemetry.Trace;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddKoreNetJwtAuthentication(builder.Configuration);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

var connectionString = builder.Configuration.GetConnectionString("FabricDb")
    ?? Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING")
    ?? KoreDb.ResolveConnectionString(builder.Configuration, "FabricSqlDb")
    ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
    ?? throw new InvalidOperationException(
        "FAIL-CLOSED: no database connection string configured (DATABASE_CONNECTION_STRING / KORENET_SQL_CONNECTION_STRING).");

builder.Services.AddDbContext<FabricDbContext>(options => options.UseKoreDb(connectionString, builder.Configuration));

// Onboarding uses IDistributedCache for idempotency keys; Redis when configured, in-memory
// otherwise so a missing Redis endpoint cannot silently disable idempotency checks.
var redis = Environment.GetEnvironmentVariable("REDIS_CONNECTION_STRING");
if (!string.IsNullOrWhiteSpace(redis))
    builder.Services.AddStackExchangeRedisCache(o => o.Configuration = redis);
else
    builder.Services.AddDistributedMemoryCache();

builder.Services.AddHttpClient("bank-onboarding");

// The real implementations, source-linked from KoreNet.API — same code the API runs.
builder.Services.AddScoped<IBankApplicationValidationService, BankApplicationValidationService>();
builder.Services.AddScoped<IBankOnboardingOrchestrationService, BankOnboardingOrchestrationService>();
builder.Services.AddScoped<IBankOnboardingMonitoringService, BankOnboardingMonitoringService>();
builder.Services.AddScoped<IBankOnboardingLickService, BankOnboardingLickService>();
builder.Services.AddScoped<IBankOnboardingCrossIntegrationService, BankOnboardingCrossIntegrationService>();
builder.Services.AddScoped<IUniversalVerificationService, UniversalVerificationService>();
builder.Services.AddScoped<ISecureDocumentUploadService, SecureDocumentUploadService>();
builder.Services.AddScoped<IOnboardingSecurityService, OnboardingSecurityService>();
builder.Services.AddScoped<IOnboardingTelemetryService, OnboardingTelemetryService>();
builder.Services.AddScoped<ISovereignSignoffOverrideService, SovereignSignoffOverrideService>();
builder.Services.AddScoped<ISovereignStackOverrideService, SovereignStackOverrideService>();

builder.Services.AddOpenTelemetry()
    .WithTracing(tracing => tracing
        .AddAspNetCoreInstrumentation()
        .AddHttpClientInstrumentation()
        .AddOtlpExporter());

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1;
    });
});

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();

if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("KUBERNETES_SERVICE_HOST")))
    app.UseHttpsRedirection();

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "BankOnboarding", version = "7.7.7" }));
app.MapGet("/healthz", () => Results.Ok(new { status = "healthy", module = "BankOnboarding", version = "7.7.7" }));

// Readiness proves the host can serve and the DB is reachable; it deliberately does not call
// downstream integrations, which fail closed when unconfigured and would otherwise hold the
// pod permanently unready.
static async Task<IResult> Ready(FabricDbContext db) =>
    await db.Database.CanConnectAsync()
        ? Results.Ok(new { status = "ready" })
        : Results.Json(new { status = "not-ready", reason = "database unreachable" },
            statusCode: StatusCodes.Status503ServiceUnavailable);

app.MapGet("/readyz", Ready);
app.MapGet("/health/ready", Ready);

await app.RunAsync();
