using Common.Fabric;
using Common.Fabric.Middleware;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Microsoft.Extensions.DependencyInjection.Extensions;
using KoreTradeX.Module.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Common.Fabric.Messaging;
using KoreNet.Messaging.Extensions;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
// KoreID-enforcement Stage 1 - Warn (non-breaking): logs any event-bus publish lacking its own
// KoreID or a sender/predecessor KoreID but still emits. Advance to Enforce per
// docs/runbooks/koreid-enforcement-rollout.md once lineage coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);
builder.Services.RemoveAll<IAuditTrail>();
builder.Services.AddHttpContextAccessor();
builder.Services.AddSingleton<IInfrastructureErrorPublisher, ServiceBusInfrastructureErrorPublisher>();
builder.Services.AddScoped<IAuditTrail, KoreTradeXAuditTrail>();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddHealthChecks();
builder.Services.AddHttpClient();
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme).AddJwtBearer(options =>
{
    options.Authority = "https://auth.korenet.cloud";
    options.Audience = "korenet-fleet";
    options.RequireHttpsMetadata = true;
});
builder.Services.AddAuthorization();
builder.Services.AddSimulationGuard();

// Register the module's UETR search service. Optional cross-module UETR search
// dependencies (IKorePulse/IKoreValues/IKoreID/... UetrSearchService) are
// injected as nullable params — absent when this Host runs standalone, which
// is the sovereign-grade per-module deployment topology.
builder.Services.AddScoped<IKoreTradeXUetrSearchService, KoreTradeXUetrSearchService>();

// Remote KoreOrchestrator UETR search — resolves the optional
// IKoreOrchestratorUetrSearchService cross-search dependency (KOREORCHESTRATOR_ENDPOINT).
builder.Services.AddKoreOrchestratorUetrSearchClient(builder.Configuration);
builder.Services.AddSingleton<IPreTradeRiskEvaluator, PreTradeRiskEvaluator>();
builder.Services.AddSingleton<IMarketSurveillanceEvaluator, MarketSurveillanceEvaluator>();
builder.Services.AddSingleton<ITradeReconstructionService, TradeReconstructionService>();
builder.Services.AddSingleton<MarketCreditExposureEvaluator>();

var app = builder.Build();
if (app.Environment.IsProduction())
{
    app.ValidateProductionMode();
    _ = app.Services.GetRequiredService<IInfrastructureErrorPublisher>();
}

app.UseSwagger();
app.UseSwaggerUI();
app.UseRouting();
app.UseSimulationGuard();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapHealthChecks("/health");
app.MapHealthChecks("/health/live");
app.MapHealthChecks("/health/ready");
app.MapGet("/", () => Results.Redirect("/swagger"));

app.Run();
