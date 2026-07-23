using Common.Fabric;
using Common.Fabric.Messaging;
using Common.Fabric.Auth;
using Common.Fabric.Security;
using DeploymentOrchestrator.Module.Services;
using M1TokenDeployment.Module.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddHttpClient();
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath)) c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
});

builder.Services.Configure<JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var jwtSection = builder.Configuration.GetSection("JwtValidation");
        var jwtOpts = jwtSection.Get<JwtValidationOptions>() ?? new JwtValidationOptions();
        options.RequireHttpsMetadata = false;
        options.SaveToken = true;
        options.TokenValidationParameters = JwtValidationOptions.CreateTokenValidationParameters(jwtOpts);
    });

builder.Services.AddScoped<IM1TokenDeploymentService, M1TokenDeploymentService>();
builder.Services.AddScoped<IDeploymentOrchestratorService, DeploymentOrchestratorService>();
builder.Services.AddSingleton<IMilitaryGradeSecurity, MilitaryGradeSecurity>();
builder.Services.AddSingleton<IIntrusionDetectionSystem, IntrusionDetectionSystem>();

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, lo => lo.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1);
});

// KoreID-enforcement rollout Stage 1 - Warn (non-breaking): logs any publish lacking a
// KoreID or sender/predecessor KoreID but still emits. Guarantees every event-bus message
// carries its own KoreID + the sender's KoreID (lineage predecessor). Advance to Enforce
// per docs/runbooks/koreid-enforcement-rollout.md once coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);
builder.Services.ValidateCommonFabricMessaging();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();
app.UseDefaultFiles();
app.UseStaticFiles();
app.UseMiddleware<ZeroTrustMiddleware>();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();

app.MapGet("/api/v1/deployment-orchestrator/info", () => Results.Ok(new
{
    service = "DeploymentOrchestrator",
    version = "7.7.7",
    description = "Coordinates chain, smart-contract, bridge, token, coin, and M1 deployment flows",
    endpoints = new[]
    {
        "POST /api/v1/deployment-orchestrator/deploy-all",
        "GET /api/v1/deployment-orchestrator/health",
        "GET /api/v1/deployment-orchestrator/preset-plan",
        "GET /api/v1/deployment-orchestrator/asset-registry",
        "PUT /api/v1/deployment-orchestrator/asset-registry",
        "POST /api/v1/deployment-orchestrator/asset-registry/deployment-request"
    }
}));

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "DeploymentOrchestrator", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "DeploymentOrchestrator", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "DeploymentOrchestrator", version = "7.7.7" }));

app.Run();