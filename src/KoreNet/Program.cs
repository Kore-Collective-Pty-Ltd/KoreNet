using KoreNet.PostGenesisVerification.Host;
using Kore.ISO20022;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Common.Fabric.ULL;
using Common.Fabric.Compliance;
using Common.Fabric.Security;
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
builder.Services.AddSwaggerGen();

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

app.UseEndpoints(endpoints =>
{
    endpoints.MapControllers();
    endpoints.MapHealthChecks("/healthz");
});

app.Run();
