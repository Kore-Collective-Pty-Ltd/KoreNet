using Fabric.Data;
using Microsoft.EntityFrameworkCore;
using OpenTelemetry.Metrics;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using KoreNet.SAPaymentVisibility.Module.Configuration;
using KoreNet.SAPaymentVisibility.Module.Data;
using KoreNet.SAPaymentVisibility.Module.Services;
using KoreNet.SAPaymentVisibility.Module.Telemetry;

var builder = WebApplication.CreateBuilder(args);

builder.Services.Configure<SAPaymentVisibilityConfig>(
    builder.Configuration.GetSection(SAPaymentVisibilityConfig.SectionName));

var config = builder.Configuration.GetSection(SAPaymentVisibilityConfig.SectionName)
    .Get<SAPaymentVisibilityConfig>() ?? new SAPaymentVisibilityConfig();

// SA Payment Visibility persistence — all data access via the shared Fabric
// data layer (SQL Server). SAPaymentVisibilityDbContext is the module's facade
// over FabricDbContext; its API surface is preserved for services and the
// design-time factory. FabricDb is the canonical connection; the module's
// historical SAPaymentVisibility-specific keys remain as overrides/fallbacks.
var connectionString = DependencyInjection.ResolveFabricDbConnectionString(builder.Configuration);
if (string.IsNullOrEmpty(connectionString))
    connectionString = config.DatabaseConnectionString;
if (string.IsNullOrEmpty(connectionString))
    connectionString = builder.Configuration.GetConnectionString("SAPaymentVisibility");

if (string.IsNullOrEmpty(connectionString))
    throw new InvalidOperationException("Database connection string is required. Configure ConnectionStrings:FabricDb (or FABRIC_DB_CONNECTION_STRING), or SAPaymentVisibility:DatabaseConnectionString / ConnectionStrings:SAPaymentVisibility.");

builder.Services.AddFabricData(builder.Configuration);
builder.Services.AddDbContext<SAPaymentVisibilityDbContext>(options =>
    options
        .UseSqlServer(connectionString, sql =>
        {
            sql.EnableRetryOnFailure(3);
            sql.CommandTimeout(30);
        })
        .AddInterceptors(new UpdatedAtInterceptor()));

builder.Services.AddSingleton<SAVisibilityTelemetry>();

builder.Services.AddScoped<IImmutableAuditLogger, ImmutableAuditLogger>();
builder.Services.AddScoped<ISAVisibilityEventPublisher, SAVisibilityEventPublisher>();
builder.Services.AddScoped<ISAPaymentVisibilityStateService, SAPaymentVisibilityStateService>();
builder.Services.AddScoped<IBankservAfricaReturnReasonParser, BankservAfricaReturnReasonParser>();
builder.Services.AddScoped<ISamosReconciliationService, SamosReconciliationService>();
builder.Services.AddScoped<ILedgerPostingVerificationService, LedgerPostingVerificationService>();
builder.Services.AddScoped<IComplianceHoldDetectionService, ComplianceHoldDetectionService>();
builder.Services.AddScoped<IValueDateValidationService, ValueDateValidationService>();
builder.Services.AddScoped<IChannelSyncValidationService, ChannelSyncValidationService>();
builder.Services.AddScoped<ISuspenseAccountDetectionService, SuspenseAccountDetectionService>();

var otelResource = ResourceBuilder.CreateDefault()
    .AddService(SAVisibilityTelemetry.ServiceName, serviceVersion: SAVisibilityTelemetry.ServiceVersion);

builder.Services.AddOpenTelemetry()
    .WithTracing(tracing =>
    {
        tracing
            .SetResourceBuilder(otelResource)
            .AddAspNetCoreInstrumentation()
            .AddHttpClientInstrumentation()
            .AddSource(SAVisibilityTelemetry.ServiceName);

        var otlpEndpoint = config.Telemetry.OtlpEndpoint;
        if (!string.IsNullOrEmpty(otlpEndpoint))
        {
            tracing.AddOtlpExporter(options => options.Endpoint = new Uri(otlpEndpoint));
        }
    })
    .WithMetrics(metrics =>
    {
        metrics
            .SetResourceBuilder(otelResource)
            .AddAspNetCoreInstrumentation()
            .AddHttpClientInstrumentation()
            .AddMeter(SAVisibilityTelemetry.ServiceName);

        var otlpEndpoint = config.Telemetry.OtlpEndpoint;
        if (!string.IsNullOrEmpty(otlpEndpoint))
        {
            metrics.AddOtlpExporter(options => options.Endpoint = new Uri(otlpEndpoint));
        }
    });

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(options =>
{
    options.SwaggerDoc("v1", new Microsoft.OpenApi.OpenApiInfo
    {
        Title = "KoreNet SA Payment Visibility API",
        Version = "7.7.7",
        Description = "South Africa Payment Visibility - BankservAfrica EFT/RTC, SAMOS reconciliation, compliance hold detection, value date validation, ledger posting verification, channel sync, suspense detection, and immutable audit logging"
    });

    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        options.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddHealthChecks();

var app = builder.Build();

// Startup migration convoy fix (mirrors KoreNet.API): schema application is
// owned out-of-band by the additive, idempotent SQL runner. Startup does NOT
// migrate by default; the gate exists only for deliberately controlled,
// one-instance migration runs (e.g. a fresh database).
var startupMigrationsEnabled = string.Equals(
    Environment.GetEnvironmentVariable("KORENET_STARTUP_MIGRATIONS"),
    "true",
    StringComparison.OrdinalIgnoreCase);
if (startupMigrationsEnabled)
{
    try
    {
        using var scope = app.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<SAPaymentVisibilityDbContext>();
        await db.Database.MigrateAsync();
        app.Logger.LogInformation("Startup EF migrations applied (KORENET_STARTUP_MIGRATIONS=true).");
    }
    catch (Exception migrationEx)
    {
        app.Logger.LogError(migrationEx,
            "Startup EF migration failed; schema is owned out-of-band by the idempotent SQL runner.");
    }
}
else
{
    app.Logger.LogInformation(
        "Startup EF migrations skipped. Set KORENET_STARTUP_MIGRATIONS=true on one controlled instance to run them.");
}

app.UseSwagger();
app.UseSwaggerUI();

app.UseRouting();
app.MapControllers();
app.MapHealthChecks("/health");

app.Run();
