using Common.Fabric;
using Common.Fabric.Messaging;
using SovereignDomains.Module.Data;
using SovereignDomains.Module.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
// KoreID-enforcement Stage 1 - Warn (non-breaking): logs any event-bus publish lacking its own
// KoreID or a sender/predecessor KoreID but still emits. Advance to Enforce per
// docs/runbooks/koreid-enforcement-rollout.md once lineage coverage is 100%.
builder.Services.AddKoreIdEnforcement(KoreIdEnforcementMode.Warn, requirePredecessor: true);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
builder.Services.AddHealthChecks()
    .AddCheck<SovereignDbHealthCheck>("sovereign-db");
builder.Services.AddHttpClient();

builder.Services.AddSingleton<SovereignDb>();

// Domain services — each persists to its own schema in the sovereign Azure SQL
// store, initialized at startup by SovereignDb.EnsureSchema().
builder.Services.AddSingleton<TenantRegistryService>();
builder.Services.AddSingleton<FleetUnifyService>();
builder.Services.AddSingleton<KoreHqService>();
builder.Services.AddSingleton<IsdoRegistryService>();
builder.Services.AddSingleton<ReliabilityService>();
builder.Services.AddSingleton<AutoHealService>();
builder.Services.AddSingleton<SentinelChatService>();
builder.Services.AddSingleton<ShadowBalancingService>();
builder.Services.AddSingleton<ReportingPlatformService>();
builder.Services.AddSingleton<RememberMeService>();
builder.Services.AddSingleton<KorePayXService>();
builder.Services.AddSingleton<SaharaCorridorService>();
builder.Services.AddSingleton<SmartCityService>();
builder.Services.AddSingleton<SpotCommodityService>();
builder.Services.AddSingleton<PhysicalStorageService>();
builder.Services.AddSingleton<IotRfidService>();
builder.Services.AddSingleton<DiamondCertService>();
builder.Services.AddSingleton<TokenRegistryService>();
builder.Services.AddSingleton<EthereumNodeService>();
builder.Services.AddSingleton<Form43101Service>();
builder.Services.AddSingleton<DigitalBridgeService>();
builder.Services.AddSingleton<GrafanaDashboardService>();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();
app.UseRouting();
app.UseAuthorization();
app.MapControllers();
app.MapHealthChecks("/health");
app.MapHealthChecks("/health/live");
app.MapHealthChecks("/health/ready");
app.MapGet("/", () => Results.Redirect("/swagger"));

app.Run();
