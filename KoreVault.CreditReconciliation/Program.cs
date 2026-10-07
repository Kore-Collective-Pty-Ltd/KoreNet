using Microsoft.EntityFrameworkCore;
using KoreVault.CreditReconciliation.Infrastructure;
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
    ?? KoreDb.ResolveConnectionString(null, "FabricSqlDb")
    ?? Environment.GetEnvironmentVariable("DB_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING");

var connectionString = envConnectionString ?? builder.Configuration.GetConnectionString("DefaultConnection");

if (string.IsNullOrWhiteSpace(connectionString))
{
    throw new InvalidOperationException("Credit reconciliation database connection string is required.");
}

if (builder.Environment.IsProduction() &&
    (connectionString.Contains("Host=postgres", StringComparison.OrdinalIgnoreCase)
     || connectionString.Contains("Host=localhost", StringComparison.OrdinalIgnoreCase)
     || connectionString.Contains("Server=localhost", StringComparison.OrdinalIgnoreCase)
     || connectionString.Contains("Server=.", StringComparison.OrdinalIgnoreCase)))
{
    throw new InvalidOperationException("Production credit reconciliation must not use a local database fallback connection string.");
}

// Force the resolved runtime database target back into configuration so every
// consumer (DbContext, health checks, and hosted services) sees the same value.
builder.Configuration["ConnectionStrings:DefaultConnection"] = connectionString;
builder.Configuration["ConnectionStrings:PostgresConnection"] = connectionString;

builder.Services.AddDbContext<CreditReconciliationDbContext>(options =>
    options.UseKoreDb(connectionString, builder.Configuration));

builder.Services.AddHealthChecks()
    .AddDbContextCheck<CreditReconciliationDbContext>();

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
    var dbContext = scope.ServiceProvider.GetRequiredService<CreditReconciliationDbContext>();
    await dbContext.Database.MigrateAsync();
    Log.Information("Database migration completed successfully");
}
catch (Exception ex)
{
    Log.Error(ex, "Error during database migration");
}

Log.Information("KoreVault Credit Reconciliation System v2.0 starting...");
Log.Information("Environment: {Environment}", app.Environment.EnvironmentName);
var dbTarget = new System.Data.Common.DbConnectionStringBuilder { ConnectionString = connectionString };
string? DbValue(params string[] keys) =>
    keys.Select(k => dbTarget.TryGetValue(k, out var v) ? v as string : null)
        .FirstOrDefault(v => !string.IsNullOrWhiteSpace(v));
Log.Information(
    "Database target: Host={Host};Database={Database};Username={Username}",
    DbValue("Host", "Server", "Data Source"),
    DbValue("Database", "Initial Catalog"),
    DbValue("Username", "User ID", "UID"));

app.Run();
