using Common.Fabric;
using Common.Fabric.Messaging;
using KorePaymentMirror.Module.Config;
using KorePaymentMirror.Module.Events;
using KorePaymentMirror.Module.Integration;
using KorePaymentMirror.Module.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.Configure<KorePaymentMirrorOptions>(builder.Configuration.GetSection("KorePaymentMirror"));

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath)) c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
});
builder.Services.AddHttpClient();

// PRODUCTION ENFORCEMENT: ITrancheRepository requires PostgreSQL — no in-memory fallback.
var mirrorDbCs = builder.Configuration.GetConnectionString("PostgresConnection")
    ?? builder.Configuration.GetConnectionString("MirrorDb")
    ?? Environment.GetEnvironmentVariable("ConnectionStrings__PostgresConnection")
    ?? throw new InvalidOperationException(
        "[PRODUCTION ENFORCEMENT] PostgresConnection connection string is required for KorePaymentMirror. No in-memory fallback allowed.");
builder.Services.AddSingleton<ITrancheRepository>(new PostgresTrancheRepository(mirrorDbCs));
builder.Services.AddSingleton<IStandardCharteredCollateralMirrorReporter, StandardCharteredCollateralMirrorReporter>();

builder.Services.AddSingleton<IKmaCredentialProvider, KmaCredentialProvider>();
builder.Services.AddTransient<KmaSigningHandler>();
builder.Services.AddHttpClient<IKmaResolverClient, KmaResolverClient>()
    .AddHttpMessageHandler<KmaSigningHandler>();
builder.Services.AddHttpClient<IKorePaymentMirrorChainClient, KorePaymentMirrorChainClient>();
builder.Services.AddHttpClient<ICryptoHostVenueRouter, CryptoHostVenueRouter>();
builder.Services.AddHttpClient<IBenjiipProceedsSweeper, BenjiipProceedsSweeper>();
builder.Services.AddHttpClient<IFlashLoanClient, FlashLoanClient>();
builder.Services.AddHttpClient<IFlashMintClient, FlashMintClient>();
builder.Services.AddHttpClient<ICitibankInfinityCreditClient, CitibankInfinityCreditClient>();
builder.Services.AddHttpClient<IMasterWalletReceiptClient, MasterWalletReceiptClient>();

// Scoped (not Singleton) because PaymentMirrorEventPublisher captures IMessageBus
// and IAuditTrail, both of which are registered as Scoped by Common.Fabric. Holding
// them in a root-lifetime captive would (a) throw "Cannot resolve scoped service
// from root provider" under ValidateScopes=true in dev, and (b) silently pin stale
// scoped dependency instances across unrelated requests in prod — the exact
// captive-dependency anti-pattern the Devin Review flagged.
builder.Services.AddScoped<IPaymentMirrorEventPublisher, PaymentMirrorEventPublisher>();
builder.Services.AddScoped<IKorePaymentMirrorService, KorePaymentMirrorService>();
builder.Services.AddScoped<RailSyncEgressListener>();
builder.Services.AddScoped<ApoSpendableTransitionListener>();
builder.Services.AddScoped<BlockchainBurnListener>();
builder.Services.AddScoped<KorePulseCreditBurnListener>();
builder.Services.AddScoped<SaRailEgressBridge>();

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

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.MapControllers();
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "KorePaymentMirror", version = "7.7.7", timestamp = DateTimeOffset.UtcNow }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "KorePaymentMirror", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "KorePaymentMirror", version = "7.7.7" }));

app.Run();
