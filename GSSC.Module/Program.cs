using GSSC.Module.Data;
using GSSC.Module.Hubs;
using GSSC.Module.Services;
using GSSC.Module.Workers;
using Microsoft.EntityFrameworkCore;
using OpenTelemetry.Trace;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new Microsoft.OpenApi.OpenApiInfo
    {
        Title = "GSSC API",
        Version = "7.7.7",
        Description = "Global Systemic Stability Controller - KoreNet + KoreNation meta-orchestrator"
    });

    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddSignalR()
    .AddMessagePackProtocol();

var connectionString = builder.Configuration.GetConnectionString("GSSCDb")
    ?? Environment.GetEnvironmentVariable("GSSC_DB_CONNECTION_STRING")
    ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_gssc;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? ""};SSL Mode=Require;Trust Server Certificate=true";

builder.Services.AddDbContext<GSSCDbContext>(options =>
    options.UseKoreDb(connectionString, builder.Configuration, npgsql: npgsqlOptions =>
    {
        npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "gssc");
        npgsqlOptions.EnableRetryOnFailure(3);
    }, sqlserver: npgsqlOptions =>
    {
        npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "gssc");
        npgsqlOptions.EnableRetryOnFailure(3);
    }));

builder.Services.AddScoped<ISimulationContext, ProductionSimulationContext>();
builder.Services.AddScoped<ISignalIngestionService, SignalIngestionService>();
builder.Services.AddScoped<ISRIComputationService, SRIComputationService>();
builder.Services.AddScoped<IEvidencePacketService, EvidencePacketService>();
builder.Services.AddScoped<IModeTransitionService, ModeTransitionService>();
builder.Services.AddScoped<IDecisionEngineService, DecisionEngineService>();
builder.Services.AddScoped<IDirectiveDispatcherService, DirectiveDispatcherService>();
builder.Services.AddScoped<IIncidentService, IncidentService>();
builder.Services.AddScoped<IDashboardService, DashboardService>();
builder.Services.AddScoped<IReportingService, ReportingService>();
builder.Services.AddScoped<ISimulationService, SimulationService>();
builder.Services.AddScoped<IGSSCOrchestratorService, GSSCOrchestratorService>();

builder.Services.AddHostedService<StabilityLoopWorker>();

builder.Services.AddOpenTelemetry()
    .WithTracing(tracing => tracing
        .AddAspNetCoreInstrumentation()
        .AddOtlpExporter());

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1;
    });

    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

var app = builder.Build();

try
{
    using var scope = app.Services.CreateScope();
    var db = scope.ServiceProvider.GetRequiredService<GSSCDbContext>();
    await db.Database.EnsureCreatedAsync();
}
catch (Exception ex)
{
    app.Logger.LogWarning(ex, "GSSC database initialization deferred — will retry on first request");
}

app.UseSwagger();
app.UseSwaggerUI();

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcService<GSSCGrpcService>();
app.MapGrpcReflectionService();
app.MapHub<GSSCHub>("/hubs/gssc");

app.MapGet("/health", () => Results.Ok(new
{
    status = "healthy",
    module = "GSSC",
    version = "7.7.7",
    state = "omega-celestial-sovereign",
    engine = "Global Systemic Stability Controller"
}));
app.MapGet("/health/ready", () => Results.Ok(new
{
    status = "ready",
    module = "GSSC",
    version = "7.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new
{
    status = "live",
    module = "GSSC",
    version = "7.7.7"
}));

await app.RunAsync();
