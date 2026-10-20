using Microsoft.EntityFrameworkCore;
using OpenTelemetry.Trace;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Seeding;
using UniversalOnboarding.Module.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
});

// MSSQL / Azure SQL only — fail closed when no SQL Server connection string is configured.
var connectionString = builder.Configuration.GetConnectionString("OnboardingSqlDb")
    ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("ONBOARDING_SQL_CONNECTION_STRING")
    ?? throw new InvalidOperationException(
        "FAIL-CLOSED: no Microsoft SQL Server connection string configured " +
        "(ConnectionStrings:OnboardingSqlDb / KORENET_SQL_CONNECTION_STRING / ONBOARDING_SQL_CONNECTION_STRING). " +
        "PostgreSQL is not a supported provider for this module.");

builder.Services.AddDbContext<OnboardingDbContext>(options =>
    options.UseSqlServer(connectionString, sql =>
    {
        sql.MigrationsHistoryTable("__EFMigrationsHistory", "onboarding");
        sql.EnableRetryOnFailure(maxRetryCount: 5, maxRetryDelay: TimeSpan.FromSeconds(10), errorNumbersToAdd: null);
        sql.CommandTimeout(60);
    }));

// Engines — pure, deterministic, unit-testable.
builder.Services.AddSingleton<OnboardingStateMachine>();
builder.Services.AddSingleton<DsmStateMachine>();
builder.Services.AddSingleton<TemplateResolver>();
builder.Services.AddSingleton<CapabilityResolver>();
builder.Services.AddSingleton<DsmHasher>();
builder.Services.AddSingleton<DsmEngine>();
builder.Services.AddSingleton<DsmDiffEngine>();
builder.Services.AddSingleton<PolicyEngine>();
builder.Services.AddSingleton<ProvisioningPlanner>();
builder.Services.AddSingleton<PreflightEngine>();
builder.Services.AddSingleton<DriftEngine>();
builder.Services.AddSingleton<ResourceGraphBuilder>();

// Services — EF-backed orchestration.
builder.Services.AddScoped<OnboardingService>();
builder.Services.AddScoped<DsmService>();
builder.Services.AddScoped<ObservedStateService>();
builder.Services.AddScoped<AuditFabric>();
builder.Services.AddScoped<RegistryQueryService>();

// Feature self-registration: every IScopedService and IHostedService in this
// assembly is registered by convention so new features land without touching
// this file (fleet swarm contract — see FEATURE_CONTRACT.md).
foreach (var t in typeof(Program).Assembly.GetTypes()
    .Where(t => t is { IsClass: true, IsAbstract: false }))
{
    if (typeof(IScopedService).IsAssignableFrom(t))
        builder.Services.AddScoped(t);
    else if (typeof(IHostedService).IsAssignableFrom(t) && t != typeof(CatalogueSeedService))
        builder.Services.Add(
            new ServiceDescriptor(typeof(IHostedService), t, ServiceLifetime.Singleton));
}

// Catalogue seeding (templates, capabilities, modules, jurisdiction packs, policies).
builder.Services.AddHostedService<CatalogueSeedService>();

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

app.UseAuthorization();
app.MapControllers();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "UniversalOnboarding", version = "7.7.7" }));
app.MapGet("/healthz", () => Results.Ok(new { status = "healthy", module = "UniversalOnboarding", version = "7.7.7" }));

// Readiness proves the host can serve and the MSSQL database is reachable.
static async Task<IResult> Ready(OnboardingDbContext db) =>
    await db.Database.CanConnectAsync()
        ? Results.Ok(new { status = "ready" })
        : Results.Json(new { status = "not-ready", reason = "database unreachable" },
            statusCode: StatusCodes.Status503ServiceUnavailable);

app.MapGet("/readyz", Ready);
app.MapGet("/health/ready", Ready);

await app.RunAsync();

public partial class Program { }
