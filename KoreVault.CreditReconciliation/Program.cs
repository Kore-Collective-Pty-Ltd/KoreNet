using Microsoft.EntityFrameworkCore;
using Fabric.Data;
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


var envConnectionString = Environment.GetEnvironmentVariable("ConnectionStrings__DefaultConnection")
    ?? Environment.GetEnvironmentVariable("ConnectionStrings__PostgresConnection")
    ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("DB_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING");

var connectionString = envConnectionString ?? builder.Configuration.GetConnectionString("DefaultConnection");

if (string.IsNullOrWhiteSpace(connectionString))
{
    throw new InvalidOperationException("Credit reconciliation database connection string is required.");
}

if (builder.Environment.IsProduction() &&
    connectionString.Contains("Host=postgres", StringComparison.OrdinalIgnoreCase))
{
    throw new InvalidOperationException("Production credit reconciliation must not use the local postgres fallback connection string.");
}

// Force the resolved runtime database target back into configuration so every
// consumer (DbContext, health checks, and hosted services) sees the same value.
builder.Configuration["ConnectionStrings:DefaultConnection"] = connectionString;
builder.Configuration["ConnectionStrings:PostgresConnection"] = connectionString;
// Bridge the resolved runtime target into the shared Fabric key so AddFabricData
// (ConnectionStrings:FabricDb / KORENET_SQL_CONNECTION_STRING) sees the same value.
builder.Configuration["ConnectionStrings:FabricDb"] = connectionString;

// Persistence — all data access via the shared Fabric data layer (SQL Server).
builder.Services.AddFabricData(builder.Configuration);

builder.Services.AddHealthChecks()
    .AddDbContextCheck<Fabric.Data.Data.FabricDbContext>();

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

try
{
    using var scope = app.Services.CreateScope();
    var dbContext = scope.ServiceProvider.GetRequiredService<Fabric.Data.Data.FabricDbContext>();
    await dbContext.Database.MigrateAsync();
    Log.Information("Database migration completed successfully");
}
catch (Exception ex)
{
    Log.Error(ex, "Error during database migration");
}

Log.Information("KoreVault Credit Reconciliation System v2.0 starting...");
Log.Information("Environment: {Environment}", app.Environment.EnvironmentName);
var dbTarget = new Microsoft.Data.SqlClient.SqlConnectionStringBuilder(connectionString);
Log.Information(
    "Database target: Server={Server};Database={Database};User Id={UserId}",
    dbTarget.DataSource,
    dbTarget.InitialCatalog,
    dbTarget.UserID);

app.Run();
