using Microsoft.EntityFrameworkCore;
using KoreVault.CreditReconciliation.Infrastructure;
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


var connectionString = builder.Configuration.GetConnectionString("DefaultConnection") 
    ?? Environment.GetEnvironmentVariable("DB_CONNECTION_STRING")
    ?? "Host=postgres;Port=5432;Database=koreops;Username=kore_user;Password=secure_pass";

builder.Services.AddDbContext<CreditReconciliationDbContext>(options =>
    options.UseNpgsql(connectionString));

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
Log.Information("Database: {ConnectionString}", connectionString.Replace(builder.Configuration["DB_PASS"] ?? "secure_pass", "***"));

app.Run();
