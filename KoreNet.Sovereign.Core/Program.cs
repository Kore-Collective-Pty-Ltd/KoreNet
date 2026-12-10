using Microsoft.EntityFrameworkCore;
using Fabric.Data;
using Fabric.Data.Data;
using KoreNet.Sovereign.Core.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;

using KoreNet.Common.Persistence;
var builder = WebApplication.CreateBuilder(args);

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Consolidated persistence: the sovereign domain folded into the shared
// FabricDbContext (schema "sovereign", see Fabric.Data/Data/Configuration/
// SovereignConfigurations.cs). AddFabricData resolves the SQL Server
// connection string from KORENET_SQL_CONNECTION_STRING / FabricSqlDb and
// fails closed when none is configured - no localhost fallback.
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

// Startup migration convoy fix (mirrors KoreNet.API): FabricDbContext carries
// the shared-store baseline migration, which can never replay against
// KoreNetProd - the database pre-dates the consolidation and already contains
// the objects under module-private migration history, so MigrateAsync() aborts
// on the first collision ("There is already an object named ...") without
// creating anything. Schema application is out-of-band through the additive,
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

public sealed record ChainAnalyticsRequest(IReadOnlyList<IndexedChainBlock> Blocks, int RequiredConfirmations);
public sealed record DigitalAssetFreezeRequest(DigitalAssetControlOrder Order);
