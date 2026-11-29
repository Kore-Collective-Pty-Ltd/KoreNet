using Microsoft.EntityFrameworkCore;
using Fabric.Data;
using Fabric.Data.Data;
using KoreNet.Sovereign.Core.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Persistence — all data access via the shared Fabric data layer (SQL Server).
// AddFabricData resolves ConnectionStrings:FabricDb (or KORENET_SQL_CONNECTION_STRING /
// FABRIC_SQL_CONNECTION_STRING env vars) and fails fast when none is configured.
builder.Services.AddFabricData(builder.Configuration);

builder.Services.AddHealthChecks()
    .AddDbContextCheck<FabricDbContext>("sovereign-db");

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme).AddJwtBearer(options =>
{
    options.Authority = "https://auth.korenet.cloud";
    options.Audience = "korenet-fleet";
    options.RequireHttpsMetadata = true;
});
builder.Services.AddAuthorization();
builder.Services.AddSingleton<ChainAnalyticsIndex>();
builder.Services.AddSingleton<ProofOfReservesEvaluator>();
builder.Services.AddSingleton<DigitalAssetFreezePolicyEngine>();
builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddSingleton<DigitalAssetControlContextProvider>();

var app = builder.Build();

// Ensure the sovereign schema exists on startup (mirrors the AccountsOrchestrator module pattern).
try
{
    using var scope = app.Services.CreateScope();
    var dbContext = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
    await dbContext.Database.MigrateAsync();
    var startupLogger = scope.ServiceProvider.GetRequiredService<ILoggerFactory>().CreateLogger("SovereignCore.Startup");
    startupLogger.LogInformation("Sovereign Core database migrations applied successfully");
}
catch (Exception ex)
{
    var startupLogger = app.Services.GetRequiredService<ILoggerFactory>().CreateLogger("SovereignCore.Startup");
    startupLogger.LogWarning(ex, "Error applying database migrations - attempting to ensure database is created");

    // Fallback: try to create the database if migrations fail
    try
    {
        using var scope = app.Services.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        await dbContext.Database.EnsureCreatedAsync();
        startupLogger.LogInformation("Sovereign Core database created successfully");
    }
    catch (Exception createEx)
    {
        startupLogger.LogError(createEx, "Failed to create database - sovereign records will not be persisted");
    }
}

app.UseAuthentication();
app.UseAuthorization();

app.MapGrpcReflectionService();

app.MapHealthChecks("/health");
app.MapHealthChecks("/health/ready");
app.MapHealthChecks("/health/live");

app.MapGet("/", () => Results.Ok(new
{
    Service = "KoreNet.Sovereign.Core",
    Version = "7.7.7",
    Description = "Kore Nation Sovereign Financial Architecture",
    Modules = new[]
    {
        "Sovereign DAO Cooperative",
        "Central Bank & Financial Regulatory Authority",
        "Sovereign Treasury",
        "Commonwealth Sovereign Reserve",
        "Custodial Trust & Title Registry",
        "Independent Audit Authority",
        "Standards & Certification Authority",
        "Financial Arbitration Court",
        "Systemic Insurance Fund",
        "People's Bank Network"
    },
    ConstitutionalInvariants = new[]
    {
        "Recognition ≠ Settlement",
        "No settlement without legal finality",
        "Dual control everywhere",
        "Treasury cannot compel monetary issuance",
        "Audit authority cannot be overridden",
        "Public repository is immutable"
    },
    Status = "Operational",
    Timestamp = DateTime.UtcNow
}));

app.MapGet("/api/sovereign/status", () => Results.Ok(new
{
    Status = "Healthy",
    Modules = new Dictionary<string, object>
    {
        ["SovereignDAO"] = new { Status = "Active", Chambers = 2 },
        ["CentralBank"] = new { Status = "Active", LicensesIssued = 0 },
        ["Treasury"] = new { Status = "Active", BudgetCount = 0 },
        ["CommonwealthReserve"] = new { Status = "Active", TotalAssets = 0m },
        ["CustodialTrust"] = new { Status = "Active", TitlesRegistered = 0 },
        ["AuditAuthority"] = new { Status = "Active", EngagementsActive = 0 },
        ["StandardsAuthority"] = new { Status = "Active", StandardsPublished = 0 },
        ["ArbitrationCourt"] = new { Status = "Active", DisputesPending = 0 },
        ["InsuranceFund"] = new { Status = "Active", FundValue = 0m },
        ["PeoplesBankNetwork"] = new { Status = "Active", MemberCount = 0 }
    },
    Timestamp = DateTime.UtcNow
}));

app.MapGet("/api/sovereign/constitutional-events", () => Results.Ok(new
{
    Events = Array.Empty<object>(),
    TotalCount = 0,
    Message = "No constitutional events recorded"
}));

app.MapPost("/api/v1/controls/validate/chain-analytics",
    (ChainAnalyticsRequest request, ChainAnalyticsIndex index) =>
        Results.Ok(index.Build(request.Blocks, request.RequiredConfirmations))).RequireAuthorization();

app.MapPost("/api/v1/controls/preview/proof-of-reserves",
    (ProofOfReservesEvaluationRequest request, ProofOfReservesEvaluator evaluator) =>
        Results.Ok(evaluator.Evaluate(request with { EvidenceAuthenticityVerified = false }))).RequireAuthorization();

app.MapPost("/api/v1/controls/validate/digital-asset-freeze",
    (DigitalAssetFreezeRequest request, HttpContext httpContext, DigitalAssetFreezePolicyEngine engine,
        DigitalAssetControlContextProvider contextProvider) =>
    {
        var correlationId = httpContext.Request.Headers["X-Correlation-Id"].ToString();
        var causationId = httpContext.Request.Headers["X-Causation-Id"].ToString();
        if (string.IsNullOrWhiteSpace(correlationId) || string.IsNullOrWhiteSpace(causationId))
            return Results.BadRequest(new { Error = "X-Correlation-Id and X-Causation-Id are required" });
        return Results.Ok(engine.Evaluate(request.Order, contextProvider.Create(correlationId, causationId)));
    }).RequireAuthorization();

app.Run();

public sealed record ChainAnalyticsRequest(IReadOnlyList<IndexedChainBlock> Blocks, int RequiredConfirmations);
public sealed record DigitalAssetFreezeRequest(DigitalAssetControlOrder Order);
