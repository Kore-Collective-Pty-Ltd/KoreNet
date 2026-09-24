using Common.Fabric.Messaging;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Common.Fabric;
using Common.Fabric.Auth;
using Common.Fabric.Services;
using Common.Fabric.ULL;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Mvc;
using KoreChain.Orchestration.Module.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddControllers();
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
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

builder.Services.AddScoped<IKoreChainOrchestrationService, KoreChainOrchestrationService>();
builder.Services.AddSingleton<Common.Fabric.Security.IMilitaryGradeSecurity, Common.Fabric.Security.MilitaryGradeSecurity>();
builder.Services.AddSingleton<Common.Fabric.Security.IIntrusionDetectionSystem, Common.Fabric.Security.IntrusionDetectionSystem>();

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, lo => lo.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1);
    options.ListenAnyIP(50051, lo => lo.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2);
});

// Fail fast at container-build time if AddCommonFabric's canonical
// IMessageBus or IKoreEventHubPublisher registrations have been shadowed
// by a later AddSingleton/AddScoped, or if a pre-AddCommonFabric
// IMessageBus pre-registration silently no-op'd the EventHub mirroring
// decorator (the class of bug fixed in PR #4431/#4462/#4466). Runs once
// at startup - zero cost in the hot path.
// KoreID-enforcement rollout Stage 1 - Warn (non-breaking): logs any publish lacking a
// KoreID or sender/predecessor KoreID but still emits. Guarantees every event-bus message
// carries its own KoreID + the sender's KoreID (lineage predecessor). Advance to Enforce
// per docs/runbooks/koreid-enforcement-rollout.md once coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);
builder.Services.ValidateCommonFabricMessaging();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();
app.UseMiddleware<Common.Fabric.Security.ZeroTrustMiddleware>();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "KoreChainOrchestration", version = "7.7.7", evidence_basis = "Process liveness only: this endpoint answers if the host is up. It asserts nothing about chain or upstream availability" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "KoreChainOrchestration", version = "7.7.7", evidence_basis = "Process liveness only" }));

// Readiness must depend on the upstream this module cannot work without, otherwise it reports
// ready while every orchestration call would fail.
app.MapGet("/health/ready", async (IKoreChainOrchestrationService service) =>
{
    var upstreamReachable = await service.GetHealthAsync();
    var payload = new
    {
        status = upstreamReachable ? "ready" : "not-ready",
        module = "KoreChainOrchestration",
        version = "7.7.7",
        upstreamReachable,
        evidence_basis = "Live HTTP probe of the configured KoreChain API endpoint"
    };
    return upstreamReachable ? Results.Ok(payload) : Results.Json(payload, statusCode: StatusCodes.Status503ServiceUnavailable);
});

app.Run();
