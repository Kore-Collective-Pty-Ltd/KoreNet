using Microsoft.EntityFrameworkCore;
using Fabric.Data;
using Fabric.Data.Data;
using KoreVault.CreditReconciliation.Services;
using Serilog;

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


// Credit-reconciliation persistence — all data access via the shared Fabric
// data layer (SQL Server). Connection string resolution (ConnectionStrings:FabricDb
// / FABRIC_DB_CONNECTION_STRING / AZURE_SQL_CONNECTION_STRING) happens inside
// AddFabricData and fails closed when unresolved.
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

try
{
    using var scope = app.Services.CreateScope();
    var dbContext = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
    await dbContext.Database.MigrateAsync();
    Log.Information("Database migration completed successfully");
}
catch (Exception ex)
{
    Log.Error(ex, "Error during database migration");
}

Log.Information("KoreVault Credit Reconciliation System v2.0 starting...");
Log.Information("Environment: {Environment}", app.Environment.EnvironmentName);
Log.Information("Database target: shared Fabric SQL Server store (schema korevault)");

app.Run();
