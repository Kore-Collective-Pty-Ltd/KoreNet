using KoreNet.Platform.Events;
using KoreNet.Platform.Governance;
using KoreNet.Platform.Hosting;

var builder = WebApplication.CreateBuilder(args);

// Structured JSON console logging so every platform log line (correlationId, event, audit) is machine-readable.
builder.Logging.AddJsonConsole();

// Governance thresholds are configuration-bound — never hardcoded limits in tools.
builder.Services.Configure<GovernanceOptions>(builder.Configuration.GetSection("Platform:Governance"));

// Claims → RBAC/ABAC projection is configuration-bound so the host targets Entra ID, a custom
// IdP, or gateway-injected claims without code changes.
builder.Services.Configure<PlatformSecurityOptions>(builder.Configuration.GetSection("Platform:Security"));

// The KoreNet unified agent platform control plane (Tool Hub, MCP, governance, approvals, audit, orchestration).
builder.Services.AddKoreNetPlatform();

// Seed the initial tool set into the Tool Hub at startup. The built-in `verification` tool is
// ensured as a first-class initial tool inside the tools plugin; the rest of the seed is config-bound.
builder.Services.Configure<ToolSeedOptions>(builder.Configuration.GetSection("Platform:ToolHub"));
builder.Services.AddKoreNetPlatformToolSeed();

// Event-driven topic routing. Events fan out to in-process subscribers AND a bus transport,
// routed per the KoreNet doctrine. The in-memory transport is the default; a deployment
// registers an Azure Service Bus / Event Grid transport (IPlatformEventTransport) to go live.
builder.Services.Configure<EventRoutingOptions>(builder.Configuration.GetSection("Platform:EventRouting"));
builder.Services.AddKoreNetPlatformEventRouting();

// Authentication is added by the deployment (e.g. AddAuthentication().AddJwtBearer(...) for Entra ID).
// When a token is present, HttpContext.User is projected onto the platform principal by the
// correlation middleware; when absent, the caller is Anonymous and governance fails closed.
builder.Services.AddAuthentication();
builder.Services.AddAuthorization();

var app = builder.Build();

app.UseAuthentication();
app.UseAuthorization();

// Establish the ambient correlation context (correlationId + causationId) for every request.
app.UseKoreNetPlatform();

// Liveness / readiness for orchestration and health monitoring.
app.MapGet("/health", () => Results.Ok(new { status = "healthy", service = "korenet-platform" }))
   .WithTags("Health").AllowAnonymous();
app.MapGet("/readyz", () => Results.Ok(new { status = "ready" }))
   .WithTags("Health").AllowAnonymous();

// Root discovery banner listing the control-plane surface (agents discover capabilities via the Tool Hub / MCP).
app.MapGet("/", () => Results.Ok(new
{
    service = "korenet-platform",
    description = "KoreNet unified agent platform control plane",
    endpoints = new[]
    {
        "POST /api/toolhub/register",
        "GET  /api/toolhub/tools",
        "GET  /api/toolhub/capabilities",
        "GET  /mcp",
        "POST /api/orchestrations/run",
        "POST /api/orchestrations/simulate",
        "POST /api/approvals/request",
        "GET  /api/audit",
        "POST /api/agents/register",
    },
})).WithTags("Discovery").AllowAnonymous();

// Mount the full platform control-plane surface.
app.MapKoreNetPlatform();

app.Run();

/// <summary>Program entry point marker to enable WebApplicationFactory-based integration tests.</summary>
public partial class Program;
