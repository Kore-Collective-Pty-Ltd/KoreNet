using Elsa.Extensions;
using Elsa.Persistence.EFCore.Extensions;
using Elsa.Persistence.EFCore.Modules.Management;
using Elsa.Persistence.EFCore.Modules.Runtime;
using KoreWorkflow.Fabric.Actions;
using KoreWorkflow.Fabric.Actions.BuiltIn;
using KoreWorkflow.Fabric.Api;
using KoreWorkflow.Fabric.Data;
using KoreWorkflow.Fabric.Designer;
using KoreWorkflow.Fabric.Security;
using KoreWorkflow.Fabric.Services;
using KoreWorkflow.Fabric.Workflows;
using Medallion.Threading.SqlServer;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.EntityFrameworkCore;

var builder = WebApplication.CreateBuilder(args);
var config = builder.Configuration;

// Fail closed: the fabric refuses to start without durable MSSQL persistence.
var sql = config.GetConnectionString("WorkflowFabric");
if (string.IsNullOrWhiteSpace(sql))
{
    throw new InvalidOperationException("ConnectionStrings:WorkflowFabric (MSSQL / Azure SQL) is required.");
}

builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddDbContext<FabricDbContext>(o => o.UseSqlServer(sql, s => s.MigrationsHistoryTable("__EFMigrationsHistory", FabricDbContext.Schema)));

var events = config.GetSection("Fabric:Events").Get<FabricEventOptions>() ?? new FabricEventOptions();
builder.Services.AddSingleton(events);
builder.Services.AddSingleton(config.GetSection("Fabric:Probe").Get<ProbeOptions>() ?? new ProbeOptions());
builder.Services.AddHttpClient("fabric-probe", c => c.Timeout = TimeSpan.FromSeconds(10));
builder.Services.AddSingleton<FabricReadiness>();
builder.Services.AddScoped<AuditLog>();
builder.Services.AddScoped<RunService>();
builder.Services.AddSingleton<IFabricAction, ServiceProbeAction>();
builder.Services.AddSingleton<IFabricAction, OperationalNoticeAction>();
builder.Services.AddSingleton<IFabricAction, GovernanceAttestationAction>();
builder.Services.AddSingleton(config.GetSection("Fabric:Teams").Get<TeamsOptions>() ?? new TeamsOptions());
builder.Services.AddHttpClient("fabric-teams", c => c.Timeout = TimeSpan.FromSeconds(15));
builder.Services.AddSingleton<IFabricAction, TeamsChannelPostAction>();
builder.Services.AddSingleton<IFabricAction, PublishDefinitionAction>();
builder.Services.AddSingleton<FabricActionRegistry>();
builder.Services.AddHostedService<OutboxDispatcher>();

builder.Services.AddElsa(elsa =>
{
    elsa.UseWorkflowManagement(m => m.UseEntityFrameworkCore(ef => ef.UseSqlServer(sql)));
    elsa.UseWorkflowRuntime(r =>
    {
        r.UseEntityFrameworkCore(ef => ef.UseSqlServer(sql));
        r.DistributedLockProvider = _ => new SqlDistributedSynchronizationProvider(sql);
    });
    elsa.AddActivitiesFrom<GovernedActionWorkflow>();
    elsa.AddWorkflow<GovernedActionWorkflow>();
});

var jwt = config.GetSection("Fabric:Auth:Jwt");
builder.Services.AddAuthentication("Fabric")
    .AddPolicyScheme("Fabric", "JWT or LICK", o => o.ForwardDefaultSelector = ctx =>
        ctx.Request.Headers.ContainsKey(LickAuthenticationHandler.SignatureHeader) ? LickAuthenticationHandler.SchemeName : JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(o =>
    {
        o.Authority = jwt["Authority"];
        o.Audience = jwt["Audience"];
        o.MapInboundClaims = false;
        o.TokenValidationParameters.RoleClaimType = "roles";
        o.TokenValidationParameters.NameClaimType = "name";
    })
    .AddScheme<LickAuthenticationOptions, LickAuthenticationHandler>(LickAuthenticationHandler.SchemeName, o => o.HmacKey = config["Fabric:Auth:LickHmacKey"]);
builder.Services.AddAuthorizationBuilder()
    .SetFallbackPolicy(new Microsoft.AspNetCore.Authorization.AuthorizationPolicyBuilder().RequireAuthenticatedUser().Build());

var app = builder.Build();

app.Use((http, next) => Correlation.Middleware(http, () => next(http)));
app.UseAuthentication();
app.UseAuthorization();

app.MapGet("/healthz", () => Results.Ok(new { status = "ok" })).AllowAnonymous();
app.MapGet("/readyz", async (FabricDbContext db, FabricReadiness readiness, CancellationToken ct) =>
{
    var (ready, dependencies) = await readiness.CheckAsync(db, ct);
    return ready ? Results.Ok(new { status = "ready", dependencies }) : Results.Json(new { status = "not-ready", dependencies }, statusCode: 503);
}).AllowAnonymous();
app.MapFabricApi();
app.MapDesignerApi();

// Startup migration convoy fix (mirrors KoreNet.API): schema application is
// owned out-of-band by the additive, idempotent SQL runner. Startup does NOT
// migrate by default; the gate exists only for deliberately controlled,
// one-instance migration runs (e.g. a fresh database).
var startupMigrationsEnabled = string.Equals(
    Environment.GetEnvironmentVariable("KORENET_STARTUP_MIGRATIONS"),
    "true",
    StringComparison.OrdinalIgnoreCase);
if (startupMigrationsEnabled)
{
    try
    {
        await RegistrySync.MigrateAsync(app.Services, app.Lifetime.ApplicationStopping);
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

await RegistrySync.InitialiseAsync(app.Services, app.Lifetime.ApplicationStopping);
await app.RunAsync();

public partial class Program;
