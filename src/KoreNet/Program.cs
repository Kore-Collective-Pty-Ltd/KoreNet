using KoreNet.PostGenesisVerification.Host;
using Kore.ISO20022;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Common.Fabric.ULL;
using Common.Fabric.Compliance;
using Common.Fabric.Security;
using Common.Fabric.Banking;
using Common.Fabric.Validators;
using Common.Fabric.CBDC;
using Common.Fabric.Clients;
using Common.Fabric.KoreChain;
using KoreNet.Middleware;
using KoreNet.PreGenesisReadiness.Host;
using KoreNet.GenesisFinalization.Host;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Serilog;

var builder = WebApplication.CreateBuilder(args);

builder.Host.UseSerilog((ctx, lc) =>
{
    lc.ReadFrom.Configuration(ctx.Configuration);
});

builder.Services.AddControllers()
    .AddJsonOptions(o => { o.JsonSerializerOptions.PropertyNamingPolicy = null; });

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
// Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});


builder.Services.AddGrpc(options =>
{
    options.MaxReceiveMessageSize = 10 * 1024 * 1024; // 10MB
});

builder.Services.AddIso20022Services(builder.Configuration);

builder.Services.AddScoped<UniversalAIOrchestrationService>();
builder.Services.AddScoped<UniversalSettlementService>();
builder.Services.AddScoped<EscrowSmartContractService>();
builder.Services.AddScoped<KoreIdService>();
builder.Services.AddScoped<UniversalLickService>();

builder.Services.AddScoped<IAuditTrail, AuditTrail>();
builder.Services.AddScoped<IUniversalLiquidityLedgerService, UniversalLiquidityLedgerService>();
builder.Services.AddScoped<IRegulatoryComplianceEngine, RegulatoryComplianceEngine>();
builder.Services.AddScoped<IEncryptionService, EncryptionService>();

// Fix missing DI registrations required by Common.Fabric service graph
// Compliance services (need HttpClient for external API calls)
builder.Services.AddHttpClient<IBaselCalculationService, BaselCalculationService>();
builder.Services.AddHttpClient<IFatfValidationService, FatfValidationService>();
builder.Services.AddHttpClient<IOfacScreeningService, OfacScreeningService>();

// Interface registrations for services also registered as concrete types above
builder.Services.AddScoped<IUniversalLickService, UniversalLickService>();
builder.Services.AddScoped<IUniversalSettlementService, UniversalSettlementService>();

// Security & key management
builder.Services.AddScoped<ILickKeyService, LickKeyService>();

// Banking & ULL transitive dependencies
builder.Services.AddScoped<IGlobalBankingIntegrationService, GlobalBankingIntegrationService>();
builder.Services.AddScoped<IAzureGlobalValidatorNetwork, AzureGlobalValidatorNetwork>();
builder.Services.AddScoped<ICBDCIntegrationService, CBDCIntegrationService>();

// KoreChain client (blockchain anchoring)
builder.Services.AddSingleton(new KoreChainOptions
{
    Endpoint = builder.Configuration["KoreChain:Endpoint"] ?? "https://korechain.korenet.cloud",
    ApiKey = builder.Configuration["KoreChain:ApiKey"] ?? "",
    Network = builder.Configuration["KoreChain:Network"] ?? "ethereum-mainnet",
    TimeoutSeconds = int.TryParse(builder.Configuration["KoreChain:TimeoutSeconds"], out var kct) ? kct : 30
});
builder.Services.AddHttpClient<IKoreChainClient, KoreChainHttpClient>();

// Fabric gRPC client
builder.Services.AddSingleton<IFabricClient>(sp =>
    new FabricGrpcClient(
        builder.Configuration["Fabric:Endpoint"] ?? "https://fabric.korenet.cloud",
        sp.GetService<Microsoft.Extensions.Logging.ILogger<FabricGrpcClient>>()));

// Pre-Genesis Readiness Assessment
builder.Services.AddPreGenesisReadiness(builder.Configuration);
// Genesis Global Finalization
builder.Services.AddGenesisFinalization(builder.Configuration);
// Post-Genesis Verification
builder.Services.AddPostGenesisVerification(builder.Configuration);

// Military-Grade Security for ZeroTrustMiddleware
builder.Services.AddSingleton<IMilitaryGradeSecurity, MilitaryGradeSecurity>();
builder.Services.AddSingleton<IIntrusionDetectionSystem, IntrusionDetectionSystem>();

builder.Services.AddHealthChecks();

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseDeveloperExceptionPage();
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseRouting();
app.UseSerilogRequestLogging();

app.UseMiddleware<Common.Fabric.Security.ZeroTrustMiddleware>();

app.MapControllers();
app.MapHealthChecks("/healthz");
app.MapHealthChecks("/health/live");
app.MapHealthChecks("/health/ready");

app.Run();
