using Fabric.Data;
using KoreNet.Ledger.Core.Data;
using KoreNet.Ledger.Core.Data.Repositories;
using KoreNet.Ledger.Core.Interfaces;
using KoreNet.Ledger.Core.Services;
using Microsoft.AspNetCore.Diagnostics.HealthChecks;
using Microsoft.EntityFrameworkCore;
using Microsoft.AspNetCore.Authentication.JwtBearer;

var builder = WebApplication.CreateBuilder(args);

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080);
    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Ledger persistence — all data access via the shared Fabric data layer
// (SQL Server). LedgerDbContext is the module's facade over FabricDbContext;
// its API surface is preserved for repositories, health checks and consumers.
builder.Services.AddFabricData(builder.Configuration);
builder.Services.AddDbContext<LedgerDbContext>(options =>
{
    var connectionString = DependencyInjection.ResolveFabricDbConnectionString(builder.Configuration)
        ?? builder.Configuration.GetConnectionString("LedgerDb")
        ?? Environment.GetEnvironmentVariable("LEDGER_DB_CONNECTION_STRING")
        ?? throw new InvalidOperationException(
            "[DB-CONNECTION] FabricDb connection string not found. " +
            "Set ConnectionStrings:FabricDb in appsettings, or FABRIC_DB_CONNECTION_STRING / AZURE_SQL_CONNECTION_STRING env var.");
    options.UseSqlServer(connectionString);
});

builder.Services.AddScoped<ILedgerRepository, LedgerRepository>();
builder.Services.AddScoped<ILiquidityFacilityRepository, LiquidityFacilityRepository>();
builder.Services.AddScoped<IAuditHashChainRepository, AuditHashChainRepository>();
builder.Services.AddScoped<IInstitutionalIdentityRepository, InstitutionalIdentityRepository>();
builder.Services.AddScoped<ISentinelAlertRepository, SentinelAlertRepository>();

builder.Services.AddScoped<IPromotionEngine, PromotionEngine>();
builder.Services.AddScoped<ICapitalImpactEngine, CapitalImpactEngine>();
builder.Services.AddScoped<IAuditHashChainService, AuditHashChainService>();
builder.Services.AddScoped<IIdentityMandateService, IdentityMandateService>();
builder.Services.AddScoped<ISentinelService, SentinelService>();
builder.Services.AddSingleton<CustomerAssetSegregationVerifier>();

builder.Services.AddHealthChecks()
    .AddDbContextCheck<LedgerDbContext>();

builder.Services.AddControllers();
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme).AddJwtBearer(options =>
{
    options.Authority = "https://auth.korenet.cloud";
    options.Audience = "korenet-fleet";
    options.RequireHttpsMetadata = true;
});
builder.Services.AddAuthorization();

var app = builder.Build();
app.UseAuthentication();
app.UseAuthorization();

app.MapHealthChecks("/health", new HealthCheckOptions
{
    ResponseWriter = async (context, report) =>
    {
        context.Response.ContentType = "application/json";
        var result = new
        {
            status = report.Status.ToString(),
            checks = report.Entries.Select(e => new
            {
                name = e.Key,
                status = e.Value.Status.ToString(),
                description = e.Value.Description
            }),
            totalDuration = report.TotalDuration.TotalMilliseconds
        };
        await context.Response.WriteAsJsonAsync(result);
    }
});

app.MapControllers();

app.MapGet("/", () => Results.Ok(new
{
    service = "KoreNet.Ledger.Core",
    version = "7.7.7",
    status = "running",
    components = new[]
    {
        "Three-Layer Ledger Model",
        "Promotion Engine",
        "Capital Impact Engine",
        "Sentinel SIEM",
        "Audit Hash Chains",
        "Identity & Mandates"
    }
}));

app.MapGet("/metrics", () => Results.Ok(new
{
    timestamp = DateTime.UtcNow,
    service = "ledger-core",
    version = "7.7.7"
}));

app.Run();
