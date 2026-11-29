using Microsoft.EntityFrameworkCore;
using Fabric.Data;
using Fabric.Data.Data;
using KoreVault.CreditReconciliation.Services;
using Serilog;

using KoreNet.Common.Persistence;
var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .ReadFrom.Configuration(builder.Configuration)
    .Enrich.FromLogContext()
    .WriteTo.Console()
    .WriteTo.File("logs/korevault-credit-.txt", rollingInterval: RollingInterval.Day)
    .CreateLogger();

builder.Host.UseSerilog();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
// Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});


// Consolidated persistence: the credit-reconciliation domain folded into the
// shared FabricDbContext (schema "korevault", see Fabric.Data/Data/Configuration/
// CreditReconConfigurations.cs). AddFabricData resolves the SQL Server
// connection string from KORENET_SQL_CONNECTION_STRING / ConnectionStrings:FabricSqlDb
// and fails closed when none is configured - no PostgreSQL fallback exists any
// longer (KoreDb.UseKoreDb throws on Npgsql-shaped strings), so the legacy
// Host=postgres production guard is structural rather than a runtime check.
builder.Services.AddFabricData(builder.Configuration);

builder.Services.AddHealthChecks()
    .AddDbContextCheck<FabricDbContext>();

builder.Services.AddHttpClient<KoreIDIntegrationService>();

builder.Services.AddScoped<AuditTrailService>();
builder.Services.AddScoped<VaultManagementService>();
builder.Services.AddScoped<KoreIDIntegrationService>();
builder.Services.AddScoped<ICreditSyncVerificationService, CreditSyncVerificationService>();

builder.Services.AddHostedService<BlockchainMonitorService>();
builder.Services.AddHostedService<CreditProcessorService>();
builder.Services.AddHostedService<ReconciliationService>();

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

builder.Services.AddCors(options =>
{
    options.AddDefaultPolicy(policy =>
    {
        policy.AllowAnyOrigin()
              .AllowAnyMethod()
              .AllowAnyHeader()
              .WithExposedHeaders("grpc-status", "grpc-message");
    });
});

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseSerilogRequestLogging();

app.UseCors();

app.UseAuthorization();

app.MapControllers();

app.MapHealthChecks("/health");

app.MapGrpcReflectionService();

// Startup migration convoy fix (mirrors KoreNet.API): FabricDbContext carries
// the shared-store baseline migration, which can never replay against
// KoreNetProd - the database pre-dates the consolidation and already contains
// the objects under module-private migration history, so MigrateAsync() aborts
// on the first collision ("There is already an object named 'acknowledgement_events'
// in the database") without creating anything, including the genuinely missing
// korevault.* tables. Schema application is out-of-band through the additive,
// idempotent runner Scripts/_apply_module_ddl_sqlserver.py over
// Fabric.Data/Migrations/SqlServer/*.sql. Startup therefore does NOT migrate
// by default; the gate exists only for deliberately controlled, one-instance
// migration runs (e.g. a fresh database).
var startupMigrationsEnabled = string.Equals(
    Environment.GetEnvironmentVariable("KORENET_STARTUP_MIGRATIONS"),
    "true",
    StringComparison.OrdinalIgnoreCase);
if (startupMigrationsEnabled)
{
    try
    {
        using var scope = app.Services.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        await dbContext.Database.MigrateAsync();
        Log.Information("Startup EF migrations applied (KORENET_STARTUP_MIGRATIONS=true)");
    }
    catch (Exception ex)
    {
        Log.Error(ex, "Startup EF migration failed; schema is owned out-of-band by the idempotent SQL runner");
    }
}
else
{
    Log.Information(
        "Startup EF migrations skipped. Set KORENET_STARTUP_MIGRATIONS=true on one controlled instance to run them.");
}

Log.Information("KoreVault Credit Reconciliation System v2.0 starting...");
Log.Information("Environment: {Environment}", app.Environment.EnvironmentName);

app.Run();
