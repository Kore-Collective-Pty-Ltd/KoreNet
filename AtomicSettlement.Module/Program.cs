using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Common.Fabric;
using Common.Fabric.Auth;
using Common.Fabric.Messaging;
using Common.Fabric.Services;
using Common.Fabric.ULL;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Mvc;
using AtomicSettlement.Module.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
// Correlation-enforcement rollout Stage 1 — Warn (non-breaking: logs an uncorrelated
// publish but still emits it). Must sit after AddCommonFabric and before
// ValidateCommonFabricMessaging so it replaces the single IMessageBus factory in place.
// Advance this pilot to CorrelationEnforcementMode.Enforce once correlation-coverage is
// 100% per docs/runbooks/correlation-enforcement-rollout.md.
builder.Services.AddCorrelationEnforcement(Common.Fabric.Messaging.CorrelationEnforcementMode.Warn);
// KoreID-enforcement rollout Stage 1 — Warn (non-breaking: logs a publish that lacks a
// KoreID or a sender/predecessor KoreID but still emits it). Sits after correlation
// enforcement so the two decorators compose (each publish is checked for correlationId,
// koreId, and sender/predecessor koreId). requirePredecessor:true measures KoreID-lineage
// coverage too. Advance this pilot to KoreIdEnforcementMode.Enforce once coverage is 100%
// per docs/runbooks/koreid-enforcement-rollout.md.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);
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

builder.Services.AddScoped<IAtomicSettlementService, AtomicSettlementService>();
// Bank-side settlement extension: presettlement from the infinity facility
// onto the bank's own ledger before the on-chain leg (same contract as the
// STP fleet bindings / KoreNet.API bank-side service). Options bind from
// BankSide:Settlement; empty URLs degrade honestly to the DLT failover —
// never a fabricated posting.
builder.Services.AddHttpClient("BankSidePresettlement", client =>
    client.Timeout = TimeSpan.FromSeconds(
        builder.Configuration.GetValue<int>("BankSide:Settlement:HttpTimeoutSeconds", 30)));
builder.Services.AddScoped<AtomicSettlement.Module.Services.BankSidePresettlementService>();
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
builder.Services.ValidateCommonFabricMessaging();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();
app.UseMiddleware<Common.Fabric.Security.ZeroTrustMiddleware>();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "AtomicSettlement", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "AtomicSettlement", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "AtomicSettlement", version = "7.7.7" }));

app.Run();
