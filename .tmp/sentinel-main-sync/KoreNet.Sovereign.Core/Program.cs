using Microsoft.EntityFrameworkCore;
using KoreNet.Sovereign.Core.Data;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

builder.Services.AddDbContext<SovereignDbContext>(options =>
{
    var connectionString = builder.Configuration.GetConnectionString("SovereignDb")
        ?? Environment.GetEnvironmentVariable("SOVEREIGN_DB_CONNECTION_STRING")
        ?? throw new InvalidOperationException(
            "[PRODUCTION ENFORCEMENT] SovereignDb connection string is required. " +
            "Set ConnectionStrings:SovereignDb or SOVEREIGN_DB_CONNECTION_STRING. No localhost fallback allowed.");
    options.UseNpgsql(connectionString);
});

builder.Services.AddHealthChecks()
    .AddDbContextCheck<SovereignDbContext>("sovereign-db");

builder.Services.AddEndpointsApiExplorer();

var app = builder.Build();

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

app.Run();
