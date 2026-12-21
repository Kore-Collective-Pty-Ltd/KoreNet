using Microsoft.AspNetCore.Server.Kestrel.Core;
using Microsoft.EntityFrameworkCore;
using Sentinel.Module.Data;
using Sentinel.Module.Grpc;
using Sentinel.Module.Services;
using Sentinel.Module.Services.Parsers;
using Sentinel.Module.Workers;
using KoreNet.Common.Extensions;

using KoreNet.Common.Persistence;
var builder = WebApplication.CreateBuilder(args);

// Configure Kestrel for HTTP/2 (gRPC)
builder.WebHost.ConfigureKestrel(options =>
{
    // HTTP/2 for gRPC on port 50051
    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = HttpProtocols.Http2;
    });

    // HTTP/1.1 and HTTP/2 for REST API on port 8080 (matches container port + health probes)
    options.ListenAnyIP(8080, listenOptions =>
    {
        listenOptions.Protocols = HttpProtocols.Http1AndHttp2;
    });
});

// Add services to the container
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new Microsoft.OpenApi.OpenApiInfo
    {
        Title = "Sentinel API",
        Version = "7.7.7",
        Description = "KoreNet Sentinel - Evidence-driven transaction monitoring system"
    });

    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

// Add gRPC
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Add Application Insights
builder.Services.AddApplicationInsightsTelemetry();

// Sovereign Error Event Bus - All errors logged, shown, and sent on Azure Service Bus - no exceptions
builder.Services.AddSovereignErrorEventBus(builder.Configuration);

// Add DbContext - Always use Azure SQL
var connectionString = builder.Configuration.GetConnectionString("SentinelDb")
    ?? Environment.GetEnvironmentVariable("SENTINEL_DB_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
    ?? throw new InvalidOperationException("SentinelDb connection string is not configured. Set ConnectionStrings__SentinelDb or KORENET_SQL_CONNECTION_STRING.");

builder.Services.AddDbContext<SentinelDbContext>(options =>
    options.UseKoreDb(connectionString, builder.Configuration, sqlserver: npgsqlOptions =>
    {
        npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "sentinel");
        npgsqlOptions.EnableRetryOnFailure(3);
    }));

// Register services
builder.Services.AddScoped<IEvidenceIngestionService, EvidenceIngestionService>();
builder.Services.AddScoped<IStateTransitionEngine, StateTransitionEngine>();
builder.Services.AddScoped<ISlaEngine, SlaEngine>();
builder.Services.AddScoped<IEscalationEngine, EscalationEngine>();
builder.Services.AddScoped<IIncidentPackService, IncidentPackService>();
builder.Services.AddScoped<ITranscendentalService, TranscendentalService>();

// Register parsers
builder.Services.AddSingleton<IMessageParser, Mt910Parser>();
builder.Services.AddSingleton<IMessageParser, Mt950Parser>();
builder.Services.AddSingleton<IMessageParser, Camt053Parser>();
builder.Services.AddSingleton<IMessageParser, Camt054Parser>();

// Register background workers
builder.Services.AddHostedService<SlaEvaluatorWorker>();
builder.Services.AddHostedService<EscalationProcessorWorker>();
builder.Services.AddHostedService<PatternAnalysisWorker>();

// Add authentication (configure as needed)
builder.Services.AddAuthentication("Bearer")
    .AddJwtBearer("Bearer", options =>
    {
        options.Authority = builder.Configuration["Auth:Authority"] ?? "https://auth.korenet.cloud";
        options.Audience = builder.Configuration["Auth:Audience"] ?? "sentinel-api";
        options.RequireHttpsMetadata = !builder.Environment.IsDevelopment();
    });

builder.Services.AddAuthorization();

// Add health checks
builder.Services.AddHealthChecks()
    .AddDbContextCheck<SentinelDbContext>("database");

var app = builder.Build();

// Configure the HTTP request pipeline
if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseRouting();

app.UseAuthentication();
app.UseAuthorization();

// Map endpoints
app.MapControllers();
app.MapGrpcService<SentinelGrpcService>();
app.MapGrpcReflectionService();
app.MapHealthChecks("/health");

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
        var dbContext = scope.ServiceProvider.GetRequiredService<SentinelDbContext>();
        await dbContext.Database.MigrateAsync();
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

app.Run();

// Make Program class accessible for integration tests
public partial class Program { }
